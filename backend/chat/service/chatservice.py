"""世界遗产智能对话服务。

保留原 /chat 的流式输出与自动保存协议；新增：
- 世界遗产系统提示词
- build_context / trim_context：最近 10 轮、最多约 8000 字符历史
- 只读工具调用循环与异常兜底
"""

from __future__ import annotations

import json
import uuid

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

from ai.LoadTools import LOCAL_SOURCE_NOTE, SYSTEM_PROMPT, TOOLS, llm, tools_map
from chat.dao import HistoryDao, TraceDao, chatdao
from chat.entity.ConversationEntity import ConversationEntity
from chat.service.map_link import build_map_link, build_source_url


# ===== 上下文配置 =====
MAX_HISTORY_TURNS = 10
MAX_CONTEXT_CHARS = 8000
MAX_TOOL_ROUNDS = 8
FOLLOWUP_ACKS = {"谢谢", "谢了", "好的", "好", "嗯", "明白了", "知道了", "再见", "拜拜", "ok"}


def _should_force_tool_call(parent_id: int, question: str) -> bool:
    """追问默认强制本轮至少调用一次图谱工具，避免只复用上一轮回答。"""
    if not parent_id:
        return False
    text = (question or "").strip().strip("。！？!?，, ").lower()
    return bool(text) and text not in FOLLOWUP_ACKS


def build_context(parent_id: int, username: str) -> list[BaseMessage]:
    """沿 parent_id 查历史链，转成从旧到新的 Human/AI 消息，只保留同用户记录。"""
    if not parent_id:
        return []

    rows = HistoryDao.get_context_chain(parent_id) or []
    messages: list[BaseMessage] = []
    for row in rows:
        if row.get("username") and row["username"] != username:
            continue
        if row.get("question"):
            messages.append(HumanMessage(content=row["question"]))
        if row.get("answer"):
            messages.append(AIMessage(content=row["answer"]))
    return messages


def trim_context(messages: list[BaseMessage]) -> list[BaseMessage]:
    """历史最多保留最近 10 轮、总字符不超过 8000；超了从最旧一轮开始丢。"""
    if not messages:
        return messages

    # 以 HumanMessage 为界切分成一轮轮问答
    turns: list[list[BaseMessage]] = []
    for msg in messages:
        if isinstance(msg, HumanMessage) or not turns:
            turns.append([msg])
        else:
            turns[-1].append(msg)

    turns = turns[-MAX_HISTORY_TURNS:]

    def total_chars() -> int:
        return sum(len(m.content or "") for turn in turns for m in turn)

    # 至少保留最近一轮；历史过长时优先丢最旧的
    while len(turns) > 1 and total_chars() > MAX_CONTEXT_CHARS:
        turns.pop(0)

    return [msg for turn in turns for msg in turn]


