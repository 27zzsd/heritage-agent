r"""Stage 2 后端冒烟测试（历史记录，JWT 接入前的无 token 版本）。

注意：最终 Stage 4 已给聊天/历史接口加了 JWT，本脚本按旧的 username 接口编写，
在最终版本上直接运行会收到 401；最终回归请运行 backend/tests/stage4_final_test.py。
保留本脚本和 stage2_test_report.json 作为 Stage 2 当时 35/35 的历史证据。

用法：
    python backend\tests\stage2_smoke_test.py

脚本会：
- 对照统计接口与 Neo4j 查询结果；
- 真实调用模型 + 工具测试关键问答；
- 测试多轮、历史菜单/还原/删除、手动保存；
- 测试上下文 10 轮/8000 字符裁剪；
- 使用临时用户名，结束后删除全部测试历史。
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from ai.heritage_queries import (  # noqa: E402
    category_stats,
    country_ranking,
    map_points,
    timeline,
)
from chat.dao import HistoryDao, chatdao  # noqa: E402
from chat.service.chatservice import (  # noqa: E402
    MAX_CONTEXT_CHARS,
    MAX_HISTORY_TURNS,
    build_context,
    trim_context,
)
from langchain_core.messages import AIMessage, HumanMessage  # noqa: E402


BASE_URL = os.getenv("STAGE2_BASE_URL", "http://127.0.0.1:8001")
RUN_ID = str(int(time.time()))
USERNAME = f"stage2_test_{RUN_ID}"
CTX_USERNAME = f"stage2_ctx_{RUN_ID}"
REPORT_FILE = Path(__file__).resolve().parent / "stage2_test_report.json"

checks: list[dict] = []
answers: list[dict] = []
created_roots: list[int] = []


def check(name: str, passed: bool, detail="") -> None:
    checks.append({"name": name, "passed": bool(passed), "detail": detail})
    print(("PASS " if passed else "FAIL ") + name + (f" | {detail}" if detail else ""))


def get_json(path: str, **params):
    response = client.get(BASE_URL + path, params=params)
    response.raise_for_status()
    return response.json()


def ask(question: str, parent_id: int = 0) -> tuple[str, int]:
    answer = ""
    history_id = 0
    with client.stream(
        "GET",
        BASE_URL + "/chat",
        params={"question": question, "username": USERNAME, "parent_id": parent_id},
        timeout=240,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data: "):
                continue
            payload = json.loads(line[6:])
            if "history_id" in payload:
                history_id = int(payload["history_id"] or 0)
            elif "content" in payload:
                content = payload["content"]
                if content == "[DONE]":
                    break
                answer += str(content)
    return answer, history_id


def ask_and_record(question: str, parent_id: int = 0) -> tuple[str, int]:
    started = time.time()
    answer, history_id = ask(question, parent_id)
    answers.append(
        {
            "question": question,
            "parent_id": parent_id,
            "history_id": history_id,
            "elapsed_seconds": round(time.time() - started, 1),
            "answer": answer,
        }
    )
    if parent_id == 0 and history_id:
        created_roots.append(history_id)
    print(f"\nQ: {question}\nA({round(time.time() - started, 1)}s): {answer[:180]}...\n")
    return answer, history_id


def cleanup_user(username: str) -> None:
    """删除该临时用户的全部根历史（级联删除子节点）。"""
    menu = get_json("/chat/queryHistoryMenu", username=username)
    for row in menu.get("data", []):
        get_json("/chat/handleDelete", historyId=row["historyId"])


client = httpx.Client(timeout=240)

try:
    # ---------- 1. 页面与统计接口 ----------
    docs = client.get(BASE_URL + "/docs", timeout=20)
    spec = client.get(BASE_URL + "/openapi.json", timeout=20).json()
    check("离线 /docs 可打开", docs.status_code == 200, f"HTTP {docs.status_code}")
    check(
        "OpenAPI 标题/版本",
        spec["info"]["title"] == "世界遗产时空图谱智能体" and spec["info"]["version"] == "2.0.0",
        f"{spec['info']['title']} {spec['info']['version']}",
    )
    expected_paths = {
        "/chat", "/saveConversationResult", "/chat/queryHistoryMenu",
        "/chat/conversationLog", "/chat/handleDelete",
        "/heritage/timeline", "/heritage/categories", "/heritage/countries", "/heritage/map",
    }
    check("关键路由都在 Swagger", expected_paths.issubset(set(spec["paths"])), f"{len(spec['paths'])} paths")

    categories = get_json("/heritage/categories")["data"]
    check(
        "类别接口 = Neo4j = 991/240/42",
        categories == category_stats()
        and {x["code"]: x["value"] for x in categories} == {"Cultural": 991, "Natural": 240, "Mixed": 42},
        categories,
    )
    check(
        "中国类别接口 = 42/15/4",
        {x["code"]: x["value"] for x in get_json("/heritage/categories", country="中国")["data"]}
        == {"Cultural": 42, "Natural": 15, "Mixed": 4},
    )

    countries = get_json("/heritage/countries")["data"]
    check("国家接口返回 173 国、关系总数 1378", len(countries) == 173 and sum(x["value"] for x in countries) == 1378)
    check("国家接口 = Neo4j 排行", countries == country_ranking(limit=500))
    check("国家排行 Top3 意大利/中国/法国", [(x["iso"], x["value"]) for x in countries[:3]] == [("IT", 62), ("CN", 61), ("FR", 56)])

    tl = get_json("/heritage/timeline")["data"]
    check("timeline = Neo4j 且总和 1273", tl == timeline() and sum(x["value"] for x in tl) == 1273, f"{len(tl)} years")
    check("timeline 2000 年 = 61", {x["year"]: x["value"] for x in tl}.get(2000) == 61)
    check(
        "中国自然遗产 timeline 合计 15",
        sum(x["value"] for x in get_json("/heritage/timeline", country="CN", category="自然遗产")["data"]) == 15,
    )
    check(
        "2000 年及以后 timeline 合计 646",
        sum(x["value"] for x in get_json("/heritage/timeline", start_year=2000)["data"]) == 646,
    )

    points = get_json("/heritage/map")["data"]
    check("地图接口 1271 条且 = Neo4j", len(points) == 1271 and points == map_points())
    check("地图排除缺坐标 1567/868", not ({"1567", "868"} & {x["id"] for x in points}))

    bad = get_json("/heritage/timeline", category="不存在类别")
    check("非法类别返回 code=400", bad["code"] == 400 and bad["data"] == [], bad["msg"])
    bad_range = get_json("/heritage/timeline", start_year=2020, end_year=2010)
    check("年份倒置返回 code=400", bad_range["code"] == 400, bad_range["msg"])

    # ---------- 2. 上下文裁剪（不调用模型） ----------
    messages = []
    for i in range(1, 16):
        messages += [HumanMessage(content=f"问题{i}"), AIMessage(content=f"回答{i}")]
    trimmed = trim_context(messages)
    check(
        "15 轮历史裁剪为最近 10 轮",
        len(trimmed) == 2 * MAX_HISTORY_TURNS and trimmed[0].content == "问题6" and trimmed[-1].content == "回答15",
        f"messages={len(trimmed)}",
    )
    long_messages = []
    for i in range(1, 5):
        long_messages += [HumanMessage(content=f"长问题{i}"), AIMessage(content="答" * 3000)]
    long_trimmed = trim_context(long_messages)
    total_chars = sum(len(m.content or "") for m in long_trimmed)
    check(
        "长回答按 8000 字符从最旧轮丢失",
        2 * MAX_HISTORY_TURNS >= len(long_trimmed) == 4 and total_chars <= MAX_CONTEXT_CHARS,
        f"chars={total_chars}",
    )
    prev = 0
    for i in range(1, 13):
        prev = chatdao.save_conversation_result(f"上下文问题{i}", CTX_USERNAME, f"上下文回答{i}", prev)
    db_context = build_context(prev, CTX_USERNAME)
    db_trimmed = trim_context(db_context)
    check(
        "数据库历史链 12 轮 -> 裁剪 10 轮",
        len(db_context) == 24 and len(db_trimmed) == 20 and db_trimmed[0].content == "上下文问题3",
        f"build={len(db_context)}, trim={len(db_trimmed)}",
    )
    check("build_context 过滤其他用户", len(build_context(prev, "another_user")) == 0)
    HistoryDao.handle_delete(prev)

    # ---------- 3. 真实模型 + 工具问答 ----------
    answer, root = ask_and_record("长城是哪一年列入世界遗产的？属于什么类别？")
    check("长城：1987 + 文化遗产", "1987" in answer and "文化遗产" in answer and root > 0)

    answer, _ = ask_and_record("中国有哪些自然遗产？")
    check("中国自然遗产：15 处 + 九寨沟", "15" in answer and "九寨沟" in answer)

    answer, _ = ask_and_record("中国有哪些文化与自然双重遗产？")
    check("中国双重遗产：4 处 + 泰山/黄山", "4" in answer and "泰山" in answer and "黄山" in answer)

    answer, _ = ask_and_record("2000年以后每年有多少处世界遗产列入？")
    check("2000 年以后：总计 646，2000 年 61", "646" in answer and "2000" in answer and "61" in answer)

    answer, _ = ask_and_record("2000年以后列入的世界遗产有哪些？")
    check(
        "2000 年以后有哪些：报 646 且不谎称列全",
        "646" in answer and any(k in answer for k in ["无法一次列全", "数量太多", "并非全部", "没有列出全部", "只列出"]),
    )

    answer, _ = ask_and_record("丝绸之路：长安—天山廊道路网涉及哪些国家？")
    check(
        "丝绸之路：中国/哈萨克斯坦/吉尔吉斯斯坦",
        all(k in answer for k in ["中国", "哈萨克斯坦", "吉尔吉斯斯坦"]),
    )

    answer, _ = ask_and_record("不存在遗产测试名称是哪一年列入的？")
    check(
        "不存在名称拒答",
        any(k in answer for k in ["没有查到", "未查到", "无法提供", "查不到", "不存在"])
        and "1987" not in answer,
    )

    answer, _ = ask_and_record("火星上有哪些世界遗产？")
    check("火星问题拒答", "没有查到" in answer or "不存在" in answer)

    # ---------- 4. 多轮、历史、手动保存 ----------
    answer, child = ask_and_record("它属于哪个国家？", parent_id=root)
    check("多轮追问“它属于哪个国家？”答中国", "中国" in answer and child > root)

    menu = get_json("/chat/queryHistoryMenu", username=USERNAME)
    check(
        "历史菜单包含链头",
        menu["code"] == 200 and any(x["historyId"] == root for x in menu["data"]),
    )
    log = get_json("/chat/conversationLog", historyId=root)
    check(
        "历史还原 2 轮共 4 条消息",
        log["code"] == 200 and len(log["data"]) == 4
        and log["lastHistoryId"] == child
        and [x["role"] for x in log["data"]] == ["user", "assistant", "user", "assistant"],
        f"lastHistoryId={log.get('lastHistoryId')}",
    )

    manual = client.post(
        BASE_URL + "/saveConversationResult",
        json={"question": "手动保存测试", "answer": "手动保存答案", "username": USERNAME, "parent_id": 0},
    ).json()
    check("手动保存接口兼容", manual["code"] == 200 and bool(manual["data"]), manual)
    if manual.get("data"):
        created_roots.append(manual["data"])
        manual_log = get_json("/chat/conversationLog", historyId=manual["data"])
        check("手动保存后可还原", len(manual_log["data"]) == 2)

    deleted = get_json("/chat/handleDelete", historyId=root)
    check("删除根历史级联删除 2 条", deleted["code"] == 200 and deleted["data"] == 2, deleted)
    check(
        "删除后该链不再出现在菜单",
        all(x["historyId"] != root for x in get_json("/chat/queryHistoryMenu", username=USERNAME)["data"]),
    )

finally:
    try:
        cleanup_user(USERNAME)
        cleanup_user(CTX_USERNAME)
        client.close()
    except Exception as exc:
        print("清理测试历史时出错：", type(exc).__name__, exc)

passed = sum(1 for c in checks if c["passed"])
report = {
    "run_at": datetime.now().isoformat(timespec="seconds"),
    "base_url": BASE_URL,
    "username": USERNAME,
    "total_checks": len(checks),
    "passed": passed,
    "failed": len(checks) - passed,
    "checks": checks,
    "answers": answers,
}
REPORT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\n通过 {passed}/{len(checks)} 项；报告：{REPORT_FILE}")
if passed != len(checks):
    raise SystemExit(1)
