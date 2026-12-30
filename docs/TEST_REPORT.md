# 最终测试报告

测试日期：2026-12-29（最近一次 11:20:07）  
测试环境：本机 Windows；MySQL 3306、Redis 6379、Neo4j 7687（独立数据库 heritage）、后端 8001、前端 8089  
运行方式：本机；不做跨机部署。  
测试脚本：`backend\tests\stage4_final_test.py`  
完整机器报告：`backend\tests\stage4_test_report.json`（含每道问答完整回答原文）

## 1. 总览

| 测试 | 通过/总数 | 证据 |
|---|---:|---|
| Stage 4 后端 JWT/越权/历史/真实问答/邮件集成测试 | **59 / 59** | `backend/tests/stage4_test_report.json` |
| 真实模型问答 | **20 / 20** | 同上 `questions` 数组 |
| 前端生产构建 | 成功 | `npm run build`：2287 modules，约 775ms |
| 最终前端真实浏览器 UI 回归 | **8 / 8** | `docs/screenshots/stage4_ui_checks.json` |
| Stage 1 图谱独立校验 | **31 / 31** | `data/verify_report.json` |
| 失败项 | 0 | — |

说明：

- JWT 集成测试用临时用户 `stage4_a_<时间戳>`、`stage4_b_<时间戳>`，临时用户和临时历史已清理；测试前后 MySQL 均为 `users=1`、`stu_history=5`（5 条为用户手动体验产生的真实历史，测试不会删除）。
- 后端测试的过程中真实调用了一次 `/sendEmail` 给已登记账号，并从 Redis 读取验证码走 `/checkCode`；**报告不记录邮箱地址和验证码**。
- 最终前端 UI 测试用临时账号 `演示用户` 和临时 Redis 验证码走真实登录页 `/checkCode`，结束后清理。
- `backend/tests/stage2_smoke_test.py` 是 JWT 接入前的历史测试（当时用 username），最终回归以 `stage4_final_test.py` 为准。
- Neo4j 使用独立 `heritage` 库，只有世界遗产 5 个标签；旧 `neo4j` 混合库和 `medical` 库保持不动。图谱校验 31/31，独立库内旧医疗标签为 0。

## 2. JWT 与接口安全

### 2.1 已通过的关键检查

| 检查 | 结果 |
|---|---|
| `/checkCode` 验证码成功返回 `access_token`、`token_type=bearer`、`user_id`、`username`、`email`，不含密码 | 通过 |
| JWT payload 含 `sub`（user_id 字符串）、`username`、`iat`、`exp`，`exp > iat` | 通过 |
| 验证码一次性使用，旧验证码再次使用返回 code=400 | 通过 |
| 无 token `GET /chat` | 401 |
| 无 token `GET /chat/queryHistoryMenu` | 401 |
| 无 token `GET /chat/conversationLog` | 401 |
| 无 token `GET /chat/handleDelete` | 401 |
| 无 token `POST /saveConversationResult` | 401 |
| 伪造 Bearer token 访问历史菜单 | 401 |
| 伪造 query `access_token` 访问 `/chat` | 401 |
| 已过期 token 访问历史菜单 | 401 |
| A 用 query token 聊天成功并保存历史 | 通过 |
| A 多轮 `parent_id`（自己的历史）问“它属于哪个国家？”答中国 | 通过 |
| A 历史菜单出现链头；`conversationLog` 还原 2 轮 4 条消息；`lastHistoryId` 为链尾 | 通过 |
| B 用自己 token 读 A 的 historyId | 403（驳回） |
| B 用自己 token 删 A 的 historyId | 403（驳回） |
| B 把 A 的 historyId 作为 `parent_id` 聊天 | HTTP 404（驳回） |
| B 查看历史菜单时看不到 A 的历史 | 通过 |
| B 越权操作后 A 的历史仍可读 | 通过 |
| A 带 token 手动保存时请求体伪造 `username=B`，实际记录仍归 A | 通过 |
| A 删除自己的根历史，级联删除 2 条 | 通过 |
| 删除后 A 菜单为空 | 通过 |
| 离线 `/docs` 可访问 | 200 |
| `/heritage/categories` 无需 token 可访问（当前统计接口公开） | 200 |
| 真实邮箱 `/sendEmail` 发送成功、Redis 有码、`/checkCode` 返回 token | 通过 |
| 临时用户/临时历史清理，最终恢复测试前基线 `users=1`、`stu_history=5` | 通过 |

### 2.2 认证配置

