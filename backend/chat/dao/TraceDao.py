"""问答溯源记录：保存每次回答调用的工具、参数和返回结果。"""

from __future__ import annotations

import json

from ai.load_mysql import close_mysql_conn, get_mysql_conn


TABLE = "stu_trace"


def save_trace(trace_id, history_id, username, question, answer, tool_calls):
    conn = None
    cur = None
    try:
        conn = get_mysql_conn()
        cur = conn.cursor()
        cur.execute(
            f"""
            INSERT INTO {TABLE}
              (trace_id, history_id, username, question, answer, tool_calls, create_time)
            VALUES (%s, %s, %s, %s, %s, %s, NOW())
            """,
            (
                trace_id,
                history_id or None,
                username,
                question,
                answer,
                json.dumps(tool_calls or [], ensure_ascii=False, default=str),
            ),
        )
        conn.commit()
        return True
    except Exception as exc:
        if conn:
            conn.rollback()
        print(f"[save_trace] 失败: {type(exc).__name__}")
        return False
    finally:
        if cur and conn:
            close_mysql_conn(cur, conn)


def get_trace(trace_id):
    conn = None
    cur = None
    try:
        conn = get_mysql_conn()
        cur = conn.cursor()
        cur.execute(
            f"""
            SELECT trace_id, history_id, username, question, answer, tool_calls, create_time
            FROM {TABLE}
            WHERE trace_id = %s
            LIMIT 1
            """,
            (trace_id,),
        )
        row = cur.fetchone()
        if not row:
            return None
        try:
            row["tool_calls"] = json.loads(row.get("tool_calls") or "[]")
        except Exception:
            row["tool_calls"] = []
        ct = row.get("create_time")
        row["create_time"] = ct.strftime("%Y-%m-%d %H:%M:%S") if ct else ""
        return row
    except Exception as exc:
        print(f"[get_trace] 异常: {type(exc).__name__}")
        return None
    finally:
        if cur and conn:
            close_mysql_conn(cur, conn)
