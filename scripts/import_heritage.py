"""把清洗后的 UNESCO 世界遗产 CSV 幂等导入 Neo4j。

特点：
- 只新增/更新 Heritage、Country、Region、Category(带 code)、Criterion 节点及关系；
- 默认只连接独立的 heritage 数据库，不触碰旧 medical/neo4j 数据库；
- 使用 MERGE 和唯一约束，可重复执行且不会产生重复节点/关系；
- 重复导入会按 UNESCO 原始快照恢复字段、清除管理员修改标记；
- 若真实遗产被移入回收站，重复导入会先将其恢复到正式标签，再按 CSV 更新，避免重复节点；
- 若维护者临时把 NEO4J_DATABASE 指回旧的混合 neo4j 库，旧医疗 Category 没有 code，
  必须用 HAS_CATEGORY 关系或 code 过滤，不能直接统计整个 Category 标签。
"""

from __future__ import annotations

import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from ai.load_neo4j import get_neo4j_conn  # noqa: E402


CSV_FILE = PROJECT_ROOT / "data" / "heritage_clean.csv"
REPORT_FILE = PROJECT_ROOT / "data" / "import_report.json"
BATCH_SIZE = 200

EXPECTED_CONSTRAINTS = {
    "heritage_id_unique": ("Heritage", "id"),
    "deleted_heritage_id_unique": ("DeletedHeritage", "id"),
    "country_iso_unique": ("Country", "iso"),
    "region_name_unique": ("Region", "name"),
    "category_code_unique": ("Category", "code"),
    "criterion_code_unique": ("Criterion", "code"),
}


def split_list(value: str | None, sep: str = "|") -> list[str]:
    return [item for item in (value or "").split(sep) if item]


def parse_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes"}


def parse_float(value: Any) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    return float(value)


def load_rows() -> list[dict]:
    """读取 CSV 并转换成 Neo4j 参数结构。"""
    rows: list[dict] = []
    with CSV_FILE.open(encoding="utf-8-sig", newline="") as f:
        for raw in csv.DictReader(f):
            countries = json.loads(raw["countries_json"] or "[]")
            rows.append(
                {
                    "id": raw["id_no"].strip(),
                    "lat": parse_float(raw["lat"]),
                    "lng": parse_float(raw["lng"]),
                    "category_code": raw["category_code"].strip(),
                    "category_zh": raw["category_zh"].strip(),
                    "region": raw["region"].strip(),
                    "region_zh": raw["region_zh"].strip(),
                    "countries": countries,
                    "criteria": split_list(raw["criteria_codes"]),
                    "props": {
                        "name_zh": raw["name_zh"] or None,
                        "name_en": raw["name_en"],
                        "display_name": raw["display_name"],
                        "aliases": split_list(raw["aliases"]),
                        "year_inscribed": int(raw["year_inscribed"]),
                        "category_code": raw["category_code"],
                        "category_zh": raw["category_zh"],
                        "region": raw["region"],
                        "region_zh": raw["region_zh"],
                        "countries_text": raw["states_names"].replace("|", ", "),
                        "states_names": split_list(raw["states_names"]),
                        "iso_codes": split_list(raw["iso_codes"]),
                        "is_transnational": parse_bool(raw["is_transnational"]),
                        "lat": parse_float(raw["lat"]),
                        "lng": parse_float(raw["lng"]),
                        "point_count": int(raw["point_count"] or 0),
                        "criteria_txt": raw["criteria_txt"] or None,
                        "danger": parse_bool(raw["danger"]),
                        "area_hectares": parse_float(raw["area_hectares"]),
                        "description_en": raw["description_en"] or None,
                        "description_zh": raw["description_zh"] or None,
                        "source_url": raw["source_url"],
                    },
                }
            )
    return rows


def ensure_constraints(graph) -> None:
    for name, (label, prop) in EXPECTED_CONSTRAINTS.items():
        graph.run(
            f"CREATE CONSTRAINT {name} IF NOT EXISTS "
            f"FOR (n:{label}) REQUIRE n.{prop} IS UNIQUE"
        )


def batches(rows: list[dict], size: int):
    for i in range(0, len(rows), size):
        yield rows[i : i + size]


