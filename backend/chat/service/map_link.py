"""根据一次回答实际调用的工具，生成看板地图的定位链接。

链接不使用模型输出，完全由工具参数和结果确定性生成：
- 搜索/附近查询：定位并高亮返回的遗产；
- 国家/类别/年份筛选：把筛选条件下的点带到地图；
- 某年当年或截至某年：带上年份口径，打开地图时保持一致。
"""

from __future__ import annotations

from urllib.parse import urlencode

from ai.heritage_queries import normalize_category
from ai.heritage_verification import collect_referenced_nodes


FOCUS_TOOLS = {"search_heritage_by_name", "find_nearby_heritages"}
FILTER_TOOLS = {
    "filter_heritages",
    "heritage_timeline",
    "heritage_category_stats",
    "heritage_country_ranking",
}
MAX_FOCUS_IDS = 80
MAX_SOURCE_IDS = 200


def _filter_args(args: dict) -> bool:
    return any(
        args.get(key) not in (None, "")
        for key in ("country", "category", "start_year", "end_year")
    )


def collect_answer_ids(tool_trace: list[dict]) -> list[str]:
    """提取一次回答工具结果中出现的全部遗产编号（按出现顺序）。"""
    found: dict[str, dict] = {}
    for call in tool_trace or []:
        if isinstance(call, dict):
            collect_referenced_nodes(call.get("result"), found)
    return list(found.keys())[:MAX_SOURCE_IDS]


def has_graph_evidence(tool_trace: list[dict]) -> bool:
    """回答是否引用了本地图谱的命中结果（具体节点或统计结果）。"""
    for call in tool_trace or []:
        if not isinstance(call, dict):
            continue
        result = call.get("result")
        if not isinstance(result, dict) or result.get("error"):
            continue
        items = result.get("items")
        if isinstance(items, list) and items:
            return True
        if result.get("found") is True:
            return True
        if isinstance(result.get("data"), list):
            return True
        if isinstance(result.get("total"), int) and result["total"] > 0:
            return True
    return False


def build_source_url(trace_id: str, tool_trace: list[dict]) -> str | None:
    """数据来源链接：优先按具体遗产编号进入遗产查询，统计回答退回溯源。"""
    ids = collect_answer_ids(tool_trace)
    if ids:
        return "/data?ids=" + ",".join(ids)
    if has_graph_evidence(tool_trace):
        return "/data?trace=" + trace_id
    return None


def build_map_link(trace_id: str, tool_trace: list[dict]) -> str | None:
    """返回 Markdown 链接；没有可定位的信息时返回 None。"""
    if not trace_id or not tool_trace:
        return None

    focus: dict[str, dict] = {}
    filter_args: dict | None = None

    for call in tool_trace:
        if not isinstance(call, dict):
            continue
        tool = call.get("tool")
        args = call.get("args") or {}
        result = call.get("result")

        if tool in FILTER_TOOLS and _filter_args(args):
            filter_args = args

        if tool in FOCUS_TOOLS:
            collect_referenced_nodes(result, focus)
        elif tool == "filter_heritages" and isinstance(result, dict):
            items = result.get("items") or []
            total = result.get("total")
            # 只有结果完整时，才把返回条目作为高亮集合；
            # 被截断的大结果只应用筛选条件，避免只高亮前 N 条造成误解。
            if (
                not result.get("error")
                and isinstance(items, list)
                and items
                and isinstance(total, int)
                and total == len(items)
            ):
                collect_referenced_nodes(result, focus)

    params: dict[str, str] = {}
    located = [
        key
        for key, value in focus.items()
        if value.get("lat") is not None and value.get("lng") is not None
    ]
    if located:
        params["focus"] = ",".join(located[:MAX_FOCUS_IDS])

    if filter_args:
        country = str(filter_args.get("country") or "").strip()
        if country:
            params["country"] = country
        category = filter_args.get("category")
        if category:
            try:
                params["category"] = normalize_category(category) or ""
            except ValueError:
                pass

        try:
            start = (
                int(filter_args.get("start_year"))
                if filter_args.get("start_year") not in (None, "")
                else None
            )
            end = (
                int(filter_args.get("end_year"))
                if filter_args.get("end_year") not in (None, "")
                else None
            )
        except (TypeError, ValueError):
            start = end = None

        if start is not None and end is not None and start == end:
            params["year"] = str(start)
            params["mode"] = "year"
        elif start is None and end is not None:
            params["year"] = str(end)
            params["mode"] = "cumulative"

    params = {key: value for key, value in params.items() if value not in (None, "")}
    if not any(key in params for key in ("focus", "country", "category", "year")):
        return None

    params["trace"] = trace_id
    return f"[在地图上查看](/dashboard?{urlencode(params)})"
