# API 契约

版本：Stage 4 最终版（2026-12-29）  
后端地址：`http://127.0.0.1:8001`  
离线 Swagger：<http://127.0.0.1:8001/docs>（静态资源在 `backend\static\swagger-ui`，不依赖外网 CDN）

## 1. 通用约定

- 非 SSE 接口统一返回：

```json
{"code": 200, "msg": "查询成功", "data": []}
```

- `code=200` 表示业务成功；`code=400` 表示参数/类别不合法；`code=403/404` 表示历史归属无权限/不存在；`code=500` 表示服务或数据库异常。这些业务错误仍返回 HTTP 200，前端以 JSON 的 `code` 字段判断；认证失败由 HTTP 401 表示。
- 世界遗产数据来自 UNESCO whc001 的 2026-12-29 快照。
- **JWT 认证（Stage 4 已接入）**：`/chat`、`/saveConversationResult`、`/chat/queryHistoryMenu`、`/chat/conversationLog`、`/chat/handleDelete` 需要 `Authorization: Bearer <token>`；`/chat` 为了兼容 `EventSource` 也可以把 token 放在 query `access_token` 中，其余受保护接口只认 header。当前用户由 token 的 `sub` 查 `users` 得到，**不信任客户端传的 username**。
- 未登录、token 损坏/过期返回 HTTP 401：`{"detail":"未登录或登录已过期"}`。读取/删除别人的 historyId 返回 JSON `code=403`，不存在返回 `code=404`。
- 公开接口：`/docs`、发送验证码/登录相关接口、`/heritage/*`（统计图谱数据不敏感，当前本机公开；前端仍会在有 token 时附带 Authorization）。

## 2. 聊天 SSE

### GET `/chat`

参数：

| 参数 | 必填 | 说明 |
|---|---|---|
| `question` | 是 | 用户问题 |
| `parent_id` | 否，默认 `0` | 上一轮返回的 `history_id`；0 表示新对话 |
| `access_token` | 否（但必须有 header token 或本参数） | 仅 `/chat` 兼容 EventSource 的 query token |

响应类型：`text/event-stream; charset=utf-8`，每个事件一行 `data: <JSON>`，最后是 `[DONE]`。处理顺序：

```text
data: {"content":"长城于 1987 年列入……"}
data: {"content":"……"}
data: {"history_id": 123}
data: {"content": "[DONE]"}
```

规则：

- 所有 `content` 都是字符串；前端收到 `history_id` 后保存，作为下一轮 `parent_id`。
- 回答完成后自动保存到 `stu_heritage.stu_history`，保存内容是完整回答文本（不含工具调用中间结果）。
- 如果模型/工具/网络出错，会尽量输出一段中文错误提示作为 `content`，仍按顺序发送 `history_id` 和 `[DONE]`。
- 前端当前用 GET + `EventSource`，在 query 带 `access_token`；后端优先认 `Authorization` header，没有 header 再读 query。query token 会进入访问日志，因此只用于本机演示，不上公网。
- `parent_id` 必须是当前用户自己的历史节点；把别人的节点当 `parent_id` 返回 HTTP 404。
- 多轮上下文只用于本次模型调用，不会删除数据库里的旧历史。

## 3. 历史记录

以下接口都需要 `Authorization: Bearer <token>`。

### POST `/saveConversationResult`

请求体：

```json
{
  "question": "长城是哪一年列入世界遗产的？",
  "answer": "……",
  "parent_id": 0
}
```

响应：

```json
{"code": 200, "msg": "保存成功", "data": 123}
```

`data` 是新保存的 `history_id`。`username` 字段可省略；即使请求体伪造了 `username`，后端也只按 token 当前用户保存。正常聊天已经自动保存，前端一般不需要调用此接口；保留用于兼容。

### GET `/chat/queryHistoryMenu`

只返回该用户的链头（`parent_id=0`），按 `history_id` 倒序：

```json
{
  "code": 200,
  "msg": "查询成功",
  "data": [
    {"title": "长城是哪一年列入世界遗产的？", "historyId": 123, "time": "2026-12-29 10:16:53", "active": false}
  ]
}
```

### GET `/chat/conversationLog?historyId=...`

传入链头或链中任意一条，返回整条对话链，按时间/`history_id` 升序：

