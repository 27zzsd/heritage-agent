"""Stage 4 最终集成测试：JWT、越权、多轮历史、真实问答、接口与邮箱登录。

需要本机后端 8001、Neo4j、MySQL、Redis 可用。会创建临时用户/历史，结束后清理。
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
import pymysql
import redis
from dotenv import dotenv_values


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from common.security import create_access_token  # noqa: E402


BASE_URL = os.getenv("STAGE4_BASE_URL", "http://127.0.0.1:8001")
CFG = dotenv_values(BACKEND_DIR / ".env")
RUN_ID = str(int(time.time()))
USER_A = f"stage4_a_{RUN_ID}"
USER_B = f"stage4_b_{RUN_ID}"
EMAIL_A = f"{USER_A}@example.com"
EMAIL_B = f"{USER_B}@example.com"
CODE_A = "2468"
CODE_B = "1357"
REPORT_FILE = Path(__file__).resolve().parent / "stage4_test_report.json"

checks: list[dict] = []
questions: list[dict] = []
created_user_ids: list[int] = []


def check(name: str, passed: bool, detail="") -> None:
    checks.append({"name": name, "passed": bool(passed), "detail": str(detail)})
    print(("PASS " if passed else "FAIL ") + name + (f" | {detail}" if detail else ""))


client = httpx.Client(timeout=240)


def mysql_conn():
    return pymysql.connect(
        host=CFG["MYSQL_HOST"],
        port=int(CFG["MYSQL_PORT"]),
        user=CFG["MYSQL_USER"],
        password=CFG["MYSQL_PASSWORD"],
        db=CFG["MYSQL_DATABASE"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def redis_conn():
    return redis.Redis(
        host=CFG["REDIS_HOST"],
        port=int(CFG["REDIS_PORT"]),
        password=CFG.get("REDIS_PASSWORD") or None,
        db=int(CFG.get("REDIS_DB", "0")),
        decode_responses=True,
    )


def create_temp_users():
    conn = mysql_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (username, email) VALUES (%s, %s)",
                (USER_A, EMAIL_A),
            )
            id_a = cur.lastrowid
            cur.execute(
                "INSERT INTO users (username, email) VALUES (%s, %s)",
                (USER_B, EMAIL_B),
            )
            id_b = cur.lastrowid
            conn.commit()
        created_user_ids.extend([id_a, id_b])
        return {"id": id_a, "username": USER_A, "email": EMAIL_A}, {
            "id": id_b,
            "username": USER_B,
            "email": EMAIL_B,
        }
    finally:
        conn.close()


def login_with_code(email: str, code: str):
    response = client.post(
        BASE_URL + "/checkCode", json={"email": email, "code": code}
    )
    return response


def ask(question: str, token: str, parent_id: int = 0) -> tuple[str, int, int]:
    answer = ""
    history_id = 0
    with client.stream(
        "GET",
        BASE_URL + "/chat",
        params={
            "question": question,
            "parent_id": parent_id,
            "access_token": token,
        },
        timeout=240,
    ) as response:
        if response.status_code != 200:
            return "", 0, response.status_code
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
    return answer, history_id, 200


def ask_and_cleanup(question: str, token: str) -> tuple[str, int]:
    started = time.time()
    answer, history_id, status = ask(question, token)
    if status == 200 and history_id:
        client.get(
            BASE_URL + "/chat/handleDelete",
            params={"historyId": history_id},
            headers={"Authorization": f"Bearer {token}"},
        )
    print(f"Q: {question}\nA({round(time.time() - started, 1)}s): {answer[:140]}...\n")
    return answer, history_id


def record_question(
    number: int,
    category: str,
    question: str,
    expected: str,
    answer: str,
    passed: bool,
    history_id: int,
) -> None:
    questions.append(
        {
            "id": number,
            "category": category,
            "question": question,
            "expected": expected,
            "actual": answer,
            "passed": bool(passed),
            "history_id": history_id,
        }
    )
    check(f"Q{number} [{category}] {question}", passed, expected)


def run_questions(token: str) -> None:
    qspecs = [
        (1, "名称", "长城是哪一年列入世界遗产的？属于什么类别？", "1987；文化遗产",
         lambda a: "1987" in a and "文化遗产" in a
         and "本地世界遗产知识图谱" in a and "whc.unesco.org" not in a),
        (2, "名称", "莫高窟是哪一年列入世界遗产的？", "1987",
         lambda a: "1987" in a),
        (3, "名称", "明清故宫是哪一年列入世界遗产的？", "1987",
         lambda a: "1987" in a),
        (4, "国家/类别", "吴哥窟在哪个国家？哪一年列入世界遗产？", "柬埔寨；1992",
         lambda a: "柬埔寨" in a and "1992" in a),
        (5, "跨国/多跳", "丝绸之路：长安—天山廊道路网涉及哪些国家？",
         "中国、哈萨克斯坦、吉尔吉斯斯坦；2014",
         lambda a: all(x in a for x in ["中国", "哈萨克斯坦", "吉尔吉斯斯坦"]) and "2014" in a),
        (6, "国家/类别", "中国有哪些自然遗产？", "15 处，含九寨沟",
         lambda a: "15" in a and "九寨沟" in a),
        (7, "国家/类别", "中国有哪些文化与自然双重遗产？", "4 处：泰山、黄山、峨眉山—乐山大佛、武夷山",
         lambda a: all(x in a for x in ["4", "泰山", "黄山", "峨眉山", "武夷山"])),
        (8, "国家/类别", "中国有哪些文化遗产？", "42 处，含长城",
         lambda a: "42" in a and "长城" in a),
        (9, "国家/类别", "意大利有多少处世界遗产？", "62 处",
         lambda a: "62" in a),
        (10, "国家/类别", "中国和意大利的世界遗产数量相比，哪个更多？多多少？",
         "意大利 62、多于中国 61，多 1 处",
         lambda a: "意大利" in a and "62" in a and "61" in a and "1" in a),
        (11, "年份/时间", "2000年以后每年有多少处世界遗产列入？", "含 2000 年共 646 处；2000 年 61 处",
         lambda a: "646" in a and "2000" in a and "61" in a),
        (12, "年份/时间", "2000年以后列入的世界遗产有哪些？", "646 处；数量多不能全部列出",
         lambda a: "646" in a and any(
             k in a for k in ["无法一次列全", "数量太多", "无法全部列出", "不能一次列全", "数量较多"]
         )),
        (13, "年份/时间", "1987年共有多少处世界遗产列入？", "41 处",
         lambda a: "41" in a),
        (14, "年份/时间", "2014年有多少处世界遗产列入？", "26 处",
         lambda a: "26" in a),
        (15, "年份/时间", "世界遗产列入数量最多的是哪一年？有多少处？", "2000 年，61 处",
         lambda a: "2000" in a and "61" in a),
        (16, "空间/附近", "离吴哥窟最近的三处世界遗产是什么？",
         "贡开；柏威夏寺（Temple of Preah Vihear）；三波坡雷古（Sambor Prei Kuk）",
         lambda a: "贡开" in a and (
             "Preah Vihear" in a or "柏威夏" in a
         ) and (
             "Sambor Prei Kuk" in a or "三波坡雷古" in a
         )),
        (17, "统计", "世界文化遗产、自然遗产、文化与自然双重遗产各有多少处？",
         "991 / 240 / 42",
         lambda a: all(x in a for x in ["991", "240", "42"])),
        (18, "统计", "世界遗产数量最多的前三个国家是哪些？分别有多少处？",
         "意大利 62、中国 61、法国 56",
         lambda a: all(x in a for x in ["意大利", "中国", "法国", "62", "61", "56"])),
        (19, "防编造", "火星上有哪些世界遗产？", "明确说查不到，不编造",
         lambda a: any(x in a for x in ["没有查到", "未查到", "查不到", "不存在", "没有"])),
        (20, "防编造", "“不存在遗产测试名称”是哪一年列入的？", "明确说查不到，不编造年份",
         lambda a: any(x in a for x in ["没有查到", "未查到", "查不到", "不存在", "无法提供"])
         and "1987" not in a),
    ]
    for number, category, question, expected, predicate in qspecs:
        answer, history_id = ask_and_cleanup(question, token)
        record_question(number, category, question, expected, answer, predicate(answer), history_id)


def cleanup_temp_data():
    if not created_user_ids:
        return
    try:
        conn = mysql_conn()
        with conn.cursor() as cur:
            placeholders = ",".join(["%s"] * len(created_user_ids))
            cur.execute(
                f"DELETE FROM stu_history WHERE username IN (%s, %s)",
                (USER_A, USER_B),
            )
            cur.execute(
                f"DELETE FROM users WHERE id IN ({placeholders})", created_user_ids
            )
            conn.commit()
        conn.close()
    except Exception as exc:
        print("清理临时 MySQL 数据失败：", type(exc).__name__, exc)
    try:
        r = redis_conn()
        r.delete(f"email:code:{EMAIL_A}", f"email:code:{EMAIL_B}")
    except Exception:
        pass


def main():
    baseline_conn = mysql_conn()
    with baseline_conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS n FROM users")
        baseline_users = cur.fetchone()["n"]
        cur.execute("SELECT COUNT(*) AS n FROM stu_history")
        baseline_history = cur.fetchone()["n"]
    baseline_conn.close()

    users = create_temp_users()
    user_a, user_b = users
    r = redis_conn()
    r.setex(f"email:code:{EMAIL_A}", 300, CODE_A)
    r.setex(f"email:code:{EMAIL_B}", 300, CODE_B)

    try:
        # ---------- 1. 验证码 -> JWT ----------
        login_a = login_with_code(EMAIL_A, CODE_A)
        login_b = login_with_code(EMAIL_B, CODE_B)
        data_a = login_a.json().get("data") or {}
        data_b = login_b.json().get("data") or {}
        token_a = data_a.get("access_token") or ""
        token_b = data_b.get("access_token") or ""
        check("A 验证码登录返回 access_token", login_a.status_code == 200 and bool(token_a))
        check("B 验证码登录返回 access_token", login_b.status_code == 200 and bool(token_b))
        check(
            "登录返回 token_type/user_id/username/email，且不含密码",
            data_a.get("token_type") == "bearer"
            and data_a.get("user_id") == user_a["id"]
            and data_a.get("username") == USER_A
            and data_a.get("email") == EMAIL_A
            and "password" not in json.dumps(data_a).lower(),
        )
        payload = json.loads(
            __import__("base64").urlsafe_b64decode(
                token_a.split(".")[1] + "=" * (-len(token_a.split(".")[1]) % 4)
            ).decode("utf-8")
        )
        check(
            "JWT payload 含 sub/username/iat/exp",
            payload.get("sub") == str(user_a["id"])
            and payload.get("username") == USER_A
            and isinstance(payload.get("iat"), int)
            and isinstance(payload.get("exp"), int)
            and payload["exp"] > payload["iat"],
            f"sub={payload.get('sub')} username={payload.get('username')}",
        )
        check("旧验证码一次性失效", login_with_code(EMAIL_A, CODE_A).json().get("code") == 400)
        auth_a = {"Authorization": f"Bearer {token_a}"}
        auth_b = {"Authorization": f"Bearer {token_b}"}

        # ---------- 2. 无 token / 坏 token / 过期 token ----------
        no_token_cases = [
            ("GET", "/chat", {"params": {"question": "测试", "parent_id": 0}}),
            ("GET", "/chat/queryHistoryMenu", {}),
            ("GET", "/chat/conversationLog", {"params": {"historyId": 1}}),
            ("GET", "/chat/handleDelete", {"params": {"historyId": 1}}),
            ("POST", "/saveConversationResult", {"json": {"question": "q", "answer": "a", "parent_id": 0}}),
        ]
        for method, path, kwargs in no_token_cases:
            res = client.request(method, BASE_URL + path, **kwargs)
            check(f"无 token {method} {path} -> 401", res.status_code == 401, f"HTTP {res.status_code}")
        bad = client.get(
            BASE_URL + "/chat/queryHistoryMenu",
            headers={"Authorization": "Bearer broken.token.value"},
        )
        check("伪造 token -> 401", bad.status_code == 401, f"HTTP {bad.status_code}")
        bad_query = client.get(
            BASE_URL + "/chat",
            params={"question": "测试", "parent_id": 0, "access_token": "broken.token.value"},
        )
        check("聊天 query 坏 token -> 401", bad_query.status_code == 401, f"HTTP {bad_query.status_code}")
        expired_token = create_access_token(user_a, expires_minutes=-1)
        expired = client.get(
            BASE_URL + "/chat/queryHistoryMenu",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        check("过期 token -> 401", expired.status_code == 401, f"HTTP {expired.status_code}")

        # ---------- 3. A 聊天/多轮/历史；B 越权、parent_id 越权 ----------
        answer1, root, status = ask("长城是哪一年列入世界遗产的？", token_a)
        check("A 用 query token 聊天成功", status == 200 and root > 0 and "1987" in answer1)
        answer2, child, status2 = ask("它属于哪个国家？", token_a, parent_id=root)
        check(
            "A 多轮：parent_id 属于自己且答中国",
            status2 == 200 and child > root and "中国" in answer2,
        )

        menu_a = client.get(BASE_URL + "/chat/queryHistoryMenu", headers=auth_a).json()
        check(
            "A 历史菜单包含链头",
            menu_a.get("code") == 200 and any(x["historyId"] == root for x in menu_a.get("data", [])),
        )
        log_a = client.get(
            BASE_URL + "/chat/conversationLog", params={"historyId": root}, headers=auth_a
        ).json()
        check(
            "A 还原 2 轮 4 条消息、lastHistoryId 为链尾",
            log_a.get("code") == 200
            and len(log_a.get("data", [])) == 4
            and log_a.get("lastHistoryId") == child,
        )

        b_read = client.get(
            BASE_URL + "/chat/conversationLog", params={"historyId": root}, headers=auth_b
        ).json()
        check("B 读 A 的历史 -> 403", b_read.get("code") == 403, b_read.get("msg"))
        b_delete = client.get(
            BASE_URL + "/chat/handleDelete", params={"historyId": root}, headers=auth_b
        ).json()
        check("B 删 A 的历史 -> 403", b_delete.get("code") == 403, b_delete.get("msg"))
        b_parent = client.get(
            BASE_URL + "/chat",
            params={"question": "它属于哪个国家？", "parent_id": root, "access_token": token_b},
        )
        check("B 用 A 的 parent_id 聊天 -> 404", b_parent.status_code == 404, f"HTTP {b_parent.status_code}")
        b_menu = client.get(BASE_URL + "/chat/queryHistoryMenu", headers=auth_b).json()
        check("B 看不到 A 的历史菜单", b_menu.get("data") == [], b_menu.get("data"))
        a_still = client.get(
            BASE_URL + "/chat/conversationLog", params={"historyId": root}, headers=auth_a
        ).json()
        check("B 越权后 A 的历史仍可读", a_still.get("code") == 200 and len(a_still.get("data", [])) == 4)

        # 手动保存时请求体伪造 username=B，实际必须归 A
        manual = client.post(
            BASE_URL + "/saveConversationResult",
            headers=auth_a,
            json={"question": "手动保存越权测试", "answer": "手动答案", "username": USER_B, "parent_id": 0},
        ).json()
        check("带 token 手动保存成功", manual.get("code") == 200 and bool(manual.get("data")), manual)
        manual_id = manual.get("data")
        if manual_id:
            check(
                "手动保存忽略请求体 username，记录归 A",
                any(
                    x["historyId"] == manual_id
                    for x in client.get(BASE_URL + "/chat/queryHistoryMenu", headers=auth_a).json().get("data", [])
                )
                and all(
                    x["historyId"] != manual_id
                    for x in client.get(BASE_URL + "/chat/queryHistoryMenu", headers=auth_b).json().get("data", [])
                ),
            )
            deleted_manual = client.get(
                BASE_URL + "/chat/handleDelete", params={"historyId": manual_id}, headers=auth_a
            ).json()
            check("A 删除自己的手动历史", deleted_manual.get("code") == 200 and deleted_manual.get("data") == 1)

        deleted_root = client.get(
            BASE_URL + "/chat/handleDelete", params={"historyId": root}, headers=auth_a
        ).json()
        check("A 删除自己的根历史级联删除 2 条", deleted_root.get("code") == 200 and deleted_root.get("data") == 2)
        check(
            "删除后 A 菜单为空",
            client.get(BASE_URL + "/chat/queryHistoryMenu", headers=auth_a).json().get("data") == [],
        )

        # ---------- 4. 公共接口 / 文档 ----------
        check("离线 /docs 可访问", client.get(BASE_URL + "/docs").status_code == 200)
        check("/heritage/categories 无需 token（当前公开）", client.get(BASE_URL + "/heritage/categories").status_code == 200)
        cat = client.get(BASE_URL + "/heritage/categories").json()
        check(
            "类别接口 991/240/42",
            {x["code"]: x["value"] for x in cat["data"]} == {"Cultural": 991, "Natural": 240, "Mixed": 42},
        )
        tl = client.get(BASE_URL + "/heritage/timeline").json()["data"]
        check("timeline 合计 1273，2000 年 61", sum(x["value"] for x in tl) == 1273 and {x["year"]: x["value"] for x in tl}.get(2000) == 61)
        countries = client.get(BASE_URL + "/heritage/countries").json()["data"]
        check("国家接口 173 国/意大利 62", len(countries) == 173 and countries[0]["iso"] == "IT" and countries[0]["value"] == 62)
        points = client.get(BASE_URL + "/heritage/map").json()["data"]
        check("地图接口 1271 点、排除 1567/868", len(points) == 1271 and not ({"1567", "868"} & {x["id"] for x in points}))

        # ---------- 5. 真实问答 20 题 ----------
        run_questions(token_a)

        # ---------- 6. 真实邮箱发信登录回归（发到已登记账号；不打印邮箱/验证码） ----------
        email_test = {"performed": False}
        try:
            conn = mysql_conn()
            with conn.cursor() as cur:
                cur.execute("SELECT email FROM users WHERE email NOT LIKE %s LIMIT 1", ("stage4_%",))
                row = cur.fetchone()
            conn.close()
            if row:
                email_test["performed"] = True
                sent = client.get(
                    BASE_URL + "/sendEmail", params={"email": row["email"]}, timeout=60
                ).json()
                check("真实邮箱 /sendEmail 发送成功", sent.get("code") == 200, f"code={sent.get('code')}")
                if sent.get("code") == 200:
                    rr = redis_conn()
                    stored = rr.get(f"email:code:{row['email']}")
                    check("发信后 Redis 有验证码", bool(stored))
                    if stored:
                        verified = login_with_code(row["email"], stored)
                        vdata = verified.json().get("data") or {}
                        check(
                            "真实邮箱验证码 -> /checkCode -> token",
                            verified.json().get("code") == 200 and bool(vdata.get("access_token")),
                        )
                        rr.delete(f"email:code:{row['email']}")
        except Exception as exc:
            check("真实邮箱发信登录回归", False, f"{type(exc).__name__}: {str(exc)[:160]}")

        # ---------- 7. 结束清理并核对 ----------
        cleanup_temp_data()
        conn = mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM users WHERE id IN (%s, %s)", created_user_ids)
            users_left = cur.fetchone()["n"]
            cur.execute("SELECT COUNT(*) AS n FROM stu_history WHERE username IN (%s, %s)", (USER_A, USER_B))
            history_left = cur.fetchone()["n"]
            cur.execute("SELECT COUNT(*) AS n FROM users")
            user_total = cur.fetchone()["n"]
            cur.execute("SELECT COUNT(*) AS n FROM stu_history")
            history_total = cur.fetchone()["n"]
        conn.close()
        check("临时用户已清理", users_left == 0, f"{users_left} left")
        check("临时历史已清理", history_left == 0, f"{history_left} left")
        check(
            "最终用户/历史数量恢复测试前基线",
            user_total == baseline_users and history_total == baseline_history,
            f"users={user_total}（测试前 {baseline_users}），history={history_total}（测试前 {baseline_history}）",
        )
    finally:
        cleanup_temp_data()
        client.close()

    passed = sum(1 for c in checks if c["passed"])
    report = {
        "run_at": datetime.now().isoformat(timespec="seconds"),
        "base_url": BASE_URL,
        "temp_users": [USER_A, USER_B],
        "qa_count": len(questions),
        "qa_passed": sum(1 for q in questions if q["passed"]),
        "check_count": len(checks),
        "check_passed": passed,
        "check_failed": len(checks) - passed,
        "baseline_users": baseline_users,
        "baseline_history": baseline_history,
        "checks": checks,
        "questions": questions,
        "email_regression": email_test,
    }
    REPORT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"\n检查通过 {passed}/{len(checks)}；问答通过 "
        f"{report['qa_passed']}/{report['qa_count']}；报告：{REPORT_FILE}"
    )
    if passed != len(checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
