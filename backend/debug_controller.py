"""调试日志接口：供前端 /debug 页面读取和清空日志。"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Query

from common.debug_store import MAX_EVENTS, clear_events, list_events, total_events


debug_router = APIRouter(prefix="/debug", tags=["调试日志"])


@debug_router.get("/logs", summary="读取最近的后端调用日志")
def get_debug_logs(
    limit: int = Query(160, ge=1, le=MAX_EVENTS, description="最多返回多少条事件"),
    after_id: int = Query(0, ge=0, description="只返回 id 大于该值的事件"),
):
    events = list_events(after_id=after_id, limit=limit)
    return {
        "code": 200,
        "msg": "ok",
        "data": {
            "events": events,
            "count": len(events),
            "total": total_events(),
            "max_events": MAX_EVENTS,
            "server_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        },
    }


@debug_router.delete("/logs", summary="清空调试日志")
def delete_debug_logs():
    removed = clear_events()
    return {"code": 200, "msg": f"已清空 {removed} 条日志", "data": {"removed": removed}}
