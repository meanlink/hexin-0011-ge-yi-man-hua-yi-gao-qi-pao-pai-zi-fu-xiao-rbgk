# 格译 · 漫画译稿气泡排字复校

格译给四人的照岸漫画工作室管理两页试印。项目接收原画分镜中的气泡几何与多语言译稿，通过校准纸条建立溢框复核顺序，并按每页实测清样签发印厂交接清单。

工作室在共享表里记字数和修改单。短译文放大字号后仍可能出框，印前员有时拿到旧译稿的试印，逐页交接时也难以发现漏测气泡。格译把试印中的字框版本和物理测量绑在一起，交付清单中可追溯每页所用的清样及文字。

## 业务模块

| 模块 | 功能与规则 |
|---|---|
| 版次拼页 | 按版次、页号、分镜和槽位登记气泡。天然唯一键阻止重复录入。 |
| 译稿修订 | 译文版本逐次增加，提交时带当前版号。改稿及添加气泡会把同页在途或已签清样标记为过期。 |
| 翼边校准 | 登记带轮廓、字号及溢框结果的独立校准纸条。后台任务为冻结的气泡样张估算溢框风险和检查顺序。 |
| 纸样复核 | 使用纸样的打印倍率将墨迹尺寸折算为原尺寸。观察到角部擦边、实测宽高超限或遗漏测量都会阻止封签。 |
| 印前交接 | 每一页必须有现行封签。签发按照版次页序记录原稿引用、清样及气泡译文版本，并锁定版次。 |
| 统一字号 | 圈选同版中同一角色的气泡并给出可读下限，用溢框模型从组内最大字号往下半档试探，推荐全组都低于优先检查线的最大一档。 |

| API 角色 | 演示账号 | 主要动作 |
|---|---|---|
| 翻译排字员 | `operator` / `operator-hexin-demo` | 建版、登记气泡、修订译文、提交样张 |
| 印前复核员 | `admin` / `admin-hexin-demo` | 登记校准、实测、退回或封签清样、签发整版 |
| 印厂查阅员 | `viewer` / `viewer-hexin-demo` | 查版次、气泡、清样、交接清单 |

## 一天的试印

1. 09:10 排字员打开种子版次 `NIGHT-POST-ZH-R1`，原稿引用为 `night-post-r1-layered.tiff`。
2. 09:25 页 2 分镜 2 新增一枚 36 × 20 mm 的方形气泡，并补上回复译句。
3. 10:00 复核员登记 `SHOP-REF-777` 校准，排字员提交页 1。后台拟合模型并保存每个气泡的溢框概率和样本签名。
4. 10:20 复核员拿到 125% 试印，发现首个气泡的墨迹宽度达到 34 mm 且擦过边角，退回重排。
5. 11:05 排字员把「今晚的渡口又停运了吗？」缩为「渡口停运了？」，尚未封签的上一张试印随修订过期。
6. 11:50 复核员用本轮试印的墨迹宽高和倍率复核每个现行气泡，完成两页封签。
7. 13:10 复核员签发带两页清样及逐气泡译文版号的 SHA-256 清单，印厂只读取得交接数据。
8. 14:20 排字员发现同一角色跨页的字号忽大忽小，圈选这些气泡并给出可读下限，请求统一字号预览。若期间有人改了其中一句译文，整组建议作废，需重新预览。

## 统一字号

「夜班邮差」里同一角色跨页出现时，各气泡可能被排成不同字号。排字员圈选同版中的一组气泡，并给出一个可读下限（`min_point_size`），`POST /editions/1/size-suggestions` 即返回一份整组建议：

1. **只动字号**：译文字句、硬换行与行距照旧，只用溢框模型重新打分。
2. **从现用最大字号往下试**：起点是组内各气泡当前字号的**最大值**，每次降低 **0.5 pt**，一直试到可读下限为止。
3. **优先检查线**：某档字号下，只要组内**任一**气泡的溢框概率达到模型优先检查线（0.55）就不算通过。推荐**全组都低于该线的最大一档**。
4. **无解**：试到下限仍不通过，返回 `status = no_solution`、`recommended_point_size = null`，并保留逐档概率供查看。
5. **建议作废**：预览会记下每个气泡读取时的译文版本 `copy_no`。采纳前若**任一句**被改稿（`POST …/balloons/{id}/copy`），该建议整条转为 `superseded`，采纳会返回 409，需重新预览。
6. **整组采纳**：`POST /editions/1/size-suggestions/{id}/adopt` 请求体携带预览返回的 `digest` 与调用方自选的 `reference`。通过后在同一事务内为组内每个气泡写入新的字号版本（译文和行距不变），并把组内涉及的页清样**同时**置为过期。旧清样仍按印出时的 `copy_no` 查询当日字号。
7. **回执幂等**：采纳成功但回执丢失时，以同一 `reference` 与 `digest` 重试只返回已存的回执，不重复生成译稿版本。`GET …/size-suggestions/{id}/receipt` 可随时取回。

