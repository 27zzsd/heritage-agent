from fastapi import APIRouter, Depends

from common.security import get_current_user
from chat.service import HistoryService

history_route = APIRouter()


@history_route.get(
    path="/queryHistoryMenu",
    summary="查询历史记录菜单",
)
def query_history_menu(current_user: dict = Depends(get_current_user)):
    return HistoryService.query_history_menu(current_user["username"])


@history_route.get(
    path="/conversationLog",
    summary="查询对话记录信息",
)
def conversation_log(historyId: int, current_user: dict = Depends(get_current_user)):
    return HistoryService.conversation_log(historyId, current_user["username"])


@history_route.get(
    path="/handleDelete",
    summary="删除对话信息",
)
def handle_delete(historyId: int, current_user: dict = Depends(get_current_user)):
    return HistoryService.handle_delete(historyId, current_user["username"])
