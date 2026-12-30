"""问答数据链（溯源）接口：只读、公开，凭随机 trace_id 查看。"""

from __future__ import annotations

from fastapi import APIRouter

from chat.dao import TraceDao


trace_router = APIRouter(prefix="/trace", tags=["数据溯源"])


@trace_router.get(
    "/{trace_id}",
    summary="查看回答的数据链",
    description="返回问题、工具调用参数、图谱原始结果和最终回答。只读，不需要登录。",
)
def get_trace(trace_id: str):
    record = TraceDao.get_trace(trace_id)
    if not record:
        return {"code": 404, "msg": "溯源记录不存在", "data": None}
    return {"code": 200, "msg": "查询成功", "data": record}
