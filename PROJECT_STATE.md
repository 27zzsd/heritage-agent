# 项目状态

当前阶段：**Stage 4 已完成（JWT、整合、最终测试与答辩文档）——最终交付版**  
更新时间：2026-12-29  
项目：世界遗产时空图谱智能体（四人小组，本机运行）

## 运行环境与当前状态

```text
工作目录：D:\dsgongzuoqu\heritage_agent
Python：E:\AI_path\shixi\.venv\Scripts\python.exe
Node / npm：v26.9.0 / 11.19.1
Neo4j：bolt://127.0.0.1:7687，当前项目数据库 heritage（仅世界遗产 1273 条；旧 medical/neo4j 库不动）
MySQL：localhost:3306，库 stu_heritage（当前 users=1，stu_history=5；为用户手动体验产生的真实历史，测试不删除）
Redis：127.0.0.1:6379（无临时验证码残留）
后端：http://localhost:8001（当前已启动；离线 Swagger /docs）
前端：http://localhost:8089（当前已启动；Vite dev）
```

真实 `backend\.env` 只在本机，包含 DASHSCOPE_API_KEY、MySQL/Neo4j 密码、SMTP 授权码、`SECRET_KEY` 等；**不进任何 zip/文档/截图**。`backend\.env.example` 只有占位。

## 四个阶段总览

### Stage 1 数据与 Neo4j 图谱（第 1 人）

- UNESCO whc001 2026-12-29 快照 1273 条，原始 JSON、清洗 CSV、抓取/清洗/导入/校验脚本；
- Neo4j：Heritage 1273、Country 173、Region 5、带 code 的 Category 3、Criterion 9；关系 LOCATED_IN 1378、IN_REGION 1273、HAS_CATEGORY 1273、MEETS_CRITERION 2692；
- 5 个唯一约束；重复导入幂等；31/31 校验通过；旧医疗节点保留在旧库，最终已迁入独立 `heritage` 库；
- 文档：`docs/01_数据与图谱说明.md`、`docs/heritage_schema.cypher`。

### Stage 2 后端与智能体（第 2 人）

- MySQL 新库 `stu_heritage`，只读复制本机账号 1 个，不复制旧医疗历史；
- 6 个只读世界遗产 LangChain 工具 + 系统提示词；不让模型生成 Cypher；
- 上下文裁剪：最近 10 轮、最多 8000 字符；
- `/chat` SSE（`content`、`history_id`、`[DONE]`）、自动保存、多轮、历史菜单/还原/删除；
- 4 个统计接口 `/heritage/timeline`、`/heritage/categories`、`/heritage/countries`、`/heritage/map`；
- 历史测试 35/35 通过（JWT 接入前的历史记录，脚本保留作历史证据）；
- 文档：`docs/02_后端与智能体说明.md`、`API_CONTRACT.md`。

### Stage 3 前端与可视化（第 3 人）

- Vue 3 + Vite + Element Plus 世界遗产主题；登录页、聊天页、5 个快捷问题；
- 新增 `/dashboard`；ECharts 时间轴（国家/类别筛选、当年柱状 + 累计折线）、类别环图、国家 Top10、世界地图散点；
- 地图使用本地 `world-atlas` + `topojson-client`（1271 个有坐标点），不依赖 CDN；
- 加载/失败重试/空数据三种状态；响应式 resize、销毁 dispose；
- 前端构建成功；Stage 3 UI 检查 10/10；
- 文档：`docs/03_前端与可视化说明.md`、`frontend/API_USAGE.md`、`docs/screenshots/stage3_*`。

### Stage 4 认证、整合与测试（第 4 人，最终）

#### JWT 最小实现