## 启动

```sh
cp .env.example .env
docker compose up -d --build --wait
curl http://127.0.0.1:18360/health
curl http://127.0.0.1:18360/openapi.json
docker compose exec -T backend python -m scripts.seed_demo
```

默认打开本机网关 `18360`、后端直连端口 `19360` 和 PostgreSQL 调试端口 `17860`。Redis 与工作进程通过容器内部网络连接。数据在 PostgreSQL 与 Redis 命名卷，正常停止用 `docker compose down`。只有在丢弃演示数据时才加 `-v`。

演示账号随 `SEED_DEMO=true` 创建。重复 seed 保留最近的气泡译文、清样及已有交接单。端口、`DB_PASSWORD`、`JWT_SECRET` 和 `SEED_DEMO` 见 `.env.example`。演示账号口令可由 `DEMO_ADMIN_PASSWORD`、`DEMO_OPERATOR_PASSWORD` 和 `DEMO_VIEWER_PASSWORD` 初始化覆盖。

```sh
curl -X POST http://127.0.0.1:18360/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"operator","password":"operator-hexin-demo"}'

curl http://127.0.0.1:18360/editions \
  -H "Authorization: Bearer $TOKEN"
```

| HTTP 操作 | 示例路径 |
|---|---|
| 建版及查就绪清单 | `POST /editions`、`GET /editions/1` |
| 登记气泡及提交译稿 | `POST /editions/1/balloons`、`POST /editions/1/balloons/1/copy` |
| 提交与追踪试印 | `POST /editions/1/pages/1/proofs`、`GET /jobs/1`、`GET /proofs/1` |
| 录实测、退回及封签 | `POST /proofs/1/balloons/1/measurement`、`POST /proofs/1/return`、`POST /proofs/1/seal` |
| 查独立校准纸条分布 | `GET /calibration/summary` |
| 交接清单的签发和读取 | `POST /editions/1/handoff`、`GET /editions/1/handoff` |
| 统一字号预览、采纳与回执 | `POST /editions/1/size-suggestions`、`POST /editions/1/size-suggestions/1/adopt`、`GET /editions/1/size-suggestions/1/receipt` |

## 模型口径

轮廓与留边先折算为矩形可排区。译文按 Unicode 字符类别和东亚宽度估计字面长度，再根据字号、换行与轮廓构造横向压力、纵向压力、面积填充率、宽高比、硬换行数和行距六项量。逐项生成二次项及两两交叉项，标准化后用带 L2 正则的逻辑回归拟合校准条是否溢框。每类至少需 5 条，预测达到 0.55 的气泡优先查。独立校准条按编号排序，模型设置及特征、样本编码和标签共同计算签名。同一语料和依赖版本下可复算。

种子用固定随机数 241 生成 144 条模拟校准数据。模型只用于决定复核顺序，最终签审用实测墨迹与可排区的尺寸及角部观察。示例算法以字符宽度代理真实字体，发布物为排字交接数据。

## 技术与目录

| 部件 | 实现 |
|---|---|
| API 与网关 | Python 3.11、FastAPI、Uvicorn、Nginx |
| 持久化与任务 | PostgreSQL 16 事务和迁移、Redis 7 心跳、独立评分 worker |
| 模型 | NumPy、scikit-learn |

- `backend/domain/` 包含版次、译稿、模型、清样和交接模块。状态词汇在 `briefs.py`、流转服务和对应 SQL 检查约束中。
- `backend/migrations/` 包含独立关系表、约束和索引。
- `backend/core/` 与 `backend/scripts/` 包含认证、审计、迁移、任务和 seed。
- `gateway/` 提供 HTTP 反向代理。

项目调试可用 Docker 启动后运行 `docker compose logs -f backend worker`。从仓库根目录运行 `python3 test-artifacts/hexin-20261125-backend-ml/verify.py hexin-0011` 可重跑验收。

MIT 许可。
