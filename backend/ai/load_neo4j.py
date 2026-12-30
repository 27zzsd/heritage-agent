import os
from pathlib import Path

from dotenv import load_dotenv
from py2neo import Graph


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def get_neo4j_conn() -> Graph:
    """按项目 .env 中的配置连接独立的世界遗产数据库（默认 heritage）。"""
    password = os.getenv("NEO4J_PASSWORD")
    if not password:
        raise RuntimeError("没有在项目 .env 中读取到 NEO4J_PASSWORD")

    return Graph(
        profile="bolt://127.0.0.1:7687",
        auth=("neo4j", password),
        name=os.getenv("NEO4J_DATABASE", "heritage"),
    )
