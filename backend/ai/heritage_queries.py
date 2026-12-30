"""世界遗产只读查询层（不依赖大模型）。

世界遗产的 Agent 工具和 /heritage 统计接口都复用这里的参数化只读 Cypher。
所有节点/关系都限定在 Heritage 世界遗产标签，不查询旧医疗图谱。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ai.load_neo4j import get_neo4j_conn  # noqa: E402


_graph = None

CRITERIA_ORDER = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"]

CATEGORY_ALIASES = {
    "cultural": "Cultural",
    "culture": "Cultural",
    "文化遗产": "Cultural",
    "文化": "Cultural",
    "natural": "Natural",
    "nature": "Natural",
    "自然遗产": "Natural",
    "自然": "Natural",
    "mixed": "Mixed",
    "文化与自然双重遗产": "Mixed",
    "文化和自然双重遗产": "Mixed",
    "文化自然双重遗产": "Mixed",
    "双重遗产": "Mixed",
    "文化和自然遗产": "Mixed",
    "文化与自然遗产": "Mixed",
}


def _get_graph():
    """Neo4j 延迟连接；查询出错时丢弃缓存连接，下次重连。"""
    global _graph
    if _graph is None:
        _graph = get_neo4j_conn()
    return _graph


def _run(cypher: str, **params):
    global _graph
    try:
        return _get_graph().run(cypher, **params).data()
    except Exception:
        _graph = None
        raise


def normalize_category(category: str | None) -> str | None:
    """把中文/英文类别说法统一为 Cultural/Natural/Mixed。"""
    if category is None:
        return None
    text = str(category).strip()
    if not text:
        return None
    normalized = CATEGORY_ALIASES.get(text.lower()) or CATEGORY_ALIASES.get(text)
    if not normalized:
        raise ValueError(
            f"不支持的遗产类别“{text}”；可用 Cultural(文化遗产)、"
            "Natural(自然遗产)、Mixed(文化与自然双重遗产)"
        )
    return normalized


def _normalize_year(value: Any) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"年份必须是整数：{value}") from exc


def _clamp_limit(value: Any, default: int = 50, maximum: int = 100) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    return max(1, min(number, maximum))


def _build_filters(
    country: str | None = None,
    category: str | None = None,
    start_year: Any = None,
    end_year: Any = None,
    require_geo: bool = False,
    keyword: str | None = None,
    local_only: bool = False,
) -> tuple[str, dict]:
    """返回 MATCH/WHERE 片段和参数；只用固定片段拼接，所有值参数化。"""
    category_code = normalize_category(category)
    start = _normalize_year(start_year)
    end = _normalize_year(end_year)
    if start is not None and end is not None and start > end:
        raise ValueError("start_year 不能大于 end_year")

    country = (country or "").strip()
    keyword = (keyword or "").strip()
    clauses = ["MATCH (h:Heritage)"]
    where: list[str] = []
    params: dict = {}

    if category_code:
        clauses.append("MATCH (h)-[:HAS_CATEGORY]->(cat_filter:Category)")
        where.append("cat_filter.code = $category")
        params["category"] = category_code

    if country:
        clauses.append("MATCH (h)-[:LOCATED_IN]->(country_filter:Country)")
        where.append(
            "(toLower(country_filter.iso) = toLower($country) "
            "OR country_filter.name_zh CONTAINS $country "
            "OR toLower(country_filter.name_en) CONTAINS toLower($country))"
        )
        params["country"] = country

    if start is not None:
        where.append("h.year_inscribed >= $start_year")
        params["start_year"] = start
    if end is not None:
        where.append("h.year_inscribed <= $end_year")
        params["end_year"] = end
    if require_geo:
        where.append("h.lat IS NOT NULL AND h.lng IS NOT NULL")
    if keyword:
        where.append(
            "(toLower(coalesce(h.name_zh, '')) CONTAINS toLower($keyword) "
            "OR toLower(coalesce(h.name_en, '')) CONTAINS toLower($keyword) "
            "OR any(a IN coalesce(h.aliases, []) WHERE toLower(a) CONTAINS toLower($keyword)) "
            "OR h.id = $keyword)"
        )
        params["keyword"] = keyword
    if local_only:
        where.append("h.data_status = 'local_added'")

    cypher = "\n".join(clauses)
    if where:
        cypher += "\nWHERE " + "\n  AND ".join(where)
    return cypher, params


ITEM_RETURN_FIELDS = """
    h.id AS id,
    coalesce(h.display_name, h.name_en) AS display_name,
    h.name_zh AS name_zh,
    h.name_en AS name_en,
    h.year_inscribed AS year_inscribed,
    cat.code AS category,
    cat.name_zh AS category_zh,
    countries,
    country_codes,
    h.countries_text AS countries_text,
    h.region_zh AS region_zh,
    h.lat AS lat,
    h.lng AS lng,
    coalesce(h.aliases, []) AS aliases,
    h.danger AS danger,
    h.source_url AS source_url,
    coalesce(h.data_status, 'official') AS data_status,
    h.description_zh AS description_zh,
    h.description_en AS description_en,
    h.area_hectares AS area_hectares,
    h.criteria_txt AS criteria_txt