- 本机生成随机长 `SECRET_KEY`，`ALGORITHM=HS256`，`ACCESS_TOKEN_EXPIRE_MINUTES=120`，只在 `backend\.env`；
- `backend\common\security.py`：`create_access_token`、`decode_token`、`get_current_user`、`get_current_user_allow_query`；
- `/checkCode` 验证码成功后按 `users.id` 签发 JWT，返回 `access_token/token_type/user_id/username/email`，不返回密码；
- 普通受保护接口只认 `Authorization: Bearer`；`/chat` 额外接受 query `access_token`（EventSource 兼容，本机妥协）；
- 保护 `/chat`、`/saveConversationResult`、`/chat/queryHistoryMenu`、`/chat/conversationLog`、`/chat/handleDelete`；
- 手动保存忽略请求体 username，按 token 当前用户保存；
- 历史读/删前校验 owner：不存在 404，非本人 403；DAO 按 username 过滤整条链；`parent_id` 接入也校验 owner；
- `/docs`、邮箱验证码接口、`/heritage/*` 公开（统计接口不敏感，本机可公开；前端有 token 时仍附 Authorization）。

#### Neo4j 独立数据库（最终整合）

- 本机 Neo4j Enterprise 实例现有 `heritage`、`medical`、`neo4j`、`system` 四个在线数据库；
- 新建独立 `heritage` 数据库，只导入 UNESCO 世界遗产数据；只有 `Heritage/Country/Region/Category/Criterion` 5 个标签，`Disease` 等医疗标签为 0；
- `backend\.env` 设置 `NEO4J_DATABASE=heritage`；`backend\ai\load_neo4j.py` 默认库也改为 `heritage`；
- 旧 `neo4j` 混合库（旧医疗+当时导入的世界遗产）和 `medical` 库保持不动，作为备份；没有删除旧数据；
- 独立库重新导入后：Heritage 1273、Country 173、Region 5、Category 3、Criterion 9；关系数量与原来一致；图谱校验 31/31；
- 新增 `scripts/init_heritage_neo4j.py`，可重复执行创建/检查 `heritage` 数据库（只建新库，不动旧库）；
- `scripts/import_heritage.py`、`scripts/verify_heritage.py` 的说明/校验已改为独立库口径：不再要求独立库里有旧医疗节点，而是校验“独立 heritage 库不含旧医疗节点”；
- Neo4j Browser 查看时需在数据库下拉选择 `heritage`（或执行 `:use heritage`）；不要默认看 `neo4j`，否则仍会看到旧的混合数据。

#### 前端 JWT 改造

- 新增 `frontend/src/utils/auth.js`：保存/清除 token、读取 header、解码 exp、判断登录态；
- 登录成功保存 `access_token/token_type/user_id/username/email`；缺 token 会提示；
- 路由守卫检查 token 非空、未过期、username 非空；坏 token 清空回登录；
- 历史请求带 `Authorization: Bearer`；401 清登录态并跳回 `/`；
- `/chat` 的 EventSource 在 query 带 `access_token`，SSE 字段顺序不变；
- 退出登录清除所有认证字段；看板退出同样清 token；
- `/heritage` 请求有 token 时附 Authorization（当前接口公开，附带不改变结果）。

#### 最终测试（全部通过）

测试时间：2026-12-29T11:20:07（后端，独立 heritage 库）/ 最终 UI 8/8

```text
Stage 4 后端最终集成：59/59 通过
真实模型问答（7类）：20/20 通过
Stage 1 图谱校验：31/31 通过
最终前端真实浏览器 UI：8/8 通过
前端生产构建：成功（2287 modules，约 775ms）
```

报告：

```text
backend/tests/stage4_test_report.json
docs/screenshots/stage4_ui_checks.json
data/verify_report.json
```

关键验证：

