# 世界遗产时空图谱智能体

一个基于 **UNESCO 官方世界遗产名录**、**Neo4j 知识图谱**、**FastAPI + LangChain 智能体** 和 **Vue 3 + ECharts** 的课程设计项目。用户在浏览器中通过邮箱验证码登录，用自然语言查询世界遗产的列入年份、类别、国家和年度分布，同时可以在数据看板中查看时间轴、类别、国家排行和世界地图。

![最终看板](docs/screenshots/stage4_dashboard.png)

## 功能

- **真实数据**：UNESCO `whc001` 官方数据集，2026-12-29 快照共 1273 条，许可 CC BY-SA 4.0。
- **Neo4j 独立图谱库**：本项目使用独立数据库 `heritage`，只有 Heritage、Country、Region、Category、Criterion 五类节点和四种关系；5 个唯一约束；脚本可重复导入。旧 `neo4j` 混合库和 `medical` 库保持不动。
- **智能问答**：LangChain 绑定 6 个只读世界遗产工具，通义千问 `qwen4-max` 必须先查图谱再回答；不存在的遗产明确拒答。
- **多轮对话**：沿 `parent_id` 找回历史链，最近 10 轮、最多 8000 字符参与模型上下文；完整历史仍在 MySQL。
- **SSE 流式输出**：`/chat` 逐块输出文本，最后给 `history_id` 和 `[DONE]`。
- **JWT 登录**：邮箱验证码登录成功后签发 JWT，保护聊天、手动保存和历史接口；用户只能读取/删除自己的历史。
- **本地来源标注**：正常问答末尾统一显示“数据来源：本地世界遗产知识图谱（Neo4j，UNESCO whc001 2026-12-29 快照）”，不显示 UNESCO 外网链接；工具内部 `source_url` 只用于追溯。
- **数据看板**：ECharts 年度时间轴（当年柱状 + 累计折线，国家/类别筛选）、类别环图、国家 Top10、本地世界地图 1271 个经纬度散点。
- **本机演示**：后端 8001，前端 8089，不需要跨机部署、公网、HTTPS 或其它电脑装环境。

## 数据来源与许可

- 世界遗产数据集：UNESCO `whc001`  
  <https://data.unesco.org/explore/dataset/whc001/information/>
- 抓取 API：`https://data.unesco.org/api/explore/v2.1/catalog/datasets/whc001/records`
- 备用：<https://whc.unesco.org/en/list/xml/>
- 许可：**CC BY-SA 4.0**；文档和图表均注明 UNESCO 来源。
- 快照日期：2026-12-29。
- 注意：`date_inscribed` / `year_inscribed` 是**列入《世界遗产名录》的年份**，不是建造年代。
- 地图底图：Natural Earth 数据通过本地 npm 包 `world-atlas@2.0.2`（ISC）和 `topojson-client` 引入，不依赖外网 CDN。

## 技术栈

```text
数据：UNESCO API、httpx、Babel、Python 脚本
图数据库：Neo4j 2026.05 / Cypher 5（本机 bolt://127.0.0.1:7687）
关系数据库：MySQL 8（新库 stu_heritage）
缓存：Redis（邮箱验证码）
后端：FastAPI + Uvicorn + LangChain + python-jose + py2neo + pymysql
模型：通义千问 qwen4-max（DashScope OpenAI 兼容接口）
前端：Vue 3 + Vite + Element Plus + ECharts 6 + world-atlas + topojson-client
```

## 架构

```text
浏览器（Vue 3 + ECharts，8089）
   │  fetch / SSE / Bearer token
   ▼
FastAPI（8001）
   ├─ /sendEmail、/checkCode → Redis 验证码 + MySQL users → 签发 JWT
   ├─ /chat → 校验 JWT → 历史上下文裁剪 → LangChain 工具 → Neo4j → SSE
   ├─ /chat/*History → 校验 JWT + historyId 归属 → MySQL stu_history
   ├─ /saveConversationResult → 校验 JWT → 保存到当前用户历史
   └─ /heritage/* → 参数化只读 Cypher → Neo4j → 确定性统计 JSON
        │
        ├─ MySQL stu_heritage：users、stu_history（空表开始，只复制登录账号）
        ├─ Redis：email:code:<email>，60 秒一次性验证码
        └─ Neo4j：1273 条 UNESCO 世界遗产图谱
```

## 目录结构

