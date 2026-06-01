# TaskFlow

[![CI](https://github.com/niugie/taskflow/actions/workflows/ci.yml/badge.svg)](https://github.com/niugie/taskflow/actions/workflows/ci.yml)
![Coverage](https://img.shields.io/badge/coverage-92%25-brightgreen)
![Python](https://img.shields.io/badge/python-3.12-blue)

实习作品集用的后端练手项目：做一个类似 Trello 的简易看板，把 JWT、Redis、WebSocket、Docker 这些平时课里讲得比较散的东西串起来做一遍。

---

## 入口

| 路径 | 说明 |
|------|------|
| `/` | Web 看板（登录、Kanban、评论、统计） |
| `/docs` | Swagger API 文档 |
| `/health` | 健康检查（DB + Redis） |
| `/metrics` | Prometheus 指标 |

本地：http://localhost:8000  
暂无固定公网 Demo；Windows + WSL 若 localhost 不通见下方 [Windows 说明](#windows--wsl)。

### 截图

| 看板 | API 文档 |
|------|----------|
| ![kanban](docs/screenshots/kanban.png) | ![swagger](docs/screenshots/swagger.png) |

图放 `docs/screenshots/`，文件名 `kanban.png` / `swagger.png`。

---

## 技术栈

| 类别 | 技术 |
|------|------|
| 后端 | FastAPI 0.115、SQLAlchemy 2.0、Alembic |
| 数据库 | PostgreSQL 16 |
| 缓存 / 中间件 | Redis 7（缓存、JWT 黑名单、滑动窗口限流） |
| 鉴权 | JWT（python-jose）、passlib + bcrypt |
| 实时 | WebSocket |
| 可观测 | 结构化日志、Prometheus（prometheus-client） |
| 前端 | 原生 HTML / CSS / JS（Kanban、拖拽、评论侧栏） |
| 质量 | pytest、pytest-cov（92%）、ruff、GitHub Actions |
| 部署 | Docker、Docker Compose |

---

## 功能

- 用户注册 / 登录 / 刷新 Token / 登出（JWT + Redis 黑名单）
- 项目 CRUD、成员管理、Owner 权限
- 任务 Kanban（待办 / 进行中 / 完成）、搜索、分页
- 任务评论、操作审计（`activity_logs`）、项目统计
- Web 看板：拖拽、WebSocket 多端同步
- Redis 缓存任务列表；限流 120 req/min/IP
- 请求日志 + 文件落盘；`/metrics` 暴露 Prometheus 指标

---

## 架构

```mermaid
flowchart TB
    subgraph Client
        Web[Web UI]
        API_Client[Swagger / curl]
    end

    subgraph FastAPI
        MW[Logging / Metrics / RateLimit]
        R[Routers]
        WS[WebSocket]
    end

    subgraph Data
        PG[(PostgreSQL)]
        RD[(Redis)]
    end

    Web --> MW
    API_Client --> MW
    MW --> R
    MW --> WS
    R --> PG
    R --> RD
    WS --> RD
    RD --> Cache[读缓存]
    RD --> BL[JWT 黑名单]
    RD --> RL[限流 ZSET]
```

**请求链路：** Client → 中间件（日志 / 指标 / 限流）→ Router → PostgreSQL / Redis

---

## 设计说明

| 点 | 选型 | 原因 |
|----|------|------|
| Web 框架 | FastAPI | 异步、自动 OpenAPI、类型提示 |
| 数据库 | PostgreSQL | 关系型 + 统计聚合方便 |
| 缓存 | Redis | 读多写少的项目/任务列表；顺便做黑名单和限流 |
| 登出 | Redis 黑名单 + TTL | JWT 本身无状态，按 token 剩余有效期过期 |
| 限流 | Redis ZSET 滑动窗口 | 比固定窗口平滑；默认 120/min/IP |
| 实时 | WebSocket + JWT | 看板协作，避免前端轮询 |
| 分页 | offset | 任务量不大，实现简单 |
| 建表 | 开发 `create_all` / 生产 Alembic | 本地省事，上线用迁移 |
| 日志 | stdout + 可选文件轮转 | Docker 友好，本地可看 `logs/` |

### 限流相关响应头

| 响应头 | 说明 |
|--------|------|
| `X-RateLimit-Limit` | 窗口内上限（默认 120） |
| `X-RateLimit-Remaining` | 剩余次数 |
| `Retry-After` | 触发 429 时建议等待秒数 |
| `X-Request-ID` | 请求 ID，对应运维日志 |

---

## 怎么跑起来

```bash
git clone https://github.com/niugie/taskflow.git
cd taskflow
cp .env.example .env
docker compose up --build -d
curl http://localhost:8000/health
```

浏览器打开 http://localhost:8000，注册账号即可使用。

### Windows / WSL

我本地是 **Windows + WSL2 + Docker**，Docker 跑在 WSL 里：

```powershell
.\scripts\start.ps1      # 启动
.\scripts\tunnel.ps1     # localhost 不通时用，新窗口会给临时 https 地址
```

tunnel 窗口不能关。更多排查：[scripts/wsl-network-fix.md](scripts/wsl-network-fix.md)。

---

## 主要 API

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/auth/register` | 注册 |
| POST | `/api/v1/auth/login` | 登录 |
| POST | `/api/v1/auth/logout` | 登出（token 进黑名单） |
| POST | `/api/v1/auth/refresh` | 刷新 token |
| GET | `/api/v1/auth/me` | 当前用户 |
| GET/POST | `/api/v1/projects` | 项目列表 / 创建 |
| PATCH/DELETE | `/api/v1/projects/{id}` | 更新 / 删除项目 |
| POST | `/api/v1/projects/{id}/members` | 添加成员 |
| GET/POST | `/api/v1/projects/{id}/tasks` | 任务列表 / 创建 |
| PATCH/DELETE | `/api/v1/projects/{id}/tasks/{tid}` | 更新 / 删除任务 |
| GET | `/api/v1/projects/{id}/stats` | 项目统计 |
| GET | `/api/v1/projects/{id}/activities` | 操作动态 |
| GET/POST | `/api/v1/projects/{id}/tasks/{tid}/comments` | 评论 |
| WS | `/api/v1/ws/projects/{id}?token=` | 实时推送 |

完整定义见 `/docs`。

### 鉴权示例

```bash
# 登录
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"your-password"}'

# 带 token 请求
curl http://localhost:8000/api/v1/auth/me \
  -H "Authorization: Bearer <access_token>"
```

Swagger：右上角 **Authorize** → 填 `Bearer <token>`。

WebSocket：`ws://localhost:8000/api/v1/ws/projects/{project_id}?token=<access_token>`

---

## 日志

两类别搞混：

| 类型 | 存哪 | 干什么用 |
|------|------|----------|
| **运维日志** | stdout / `logs/taskflow.log` | 查请求、登录、限流、WS、启动异常 |
| **业务审计** | PostgreSQL `activity_logs` | 记录项目内操作，API `/activities` |
| **指标** | `/metrics` | Prometheus：`http_requests_total`、延迟直方图 |

### Logger 划分

| Logger | 内容 |
|--------|------|
| `taskflow.request` | HTTP 请求 method/path/status/耗时 |
| `taskflow.auth` | 注册、登录、登出、refresh |
| `taskflow.ratelimit` | 429 限流 |
| `taskflow.ws` | WebSocket 连接 / 断开 |
| `taskflow.startup` | 启动、DB 重试、关闭 |
| `taskflow.health` | health 检查异常 |

示例：

```text
2026-06-01T08:00:01 | INFO | taskflow.auth | 登录成功 user=alice id=1 ip=172.18.0.1
2026-06-01T08:00:02 | INFO | taskflow.request | [a1b2c3d4] GET /api/v1/projects -> 200 12.5ms ip=172.18.0.1
```

查看：

```bash
docker compose logs -f api
tail -f logs/taskflow.log
```

---

## 环境变量

复制 `.env.example`：

| 变量 | 说明 | 默认 |
|------|------|------|
| `SECRET_KEY` | JWT 密钥 | **部署必改** |
| `DATABASE_URL` | PostgreSQL | `postgresql://taskflow:taskflow@localhost:5432/taskflow` |
| `REDIS_URL` | Redis | `redis://localhost:6379/0` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access Token 分钟 | `60` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh Token 天 | `7` |
| `CACHE_TTL_SECONDS` | 缓存 TTL | `300` |
| `LOG_LEVEL` | 日志级别 | `INFO` |
| `LOG_FILE` | 日志文件，空=仅 stdout | `logs/taskflow.log` |
| `DEBUG` | 调试 | `false` |

Docker Compose 会覆盖 `DATABASE_URL`、`REDIS_URL` 为容器内地址。

---

## 本地开发

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux / macOS
pip install -r requirements.txt
docker compose up db redis -d
uvicorn app.main:app --reload
```

### 数据库迁移

```bash
alembic upgrade head
alembic revision --autogenerate -m "describe change"   # 改 models 后
```

### 测试

Windows 本地直接 pytest 可能踩 SQLite 坑，推荐 Docker（与 CI 一致）：

```bash
docker compose build api
docker compose run --rm --no-deps api pytest -v --cov=app --cov-report=term-missing --cov-fail-under=70
docker compose run --rm --no-deps api ruff check app tests
```

当前 **31** 个用例，覆盖率约 **92%**。

---

## 项目结构

```
.
├── app/
│   ├── main.py              # 入口、/health、/metrics
│   ├── logging_config.py    # 日志、文件轮转
│   ├── middleware/          # 请求日志、Prometheus、限流
│   ├── routers/             # auth, projects, tasks, comments, stats, ws
│   ├── services/            # activity、ws_manager
│   ├── static/              # 前端
│   ├── models.py
│   └── schemas.py
├── alembic/                 # 迁移
├── tests/
├── scripts/                 # Windows/WSL 启动脚本
├── .github/workflows/ci.yml
├── docker-compose.yml
├── Dockerfile
└── logs/                    # 运行时日志（gitignore）
```

---

## 部署

1. 服务器安装 Docker Compose
2. `cp .env.example .env`，改 `SECRET_KEY`
3. `docker compose up -d --build`
4. `alembic upgrade head`
5. Nginx 反代 + HTTPS
6. 日志：`docker compose logs api` 或 `logs/taskflow.log`

---

## 故障排查

| 现象 | 处理 |
|------|------|
| `docker compose up` 失败 | WSL 里确认 Docker 已启：`docker info` |
| Windows 打不开 localhost:8000 | `.\scripts\tunnel.ps1` 或看 `scripts/wsl-network-fix.md` |
| API 容器重启 | `docker compose logs api`，看 db/redis 是否 healthy |
| 429 | 等 60s；默认 120 次/分钟/IP |
| CI badge 灰 | 推 GitHub 后等 workflow 跑完 |

---

## 后面想加的

- [ ] 固定域名 Demo
- [ ] Celery 异步通知
- [ ] GitHub Actions 自动部署
- [ ] 补截图、压测报告

---

## License

MIT