- 算法：HS256（`backend/.env` 的 `ALGORITHM`）。
- 过期：120 分钟（`ACCESS_TOKEN_EXPIRE_MINUTES`）。
- 密钥：本机随机长 `SECRET_KEY`，只在 `backend/.env`，不进 zip。
- `get_current_user` 解码后按 `sub` 查 `users`；用户被删除或用户名变化时 token 失效。
- 普通受保护接口只认 `Authorization: Bearer <token>`；`/chat` 额外接受 query `access_token`（EventSource 限制，仅本机演示）。

## 3. 真实问答测试（20 题，7 类）

期望值来自 `data/heritage_clean.csv`、Stage 1 Cypher 校验和 `/heritage` 确定性接口；不是反推模型回答。下表“实际”为回答节选，完整回答在 JSON 报告中。

| # | 类别 | 问题 | 期望 | 实际（节选） | 结果 |
|---:|---|---|---|---|---|
| 1 | 名称 | 长城是哪一年列入世界遗产的？属于什么类别？ | 1987；文化遗产 | 1987 年列入，文化遗产（Cultural），位于中国 | 通过 |
| 2 | 名称 | 莫高窟是哪一年列入世界遗产的？ | 1987 | 莫高窟于 1987 年列入《世界遗产名录》，文化遗产，中国 | 通过 |
| 3 | 名称 | 明清故宫是哪一年列入世界遗产的？ | 1987 | 明清故宫于 1987 年列入，文化遗产，中国 | 通过 |
| 4 | 国家/类别 | 吴哥窟在哪个国家？哪一年列入世界遗产？ | 柬埔寨；1992 | 位于柬埔寨，1992 年列入 | 通过 |
| 5 | 跨国/多跳 | 丝绸之路：长安—天山廊道路网涉及哪些国家？ | 中国、哈萨克斯坦、吉尔吉斯斯坦；2014 | 涉及 3 国：中国、哈萨克斯坦、吉尔吉斯斯坦 | 通过 |
| 6 | 国家/类别 | 中国有哪些自然遗产？ | 15 处，含九寨沟 | 共 15 处，列出九寨沟、黄龙、武陵源等 | 通过 |
| 7 | 国家/类别 | 中国有哪些文化与自然双重遗产？ | 4 处：泰山、黄山、峨眉山—乐山大佛、武夷山 | 共 4 处，列出泰山、黄山、峨眉山—乐山大佛、武夷山 | 通过 |
| 8 | 国家/类别 | 中国有哪些文化遗产？ | 42 处，含长城 | 共 42 处，按年份列出，含长城等 | 通过 |
| 9 | 国家/类别 | 意大利有多少处世界遗产？ | 62 处 | 意大利 62 处；文化 56、自然 6、双重 0 | 通过 |
| 10 | 国家/类别 | 中国和意大利的世界遗产数量相比，哪个更多？多多少？ | 意大利 62、中国 61，多 1 处 | 意大利更多，62 vs 61，多 1 处 | 通过 |
| 11 | 年份/时间 | 2000年以后每年有多少处世界遗产列入？ | 含 2000 年共 646；2000 年 61 | 2000 年及以后共 646，2000 年 61，并给年度表 | 通过 |
| 12 | 年份/时间 | 2000年以后列入的世界遗产有哪些？ | 646 处；数量多不能全部列出 | 报 646，说明数量太多无法全部列出，给年度分布和部分示例 | 通过 |
| 13 | 年份/时间 | 1987年共有多少处世界遗产列入？ | 41 | 1987 年共有 41 处 | 通过 |
| 14 | 年份/时间 | 2014年有多少处世界遗产列入？ | 26 | 2014 年共有 26 处 | 通过 |
| 15 | 年份/时间 | 世界遗产列入数量最多的是哪一年？有多少处？ | 2000 年，61 处 | 2000 年 61 处，最高；1999 年 48 处次之 | 通过 |
| 16 | 空间/附近 | 离吴哥窟最近的三处世界遗产是什么？ | 贡开；柏威夏寺；三波坡雷古 | 贡开约 74.5 km、Temple of Preah Vihear、Sambor Prei Kuk 等均在柬埔寨 | 通过 |
| 17 | 统计 | 世界文化遗产、自然遗产、文化与自然双重遗产各有多少处？ | 991 / 240 / 42 | 991 / 240 / 42，合计 1273 | 通过 |
| 18 | 统计 | 世界遗产数量最多的前三个国家是哪些？分别有多少处？ | 意大利 62、中国 61、法国 56 | 意大利 62、中国 61、法国 56 | 通过 |
| 19 | 防编造 | 火星上有哪些世界遗产？ | 明确说查不到，不编造 | 图谱没有查到“火星”相关世界遗产，不编造 | 通过 |
| 20 | 防编造 | “不存在遗产测试名称”是哪一年列入的？ | 明确说查不到，不编造年份 | 没查到，无法提供列入年份 | 通过 |

