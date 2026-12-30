"""管理员对世界遗产图谱的增删改（只写当前连接的 Neo4j 数据库）。

- 删除为软删除：节点移入 DeletedHeritage 标签，进入回收站；
- 回收站支持恢复、彻底删除和清空；
- 写操作只作用于 Heritage 及其国家/地区/类别/标准关系；
- 不删除 Country/Region/Category/Criterion 共享节点，也不触碰旧医疗数据库。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ai.heritage_queries import (
    get_heritage_detail,
    normalize_category,
)
from ai.load_neo4j import get_neo4j_conn


CRITERIA_ORDER = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"]
CATEGORY_ZH = {
    "Cultural": "文化遗产",
    "Natural": "自然遗产",
    "Mixed": "文化与自然双重遗产",
}


class HeritageConflict(Exception):
    pass


class HeritageNotFound(Exception):
    pass


def _clean(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _unique(items: list[str]) -> list[str]:
    seen = set()
    result = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result


def _criteria_sort(codes: list[str]) -> list[str]:
    return sorted(
        codes,
        key=lambda code: CRITERIA_ORDER.index(code) if code in CRITERIA_ORDER else 99,
    )


def _now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_admin_meta() -> dict:
    graph = get_neo4j_conn()
    categories = graph.run(
        "MATCH (c:Category) WHERE c.code IS NOT NULL "
        "RETURN c.code AS code, c.name_zh AS name_zh ORDER BY c.code"
    ).data()
    regions = graph.run(
        "MATCH (r:Region) RETURN r.name AS name, r.name_zh AS name_zh ORDER BY r.name"
    ).data()
    criteria = _criteria_sort(
        [
            row["code"]
            for row in graph.run(
                "MATCH (k:Criterion) RETURN k.code AS code ORDER BY k.code"
            ).data()
        ]
    )
    countries = graph.run(
        "MATCH (c:Country) WHERE c.iso IS NOT NULL "
        "RETURN c.iso AS iso, c.name_zh AS name_zh, c.name_en AS name_en "
        "ORDER BY c.name_zh"
    ).data()
    return {
        "categories": categories,
        "regions": regions,
        "countries": countries,
        "criteria": [{"code": code} for code in criteria],
    }


def _prepare_payload(
    payload: dict,
    existing: dict | None = None,
    meta: dict | None = None,
) -> tuple[dict, dict]:
    """校验元数据并整理成 Heritage 属性 + 关系参数。"""
    meta = meta or get_admin_meta()
    category_map = {row["code"]: row for row in meta["categories"]}
    region_map = {row["name"]: row for row in meta["regions"]}
    country_map = {row["iso"]: row for row in meta["countries"]}
    criterion_set = {row["code"] for row in meta["criteria"]}

    name_zh = _clean(payload.get("name_zh")) or None
    name_en = _clean(payload.get("name_en")) or None
    if not name_zh and not name_en:
        raise ValueError("中文名和英文名至少填写一个")

    year_raw = payload.get("year_inscribed")
    if year_raw in (None, ""):
        year = None
    else:
        try:
            year = int(year_raw)
        except (TypeError, ValueError) as exc:
            raise ValueError("列入年份如果填写，必须是整数") from exc
        if not 1000 <= year <= 2100:
            raise ValueError("列入年份应在 1000–2100 之间")

    category = normalize_category(payload.get("category_code"))
    if category and category not in category_map:
        raise ValueError(f"类别不存在：{category}")

    region = _clean(payload.get("region")) or None
    if region and region not in region_map:
        raise ValueError(f"地区不存在：{region}")

    countries = _unique([_clean(item).upper() for item in (payload.get("countries") or [])])
    invalid_countries = [iso for iso in countries if iso not in country_map]
    if invalid_countries:
        raise ValueError(f"国家代码不存在：{', '.join(invalid_countries)}")

    criteria = _unique([_clean(item) for item in (payload.get("criteria_codes") or [])])
    criteria = _criteria_sort(criteria)
    invalid_criteria = [code for code in criteria if code not in criterion_set]
    if invalid_criteria:
        raise ValueError(f"入选标准不存在：{', '.join(invalid_criteria)}")

    lat = payload.get("lat")
    lng = payload.get("lng")
    lat = None if lat in (None, "") else float(lat)
    lng = None if lng in (None, "") else float(lng)
    if (lat is None) != (lng is None):
        raise ValueError("纬度和经度需要同时填写，或同时留空")
    if lat is not None and not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ValueError("经纬度超出范围：纬度 -90~90，经度 -180~180")

    area = payload.get("area_hectares")
    area = None if area in (None, "") else float(area)
    if area is not None and area < 0:
        raise ValueError("面积不能为负数")

    aliases = _unique(
        [_clean(item) for item in (payload.get("aliases") or []) if _clean(item)]
    )

    # 坐标不变时保留原 point_count；新建或改坐标时使用 1 个代表点
    point_count = 0
    if lat is not None and lng is not None:
        if (
            existing
            and existing.get("lat") is not None
            and existing.get("lng") is not None
            and abs(float(existing["lat"]) - lat) < 1e-9
            and abs(float(existing["lng"]) - lng) < 1e-9
        ):
            point_count = existing.get("point_count") or 1
        else:
            point_count = 1

    states_names = [
        country_map[iso].get("name_en") or iso for iso in countries
    ] if countries else []
    props = {
        "name_zh": name_zh,
        "name_en": name_en,
        "display_name": name_zh or name_en,
        "aliases": aliases,
        "year_inscribed": year,
        "category_code": category,
        "category_zh": (
            category_map[category].get("name_zh") or CATEGORY_ZH.get(category)
        ) if category else None,
        "region": region,
        "region_zh": region_map[region].get("name_zh") if region else None,
        "countries_text": ", ".join(states_names) if states_names else None,
        "states_names": states_names,
        "iso_codes": countries,
        "is_transnational": len(countries) > 1,
        "lat": lat,
        "lng": lng,
        "point_count": point_count,
        "criteria_txt": "".join(f"({code})" for code in criteria) or None,
        "danger": bool(payload.get("danger", False)),
        "area_hectares": area,
        "description_zh": _clean(payload.get("description_zh")) or None,
        "description_en": _clean(payload.get("description_en")) or None,
        "source_url": _clean(payload.get("source_url")) or None,
    }
    relations = {
        "countries": countries,
        "category": category,
        "region": region,
        "criteria": criteria,
    }
    return props, relations


def _replace_relations(tx, heritage_id: str, relations: dict) -> None:
    tx.run(
        """
        MATCH (h:Heritage {id: $id})-[r:HAS_CATEGORY|IN_REGION|LOCATED_IN|MEETS_CRITERION]->()
        DELETE r
        """,
        id=heritage_id,
    )
    if relations.get("category"):
        tx.run(
            """
            MATCH (h:Heritage {id: $id})
            MATCH (cat:Category {code: $category})
            MERGE (h)-[:HAS_CATEGORY]->(cat)
            """,
            id=heritage_id,
            category=relations["category"],
        )
    if relations.get("region"):
        tx.run(
            """
            MATCH (h:Heritage {id: $id})
            MATCH (region:Region {name: $region})
            MERGE (h)-[:IN_REGION]->(region)
            """,
            id=heritage_id,
            region=relations["region"],
        )
    for iso in relations["countries"]:
        tx.run(
            """
            MATCH (h:Heritage {id: $id})
            MATCH (c:Country {iso: $iso})
            MERGE (h)-[:LOCATED_IN]->(c)
            """,
            id=heritage_id,
            iso=iso,
        )
    for code in relations["criteria"]:
        tx.run(
            """
            MATCH (h:Heritage {id: $id})
            MATCH (k:Criterion {code: $code})
            MERGE (h)-[:MEETS_CRITERION]->(k)
            """,
            id=heritage_id,
            code=code,
        )


def next_heritage_id(graph=None) -> str:
    """本地新增且未提供编号时，生成一个可读的数字编号。"""
    graph = graph or get_neo4j_conn()
    rows = graph.run(
        """
        MATCH (h)
        WHERE (h:Heritage OR h:DeletedHeritage) AND h.id IS NOT NULL
        WITH toInteger(h.id) AS number
        WHERE number IS NOT NULL
        RETURN coalesce(max(number), 999000) + 1 AS next_id
        """
    ).data()
    return str(rows[0]["next_id"] if rows else 999001)


def create_heritage(payload: dict) -> dict:
    heritage_id = _clean(payload.get("id"))
    graph = get_neo4j_conn()
    if not heritage_id:
        heritage_id = next_heritage_id(graph)
    if graph.run(
        "MATCH (h:Heritage {id: $id}) RETURN h.id LIMIT 1", id=heritage_id
    ).data():
        raise HeritageConflict(f"遗产编号已存在：{heritage_id}")
    if graph.run(
        "MATCH (h:DeletedHeritage {id: $id}) RETURN h.id LIMIT 1", id=heritage_id
    ).data():
        raise HeritageConflict(f"遗产编号在回收站中：{heritage_id}，请先恢复或彻底删除")

    props, relations = _prepare_payload(payload, existing=None)
    props["id"] = heritage_id
    props["data_status"] = "local_added"
    tx = graph.begin()
    try:
        tx.run(
            """
            CREATE (h:Heritage {id: $id})
            SET h = $props
            SET h.geo_point = CASE
                WHEN $lat IS NULL OR $lng IS NULL THEN null
                ELSE point({latitude: $lat, longitude: $lng})
            END
            """,
            id=heritage_id,
            props=props,
            lat=props["lat"],
            lng=props["lng"],
        )
        _replace_relations(tx, heritage_id, relations)
        graph.commit(tx)
    except Exception:
        graph.rollback(tx)
        raise
    return get_heritage_detail(heritage_id)


def update_heritage(heritage_id: str, payload: dict) -> dict:
    heritage_id = _clean(heritage_id)
    existing = get_heritage_detail(heritage_id)
    if not existing:
        raise HeritageNotFound(f"世界遗产不存在：{heritage_id}")

    props, relations = _prepare_payload(payload, existing=existing)
    props["id"] = heritage_id
    props["data_status"] = (
        "local_added"
        if existing.get("data_status") == "local_added"
        else "local_modified"
    )
    graph = get_neo4j_conn()
    tx = graph.begin()
    try:
        tx.run(
            """
            MATCH (h:Heritage {id: $id})
            SET h = $props
            SET h.geo_point = CASE
                WHEN $lat IS NULL OR $lng IS NULL THEN null
                ELSE point({latitude: $lat, longitude: $lng})
            END
            """,
            id=heritage_id,
            props=props,
            lat=props["lat"],
            lng=props["lng"],
        )
        _replace_relations(tx, heritage_id, relations)
        graph.commit(tx)
    except Exception:
        graph.rollback(tx)
        raise
    return get_heritage_detail(heritage_id)


def delete_heritage(heritage_id: str) -> bool:
    heritage_id = _clean(heritage_id)
    existing = get_heritage_detail(heritage_id)
    if not existing:
        raise HeritageNotFound(f"世界遗产不存在：{heritage_id}")
    graph = get_neo4j_conn()
    if graph.run(
        "MATCH (h:DeletedHeritage {id: $id}) RETURN h.id LIMIT 1", id=heritage_id
    ).data():
        raise HeritageConflict(f"遗产编号已在回收站中：{heritage_id}")
    graph.run(
        """
        MATCH (h:Heritage {id: $id})
        SET h.deleted_at = $deleted_at
        SET h:DeletedHeritage
        REMOVE h:Heritage
        """,
        id=heritage_id,
        deleted_at=_now_text(),
    )
    return True


def list_trash() -> dict:
    """回收站列表：只返回 DeletedHeritage，不影响正式图谱查询。"""
    graph = get_neo4j_conn()
    rows = graph.run(
        """
        MATCH (h:DeletedHeritage)
        RETURN h.id AS id,
               coalesce(h.display_name, h.name_zh, h.name_en) AS display_name,
               h.year_inscribed AS year_inscribed,
               coalesce(h.category_zh, h.category_code) AS category_zh,
               h.countries_text AS countries_text,
               coalesce(h.deleted_at, '') AS deleted_at,
               coalesce(h.data_status, 'official') AS data_status
        ORDER BY h.deleted_at DESC, h.id
        """
    ).data()
    return {"total": len(rows), "items": rows}


def restore_heritage(heritage_id: str) -> dict:
    heritage_id = _clean(heritage_id)
    graph = get_neo4j_conn()
    if not graph.run(
        "MATCH (h:DeletedHeritage {id: $id}) RETURN h.id LIMIT 1", id=heritage_id
    ).data():
        raise HeritageNotFound(f"回收站中没有该遗产：{heritage_id}")
    if graph.run(
        "MATCH (h:Heritage {id: $id}) RETURN h.id LIMIT 1", id=heritage_id
    ).data():
        raise HeritageConflict(f"正式图谱中已存在同编号遗产，无法恢复：{heritage_id}")
    graph.run(
        """
        MATCH (h:DeletedHeritage {id: $id})
        SET h:Heritage
        REMOVE h:DeletedHeritage
        REMOVE h.deleted_at
        """,
        id=heritage_id,
    )
    return get_heritage_detail(heritage_id)


def purge_heritage(heritage_id: str) -> bool:
    heritage_id = _clean(heritage_id)
    graph = get_neo4j_conn()
    if not graph.run(
        "MATCH (h:DeletedHeritage {id: $id}) RETURN h.id LIMIT 1", id=heritage_id
    ).data():
        raise HeritageNotFound(f"回收站中没有该遗产：{heritage_id}")
    graph.run("MATCH (h:DeletedHeritage {id: $id}) DETACH DELETE h", id=heritage_id)
    return True


def empty_trash() -> int:
    graph = get_neo4j_conn()
    count_rows = graph.run(
        "MATCH (h:DeletedHeritage) RETURN count(h) AS n"
    ).data()
    count = count_rows[0]["n"] if count_rows else 0
    if count:
        graph.run("MATCH (h:DeletedHeritage) DETACH DELETE h")
    return count


def import_heritages(items: list[dict], dry_run: bool = False) -> dict:
    """批量新增：支持预校验(dry_run)和部分成功；失败项逐条返回原因。"""
    if not isinstance(items, list):
        raise ValueError("导入内容必须是 JSON 数组")
    if not items:
        raise ValueError("导入内容为空")
    if len(items) > 100:
        raise ValueError("一次最多导入 100 条")

    graph = get_neo4j_conn()
    meta = get_admin_meta()
    active_ids = {
        str(row["id"])
        for row in graph.run("MATCH (h:Heritage) RETURN h.id AS id").data()
    }
    trash_ids = {
        str(row["id"])
        for row in graph.run(
            "MATCH (h:DeletedHeritage) RETURN h.id AS id"
        ).data()
    }
    seen: set[str] = set()
    results: list[dict] = []
    valid_count = 0
    imported_count = 0
    failed_count = 0

    for row_number, item in enumerate(items, start=1):
        result = {
            "row": row_number,
            "id": None,
            "name": None,
            "status": "failed",
            "message": "",
        }
        if not isinstance(item, dict):
            result["message"] = "每条记录必须是 JSON 对象"
            failed_count += 1
            results.append(result)
            continue

        heritage_id = _clean(item.get("id"))
        result["id"] = heritage_id or None
        result["name"] = _clean(item.get("name_zh") or item.get("name_en")) or None

        if not heritage_id:
            result["message"] = "缺少遗产编号 id"
        elif heritage_id in seen:
            result["message"] = "文件内存在重复编号"
        elif heritage_id in active_ids:
            result["message"] = "编号已存在于正式图谱"
        elif heritage_id in trash_ids:
            result["message"] = "编号在回收站，请先恢复或彻底删除"
        else:
            try:
                _prepare_payload(item, existing=None, meta=meta)
            except (ValueError, TypeError) as exc:
                result["message"] = str(exc)
            else:
                seen.add(heritage_id)
                valid_count += 1
                if dry_run:
                    result["status"] = "valid"
                    result["message"] = "校验通过"
                else:
                    try:
                        create_heritage(item)
                    except Exception as exc:
                        result["message"] = f"写入失败：{type(exc).__name__}"
                    else:
                        active_ids.add(heritage_id)
                        imported_count += 1
                        result["status"] = "imported"
                        result["message"] = "已导入"

        if result["status"] == "failed":
            failed_count += 1
        results.append(result)

    return {
        "dry_run": dry_run,
        "total": len(items),
        "valid": valid_count,
        "imported": imported_count,
        "failed": failed_count,
        "results": results,
    }