def _text_of(content) -> str:
    """兼容字符串/分块列表两种 content 形态，保证 SSE 正文始终是字符串。"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text") or ""))
        return "".join(parts)
    return "" if content is None else str(content)


def _invoke_tool(tool_call: dict) -> dict:
    name = tool_call.get("name")
    tool = tools_map.get(name)
    if tool is None:
        return {"error": f"未知工具：{name}"}
    try:
        return tool.invoke(tool_call.get("args") or {})
    except Exception as exc:
        print(f"[chat] 工具 {name} 执行失败：{type(exc).__name__}")
        return {"error": f"工具执行失败：{type(exc).__name__}"}


def chat(question: str, username: str = "cc", parent_id: int = 0):
    """生成器：yield 文本块，最后 yield {"_saved_history_id": id}。"""

    def generator():
        messages: list[BaseMessage] = [SystemMessage(content=SYSTEM_PROMPT)]
        messages.extend(trim_context(build_context(parent_id, username)))
        messages.append(HumanMessage(content=question))
        force_tool = _should_force_tool_call(parent_id, question)
        first_round_llm = (
            llm.bind_tools(TOOLS, tool_choice="required") if force_tool else llm
        )
        answer_parts: list[str] = []
        trace_id = uuid.uuid4().hex
        tool_trace: list[dict] = []
        had_error = False

        try:
            for round_index in range(MAX_TOOL_ROUNDS):
                ai_msg = None
                round_llm = first_round_llm if (force_tool and round_index == 0) else llm
                for chunk in round_llm.stream(messages):
                    text = _text_of(chunk.content)
                    if text:
                        answer_parts.append(text)
                        yield text
                    if getattr(chunk, "tool_call_chunks", None):
                        ai_msg = chunk if ai_msg is None else ai_msg + chunk

                if not ai_msg or not ai_msg.tool_calls:
                    break

                messages.append(ai_msg)
                for tc in ai_msg.tool_calls:
                    result = _invoke_tool(tc)
                    tool_trace.append(
                        {
                            "step": len(tool_trace) + 1,
                            "tool": tc.get("name"),
                            "args": tc.get("args") or {},
                            "result": result,
                        }
                    )
                    messages.append(
                        ToolMessage(
                            content=json.dumps(result, ensure_ascii=False, default=str),
                            tool_call_id=tc.get("id") or "",
                        )
                    )
            else:
                # 连续多轮仍要继续调用工具，避免无限循环
                if not answer_parts:
                    fallback = "抱歉，这次查询步骤过多，暂时无法完成。请缩小问题范围后再试。"
                    answer_parts.append(fallback)
                    had_error = True
                    yield fallback
        except Exception as exc:
            print(f"[chat] 模型/工具调用异常：{type(exc).__name__}: {str(exc)[:200]}")
            fallback = "抱歉，智能体调用模型或知识图谱时出错，暂时无法回答。请确认网络、模型配置和 Neo4j 服务后重试。"
            answer_parts.append(fallback)
            had_error = True
            yield fallback

        full_answer = "".join(answer_parts).strip()
        if not full_answer:
            full_answer = "抱歉，这次没有生成有效回答，请换个问法再试。"
            had_error = True
            yield full_answer

        # 有图谱命中时追加本地来源和数据链/地图链接；
        # 没有图谱命中时明确说明这是大模型补充，不能伪装成图谱结论。
        if (
            not had_error
            and "/data?trace=" not in full_answer
            and "/data?ids=" not in full_answer
        ):
            source_url = build_source_url(trace_id, tool_trace)
            if source_url:
                suffix = (
                    "\n\n["
                    + LOCAL_SOURCE_NOTE
                    + "]("
                    + source_url
                    + ")"
                )
                map_link = build_map_link(trace_id, tool_trace)
                if map_link:
                    suffix += " · " + map_link
            else:
                suffix = (
                    "\n\n> 本次回答未引用本地图谱命中数据；"
                    "回答由大模型直接生成，未经本地图谱核实。"
                )
            full_answer = full_answer.rstrip() + suffix
            yield suffix

        history_id = chatdao.save_conversation_result(
            question=question,
            username=username,
            answer=full_answer,
            parent_id=parent_id,
        )
        if not had_error:
            TraceDao.save_trace(
                trace_id,
                history_id,
                username,
                question,
                full_answer,
                tool_trace,
            )
        yield {"_saved_history_id": history_id}

    return generator()


def save_conversation_result(conversationEntity: ConversationEntity, username=None):
    """手动保存接口的兼容实现；正常聊天由 /chat 自动保存，无需前端再调。"""
    question = getattr(conversationEntity, "question", None)
    # 传入的 username 来自已认证的 current_user；未传时才兼容旧请求体
    username = username or getattr(conversationEntity, "username", None) or "cc"
    answer = getattr(conversationEntity, "answer", None)
    parent_id = getattr(conversationEntity, "parent_id", 0) or 0

    if not question or not answer:
        return {"code": 400, "msg": "question/answer 不能为空", "data": None}

    history_id = chatdao.save_conversation_result(
        question=question,
        username=username,
        answer=answer,
        parent_id=parent_id,
    )
    if history_id:
        return {"code": 200, "msg": "保存成功", "data": history_id}
    return {"code": 500, "msg": "保存失败", "data": None}
