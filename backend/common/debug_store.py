"""进程内调试日志。

记录聊天请求、后端发给大模型的请求/响应、工具调用参数/结果，供 /debug
页面轮询查看。日志只保存在当前后端进程的内存里，重启后自动清空。
"""

from __future__ import annotations

import threading
import time
from collections import deque
from datetime import datetime


MAX_EVENTS = 400
MAX_STRING = 12000
MAX_ITEMS = 80

_lock = threading.Lock()
_events: deque[dict] = deque(maxlen=MAX_EVENTS)
_next_id = 0


def _clean(value, depth: int = 0):
    """把任意对象变成可 JSON 序列化、体积受控的结构。"""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        if len(value) > MAX_STRING:
            return value[:MAX_STRING] + f"\n…（已截断，原长 {len(value)} 字符）"
        return value
    if isinstance(value, dict):
        if depth >= 8:
            return str(value)[:500]
        return {str(k): _clean(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        if depth >= 8:
            return str(value)[:500]
        items = [_clean(item, depth + 1) for item in list(value)[:MAX_ITEMS]]
        if len(value) > MAX_ITEMS:
            items.append(f"…（共 {len(value)} 项，已截断）")
        return items
    return _clean(str(value), depth + 1)


def _now() -> str:
    return datetime.now().strftime("%H:%M:%S.%f")[:-3]


def add_event(
    *,
    kind: str,
    title: str,
    trace_id: str | None = None,
    status: str = "running",
    status_code: int | None = None,
    duration_ms: int | None = None,
    request=None,
    response=None,
    error: str | None = None,
    extra: dict | None = None,
) -> dict:
    """新增一条日志，返回事件副本（含 id）。"""
    global _next_id
    with _lock:
        _next_id += 1
        event = {
            "id": _next_id,
            "ts": _now(),
            "timestamp": time.time(),
            "trace_id": trace_id or "",
            "kind": kind,
            "title": title,
            "status": status,
            "status_code": status_code,
            "duration_ms": duration_ms,
            "request": _clean(request),
            "response": _clean(response),
            "error": error,
        }
        if extra:
            event.update(_clean(extra))
        _events.append(event)
        return dict(event)


def update_event(event_id: int, **fields) -> bool:
    """按 id 更新事件的字段（响应、状态、耗时、错误等）。"""
    with _lock:
        for event in _events:
            if event["id"] == event_id:
                for key, value in fields.items():
                    if key in {"request", "extra"}:
                        continue
                    if key in {"response", "error"}:
                        event[key] = _clean(value)
                    else:
                        event[key] = value
                return True
    return False


def interrupt_trace(trace_id: str, reason: str = "客户端已断开或流式生成未完成") -> int:
    """把某次聊天中仍在 running 的事件标记为失败（连接被中断时用）。"""
    if not trace_id:
        return 0
    changed = 0
    now = time.time()
    with _lock:
        for event in _events:
            if event.get("trace_id") != trace_id or event.get("status") != "running":
                continue
            event["status"] = "error"
            event["error"] = event.get("error") or reason
            if event.get("duration_ms") is None:
                event["duration_ms"] = int((now - event.get("timestamp", now)) * 1000)
            changed += 1
    return changed


def list_events(after_id: int = 0, limit: int = 200) -> list[dict]:
    with _lock:
        events = [dict(event) for event in _events if event["id"] > after_id]
    if limit > 0:
        events = events[-limit:]
    return events


def clear_events() -> int:
    with _lock:
        count = len(_events)
        _events.clear()
    return count


def total_events() -> int:
    with _lock:
        return len(_events)