```json
{
  "code": 200,
  "msg": "查询成功",
  "data": [
    {"role": "user", "content": "长城是哪一年列入世界遗产的？"},
    {"role": "assistant", "content": "长城于 1987 年……"}
  ],
  "lastHistoryId": 124
}
```

`lastHistoryId` 是链尾，前端继续追问时把它作为 `parent_id`。

### GET `/chat/handleDelete?historyId=...`

删除该节点所在的**整条对话链**，`data` 是删除条数：

```json
{"code": 200, "msg": "删除成功", "data": 2}
```

对 `/chat/conversationLog` 和 `/chat/handleDelete`：不是自己的记录返回 `{"code":403,"msg":"无权访问该历史记录","data":[]}`，记录不存在返回 `{"code":404,"msg":"历史记录不存在","data":[]}`；删除接口的 `data` 此时为 `null`。

## 4. 邮箱验证码（Stage 2 保留原接口，Stage 4 增加 JWT）

```text
POST /sendEmailCode        body: {"email":"..."}  发送验证码（通用发送）
GET  /sendEmail?email=...                         给已登记用户发送登录验证码
POST /verifyEmailCode      body: {"email":"...","code":"1234"}
POST /checkCode            body: {"email":"...","code":"1234"}
```

`/checkCode` 验证成功后返回：

```json
{
  "code": 200,
  "msg": "验证码正确",
  "data": {
    "access_token": "<JWT>",
    "token_type": "bearer",
    "user_id": 1,
    "username": "游客",
    "email": "demo@example.com"
  }
}
```

JWT payload 含 `sub`（user_id 字符串）、`username`、`iat`、`exp`；默认 120 分钟过期。验证码验证成功后立即从 Redis 删除，只能使用一次；不返回密码。

## 5. 世界遗产统计接口（确定性，不经过模型）

所有接口复用 `backend\ai\heritage_queries.py` 的参数化只读 Cypher。  
`country` 可传中文名（中国）、英文名（China）或 ISO 代码（CN）；`category` 可传 `Cultural/Natural/Mixed` 或 `文化遗产/自然遗产/文化与自然双重遗产`；年份均为“列入年份”。

### GET `/heritage/timeline`

查询参数（都可选）：

```text
country, category, start_year, end_year
```

响应 `data` 按年份升序，`value` 是**当年**列入数量，不是累计：

```json
{
  "code": 200,
  "msg": "查询成功",
  "data": [
    {"year": 1978, "value": 12},
    {"year": 1987, "value": 41}
  ]
}
```

核对值：无筛选时 47 个年份、总和 1273；2000 年为 61；`start_year=2000` 合计 646；中国自然遗产合计 15。

### GET `/heritage/categories`

可选参数：`country, start_year, end_year`。

```json
{
  "code": 200,
  "msg": "查询成功",
  "data": [
    {"code": "Cultural", "name_zh": "文化遗产", "value": 991},
    {"code": "Natural", "name_zh": "自然遗产", "value": 240},
    {"code": "Mixed", "name_zh": "文化与自然双重遗产", "value": 42}
  ]
}
```

中国：42 / 15 / 4。

### GET `/heritage/countries`

无参数，返回全部 173 个国家，按 `LOCATED_IN` 关系数量降序：

```json
{
  "code": 200,
  "msg": "查询成功",
  "data": [
    {"iso": "IT", "name_zh": "意大利", "name_en": "Italy", "value": 62},
    {"iso": "CN", "name_zh": "中国", "name_en": "China", "value": 61}
  ]
}
```

前五：意大利 62、中国 61、法国 56、德国 55、西班牙 50。  
**跨国遗产在每个国家各计一次，所以所有 `value` 相加为 1378，大于遗产总数 1273；这是统计口径，不是重复数据错误。**

### GET `/heritage/map`

可选参数：`country, category, start_year, end_year`。

```json
{
  "code": 200,
  "msg": "查询成功",
  "data": [
    {"id": "438", "name": "长城", "lat": 40.039229, "lng": 111.34474289, "year": 1987, "category": "Cultural"}
  ]
}
```

- 无筛选返回 1271 条；缺坐标的 id 1567、868 不返回。
- `lat` 是纬度，`lng` 是经度；坐标是 UNESCO MultiPoint 的平均代表点，不是遗址边界。
- `name` 使用 `display_name`（缺中文名时为英文名）。

