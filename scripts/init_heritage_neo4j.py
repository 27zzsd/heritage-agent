"""在当前 Neo4j 实例中创建独立的世界遗产数据库 heritage。

要求当前 Neo4j 为企业版（支持一个实例多数据库）；本机已创建时可重复运行。
不会修改或删除旧的 medical / neo4j 数据库。
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from py2neo import Graph


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
load_dotenv(BACKEND_DIR / ".env")

TARGET_DB = "heritage"


def main() -> None:
    password = os.getenv("NEO4J_PASSWORD")
    if not password:
        raise SystemExit("backend/.env 缺少 NEO4J_PASSWORD")

    system_graph = Graph(
        profile="bolt://127.0.0.1:7687",
        auth=("neo4j", password),
        name="system",
    )
    system_graph.run(f"CREATE DATABASE {TARGET_DB} IF NOT EXISTS")

    status = None
    for _ in range(60):
        rows = system_graph.run(
            "SHOW DATABASES YIELD name, currentStatus RETURN name, currentStatus"
        ).data()
        status = {row["name"]: row["currentStatus"] for row in rows}
        if status.get(TARGET_DB) == "online":
            break
        time.sleep(1)

    print(f"Neo4j 数据库 {TARGET_DB} 状态：{status.get(TARGET_DB) if status else 'unknown'}")
    print("现有数据库：", ", ".join(sorted(status or {})))
    if not status or status.get(TARGET_DB) != "online":
        raise SystemExit("heritage 数据库没有变为 online，请检查 Neo4j 日志/企业版许可")
    print("请确认 backend/.env 中 NEO4J_DATABASE=heritage，再运行 scripts/import_heritage.py")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"创建/检查 heritage 数据库失败：{type(exc).__name__}: {exc}")
        sys.exit(1)