```text
heritage_agent/
├─ README.md                         本文件
├─ API_CONTRACT.md                   最终接口契约
├─ PROJECT_STATE.md                  最终项目状态
├─ HANDOFF.md                        最终交接与提交说明
├─ backend/
│  ├─ main.py                        FastAPI 入口、路由、离线 Swagger
│  ├─ heritage_controller.py         /heritage 统计接口
│  ├─ common/security.py             JWT 签发/解码/get_current_user
│  ├─ ai/                            LLM、图谱查询层、Agent 工具、系统提示词
│  ├─ chat/                          用户、验证码、聊天、历史控制器/服务/DAO
│  ├─ sql/                           MySQL 建库建表脚本
│  ├─ tests/                         Stage 2 历史测试、Stage 4 最终测试与报告
│  ├─ static/swagger-ui/             离线 Swagger 资源
│  ├─ requirements.txt               后端依赖
│  ├─ .env.example                   环境变量模板（真实 .env 不进包）
│  └─ .env                           仅本机，含真实密钥，不提交/不打包
├─ frontend/
│  ├─ src/
│  │  ├─ api/heritage.js             统计接口 fetch 封装
│  │  ├─ utils/auth.js               token 保存/读取/过期/Authorization
│  │  ├─ components/login.vue        登录页
│  │  ├─ components/chat.vue         聊天、SSE、历史
│  │  ├─ components/Heritage*.vue    看板、时间轴、类别、国家、地图
│  │  ├─ router/index.js             路由与登录守卫
│  │  └─ style.css                   遗产主题
│  ├─ package.json / package-lock.json
│  ├─ API_USAGE.md                   前端接口调用说明
│  └─ vite.config.js                 开发端口 8089
├─ data/
│  ├─ raw/unesco_whc001_20261229.json   原始快照（约 20.6 MB）
│  ├─ heritage_clean.csv                清洗后 1273 行
│  ├─ clean_report.json / import_report.json / verify_report.json
├─ scripts/
│  ├─ fetch_unesco.py                下载 UNESCO 数据
│  ├─ clean_heritage.py              清洗
│  ├─ import_heritage.py             幂等导入 Neo4j
│  └─ verify_heritage.py             31 项校验
└─ docs/
   ├─ 00_总规划与验收.md / 01_共享契约.md / 数据源速查.md
   ├─ 01_数据与图谱说明.md
   ├─ 02_后端与智能体说明.md
   ├─ 03_前端与可视化说明.md
   ├─ 04_认证整合测试说明.md
   ├─ TEST_REPORT.md                  最终测试报告
   ├─ DEMO_SCRIPT.md                  5~8 分钟演示脚本
   ├─ DEFENSE.md                      答辩提纲与问答
   ├─ 运行手册.md                     仅本机启动手册
   ├─ heritage_schema.cypher          Neo4j 查询模板
   ├─ 个人说明文档模板.md
   └─ screenshots/                    登录/聊天/看板截图与 UI 校验 JSON
```

## 快速开始（仅本机）

> 当前这台机器通常已经启动 MySQL、Redis、Neo4j、后端 8001、前端 8089。先检查端口，避免重复启动。完整步骤和常见问题见 [docs/运行手册.md](docs/运行手册.md)。

### 1. 检查服务

需要：

```text
MySQL       localhost:3306
Redis       127.0.0.1:6379
Neo4j       bolt://127.0.0.1:7687，数据库 heritage（本项目独立库）
后端        http://127.0.0.1:8001
前端        http://127.0.0.1:8089
```

Neo4j 实例目录（本机当前）：
`C:\Users\a\.Neo4jDesktop2\Data\dbmss\dbms-79e01bc9-d15a-4c8e-b1e4-b78db1dabc69`。

本机已建好独立世界遗产库 `heritage`。如果以后需要重建，先运行：

```powershell
cd D:\dsgongzuoqu\heritage_agent
& 'E:\AI_path\shixi\.venv\Scripts\python.exe' scripts\init_heritage_neo4j.py
& 'E:\AI_path\shixi\.venv\Scripts\python.exe' scripts\import_heritage.py
```

看到数据库 `heritage` 已 `online` 后，确认 `backend\.env` 中 `NEO4J_DATABASE=heritage`。

### 2. 后端环境

```powershell
cd D:\dsgongzuoqu\heritage_agent
Copy-Item backend\.env.example backend\.env   # 已存在则跳过，不要覆盖真实配置
```

在 `backend\.env` 中填写本机配置（不提交、不打包）：

```dotenv
DASHSCOPE_API_KEY=...
DASHSCOPE_MODEL=qwen4-max
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
NEO4J_PASSWORD=...
NEO4J_DATABASE=heritage
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=...
MYSQL_DATABASE=stu_heritage
REDIS_HOST=127.0.0.1
REDIS_PORT=6379
REDIS_DB=0
SMTP_HOST=smtp.qq.com
SMTP_PORT=587
SENDER_EMAIL=...
SENDER_EMAIL_PASSWORD=...
SECRET_KEY=<随机长字符串>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=120
```

生成随机 `SECRET_KEY` 的示例（只写入本机 `.env`，不要输出）：

