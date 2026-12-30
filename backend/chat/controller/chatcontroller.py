import json
from fastapi import APIRouter, Depends, HTTPException
from starlette.responses import StreamingResponse
from chat.service import chatservice
from chat.entity.ConversationEntity import ConversationEntity
from chat.dao import HistoryDao
from common.security import get_current_user, get_current_user_allow_query

chat_router = APIRouter()


@chat_router.get(
    path="/chat",
    summary="聊天",
    description="SSE 流式输出；必须带 token，参数带 question 和 parent_id",
)
def chat(
    question: str,
    parent_id: int = 0,
    current_user: dict = Depends(get_current_user_allow_query),
):
    username = current_user["username"]
    # 不允许把别人的历史节点当作 parent_id 接入
    if parent_id:
        owner = HistoryDao.get_history_owner(parent_id)
        if owner != username:
            raise HTTPException(status_code=404, detail="对话记录不存在或无权访问")

    def generator():
        for chunk in chatservice.chat(question, username, parent_id):
            # 保存结果单独发顶层 history_id，不要塞进 content
            if isinstance(chunk, dict) and "_saved_history_id" in chunk:
                yield f"data: {json.dumps({'history_id': chunk['_saved_history_id']}, ensure_ascii=False)}\n\n"
            else:
                yield f"data: {json.dumps({'content': str(chunk)}, ensure_ascii=False)}\n\n"

        yield f"data: {json.dumps({'content': '[DONE]'}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        content=generator(),
        media_type="text/event-stream; charset=utf-8",
    )


@chat_router.post(
    path="/saveConversationResult",
    summary="手动保存聊天历史记录",
)
def save_conversation_result(
    conversationEntity: ConversationEntity,
    current_user: dict = Depends(get_current_user),
):
    return chatservice.save_conversation_result(
        conversationEntity, username=current_user["username"]
    )
