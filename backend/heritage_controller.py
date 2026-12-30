"""世界遗产确定性统计接口（不经过大模型）。

统一响应：{"code": 200, "msg": "查询成功", "data": [...]}
所有统计都复用 ai.heritage_queries 中的参数化只读 Cypher。
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query

from ai.heritage_queries import (
    category_stats,
    country_ranking,
    get_heritage_detail,
    get_heritages_by_ids,
    map_points,
    search_by_name,
    timeline,
)


heritage_router = APIRouter(prefix="/heritage", tags=["世界遗产统计"])


def _run_query(function, *args, **kwargs) -> dict:
    try:
        data = function(*args, **kwargs)
        return {"code": 200, "msg": "查询成功", "data": data}
    except ValueError as exc:
        return {"code": 400, "msg": str(exc), "data": []}
    except Exception as exc:
        print(f"[heritage_api] {function.__name__} 查询失败：{type(exc).__name__}")
        return {
            "code": 500,
            "msg": "查询失败，请确认 Neo4j 服务已启动",
            "data": [],
        }


@heritage_router.get(
    "/timeline",
    summary="年度列入数量",
    description="按年统计当年列入的世界遗产数量（非累计）。可按国家、类别、年份范围过滤。",
)
def get_timeline(
    country: Optional[str] = None,
    category: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
):
    return _run_query(
        timeline,
        country=country,
        category=category,
        start_year=start_year,
        end_year=end_year,
    )


@heritage_router.get(
    "/categories",
    summary="遗产类别分布",
    description="返回文化遗产/自然遗产/双重遗产的数量，可按国家、年份范围过滤。",
)
def get_categories(
    country: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
):
    return _run_query(
        category_stats,
        country=country,
        start_year=start_year,
        end_year=end_year,
    )


@heritage_router.get(
    "/countries",
    summary="国家遗产数量排行",
    description="按 LOCATED_IN 关系统计各国遗产数量；跨国遗产会在每个国家各计一次。",
)
def get_countries():
    return _run_query(country_ranking, limit=500)


@heritage_router.get(
    "/map",
    summary="地图点数据",
    description="返回有经纬度的世界遗产；缺坐标的遗产不返回。可按国家、类别、年份范围过滤。",
)
def get_map(
    country: Optional[str] = None,
    category: Optional[str] = None,
    start_year: Optional[int] = None,
    end_year: Optional[int] = None,
):
    return _run_query(
        map_points,
        country=country,
        category=category,
        start_year=start_year,
        end_year=end_year,
    )


@heritage_router.get(
    "/search",
    summary="按名称/编号搜索遗产（只读）",
    description="供数据溯源页使用；支持中文名、英文名、别名和编号。",
)
def search_heritage(
    keyword: str = Query(..., min_length=1, max_length=100),
    limit: int = Query(20, ge=1, le=50),
):
    try:
        data = search_by_name(keyword, limit=limit)
        return {"code": 200, "msg": "查询成功", "data": data}
    except ValueError as exc:
        return {"code": 400, "msg": str(exc), "data": None}
    except Exception as exc:
        print(f"[heritage_api] search 查询失败：{type(exc).__name__}")
        return {"code": 500, "msg": "查询失败，请确认 Neo4j 服务已启动", "data": None}


@heritage_router.get(
    "/detail/{heritage_id}",
    summary="查看一处遗产的完整图谱数据链（只读）",
)
def heritage_detail(heritage_id: str):
    try:
        data = get_heritage_detail(heritage_id)
        if not data:
            return {"code": 404, "msg": "未找到该世界遗产", "data": None}
        return {"code": 200, "msg": "查询成功", "data": data}
    except Exception as exc:
        print(f"[heritage_api] detail 查询失败：{type(exc).__name__}")
        return {"code": 500, "msg": "查询失败，请确认 Neo4j 服务已启动", "data": None}


@heritage_router.get(
    "/batch",
    summary="按编号批量查询遗产（只读）",
    description="供回答末尾的遗产查询链接一次展示全部相关地点。",
)
def heritage_batch(
    ids: str = Query(..., min_length=1, max_length=8000),
):
    try:
        data = get_heritages_by_ids(ids.split(","))
        return {"code": 200, "msg": "查询成功", "data": data}
    except Exception as exc:
        print(f"[heritage_api] batch 查询失败：{type(exc).__name__}")
        return {"code": 500, "msg": "查询失败，请确认 Neo4j 服务已启动", "data": None}
