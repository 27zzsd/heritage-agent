# 最终交接说明（Stage 4 完成）

日期：2026-12-29  
项目：世界遗产时空图谱智能体  
状态：**四个阶段全部完成，最终可运行版本**  
下一人：无；本文件用于最终提交、答辩和后续维护。

## 一、最终成果

```text
第1人 数据与 Neo4j 图谱     1273 条 UNESCO 数据；31/31 图谱校验
第2人 后端与智能体          FastAPI、6 个只读工具、SSE、10轮/8000字符上下文、4 个统计接口
第3人 前端与可视化          Vue3 世界遗产主题、ECharts 时间轴/类别/国家/地图
第4人 JWT、整合与测试       最小 JWT、接口保护、历史归属、独立 heritage 数据库、59/59 集成测试、20/20 问答、8/8 UI
```

最终测试（2026-12-29）：

```text
Stage 4 后端集成测试：59/59
真实问答：20/20（7 类）
Stage 1 图谱校验：31/31
最终前端真实浏览器 UI：8/8
前端 npm run build：成功（2287 modules，约 775ms）
```

Neo4j 当前：独立 `heritage` 数据库，只有世界遗产 5 个标签（Heritage/Country/Region/Category/Criterion），旧 `neo4j` 混合库和 `medical` 库保留不动；`backend\.env` 的 `NEO4J_DATABASE=heritage`。Neo4j Browser 查看时需选择 `heritage` 或执行 `:use heritage`。

## 二、当前启动与入口

当前机器（交付时）：

```text
Neo4j 7687、MySQL 3306、Redis 6379 已运行
后端 8001 已启动
前端 8089 已启动
```

重启命令：

```powershell
# 后端
cd D:\dsgongzuoqu\heritage_agent\backend
& 'E:\AI_path\shixi\.venv\Scripts\python.exe' -m uvicorn main:app --host 127.0.0.1 --port 8001

# 前端
cd D:\dsgongzuoqu\heritage_agent\frontend
npm install
npm run dev -- --host 127.0.0.1
```

浏览器：

```text
前端     http://localhost:8089
Swagger  http://localhost:8001/docs
```

启动顺序、常见问题详见 `docs\运行手册.md`。`backend\.env` 真实文件只在本机，**不在任何 zip**；包含 DASHSCOPE_API_KEY、MySQL/Neo4j 密码、SMTP 授权码、JWT SECRET_KEY。

## 三、认证与接口最终状态

- `/checkCode` 验证码成功后签发 JWT（HS256，120 分钟），返回 `access_token/token_type/user_id/username/email`。
- `get_current_user` 解码 token，按 `sub` 查 `users`，失败 HTTP 401。
- 保护：`GET /chat`、`POST /saveConversationResult`、`GET /chat/queryHistoryMenu`、`/chat/conversationLog`、`/chat/handleDelete`。
- `/chat` 为 EventSource 额外接受 query `access_token`；其余受保护接口只认 `Authorization: Bearer`。
- 历史越权：读/删他人 historyId -> JSON code=403；不存在 -> 404；把他人节点当 `parent_id` -> HTTP 404。
- `/heritage/*` 当前公开（本机图谱统计），前端有 token 时仍附带 Authorization。
- 前端 `utils/auth.js` 管理 token；路由守卫检查 token 过期；401 清登录态回 `/`；退出清全部认证字段。
- SSE 字段顺序保持：`{"content":"..."}`、`{"history_id":N}`、`{"content":"[DONE]"}`。

## 四、最终文件与文档

```text
README.md                         项目总览、架构、启动、测试、限制
API_CONTRACT.md                   最终接口契约（JWT/401/403/404/token携带）
docs/01_数据与图谱说明.md           第1人详细说明
docs/02_后端与智能体说明.md         第2人详细说明（Stage2 状态；顶部有 Stage4 最终说明）
docs/03_前端与可视化说明.md         第3人详细说明（Stage3 状态；顶部有 Stage4 最终说明）
docs/04_认证整合测试说明.md          第4人详细说明（JWT/整合/测试/答辩问答）
docs/TEST_REPORT.md                最终测试报告（20题+59项+31项+UI）
docs/DEMO_SCRIPT.md                5~8分钟演示脚本
docs/DEFENSE.md                    答辩提纲+10个问答
docs/运行手册.md                    仅本机启动与故障排查
docs/screenshots/                  最终截图和 UI 校验 JSON
frontend/API_USAGE.md              前端接口调用说明
```

## 五、最终测试证据

```text
backend/tests/stage4_test_report.json   （含 59 项 checks + 20 道问答完整回答 + 邮件回归）
docs/screenshots/stage4_ui_checks.json  （最终 UI 8/8）
data/verify_report.json                  （图谱 31/31）
docs/screenshots/stage4_dashboard.png
docs/screenshots/stage4_chat.png
docs/screenshots/stage4_login.png
```

测试清理状态：测试前后均 `users=1`、`stu_history=5`（5 条为用户手动体验产生，测试保留真实用户历史）；无临时用户/历史/Redis 验证码残留；旧 `stu_mysql` 未改。

## 六、已知限制（答辩要主动说）

- 只在本机演示；未做公网/HTTPS/跨机部署/刷新 token/角色 RBAC。
- `/chat` query token 会进入访问日志，适合本机，不适合生产。
- JWT 是最小实现，密钥只在本地 `.env`，无轮换。
- `/heritage/*` 当前公开；若要敏感数据可再加认证。
- 数据 2026-12-29 快照；`year_inscribed` 是列入年份，不是建造年份。
- 缺中文名 169、缺坐标 2（1567/868）、缺 ISO 1（148 无 LOCATED_IN）、缺标准 17、缺中文简介 172。
- 51 处跨国遗产导致国家关系统计 1378 > 遗产 1273。
- 旧医疗节点仍在旧 `neo4j`/`medical` 库；本项目后端只连独立 `heritage` 库，不会混入。若直接查看旧混合库，其 `Category` 55 个无 code 节点仍要按 `HAS_CATEGORY`/`code IS NOT NULL` 过滤。
- 时间轴筛选只影响时间轴；类别/国家/地图全量。
- 地图是 MultiPoint 平均代表点，不是边界；缺坐标不显示。
- 看板块约 1.24 MB，Vite 提示拆包，本机可接受。
- `backend/tests/stage2_smoke_test.py` 是 JWT 前历史测试，最终回归用 `stage4_final_test.py`。

## 七、最终交付与提交

```text
最终完整项目：D:\dsgongzuoqu\heritage_handoff4_20261229\handoffs\stage4_final_project.zip
最终完整项目副本：D:\dsgongzuoqu\heritage_handoff4_20261229\handoffs\最终完整项目.zip
个人提交包：D:\dsgongzuoqu\heritage_handoff4_20261229\submissions\04_auth_integration_submission.zip
```

四个包同时存在：

```text
submissions/01_data_kg_submission.zip
submissions/02_backend_agent_submission.zip
submissions/03_frontend_charts_submission.zip
submissions/04_auth_integration_submission.zip
```

答辩前建议：

1. 用 `docs\DEMO_SCRIPT.md` 排练一遍；
2. 每个人按 `docs\DEFENSE.md` 自查；
3. 现场只打开本机完整项目，不要展示/输出 `.env`、真实邮箱/验证码、API Key、QQ 授权码；
4. 当前 `stu_history=5` 是用户手动体验产生的真实历史，可在界面保留或删除；不要运行会清空全局历史的脚本；
5. 不要重复启动已占用的 8001/8089/7687 服务。
