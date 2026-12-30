from ai.load_mysql import close_mysql_conn, get_mysql_conn


def check_email(email):
    """按邮箱查询已登记用户，返回用户列表。"""
    conn = get_mysql_conn()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT id, username, email FROM users WHERE email = %s LIMIT 1",
            (email,),
        )
        return cur.fetchall()
    finally:
        close_mysql_conn(cur, conn)


def get_by_id(user_id):
    """按 users.id 查询当前用户（JWT 认证使用）。"""
    conn = get_mysql_conn()
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT id, username, email FROM users WHERE id = %s LIMIT 1",
            (user_id,),
        )
        return cur.fetchone()
    finally:
        close_mysql_conn(cur, conn)
