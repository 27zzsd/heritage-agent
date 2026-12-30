# 前端接口调用说明（Stage 4 最终）

前端代码位置：`frontend/`  
开发地址：`http://localhost:8089`（Vite）  
后端地址：`http://localhost:8001`  
统一接口契约：根目录 `API_CONTRACT.md`

## 1. 统计接口统一封装

新文件 `src/api/heritage.js` 负责所有图表取数：

```js
const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8001'
```

每个函数都会：

1. 拼接查询参数（空值不传）；
2. `fetch` 请求后端；
3. 解析 JSON；
4. 检查 `json.code === 200`，不是 200 或有网络错误时抛出中文错误，交给组件显示失败状态。

| 函数 | 实际请求 | 使用组件 |
|---|---|---|
| `fetchHeritageTimeline(params)` | `GET /heritage/timeline?country=&category=&start_year=&end_year=` | `HeritageTimeline.vue` |
| `fetchHeritageCategories(params)` | `GET /heritage/categories?country=&start_year=&end_year=` | `HeritageTimeline.vue`（类别选项）、`HeritageCategoryPie.vue` |
| `fetchHeritageCountries()` | `GET /heritage/countries` | `HeritageTimeline.vue`（国家选项）、`HeritageCountryRanking.vue` |
| `fetchHeritageMap(params)` | `GET /heritage/map?country=&category=&start_year=&end_year=` | `HeritageMapScatter.vue` |

如果以后后端地址或前缀变了，只改 `API_BASE`（或设置 `VITE_API_BASE` 环境变量）。

## 2. 页面到接口的对应关系

### 登录页 `/`

文件：`src/components/login.vue`

```text
获取验证码：GET  /sendEmail?email=...
登录：      POST /checkCode  body: {email, code}
成功：      saveAuth(data) 保存 access_token / token_type / user_id / username / email
跳转：      /chat（不再把 username 放 URL）
```

登录响应缺少 `access_token` 时会提示后端未升级，不会进入聊天页。登录态由 `src/utils/auth.js` 统一管理。

### 聊天页 `/chat`

文件：`src/components/chat.vue`

```text
提问：GET /chat?question=&parent_id=&access_token=<token>   （EventSource，SSE）
历史菜单：GET /chat/queryHistoryMenu                 header: Authorization: Bearer <token>
还原整条链：GET /chat/conversationLog?historyId=     header: Authorization: Bearer <token>
删除整条链：GET /chat/handleDelete?historyId=        header: Authorization: Bearer <token>
```

解析规则保持：

- `{"content":"文本块"}` → 拼接显示；
- `{"history_id":N}` → 保存为下一轮 `parent_id`；
- `{"content":"[DONE]"}` → 关闭连接；
- 新对话 `parent_id=0`，历史点击后 `lastHistoryId` 作为下一轮 `parent_id`。

`EventSource` 不能加自定义 header，因此 `/chat` 使用 query token；后端优先认 `Authorization`，没有 header 才读 query。历史接口只认 `Authorization: Bearer`。遇到 401 会清空本地登录态并跳回登录页；SSE 断开时也会用一次受保护请求检查是否 token 失效。

前端不再发送 username 作为身份依据；后端从 token 的 `sub` 查 `users` 表。请求体里若伪造 username 也会被忽略。

### 看板 `/dashboard`

文件：`src/components/HeritageDashboard.vue`

组装：

- `HeritageTimeline.vue` → `/heritage/timeline`
- `HeritageMapScatter.vue` → `/heritage/map`
- `HeritageCategoryPie.vue` → `/heritage/categories`
- `HeritageCountryRanking.vue` → `/heritage/countries`

时间轴的国家/类别下拉框来自 `/heritage/countries` 与 `/heritage/categories`。
切换筛选时只重新请求 `/heritage/timeline`；类别环图、国家排行、世界地图当前仍显示全量数据（全量口径在各自卡片注明）。
`src/api/heritage.js` 在存在 token 时会给 `/heritage` 请求附带 `Authorization`（这些统计接口当前公开，附带 token 不改变结果）。

## 3. 路由

```js
/            login.vue             不需要登录
/chat        chat.vue              meta.Login=true，需有效 token + username
/dashboard   HeritageDashboard.vue meta.Login=true，需有效 token + username
/hello       HelloWorld.vue        基线遗留演示路由，实际项目不使用
```

登录成功时写入 `access_token`、`token_type`、`user_id`、`username`、`email`；路由守卫检查 token 存在、未过期、username 非空。坏 token 会清空并回登录。退出登录清除全部认证字段。

`src/utils/auth.js` 提供：`saveAuth`、`clearAuth`、`getToken`、`getUsername`、`authHeaders`、`decodeJwtPayload`、`isTokenExpired`、`hasValidSession`。这只是本机演示的最小前端认证，不是生产安全方案。

## 4. 新增组件和依赖

```text
src/api/heritage.js
src/components/HeritageTimeline.vue
src/components/HeritageCategoryPie.vue
src/components/HeritageCountryRanking.vue
src/components/HeritageMapScatter.vue
src/components/HeritageDashboard.vue
```

新增 npm 依赖：

```text
echarts              图表库
world-atlas          本地世界 TopoJSON（Natural Earth，ISC）
topojson-client      TopoJSON → ECharts registerMap 需要的 GeoJSON
```

世界地图数据在 `node_modules/world-atlas/countries-110m.json`，随 npm 安装本地使用，不访问外网 CDN。

## 5. 与 `API_CONTRACT.md` 的一致性

当前实现全部遵循最终 API 契约：

- `/heritage/timeline`：`{year, value}`，`value` 为当年数量；
- `/heritage/categories`：`{code, name_zh, value}`；
- `/heritage/countries`：`{iso, name_zh, name_en, value}`；
- `/heritage/map`：`{id, name, lat, lng, year, category}`；
- 失败时 HTTP 200 但 JSON `code=400/500`，前端统一抛出 `msg` 并显示失败卡片。
- 未登录/坏 token/过期 token 为 HTTP 401；历史越权为 JSON `code=403`；不存在为 `code=404`。

前端没有让模型生成图表数据；Stage 4 只增加了 token 的保存、携带、401 处理和路由守卫，没有改图表字段。