补充已验证的对话与历史项：

- 来源显示：20/20 个回答末尾统一为“数据来源：本地世界遗产知识图谱（Neo4j，UNESCO whc001 2026-12-29 快照）”，所有回答均不含 http/https 外网链接；工具内部的 `source_url` 只用于追溯，不交给模型展示。
- 多轮：先问“长城是哪一年列入世界遗产的？”再问“它属于哪个国家？”→ 中国；`parent_id` 是自己的历史链。
- 历史：菜单只列链头；点击还原 2 轮 4 条消息；`lastHistoryId` 是链尾；删除根节点级联删除 2 条；删除后菜单为空。
- 手动保存：带 token 保存成功；请求体伪造 username 被忽略；A 能删除自己的手动保存记录。
- 越权：B 读/删 A 的 historyId 被 403；B 拿 A 的 parent_id 聊天被 404；A 记录不受影响。

## 4. 图表/接口一致性

| 检查 | 期望 | 实际 | 结果 |
|---|---|---|---|
| `/heritage/categories` | Cultural 991、Natural 240、Mixed 42 | 991 / 240 / 42 | 通过 |
| `/heritage/timeline` | 47 个年份、合计 1273 | 合计 1273 | 通过 |
| 2000 年当年列入数量 | 61 | 61 | 通过 |
| `/heritage/countries` | 173 国；意大利 62、中国 61、法国 56 | 173 国、Top3 正确 | 通过 |
| `/heritage/map` | 1271 条；排除 1567、868 | 1271 条，缺坐标两条不在 | 通过 |
| `verify_heritage.py` | 31 项 | 31/31 | 通过 |

前端最终 UI 真实浏览器测试（Chrome 无头模式 + DevTools Protocol）：

| # | 检查 | 结果 |
|---:|---|---|
| 1 | 未登录访问 `/dashboard` 被路由守卫拦回登录页 | 通过 |
| 2 | 验证码登录成功，localStorage 保存 `access_token`、`username` | 通过 |
| 3 | 登录后 URL 为 `/chat`，不依赖 query username | 通过 |
| 4 | JWT 下 SSE 真实提问得到长城 1987/文化遗产 | 通过 |
| 5 | JWT 下历史菜单出现并可点击还原整条链 | 通过 |
| 6 | JWT 下看板时间轴 1273 / 47 年 / 峰值 2000 年 61 | 通过 |
| 7 | JWT 下地图 1271 点、四张 ECharts canvas 渲染 | 通过 |
| 8 | 坏 token 访问 `/chat` 被清空并跳回登录页 | 通过 |

截图：

```text
docs/screenshots/stage4_dashboard.png
docs/screenshots/stage4_chat.png
docs/screenshots/stage4_login.png
docs/screenshots/stage4_ui_checks.json
```

## 5. 构建

```powershell
cd D:\dsgongzuoqu\heritage_agent\frontend
npm run build
```

实测成功：

```text
vite v8.4.6 building client environment for production...
✓ 2287 modules transformed.
✓ built in 775ms
```

Vite 仍提示 `HeritageDashboard` 块大于 500 kB（ECharts + 本地世界底图），这是优化提示不是失败；本机演示可接受。

## 6. 清理与回归

- 后端测试结束：临时用户 A/B = 0，临时历史 = 0；最终恢复测试前基线 `users=1`、`stu_history=5`（真实用户历史保留）。
- 前端 UI 测试结束：临时用户 `演示用户` 和历史已删除，Redis 验证码已清理；测试前基线 `users=1`、`stu_history=5` 保持不变。
- 图谱独立校验：31/31；独立 `heritage` 库内 `Disease` 等旧医疗标签为 0，旧医疗数据保留在旧 `neo4j`/`medical` 库。
- 第 1~3 人成果未被破坏：SSE 字段顺序、历史接口返回字段、四个 `/heritage` 字段保持一致（仅增加 JWT/401/403 行为）。

## 7. 未测/限制

- 本机未开公网、HTTPS、跨机部署；未测并发/压测/刷新 token/角色 RBAC。
- `/chat` 的 query token 会进入访问日志，仅本机演示使用。
- 真实发信测试只覆盖一次正常发送和验证码登录；没有覆盖所有 QQ SMTP 故障分支。
- 模型回答措辞可能变化，测试以事实关键词和数据库期望值核对；本机 `qwen4-max` 本轮全部通过。
- 宽泛问题只验证“报总数 + 截断说明”，不要求列全 646 条。
