"""初始化世界遗产项目独立的 MySQL 数据库 stu_heritage。

- 只创建新库、users 表和空的 stu_history 表；
- 从旧 stu_mysql.users 复制本机可用登录账号（按 id/username/email 去重）；
- 不复制旧医疗聊天历史，不修改旧库；
- 不打印任何邮箱、密码。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pymysql
from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")

TARGET_DB = "stu_heritage"
SOURCE_DB = "stu_mysql"

TABLE_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS users (
      id BIGINT NOT NULL AUTO_INCREMENT,
      username VARCHAR(100) NOT NULL,
      email VARCHAR(255) NOT NULL,
      created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
      PRIMARY KEY (id),
      UNIQUE KEY uq_users_email (email),
      UNIQUE KEY uq_users_username (username)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    """
    CREATE TABLE IF NOT EXISTS stu_history (
      history_id INT NOT NULL AUTO_INCREMENT,
      username VARCHAR(255) NOT NULL,
      question VARCHAR(255) NOT NULL,
      answer TEXT NOT NULL,
      parent_id INT NOT NULL DEFAULT 0,
      create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
      PRIMARY KEY (history_id),
      KEY idx_stu_history_username (username)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
    """
    CREATE TABLE IF NOT EXISTS stu_trace (
      trace_id VARCHAR(64) NOT NULL,
      history_id INT NULL,
      username VARCHAR(255) NOT NULL,
      question VARCHAR(255) NOT NULL,
      answer TEXT NOT NULL,
      tool_calls LONGTEXT NOT NULL,
      create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
      PRIMARY KEY (trace_id),
      KEY idx_stu_trace_history (history_id),
      KEY idx_stu_trace_username (username)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """,
]


def main() -> None:
    import os

    cfg = {
        "host": os.getenv("MYSQL_HOST", "localhost"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER", "root"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
        "charset": "utf8mb4",
        "autocommit": True,
    }
    if not cfg["password"]:
        raise SystemExit("backend/.env 缺少 MYSQL_PASSWORD")

    conn = pymysql.connect(**cfg)
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{TARGET_DB}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"
            )
            conn.select_db(TARGET_DB)
            for statement in TABLE_STATEMENTS:
                cur.execute(statement)

            copied = 0
            cur.execute(
                "SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema=%s AND table_name='users'",
                (SOURCE_DB,),
            )
            source_exists = cur.fetchone()[0] > 0
            if source_exists:
                cur.execute(
                    f"SELECT id, username, email, created_at FROM `{SOURCE_DB}`.users"
                )
                rows = cur.fetchall()
                for row in rows:
                    cur.execute(
                        f"INSERT IGNORE INTO `{TARGET_DB}`.users "
                        "(id, username, email, created_at) VALUES (%s, %s, %s, %s)",
                        row,
                    )
                    copied += cur.rowcount

            cur.execute(f"SELECT COUNT(*) FROM `{TARGET_DB}`.users")
            user_count = cur.fetchone()[0]
            cur.execute(f"SELECT COUNT(*) FROM `{TARGET_DB}`.stu_history")
            history_count = cur.fetchone()[0]
            print(
                f"数据库 {TARGET_DB} 初始化完成："
                f"新复制账号 {copied} 个，当前 users={user_count}，"
                f"stu_history={history_count} 行（空表开始）"
            )
            print("旧库仅只读复制 users 表；未复制旧聊天历史。")
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"MySQL 初始化失败：{type(exc).__name__}: {exc}")
        sys.exit(1)