### 错误示例

```json
{"code": 400, "msg": "不支持的遗产类别“不存在类别”；可用 Cultural(文化遗产)、Natural(自然遗产)、Mixed(文化与自然双重遗产)", "data": []}
```

```json
{"code": 400, "msg": "start_year 不能大于 end_year", "data": []}
```

```json
{"code": 500, "msg": "查询失败，请确认 Neo4j 服务已启动", "data": []}
```

## 6. Agent 只读工具（模型可见，前端不需要直接调用）

| 工具名 | 作用 | 关键参数 |
|---|---|---|
| `search_heritage_by_name` | 按中文名/英文名/别名/编号搜索 | `keyword`, `limit` |
| `filter_heritages` | 国家 + 类别 + 年份范围筛选 | `country`, `category`, `start_year`, `end_year`, `limit` |
| `heritage_timeline` | 按年统计当年数量 | 同上（无 limit） |
| `heritage_category_stats` | 类别分布 | `country`, `start_year`, `end_year` |
| `heritage_country_ranking` | 国家排行 | `category`, `start_year`, `end_year`, `limit` |
| `find_nearby_heritages` | 按代表点球面距离找附近遗产 | `name_or_id`, `limit` |

所有工具只读、参数化，不接受模型生成的 Cypher。模型拿不到写权限；`/chat` 的模型提示词要求工具无结果时明确说没查到。

## 7. 当前阶段已知限制

- 已接入最小 JWT（本机 HS256，无刷新 token、无角色 RBAC）；不用于公网/HTTPS 生产环境。
- 前端已完成世界遗产主题、ECharts 时间轴、类别环图、国家排行和世界地图，并在登录/历史/SSE 流程接入 token；详见 `frontend/API_USAGE.md`、`docs/03_前端与可视化说明.md`、`docs/04_认证整合测试说明.md`。
- 工具条数有上限并返回 `truncated/note`；问题过宽时应提示缩小范围。
- 数据为 2026-12-29 快照；`year_inscribed` 是列入年份，不是建造年份。
- 缺中文名 169 条、缺坐标 2 条、缺 ISO 1 条、缺入选标准 17 条，均如实保留。

## 8. 前端接入（Stage 4 最终）

前端位置：`frontend/`，开发地址 `http://localhost:8089`，路由：

```text
/            登录页 login.vue
/chat        聊天页 chat.vue（meta.Login=true）
/dashboard   看板 HeritageDashboard.vue（meta.Login=true）
```

统计接口统一封装在 `frontend/src/api/heritage.js`：

| 前端函数 | 后端接口 | 使用位置 |
|---|---|---|
| `fetchHeritageTimeline(params)` | `GET /heritage/timeline` | `HeritageTimeline.vue` |
| `fetchHeritageCategories(params)` | `GET /heritage/categories` | 时间轴类别下拉、`HeritageCategoryPie.vue` |
| `fetchHeritageCountries()` | `GET /heritage/countries` | 时间轴国家下拉、`HeritageCountryRanking.vue` |
| `fetchHeritageMap(params)` | `GET /heritage/map` | `HeritageMapScatter.vue` |

当前前端使用约定：

- 登录成功后 `login.vue` 通过 `utils/auth.js` 保存 `access_token`、`token_type`、`user_id`、`username`、`email` 到 `localStorage`；路由守卫检查 token 存在、未过期和用户名。
- 历史请求（菜单/还原/删除）在 `chat.vue` 中带 `Authorization: Bearer`；401 清除登录态并跳回登录页。
- `/chat` 仍使用 `EventSource`，把 `access_token` 放在 query；解析 `content` / `history_id` / `[DONE]` 的顺序和字段不变。
- 统计接口 `api/heritage.js` 在存在 token 时带 `Authorization`；后端 `/heritage/*` 当前公开，返回字段仍按第 5 节。
- 退出登录清除 token、username 等本地字段；看板退出同样清 token。
- 看板的时间轴国家/类别筛选只作用于 `/heritage/timeline`；类别环图、国家排行、世界地图当前展示全量。地图按类别分三个 scatter 系列，可点击图例显隐。
- 世界地图底图使用本地依赖 `world-atlas/countries-110m.json` + `topojson-client` 转换，不请求外网 CDN。
