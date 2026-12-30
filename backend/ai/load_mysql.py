import os
from pathlib import Path

import pymysql
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


def get_mysql_conn():
    """从 .env 读取 MySQL 配置并创建连接。"""
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        db=os.getenv("MYSQL_DATABASE", "stu_mysql"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def close_mysql_conn(cursor, conn):
    """关闭游标和数据库连接。"""
    if cursor is not None:
        cursor.close()
    if conn is not None:
        conn.close()