def import_heritage(graph, rows: list[dict]) -> None:
    for batch in batches(rows, BATCH_SIZE):
        # 0) 如果真实遗产在回收站中，先恢复到正式标签，避免 MERGE 创建重复节点。
        graph.run(
            """
            UNWIND $ids AS id
            MATCH (h:DeletedHeritage {id: id})
            SET h:Heritage
            REMOVE h:DeletedHeritage
            REMOVE h.deleted_at
            """,
            ids=[row["id"] for row in batch],
        )

        # 1) Heritage 主节点
        graph.run(
            """
            UNWIND $rows AS row
            MERGE (h:Heritage {id: row.id})
            SET h += row.props
            REMOVE h.data_status
            SET h.geo_point = CASE
                WHEN row.lat IS NULL OR row.lng IS NULL THEN null
                ELSE point({latitude: row.lat, longitude: row.lng})
            END
            """,
            rows=batch,
        )

        # 2) 所在地区
        graph.run(
            """
            UNWIND $rows AS row
            MATCH (h:Heritage {id: row.id})
            MERGE (r:Region {name: row.region})
            SET r.name_zh = row.region_zh
            MERGE (h)-[:IN_REGION]->(r)
            """,
            rows=batch,
        )

        # 3) 遗产类别（用 code 匹配；独立 heritage 库只有 3 个带 code 的类别）
        graph.run(
            """
            UNWIND $rows AS row
            MATCH (h:Heritage {id: row.id})
            MERGE (c:Category {code: row.category_code})
            SET c.name_zh = row.category_zh
            MERGE (h)-[:HAS_CATEGORY]->(c)
            """,
            rows=batch,
        )

        # 4) 所属国家；id=148 的 iso 为空，跳过，不建立 LOCATED_IN
        graph.run(
            """
            UNWIND $rows AS row
            MATCH (h:Heritage {id: row.id})
            UNWIND row.countries AS c
            WITH h, c
            WHERE c.iso IS NOT NULL AND c.iso <> ''
            MERGE (n:Country {iso: toUpper(c.iso)})
            SET n.name_en = c.name_en,
                n.name_zh = c.name_zh
            MERGE (h)-[:LOCATED_IN]->(n)
            """,
            rows=batch,
        )

        # 5) 入选标准 (i)(ii)...；没有标准的 17 条不建立关系
        graph.run(
            """
            UNWIND $rows AS row
            MATCH (h:Heritage {id: row.id})
            UNWIND row.criteria AS code
            MERGE (k:Criterion {code: code})
            MERGE (h)-[:MEETS_CRITERION]->(k)
            """,
            rows=batch,
        )


def collect_stats(graph) -> dict:
    def scalar(cypher: str, **params):
        return graph.run(cypher, **params).data()[0]

    return {
        "heritage": scalar("MATCH (h:Heritage) RETURN count(h) AS n")["n"],
        "country": scalar(
            "MATCH (c:Country) WHERE c.iso IS NOT NULL RETURN count(c) AS n"
        )["n"],
        "region": scalar("MATCH (r:Region) RETURN count(r) AS n")["n"],
        "category_with_code": scalar(
            "MATCH (c:Category) WHERE c.code IS NOT NULL RETURN count(c) AS n"
        )["n"],
        "criterion": scalar("MATCH (k:Criterion) RETURN count(k) AS n")["n"],
        "rel_located_in": scalar(
            "MATCH ()-[r:LOCATED_IN]->() RETURN count(r) AS n"
        )["n"],
        "rel_in_region": scalar(
            "MATCH ()-[r:IN_REGION]->() RETURN count(r) AS n"
        )["n"],
        "rel_has_category": scalar(
            "MATCH ()-[r:HAS_CATEGORY]->() RETURN count(r) AS n"
        )["n"],
        "rel_meets_criterion": scalar(
            "MATCH ()-[r:MEETS_CRITERION]->() RETURN count(r) AS n"
        )["n"],
    }


def main() -> None:
    if not CSV_FILE.exists():
        raise SystemExit(f"找不到清洗数据：{CSV_FILE}，请先运行 clean_heritage.py")

    rows = load_rows()
    graph = get_neo4j_conn()
    print("Neo4j 连接正常:", graph.run("RETURN 1 AS ok").data())

    ensure_constraints(graph)
    import_heritage(graph, rows)

    stats = collect_stats(graph)
    report = {
        "source_csv": str(CSV_FILE),
        "database": os.getenv("NEO4J_DATABASE", "heritage"),
        "csv_rows": len(rows),
        "idempotent": "MERGE + 唯一约束，可重复运行",
        "constraints": [
            {"name": n, "label": l, "property": p}
            for n, (l, p) in EXPECTED_CONSTRAINTS.items()
        ],
        "node_counts": {
            k: stats[k] for k in ["heritage", "country", "region", "category_with_code", "criterion"]
        },
        "relationship_counts": {
            k.replace("rel_", "").upper(): stats[k]
            for k in [
                "rel_located_in",
                "rel_in_region",
                "rel_has_category",
                "rel_meets_criterion",
            ]
        },
        "notes": [
            "当前连接独立 heritage 数据库，只导入世界遗产标签/关系，不含旧医疗节点。",
            "若维护者把 NEO4J_DATABASE 指回旧的混合 neo4j 库，旧医疗 Category 没有 code，需用 code IS NOT NULL 或 HAS_CATEGORY 关系统计。",
            "id=148 缺 iso_codes，保留 Heritage，但不建立 LOCATED_IN 关系。",
            "重复导入会按 CSV 恢复真实遗产字段并清除管理员修改标记；回收站中同编号的真实遗产会先恢复到正式标签再更新。",
            "编号不在 CSV 中的本地新增测试数据不会被导入脚本删除，仍保留在正式图谱或回收站。",
        ],
    }
    REPORT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