"""


def search_by_name(keyword: str, limit: int = 10) -> dict:
    """按中文名/英文名/别名/编号搜索世界遗产。"""
    keyword = str(keyword or "").strip()
    if not keyword:
        raise ValueError("keyword 不能为空")
    limit = _clamp_limit(limit, default=10, maximum=50)

    match_where = """
    MATCH (h:Heritage)
    WHERE toLower(coalesce(h.name_zh, '')) CONTAINS toLower($keyword)
       OR toLower(coalesce(h.name_en, '')) CONTAINS toLower($keyword)
       OR any(a IN coalesce(h.aliases, []) WHERE toLower(a) CONTAINS toLower($keyword))
       OR h.id = $keyword
    """
    total_rows = _run(
        match_where + "\nRETURN count(DISTINCT h) AS total",
        keyword=keyword,
    )
    total = total_rows[0]["total"] if total_rows else 0
    items = _run(
        match_where
        + """
        WITH DISTINCT h
        OPTIONAL MATCH (h)-[:HAS_CATEGORY]->(cat:Category)
        OPTIONAL MATCH (h)-[:LOCATED_IN]->(co:Country)
        WITH h, cat,
             collect(DISTINCT coalesce(co.name_zh, co.iso)) AS countries,
             collect(DISTINCT co.iso) AS country_codes
        RETURN
        """
        + ITEM_RETURN_FIELDS
        + """
        ORDER BY h.year_inscribed, h.id
        LIMIT $limit
        """,
        keyword=keyword,
        limit=limit,
    )
    return {
        "keyword": keyword,
        "total": total,
        "returned": len(items),
        "truncated": total > len(items),
        "items": items,
        "note": "未找到匹配的世界遗产" if total == 0 else "",
    }


def find_exact_heritages(text: str, limit: int = 5) -> list[dict]:
    """按编号、中文名、英文名、别名做精确匹配，供详情工具消歧。"""
    text = str(text or "").strip()
    if not text:
        return []
    return _run(
        """
        MATCH (h:Heritage)
        WHERE h.id = $text
           OR toLower(coalesce(h.name_zh, '')) = toLower($text)
           OR toLower(coalesce(h.name_en, '')) = toLower($text)
           OR any(a IN coalesce(h.aliases, []) WHERE toLower(a) = toLower($text))
        RETURN h.id AS id,
               coalesce(h.display_name, h.name_zh, h.name_en) AS display_name
        ORDER BY CASE WHEN h.id = $text THEN 0 ELSE 1 END, h.id
        LIMIT $limit
        """,
        text=text,
        limit=limit,
    )


def search_by_content(keyword: str, limit: int = 10) -> dict:
    """按中英文简介内容搜索遗产，不匹配名称或别名。"""
    keyword = str(keyword or "").strip()
    if not keyword:
        raise ValueError("keyword 不能为空")
    limit = _clamp_limit(limit, default=10, maximum=30)
    match_where = """
    MATCH (h:Heritage)
    WHERE toLower(coalesce(h.description_zh, '')) CONTAINS toLower($keyword)
       OR toLower(coalesce(h.description_en, '')) CONTAINS toLower($keyword)
    """
    total_rows = _run(
        match_where + "\nRETURN count(DISTINCT h) AS total",
        keyword=keyword,
    )
    total = total_rows[0]["total"] if total_rows else 0
    items = _run(
        match_where
        + """
        WITH DISTINCT h
        OPTIONAL MATCH (h)-[:HAS_CATEGORY]->(cat:Category)
        OPTIONAL MATCH (h)-[:LOCATED_IN]->(co:Country)
        WITH h, cat,
             collect(DISTINCT coalesce(co.name_zh, co.iso)) AS countries,
             collect(DISTINCT co.iso) AS country_codes
        RETURN
        """
        + ITEM_RETURN_FIELDS
        + """
        ORDER BY h.year_inscribed, h.id
        LIMIT $limit
        """,
        keyword=keyword,
        limit=limit,
    )
    return {
        "keyword": keyword,
        "total": total,
        "returned": len(items),
        "truncated": total > len(items),
        "items": items,
        "note": "没有找到简介匹配的遗产" if total == 0 else "",
    }


def filter_heritages(
    country: str | None = None,
    category: str | None = None,
    start_year: Any = None,
    end_year: Any = None,
    limit: int = 50,
    keyword: str | None = None,
    test_only: bool = False,
) -> dict:
    """按国家、类别、年份范围筛选世界遗产。"""
    category_code = normalize_category(category)
    limit = _clamp_limit(limit, default=50, maximum=100)
    base, params = _build_filters(
        country=country,
        category=category_code,
        start_year=start_year,
        end_year=end_year,
        keyword=keyword,
        local_only=test_only,
    )
    total_rows = _run(base + "\nRETURN count(DISTINCT h) AS total", **params)
    total = total_rows[0]["total"] if total_rows else 0
    items = _run(
        base
        + """
        WITH DISTINCT h
        OPTIONAL MATCH (h)-[:HAS_CATEGORY]->(cat:Category)
        OPTIONAL MATCH (h)-[:LOCATED_IN]->(co:Country)
        WITH h, cat,
             collect(DISTINCT coalesce(co.name_zh, co.iso)) AS countries,
             collect(DISTINCT co.iso) AS country_codes
        RETURN
        """
        + ITEM_RETURN_FIELDS
        + """
        ORDER BY h.year_inscribed, h.id
        LIMIT $limit
        """,
        **params,
        limit=limit,
    )
    note = ""
    if total == 0:
        note = "没有找到符合条件的遗产，请明确告诉用户未查到，不要编造。"
    elif total > len(items):
        note = f"共 {total} 条，只返回前 {len(items)} 条；不要声称已列全，请提示用户缩小范围。"
    return {
        "filters": {
            "keyword": (keyword or "").strip() or None,
            "country": (country or "").strip() or None,
            "category": category_code,
            "start_year": _normalize_year(start_year),
            "end_year": _normalize_year(end_year),
        },
        "total": total,
        "returned": len(items),
        "truncated": total > len(items),
        "items": items,
        "note": note,
    }


def get_heritage_detail(heritage_id: str) -> dict | None:
    """返回单条遗产的完整属性及其国家/类别/地区/标准关系，供溯源页/管理员表单使用。"""
    heritage_id = str(heritage_id or "").strip()
    if not heritage_id:
        return None
    rows = _run(
        """
        MATCH (h:Heritage {id: $id})
        OPTIONAL MATCH (h)-[:HAS_CATEGORY]->(cat:Category)
        OPTIONAL MATCH (h)-[:IN_REGION]->(region:Region)
        OPTIONAL MATCH (h)-[:LOCATED_IN]->(country:Country)
        OPTIONAL MATCH (h)-[:MEETS_CRITERION]->(criterion:Criterion)
        WITH h, cat, region,
             collect(DISTINCT CASE WHEN country IS NOT NULL THEN
                 {iso: country.iso, name_zh: country.name_zh, name_en: country.name_en}
             END) AS countries,
             collect(DISTINCT country.iso) AS iso_codes,
             collect(DISTINCT criterion.code) AS criteria_codes
        RETURN h.id AS id,
               h.name_zh AS name_zh,
               h.name_en AS name_en,
               coalesce(h.display_name, h.name_en) AS display_name,
               coalesce(h.aliases, []) AS aliases,
               h.year_inscribed AS year_inscribed,
               cat.code AS category_code,
               cat.name_zh AS category_zh,
               region.name AS region,
               region.name_zh AS region_zh,
               h.countries_text AS countries_text,
               countries,
               iso_codes,
               h.is_transnational AS is_transnational,
               criteria_codes,
               h.criteria_txt AS criteria_txt,
               coalesce(h.danger, false) AS danger,
               h.area_hectares AS area_hectares,
               h.lat AS lat,
               h.lng AS lng,
               h.point_count AS point_count,
               h.description_zh AS description_zh,
               h.description_en AS description_en,
               h.source_url AS source_url,
               coalesce(h.data_status, 'official') AS data_status
        """,
        id=heritage_id,
    )
    if not rows:
        return None
    row = rows[0]
    row["countries"] = sorted(
        [c for c in (row.get("countries") or []) if c],
        key=lambda c: str(c.get("iso") or ""),
    )
    row["iso_codes"] = sorted([x for x in (row.get("iso_codes") or []) if x])
    row["criteria_codes"] = sorted([x for x in (row.get("criteria_codes") or []) if x])
    row["aliases"] = [x for x in (row.get("aliases") or []) if x]
    return row


def get_heritages_by_ids(ids: list[str], limit: int = 300) -> dict:
    """按编号批量查询正式图谱中的遗产，供回答来源链接一次展示全部地点。"""
    clean_ids = []
    for item in ids or []:
        value = str(item or "").strip()
        if value and value not in clean_ids:
            clean_ids.append(value)
    clean_ids = clean_ids[:limit]
    if not clean_ids:
        return {"requested": 0, "total": 0, "missing_ids": [], "items": []}
    rows = _run(
        """
        MATCH (h:Heritage)
        WHERE h.id IN $ids
        OPTIONAL MATCH (h)-[:HAS_CATEGORY]->(cat:Category)
        OPTIONAL MATCH (h)-[:LOCATED_IN]->(co:Country)
        WITH h, cat,
             collect(DISTINCT coalesce(co.name_zh, co.iso)) AS countries,
             collect(DISTINCT co.iso) AS country_codes
        RETURN h.id AS id,
               coalesce(h.display_name, h.name_zh, h.name_en) AS display_name,
               h.name_zh AS name_zh,
               h.name_en AS name_en,
               h.year_inscribed AS year_inscribed,
               cat.code AS category,
               cat.name_zh AS category_zh,
               [x IN countries WHERE x IS NOT NULL] AS countries,
               [x IN country_codes WHERE x IS NOT NULL] AS country_codes,
               h.countries_text AS countries_text,
               h.region_zh AS region_zh,
               h.lat AS lat,
               h.lng AS lng,
               coalesce(h.aliases, []) AS aliases,
               h.danger AS danger,
               h.source_url AS source_url,
               coalesce(h.data_status, 'official') AS data_status
        """,
        ids=clean_ids,
    )
    by_id = {str(row["id"]): row for row in rows}
    items = [by_id[value] for value in clean_ids if value in by_id]
    for row in items:
        row["countries"] = [x for x in (row.get("countries") or []) if x]
        row["country_codes"] = [x for x in (row.get("country_codes") or []) if x]
        row["aliases"] = [x for x in (row.get("aliases") or []) if x]
    missing_ids = [value for value in clean_ids if value not in by_id]
    return {
        "requested": len(clean_ids),
        "total": len(items),
        "missing_ids": missing_ids,
        "items": items,
    }


def export_heritages(
    country: str | None = None,
    category: str | None = None,
    start_year: Any = None,
    end_year: Any = None,
    keyword: str | None = None,
    limit: int = 2000,
    test_only: bool = False,
) -> dict:
    """按当前筛选条件导出可重新导入的遗产记录（不包含回收站数据）。"""
    category_code = normalize_category(category)
    limit = _clamp_limit(limit, default=2000, maximum=3000)
    base, params = _build_filters(
        country=country,
        category=category_code,
        start_year=start_year,
        end_year=end_year,
        keyword=keyword,
        local_only=test_only,
    )
    total_rows = _run(base + "\nRETURN count(DISTINCT h) AS total", **params)
    total = total_rows[0]["total"] if total_rows else 0
    rows = _run(
        base
        + """
        WITH DISTINCT h
        OPTIONAL MATCH (h)-[:HAS_CATEGORY]->(cat:Category)
        OPTIONAL MATCH (h)-[:IN_REGION]->(region:Region)
        OPTIONAL MATCH (h)-[:LOCATED_IN]->(co:Country)
        WITH h, cat, region,
             collect(DISTINCT co.iso) AS countries
        OPTIONAL MATCH (h)-[:MEETS_CRITERION]->(criterion:Criterion)
        WITH h, cat, region, countries,
             collect(DISTINCT criterion.code) AS criteria_codes
        RETURN h.id AS id,
               h.name_zh AS name_zh,
               h.name_en AS name_en,
               h.year_inscribed AS year_inscribed,
               cat.code AS category_code,
               region.name AS region,
               [x IN countries WHERE x IS NOT NULL] AS countries,
               [x IN criteria_codes WHERE x IS NOT NULL] AS criteria_codes,
               [x IN coalesce(h.aliases, []) WHERE x IS NOT NULL] AS aliases,
               h.lat AS lat,
               h.lng AS lng,
               coalesce(h.danger, false) AS danger,
               h.area_hectares AS area_hectares,
               h.description_zh AS description_zh,
               h.description_en AS description_en,
               h.source_url AS source_url
        ORDER BY h.year_inscribed, h.id
        LIMIT $limit
        """,
        **params,
        limit=limit,
    )
    for row in rows:
        row["countries"] = sorted(
            [x for x in (row.get("countries") or []) if x]
        )
        row["criteria_codes"] = sorted(
            [x for x in (row.get("criteria_codes") or []) if x],
            key=lambda code: CRITERIA_ORDER.index(code) if code in CRITERIA_ORDER else 99,
        )
        row["aliases"] = [x for x in (row.get("aliases") or []) if x]
    return {
        "total": total,
        "count": len(rows),
        "truncated": total > len(rows),
        "items": rows,
    }


def timeline(
    country: str | None = None,
    category: str | None = None,
    start_year: Any = None,
    end_year: Any = None,
) -> list[dict]:
    """按年统计当年列入数量（非累计）。"""
    category_code = normalize_category(category)
    base, params = _build_filters(
        country=country,
        category=category_code,
        start_year=start_year,
        end_year=end_year,
    )
    return _run(
        base
        + """
        WITH h
        WHERE h.year_inscribed IS NOT NULL
        RETURN h.year_inscribed AS year, count(DISTINCT h) AS value
        ORDER BY year
        """,
        **params,
    )


def category_stats(
    country: str | None = None,
    start_year: Any = None,
    end_year: Any = None,
) -> list[dict]:
    """文化遗产/自然遗产/双重遗产数量。"""
    base, params = _build_filters(
        country=country,
        start_year=start_year,
        end_year=end_year,
    )
    return _run(
        base
        + """
        MATCH (h)-[:HAS_CATEGORY]->(cat:Category)
        RETURN cat.code AS code, cat.name_zh AS name_zh, count(DISTINCT h) AS value
        ORDER BY value DESC, code
        """,
        **params,
    )


def country_ranking(
    category: str | None = None,
    start_year: Any = None,
    end_year: Any = None,
    limit: int = 10,
) -> list[dict]:
    """国家拥有的世界遗产数量排行（跨国遗产在各国各计一次）。"""
    category_code = normalize_category(category)
    # Agent 工具的参数校验限制在 50；/heritage/countries 需要返回全部国家。
    limit = _clamp_limit(limit, default=10, maximum=500)
    base, params = _build_filters(
        category=category_code,
        start_year=start_year,
        end_year=end_year,
    )
    return _run(
        base
        + """
        MATCH (h)-[:LOCATED_IN]->(co:Country)
        RETURN co.iso AS iso, co.name_zh AS name_zh, co.name_en AS name_en,
               count(DISTINCT h) AS value
        ORDER BY value DESC, iso ASC
        LIMIT $limit
        """,
        **params,
        limit=limit,
    )


def map_points(
    country: str | None = None,
    category: str | None = None,
    start_year: Any = None,
    end_year: Any = None,
) -> list[dict]:
    """地图点数据：排除无坐标遗产；返回 frontend 契约字段。"""
    category_code = normalize_category(category)
    base, params = _build_filters(
        country=country,
        category=category_code,
        start_year=start_year,
        end_year=end_year,
        require_geo=True,
    )
    return _run(
        base
        + """
        OPTIONAL MATCH (h)-[:HAS_CATEGORY]->(cat:Category)
        RETURN h.id AS id,
               coalesce(h.display_name, h.name_en) AS name,
               h.lat AS lat,
               h.lng AS lng,
               h.year_inscribed AS year,
               cat.code AS category
        ORDER BY h.year_inscribed, h.id
        """,
        **params,
    )


_ORIGIN_RETURN = """
    h.id AS id,
    coalesce(h.display_name, h.name_en) AS display_name,
    h.lat AS lat,
    h.lng AS lng,
    h.geo_point IS NOT NULL AS has_geo,
    h.source_url AS source_url,
    coalesce(h.data_status, 'official') AS data_status,
    h.description_zh AS description_zh,
    h.description_en AS description_en,
    h.area_hectares AS area_hectares,
    h.criteria_txt AS criteria_txt
