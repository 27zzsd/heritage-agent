"""用清洗 CSV 作为独立预期值，核对 Neo4j 世界遗产图谱。"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from ai.load_neo4j import get_neo4j_conn  # noqa: E402


CSV_FILE = PROJECT_ROOT / "data" / "heritage_clean.csv"
REPORT_FILE = PROJECT_ROOT / "data" / "verify_report.json"


def load_csv():
    rows = []
    with CSV_FILE.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return rows


def split_list(value: str | None) -> list[str]:
    return [x for x in (value or "").split("|") if x]


def main() -> None:
    rows = load_csv()
    ids = {r["id_no"] for r in rows}
    cat_expected = Counter(r["category_code"] for r in rows)
    region_expected = Counter(r["region"] for r in rows)
    country_expected = Counter()
    for r in rows:
        for c in json.loads(r["countries_json"] or "[]"):
            if c.get("iso"):
                country_expected[c["iso"].upper()] += 1
    criteria_expected = sum(len(split_list(r["criteria_codes"])) for r in rows)
    geo_expected = sum(1 for r in rows if r["lat"] and r["lng"])

    graph = get_neo4j_conn()
    checks: list[dict] = []

    def add(name: str, expected, actual) -> None:
        ok = expected == actual
        checks.append({"name": name, "expected": expected, "actual": actual, "passed": ok})

    def scalar(cypher: str, **params):
        return graph.run(cypher, **params).data()[0]["n"]

    # 1. 基础节点数与 ID 完整性
    add("Heritage 节点数", len(rows), scalar("MATCH (h:Heritage) RETURN count(h) AS n"))
    graph_ids = {
        r["id"]
        for r in graph.run("MATCH (h:Heritage) RETURN h.id AS id").data()
    }
    add("Heritage id 集合与 CSV 一致", True, graph_ids == ids)

    # 2. 唯一约束
    constraint_names = {
        r["name"]
        for r in graph.run("SHOW CONSTRAINTS YIELD name RETURN name").data()
    }
    expected_constraints = {
        "heritage_id_unique",
        "country_iso_unique",
        "region_name_unique",
        "category_code_unique",
        "criterion_code_unique",
    }
    add("5 个唯一约束存在", True, expected_constraints.issubset(constraint_names))

    # 3. 类别与地区
    cat_actual = {
        r["code"]: r["n"]
        for r in graph.run(
            "MATCH (h:Heritage)-[:HAS_CATEGORY]->(c:Category) "
            "RETURN c.code AS code, count(h) AS n"
        ).data()
    }
    add("类别计数 (HAS_CATEGORY)", dict(cat_expected), cat_actual)

    region_actual = {
        r["name"]: r["n"]
        for r in graph.run(
            "MATCH (h:Heritage)-[:IN_REGION]->(r:Region) "
            "RETURN r.name AS name, count(h) AS n"
        ).data()
    }
    add("地区计数 (IN_REGION)", dict(region_expected), region_actual)

    # 4. 国家与跨国遗产（跨国会在每个国家各计一次）
    country_actual = {
        r["iso"]: r["n"]
        for r in graph.run(
            "MATCH (h:Heritage)-[:LOCATED_IN]->(c:Country) "
            "RETURN c.iso AS iso, count(h) AS n"
        ).data()
    }
    add("国家计数 (LOCATED_IN)", dict(country_expected), country_actual)
    add(
        "LOCATED_IN 关系数",
        sum(country_expected.values()),
        scalar("MATCH (:Heritage)-[r:LOCATED_IN]->(:Country) RETURN count(r) AS n"),
    )
    add(
        "Country 节点数",
        len(country_expected),
        scalar("MATCH (c:Country) WHERE c.iso IS NOT NULL RETURN count(c) AS n"),
    )
    add(
        "跨国遗产数（连接多国）",
        sum(
            1
            for r in rows
            if len([c for c in json.loads(r["countries_json"] or "[]") if c.get("iso")]) > 1
        ),
        scalar(
            "MATCH (h:Heritage)-[:LOCATED_IN]->(c:Country) "
            "WITH h, count(c) AS n WHERE n > 1 RETURN count(h) AS n"
        ),
    )

    # 5. 入选标准
    add(
        "MEETS_CRITERION 关系数",
        criteria_expected,
        scalar("MATCH (:Heritage)-[r:MEETS_CRITERION]->(:Criterion) RETURN count(r) AS n"),
    )
    add(
        "Criterion 节点数",
        len({code for r in rows for code in split_list(r["criteria_codes"])}),
        scalar("MATCH (k:Criterion) RETURN count(k) AS n"),
    )
    add(
        "无入选标准的遗产数",
        sum(1 for r in rows if not r["criteria_codes"]),
        scalar(
            "MATCH (h:Heritage) WHERE NOT (h)-[:MEETS_CRITERION]->(:Criterion) "
            "RETURN count(h) AS n"
        ),
    )

    # 6. 关系唯一性与完整性
    for rel in ["LOCATED_IN", "IN_REGION", "HAS_CATEGORY", "MEETS_CRITERION"]:
        dup = scalar(
            f"MATCH (h:Heritage)-[r:{rel}]->(x) WITH h, x, count(r) AS n "
            "WHERE n > 1 RETURN count(*) AS n"
        )
        add(f"{rel} 无重复关系", 0, dup)

    add(
        "每个 Heritage 恰有 1 个地区",
        0,
        scalar(
            "MATCH (h:Heritage) OPTIONAL MATCH (h)-[:IN_REGION]->(r) "
            "WITH h, count(r) AS n WHERE n <> 1 RETURN count(h) AS n"
        ),
    )
    add(
        "每个 Heritage 恰有 1 个类别",
        0,
        scalar(
            "MATCH (h:Heritage) OPTIONAL MATCH (h)-[:HAS_CATEGORY]->(c:Category) "
            "WITH h, count(c) AS n WHERE n <> 1 RETURN count(h) AS n"
        ),
    )
    add(
        "无 LOCATED_IN 的 Heritage 数",
        1,
        scalar(
            "MATCH (h:Heritage) WHERE NOT (h)-[:LOCATED_IN]->(:Country) RETURN count(h) AS n"
        ),
    )
    add(
        "缺中文名数量",
        sum(1 for r in rows if not r["name_zh"]),
        scalar("MATCH (h:Heritage) WHERE h.name_zh IS NULL RETURN count(h) AS n"),
    )
    add(
        "有坐标/geo_point 的 Heritage 数",
        geo_expected,
        scalar("MATCH (h:Heritage) WHERE h.geo_point IS NOT NULL RETURN count(h) AS n"),
    )
    add(
        "缺坐标数量",
        sum(1 for r in rows if not r["lat"] or not r["lng"]),
        scalar("MATCH (h:Heritage) WHERE h.lat IS NULL OR h.lng IS NULL RETURN count(h) AS n"),
    )
    add(
        "年份范围",
        [
            min(int(r["year_inscribed"]) for r in rows),
            max(int(r["year_inscribed"]) for r in rows),
        ],
        [
            graph.run(
                "MATCH (h:Heritage) RETURN min(h.year_inscribed) AS lo, "
                "max(h.year_inscribed) AS hi"
            ).data()[0][k]
            for k in ("lo", "hi")
        ],
    )

    # 7. 答辩常见样例逐项核对
    def heritage_fact(heritage_id: str) -> dict:
        data = graph.run(
            """
            MATCH (h:Heritage {id: $id})
            OPTIONAL MATCH (h)-[:HAS_CATEGORY]->(cat:Category)
            OPTIONAL MATCH (h)-[:LOCATED_IN]->(co:Country)
            OPTIONAL MATCH (h)-[:IN_REGION]->(r:Region)
            RETURN h.id AS id, h.name_zh AS name_zh, h.name_en AS name_en,
                   h.year_inscribed AS year, cat.code AS category,
                   collect(DISTINCT co.iso) AS countries,
                   r.name AS region, h.aliases AS aliases
            """,
            id=heritage_id,
        ).data()[0]
        data["countries"] = sorted(data["countries"])
        return data

    add(
        "长城 (438)",
        {"id": "438", "name_zh": "长城", "name_en": "The Great Wall", "year": 1987,
         "category": "Cultural", "countries": ["CN"], "region": "Asia and the Pacific", "aliases": []},
        heritage_fact("438"),
    )
    add(
        "莫高窟 (440)",
        {"id": "440", "name_zh": "莫高窟", "name_en": "Mogao Caves", "year": 1987,
         "category": "Cultural", "countries": ["CN"], "region": "Asia and the Pacific", "aliases": []},
        heritage_fact("440"),
    )
    add(
        "明清故宫 (439)",
        {"id": "439", "name_zh": "明清故宫（北京故宫、沈阳故宫）",
         "name_en": "Imperial Palaces of the Ming and Qing Dynasties in Beijing and Shenyang",
         "year": 1987, "category": "Cultural", "countries": ["CN"],
         "region": "Asia and the Pacific", "aliases": []},
        heritage_fact("439"),
    )
    add(
        "丝绸之路 (1442)",
        {"id": "1442", "name_zh": None,
         "name_en": "Silk Roads: the Routes Network of Chang'an-Tianshan Corridor",
         "year": 2014, "category": "Cultural", "countries": ["CN", "KG", "KZ"],
         "region": "Asia and the Pacific",
         "aliases": [
             "丝绸之路：长安—天山廊道",
             "丝绸之路：长安-天山廊道路网",
             "丝绸之路：长安—天山廊道的路网",
         ]},
        heritage_fact("1442"),
    )
    add(
        "吴哥窟 (668)",
        {"id": "668", "name_zh": "吴哥窟", "name_en": "Angkor", "year": 1992,
         "category": "Cultural", "countries": ["KH"], "region": "Asia and the Pacific", "aliases": []},
        heritage_fact("668"),
    )
    add(
        "耶路撒冷 (148) 无 LOCATED_IN",
        {"id": "148", "name_zh": "耶路撒冷古城及其城墙",
         "name_en": "Old City of Jerusalem and its Walls", "year": 1981,
         "category": "Cultural", "countries": [], "region": "Arab States", "aliases": []},
        heritage_fact("148"),
    )

    # 8. 独立 heritage 库只应包含世界遗产，不得混入旧医疗节点
    add(
        "带 code 的 Category 数",
        3,
        scalar("MATCH (c:Category) WHERE c.code IS NOT NULL RETURN count(c) AS n"),
    )
    legacy = {}
    for label in ["Disease", "Symptom", "Drug", "Department"]:
        legacy[label] = scalar(f"MATCH (n:`{label}`) RETURN count(n) AS n")
    legacy["Category_total"] = scalar("MATCH (c:Category) RETURN count(c) AS n")
    independent_clean = (
        legacy["Disease"] == 0
        and legacy["Symptom"] == 0
        and legacy["Drug"] == 0
        and legacy["Department"] == 0
        and legacy["Category_total"] == 3
    )
    add("独立 heritage 库不含旧医疗节点", True, independent_clean)

    # 9. 统计榜单，便于后端/前端联调参考
    top_countries = graph.run(
        """
        MATCH (h:Heritage)-[:LOCATED_IN]->(c:Country)
        RETURN c.iso AS iso, c.name_zh AS name_zh, count(h) AS n
        ORDER BY n DESC, iso ASC LIMIT 10
        """
    ).data()
    categories = graph.run(
        """
        MATCH (h:Heritage)-[:HAS_CATEGORY]->(c:Category)
        RETURN c.code AS code, c.name_zh AS name_zh, count(h) AS n
        ORDER BY n DESC
        """
    ).data()
    timeline_top = graph.run(
        """
        MATCH (h:Heritage)
        RETURN h.year_inscribed AS year, count(h) AS n
        ORDER BY n DESC, year ASC LIMIT 5
        """
    ).data()

    passed = sum(1 for c in checks if c["passed"])
    report = {
        "csv": str(CSV_FILE),
        "total_checks": len(checks),
        "passed": passed,
        "failed": len(checks) - passed,
        "checks": checks,
        "legacy_label_counts": legacy,
        "category_counts": cat_actual,
        "region_counts": region_actual,
        "top_countries_by_heritage": top_countries,
        "criteria_count": scalar("MATCH (k:Criterion) RETURN count(k) AS n"),
        "timeline_peak_years": timeline_top,
    }
    REPORT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    for c in checks:
        mark = "PASS" if c["passed"] else "FAIL"
        print(f"[{mark}] {c['name']}")
        if not c["passed"]:
            print("       期望:", c["expected"])
            print("       实际:", c["actual"])
    print(f"\n通过 {passed}/{len(checks)} 项；报告已写入 {REPORT_FILE}")
    print("类别:", cat_actual)
    print("地区:", region_actual)
    print("国家关系数:", sum(country_expected.values()), "| 标准关系数:", criteria_expected)
    print("历年列入数量前5:", timeline_top)
    if passed != len(checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