```powershell
& 'E:\AI_path\shixi\.venv\Scripts\python.exe' -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 3. 初始化 MySQL（幂等，可重复）

```powershell
cd D:\dsgongzuoqu\heritage_agent
& 'E:\AI_path\shixi\.venv\Scripts\python.exe' backend\sql\init_mysql.py
```

预期：`数据库 stu_heritage 初始化完成：新复制账号 1 个，当前 users=1，stu_history=0 行`。

### 4. 启动后端

```powershell
cd D:\dsgongzuoqu\heritage_agent\backend
& 'E:\AI_path\shixi\.venv\Scripts\python.exe' -m uvicorn main:app --host 127.0.0.1 --port 8001
```

打开 <http://localhost:8001/docs>，应看到“世界遗产时空图谱智能体”，并可用 Swagger 的 Authorize（Bearer）测试受保护接口。

### 5. 启动前端

```powershell
cd D:\dsgongzuoqu\heritage_agent\frontend
npm install
npm run dev -- --host 127.0.0.1
```

浏览器打开 <http://localhost:8089>。用已登记邮箱获取验证码登录。默认 `demo@example.com` 是脱敏占位，需改成自己的已登记邮箱。

### 6. 演示入口

```text
登录：      http://localhost:8089/
聊天：      http://localhost:8089/chat
数据看板：  http://localhost:8089/dashboard
Swagger：   http://localhost:8001/docs
```

## 常用问题示例

```text
长城是哪一年列入世界遗产的？属于什么类别？
中国有哪些自然遗产？
中国有哪些文化与自然双重遗产？
2000年以后每年有多少处世界遗产列入？
丝绸之路：长安—天山廊道路网涉及哪些国家？
离吴哥窟最近的三处世界遗产是什么？
先问长城，再问“它属于哪个国家？”
不存在遗产测试名称是哪一年列入的？
```

## 测试

```powershell
# 1. 图谱数据校验（31项）
cd D:\dsgongzuoqu\heritage_agent
& 'E:\AI_path\shixi\.venv\Scripts\python.exe' scripts\verify_heritage.py

# 2. 后端 JWT/越权/历史/真实问答/邮件回归（最终测试）
& 'E:\AI_path\shixi\.venv\Scripts\python.exe' backend\tests\stage4_final_test.py

# 3. 前端生产构建
cd frontend
npm run build
```

最终记录：

```text
图谱校验：31/31
Stage 4 后端集成测试：59/59
真实模型问答：20/20（7类）
最终前端 UI：8/8（JWT 登录/SSE/历史/看板/坏token回登录）
```

报告：

- [docs/TEST_REPORT.md](docs/TEST_REPORT.md)
- [backend/tests/stage4_test_report.json](backend/tests/stage4_test_report.json)
- [data/verify_report.json](data/verify_report.json)
- [docs/screenshots/stage4_ui_checks.json](docs/screenshots/stage4_ui_checks.json)

> `backend/tests/stage2_smoke_test.py` 是 JWT 接入前的历史测试，按当时的无 token 接口编写；最终回归请使用 `stage4_final_test.py`。

## 截图

- [最终看板](docs/screenshots/stage4_dashboard.png)
- [最终聊天页](docs/screenshots/stage4_chat.png)
- [最终登录页](docs/screenshots/stage4_login.png)
- [Stage 3 全量看板](docs/screenshots/stage3_dashboard.png)
- [Stage 3 类别筛选后看板](docs/screenshots/stage3_dashboard_filtered.png)

## 已知限制

- 仅本机演示；未做公网、HTTPS、CORS 生产配置、跨机部署、刷新 token、角色 RBAC。
- `EventSource` 不能加 `Authorization` 头，当前 `/chat` 把 token 放在 query，会进入访问日志；只适合本机课程演示。
- JWT 密钥在本地 `.env`；不提交、不打包、不输出。
- 工具结果有上限，宽泛问题会说“无法全部列出”，需要用户缩小范围。
- 数据为 2026-12-29 快照；`year_inscribed` 是列入年份，不是建造年份；缺中文名 169、缺坐标 2、缺 ISO 1、缺入选标准 17。
- 51 处跨国遗产在多个国家各计一次，因此国家关系数 1378 大于遗产 1273。
- 旧医疗数据留在 `neo4j` 混合库和 `medical` 库中未删除；本项目后端只连接独立的 `heritage` 库，该库只有世界遗产的 5 个标签，没有旧医疗节点。维护旧混合库时仍需注意旧 `Category` 没有 `code`，要用 `HAS_CATEGORY` 或 `code IS NOT NULL` 统计。
- 地图使用 MultiPoint 平均代表点，不是遗址边界；缺坐标的 2 条不显示在地图上。
- ECharts 看板打包块约 1.24 MB，Vite 有 chunk 大小优化提示，构建成功，本机可接受。

## 文档索引

1. [第 1 人：数据与图谱](docs/01_数据与图谱说明.md)
2. [第 2 人：后端与智能体](docs/02_后端与智能体说明.md)
3. [第 3 人：前端与可视化](docs/03_前端与可视化说明.md)
4. [第 4 人：认证整合测试](docs/04_认证整合测试说明.md)
5. [最终测试报告](docs/TEST_REPORT.md)
6. [运行手册](docs/运行手册.md)
7. [演示脚本](docs/DEMO_SCRIPT.md)
8. [答辩提纲](docs/DEFENSE.md)
9. [接口契约](API_CONTRACT.md)
10. [前端接口调用说明](frontend/API_USAGE.md)
11. [Neo4j Cypher 模板](docs/heritage_schema.cypher)