"""


def _resolve_origin(text: str) -> tuple[dict | None, list[dict]]:
    """优先按 id 精确匹配，其次名称精确匹配，最后包含匹配。"""
    rows = _run(
        f"MATCH (h:Heritage {{id: $text}}) RETURN {_ORIGIN_RETURN}", text=text
    )
    if rows:
        return rows[0], []

    exact = _run(
        f"""
        MATCH (h:Heritage)
        WHERE toLower(coalesce(h.name_zh, '')) = toLower($text)
           OR toLower(h.name_en) = toLower($text)
           OR any(a IN coalesce(h.aliases, []) WHERE toLower(a) = toLower($text))
        RETURN {_ORIGIN_RETURN}
        LIMIT 5
        """,
        text=text,
    )
    if len(exact) == 1:
        return exact[0], []
    if len(exact) > 1:
        return None, exact

    contains = _run(
        f"""
        MATCH (h:Heritage)
        WHERE toLower(coalesce(h.name_zh, '')) CONTAINS toLower($text)
           OR toLower(h.name_en) CONTAINS toLower($text)
           OR any(a IN coalesce(h.aliases, []) WHERE toLower(a) CONTAINS toLower($text))
        RETURN {_ORIGIN_RETURN}
        LIMIT 5
        """,
        text=text,
    )
    if len(contains) == 1:
        return contains[0], []
    return None, contains


def nearby_heritages(name_or_id: str, limit: int = 5) -> dict:
    """以某处遗产为原点，按球面距离找最近的其他遗产。"""
    text = str(name_or_id or "").strip()
    if not text:
        raise ValueError("name_or_id 不能为空")
    limit = _clamp_limit(limit, default=5, maximum=20)

    origin, candidates = _resolve_origin(text)
    if origin is None:
        if candidates:
            return {
                "found": False,
                "reason": "匹配到多处遗产，请使用更完整的名称或 id",
                "candidates": [
                    {"id": c["id"], "display_name": c["display_name"]}
                    for c in candidates
                ],
                "nearby": [],
            }
        return {"found": False, "reason": f"未找到遗产“{text}”", "nearby": []}

    if not origin.get("has_geo"):
        return {
            "found": True,
            "origin": origin,
            "note": "这处遗产在 UNESCO 数据中没有坐标，无法计算距离。",
            "nearby": [],
        }

    rows = _run(
        """
        MATCH (origin:Heritage {id: $id})
        MATCH (h:Heritage)
        WHERE h.id <> origin.id AND h.geo_point IS NOT NULL
        WITH h, point.distance(origin.geo_point, h.geo_point) AS meters
        ORDER BY meters, h.id
        LIMIT $limit
        OPTIONAL MATCH (h)-[:HAS_CATEGORY]->(cat:Category)
        OPTIONAL MATCH (h)-[:LOCATED_IN]->(co:Country)
        WITH h, meters, cat,
             collect(DISTINCT coalesce(co.name_zh, co.iso)) AS countries
        RETURN h.id AS id,
               coalesce(h.display_name, h.name_en) AS display_name,
               h.year_inscribed AS year_inscribed,
               cat.code AS category,
               countries,
               h.lat AS lat,
               h.lng AS lng,
               meters,
               h.source_url AS source_url,
               coalesce(h.data_status, 'official') AS data_status,
               h.description_zh AS description_zh,
               h.description_en AS description_en,
               h.area_hectares AS area_hectares,
               h.criteria_txt AS criteria_txt
        ORDER BY meters, h.id
        """,
        id=origin["id"],
        limit=limit,
    )
    for row in rows:
        row["distance_km"] = round(row.pop("meters") / 1000, 2)
    return {
        "found": True,
        "origin": origin,
        "nearby": rows,
    }