- 5 个受保护接口无 token 全部 401；
- 伪造 Bearer、伪造 query token、过期 token 均 401；
- A/B 两个临时用户：B 读/删 A 历史 403；B 用 A 的 parent_id 聊天 404；B 看不到 A 菜单；A 历史仍可读；
- A 用 token 多轮：长城 → 它属于哪个国家 → 中国；历史菜单/还原 4 条/`lastHistoryId`/级联删除 2 条；
- A 手动保存伪造 username=B，记录仍归 A；
- 真实邮箱 `/sendEmail` 发送成功、Redis 有码、`/checkCode` 返回 token；
- 20 道真实问答全部通过：长城 1987/文化遗产、中国自然 15、双重 4、文化 42、意大利 62、中国 61、2000 年及以后 646、2000 年 61、1987 年 41、2014 年 26、吴哥窟最近三处、类别 991/240/42、国家 Top3、防编造两题；
- 前端 UI：未登录守卫、验证码登录、JWT SSE 问答、历史还原、看板时间轴、地图 1271/四图渲染、坏 token 回登录；
- 问答来源显示：20/20 个回答末尾统一为“数据来源：本地世界遗产知识图谱（Neo4j，UNESCO whc001 2026-12-29 快照）”，没有任何 http/https 外网链接；工具内部 `source_url` 只用于追溯，不交给模型展示；
- 测试后数据库恢复测试前基线：`users=1`、`stu_history=5`（你的 5 条历史被保留），无 `stage3%`/`stage4%`/`演示用户` 残留；Redis 无 `email:code:stage3*/stage4*` 残留。

#### 最终文档

```text
README.md
API_CONTRACT.md
docs/运行手册.md
docs/TEST_REPORT.md
docs/DEMO_SCRIPT.md
docs/DEFENSE.md
docs/04_认证整合测试说明.md
docs/screenshots/stage4_*.png / stage4_ui_checks.json
```

## 最终数据口径（答辩要点）

- 世界遗产总数 1273（2026-12-29 快照）；
- 类别：文化 991 / 自然 240 / 双重 42；
- 地区：欧洲和北美 588 / 亚洲和太平洋 313 / 拉美和加勒比 155 / 非洲 115 / 阿拉伯地区 102；
- 国家 173；国家关系统计合计 1378（51 处跨国遗产在各国各计一次）；
- 国家 Top3：意大利 62、中国 61、法国 56；
- 年份 1978–2026，共 47 个不同年份；2000 年 61 是峰值；2000 年及以后 646；
- 缺中文名 169、缺坐标 2（1567/868）、缺 ISO 1（148，无 LOCATED_IN）、缺标准 17、缺中文简介 172；
- `year_inscribed` 是列入年份，不是建造年份；
- 坐标是 MultiPoint 平均代表点，不是边界；地图 1271 点。

## 已知限制与风险

- 只在本机运行；不做公网、HTTPS、生产 CORS、跨机部署、刷新 token、角色 RBAC。
- `/chat` query token 会进入访问日志，仅本机演示；生产应改 fetch SSE + header 或 HttpOnly Cookie。
- JWT 是最小 HS256 实现；密钥在本地 `.env`，无轮换；用户删除/改名会让旧 token 401。
- `/heritage/*` 当前公开；若敏感可统一加认证依赖。
- 数据是 2026-12-29 快照，名单会更新；缺失字段如实保留。
- 旧医疗 Neo4j 节点仍在旧 `neo4j`/`medical` 库，本项目后端只连 `heritage`；如果直接打开旧混合库，旧 `Category` 无 `code`，仍需用 `HAS_CATEGORY`/`code IS NOT NULL` 统计。
- 工具返回有上限，宽泛问题需缩小范围。
- 时间轴筛选只影响时间轴；类别/国家/地图为全量。
- 地图底图 110m 较粗，无点击详情；缺坐标不显示。
- 看板构建块约 1.24 MB，Vite 提示可拆包，本机可接受。
- `backend/tests/stage2_smoke_test.py` 是 JWT 前历史测试，不适用于最终接口；最终回归用 `stage4_final_test.py`。
- 数据库当前 `stu_history=5`，均为用户手动体验产生的真实历史；测试清理只删除临时测试账号/历史，不会删除真实用户历史；答辩前可在界面按需删除。

## 最终交付物

```text
最终完整项目：D:\dsgongzuoqu\heritage_handoff4_20261229\handoffs\stage4_final_project.zip
最终完整项目副本：D:\dsgongzuoqu\heritage_handoff4_20261229\handoffs\最终完整项目.zip
个人提交包：D:\dsgongzuoqu\heritage_handoff4_20261229\submissions\04_auth_integration_submission.zip
项目根：D:\dsgongzuoqu\heritage_agent
```
