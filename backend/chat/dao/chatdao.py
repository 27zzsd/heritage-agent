from ai.load_mysql import get_mysql_conn, close_mysql_conn

TABLE = "stu_history"


def save_conversation_result(question, username, answer, parent_id):
    conn = None
    cursor = None
    try:
        conn = get_mysql_conn()
        cursor = conn.cursor()

        sql = "INSERT INTO stu_history (username, question, answer, parent_id, create_time) VALUES (%s, %s, %s, %s, NOW())"
        cursor.execute(sql, (username, question, answer, parent_id))
        conn.commit()
        # 必须在 INSERT 之后取 lastrowid，并在关闭连接之前返回
        return cursor.lastrowid or 0

    except Exception as e:
        if conn:
            conn.rollback()
        print(f"[save_conversation_result] 失败: {e}")
        return 0

    finally:
        if cursor and conn:
            close_mysql_conn(cursor, conn)


if __name__ == '__main__':
    hid = save_conversation_result("测试问题", "cc", "测试答案", 0)
    print("新增 history_id =", hid)
