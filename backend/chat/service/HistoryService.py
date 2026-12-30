from chat.dao import HistoryDao


def _ownership_error(historyId, username):
    """返回 None 表示有权限；否则返回 404/403 响应。"""
    owner = HistoryDao.get_history_owner(historyId)
    if owner is None:
        return {"code": 404, "msg": "历史记录不存在", "data": []}
    if owner != username:
        return {"code": 403, "msg": "无权访问该历史记录", "data": []}
    return None


def query_history_menu(username):
    results = HistoryDao.query_history_menu(username)
    data_list = []

    for item in results:
        ct = item.get("create_time")
        data_list.append({
            "title": item.get("question") or "未命名对话",
            "historyId": item.get("history_id"),
            "time": ct.strftime("%Y-%m-%d %H:%M:%S") if ct else "",
            "active": False,
        })

    return {
        "code": 200,
        "msg": "查询成功",
        "data": data_list,
    }


def conversation_log(historyId, username):
    denied = _ownership_error(historyId, username)
    if denied:
        return denied

    results = HistoryDao.conversation_log(historyId, username)
    data_list = []
    last_id = int(historyId)

    for item in results:
        if item.get("question"):
            data_list.append({"role": "user", "content": item["question"]})
        if item.get("answer"):
            data_list.append({"role": "assistant", "content": item["answer"]})
        last_id = item.get("history_id", last_id)

    return {
        "code": 200,
        "msg": "查询成功",
        "data": data_list,
        "lastHistoryId": last_id,   # 链尾 ID，前端继续对话用
    }


def handle_delete(historyId, username):
    denied = _ownership_error(historyId, username)
    if denied:
        denied["data"] = None
        return denied

    result = HistoryDao.handle_delete(historyId, username)
    if result and result > 0:
        return {"code": 200, "msg": "删除成功", "data": result}
    return {"code": 500, "msg": "删除失败", "data": None}


if __name__ == "__main__":
    print(query_history_menu("游客"))
