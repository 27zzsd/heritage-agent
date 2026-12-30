"""回答引用的遗产节点核验（确定性检查，不调用大模型）。

只回答两件事：
1. 回答中工具结果涉及的遗产节点，在当前图谱里是否有效；
2. 这些节点的来源状态：UNESCO 原始快照、管理员修改过、本地新增或来源未标记。

不判断模型对年份、类别、国家的文字表述是否与图谱逐句一致。
"""

from __future__ import annotations

import csv
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from ai.load_neo4j import get_neo4j_conn


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CSV_FILE = PROJECT_ROOT / "data" / "heritage_clean.csv"

SOURCE_ZH = {
    "official": "UNESCO 原始数据",
    "modified": "管理员已修改",
    "local_added": "本地新增数据",
    "unknown": "来源未标记",
}
CURRENT_ZH = {
    "active": "当前有效",
    "trash": "已移入回收站",
    "missing": "当前不存在",
}


@lru_cache(maxsize=1)
def official_ids() -> frozenset[str]:
    """读取原始 CSV 的遗产编号，用于区分 UNESCO 原始数据与本地新增数据。"""
    if not CSV_FILE.exists():
        return frozenset()
    with CSV_FILE.open(encoding="utf-8-sig", newline="") as handle:
        return frozenset(
            str(row.get("id_no", "")).strip()
            for row in csv.DictReader(handle)
            if str(row.get("id_no", "")).strip()
        )


def collect_referenced_nodes(value: Any, found: dict[str, dict]) -> None:
    """从工具返回中提取遗产节点；与页面端的识别规则保持同一口径。"""
    if value is None:
        return
    if isinstance(value, list):
        for item in value:
            collect_referenced_nodes(item, found)
        return
    if not isinstance(value, dict):
        return

    heritage_id = value.get("id")
    display_name = value.get("display_name") or value.get("name_zh") or value.get("name_en")
    has_node_marker = any(
        key in value
        for key in ("year_inscribed", "year", "lat", "lng", "category", "category_zh")
    )
    if heritage_id is not None and display_name and has_node_marker:
        key = str(heritage_id).strip()
        if key and key not in found:
            found[key] = {
                "id": key,
                "recorded_name": str(display_name).strip(),
                "lat": value.get("lat"),
                "lng": value.get("lng"),
            }
    for item in value.values():
        collect_referenced_nodes(item, found)


def _classify_source(data_status: Any, heritage_id: str) -> str:
    if data_status == "local_added":
        return "local_added"
    if data_status == "local_modified":
        return "modified"
    if heritage_id in official_ids():
        return "official"
    return "unknown"


def _lookup_current(ids: list[str]) -> dict[str, dict]:
    if not ids:
        return {}
    graph = get_neo4j_conn()
    rows = graph.run(
        """
        UNWIND $ids AS id
        OPTIONAL MATCH (h:Heritage {id: id})
        OPTIONAL MATCH (t:DeletedHeritage {id: id})
        RETURN id,
               h IS NOT NULL AS active,
               t IS NOT NULL AS trashed,
               coalesce(h.data_status, t.data_status) AS data_status
        """,
        ids=ids,
    ).data()
    return {str(row["id"]): row for row in rows}


def _empty_verification(title: str, summary: str, tool_call_count: int) -> dict:
    return {
        "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "level": "empty",
        "title": title,
        "summary": summary,
        "tool_call_count": tool_call_count,
        "node_count": 0,
        "active_count": 0,
        "trashed_count": 0,
        "missing_count": 0,
        "official_count": 0,
        "modified_count": 0,
        "local_added_count": 0,
        "unknown_count": 0,
        "items": [],
        "note": "仅核验本次工具返回的遗产节点，不代表对回答每句表述的语义判断。",
    }


def build_trace_verification(record: dict) -> dict:
    """给定 stu_trace 记录，返回回答引用节点的核验摘要。"""
    tool_calls = record.get("tool_calls") or []
    tool_call_count = len(tool_calls)
    if not tool_call_count:
        return _empty_verification(
            "未调用图谱工具",
            "本次回答没有调用图谱工具，没有可核验的遗产节点。",
            tool_call_count,
        )

    found: dict[str, dict] = {}
    for call in tool_calls:
        if isinstance(call, dict):
            collect_referenced_nodes(call.get("result"), found)
    if not found:
        return _empty_verification(
            "未返回具体遗产",
            f"本次调用了 {tool_call_count} 次图谱工具，但没有返回可核验的遗产节点（可能为统计查询）。",
            tool_call_count,
        )

    try:
        current = _lookup_current(list(found.keys()))
    except Exception as exc:
        result = _empty_verification(
            "暂时无法核验",
            "图谱查询失败，未能确认引用节点的当前状态。",
            tool_call_count,
        )
        result.update(
            {
                "level": "error",
                "node_count": len(found),
                "items": [
                    {
                        "id": item["id"],
                        "display_name": item["recorded_name"],
                        "current_status": "unknown",
                        "current_status_zh": "无法确认",
                        "data_status": "unknown",
                        "data_status_zh": SOURCE_ZH["unknown"],
                    }
                    for item in found.values()
                ],
            }
        )
        print(f"[verification] 查询失败：{type(exc).__name__}")
        return result

    items: list[dict] = []
    counts = {
        "active": 0,
        "trash": 0,
        "missing": 0,
        "official": 0,
        "modified": 0,
        "local_added": 0,
        "unknown": 0,
    }
    for heritage_id, recorded in found.items():
        row = current.get(heritage_id, {})
        if row.get("active"):
            current_status = "active"
        elif row.get("trashed"):
            current_status = "trash"
        else:
            current_status = "missing"
        source_status = _classify_source(row.get("data_status"), heritage_id)
        counts[current_status] += 1
        counts[source_status] += 1
        items.append(
            {
                "id": heritage_id,
                "display_name": recorded["recorded_name"],
                "current_status": current_status,
                "current_status_zh": CURRENT_ZH[current_status],
                "data_status": source_status,
                "data_status_zh": SOURCE_ZH[source_status],
            }
        )

    node_count = len(items)
    issues: list[str] = []
    if counts["trash"]:
        issues.append(f"{counts['trash']} 个已移入回收站")
    if counts["missing"]:
        issues.append(f"{counts['missing']} 个当前不存在")
    if counts["modified"]:
        issues.append(f"{counts['modified']} 个被管理员修改过")
    if counts["local_added"]:
        issues.append(f"{counts['local_added']} 个为本地新增数据")
    if counts["unknown"]:
        issues.append(f"{counts['unknown']} 个来源未标记")

    if issues:
        level = "warning"
        title = "引用数据需留意"
        summary = f"引用的 {node_count} 个遗产节点中：" + "；".join(issues) + "。"
    else:
        level = "ok"
        title = "引用数据核验通过"
        summary = f"引用的 {node_count} 个遗产节点当前均有效，且均为 UNESCO 原始数据。"

    return {
        "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "level": level,
        "title": title,
        "summary": summary,
        "tool_call_count": tool_call_count,
        "node_count": node_count,
        "active_count": counts["active"],
        "trashed_count": counts["trash"],
        "missing_count": counts["missing"],
        "official_count": counts["official"],
        "modified_count": counts["modified"],
        "local_added_count": counts["local_added"],
        "unknown_count": counts["unknown"],
        "items": items,
        "note": "仅核验本次工具返回的遗产节点是否存在及其来源状态，不判断回答每句表述是否准确。",
    }
