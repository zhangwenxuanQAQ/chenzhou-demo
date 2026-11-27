# 郴州 AI 年报平台（chenzhou-demo）

面向经营主体的「企业数据填报一件事」演示系统。包含两套界面：

- **管理控制台**：用户/角色/智能体/模型/机器人/表单模板/填报流程/知识库等后台管理。
- **对外演示端**：仿「国家企业信用信息公示系统」政府门户风格，供经营主体登录、填报年度报告、使用智能问答与报告助手。

> 前端使用 **HashRouter**，所有页面地址都带 `#`，例如 `http://localhost:8300/#/login`。

---

## 一、技术栈与运行形态

| 层 | 技术 | 说明 |
|---|---|---|
| 前端 | React 18 + Vite 5 + Ant Design 5 + react-router-dom 6 | 单页应用，构建产物为 `frontend/dist` |
| 后端 | FastAPI + Uvicorn + SQLite | 单体服务，默认监听 `0.0.0.0:8301` |
| 大模型 | Hermes Agent（`hermes-agent==0.19.0`）+ 文本/视觉模型工厂 | 智能问答、报告助手、思考过程与工具调用流式输出 |
| 数据 | SQLite（`data/app.db`） | 启动时自动建表 + 幂等种子数据 |
| 部署 | Docker 多阶段构建 | 阶段 1 用 `node:18-alpine` 构建前端，阶段 2 用 `python:3.11-slim` 跑后端并托管静态资源 |

**单端口同源**：生产/容器模式下没有独立的前端 Web 服务，后端 `app.py` 会把 `frontend-dist`（Docker）或 `../frontend/dist`（本地）挂到 `/`，页面里的 `/api/...` 请求走同源，无需配置后端地址。

---

## 二、功能模块

### 2.1 管理控制台（`/system/login` 登录后）

| 模块 | 路由 | 能力 |
|---|---|---|
| 工作台 | `/` | 概览统计 |
| 用户管理 | `/users` | 用户 CRUD、企业类型（8 类）、API Key |
| 角色权限 | `/roles` | 角色与菜单权限 |
| 智能体 | `/agents`、`/agents/:name` | Hermes 智能体配置、技能/工具、对话调试 |
| 模型库 | `/models` | 文本/视觉/嵌入/重排模型配置 |
| 机器人 | `/bots` | 机器人列表与发布（演示端左上角机器人下拉来源） |
| 表单管理 | `/forms` | 表单模板、信息项、校验规则、联动规则、版本发布 |
| 智能填报 | `/filling` | 填报流程（`filling_flows`）草稿与进度 |
| 智能问答 | `/qa` | 后台问答调试 |
| 知识库 | `/kb` | 文档上传与检索 |
| 个人资料 / 历史填报 | `/users/mine`、`/users/records` | 用户资料、历史填报记录（`form_records`） |

### 2.2 对外演示端（`/login` 登录后）

| 模块 | 路由 | 能力 |
|---|---|---|
| 演示登录 | `/login` | 4 种登录方式：电子营业执照、联络员（仅验证码）、经营者（图形验证码）、CA 证书 |
| 门户首页 | `/u/home` | 年度报告填写 / 智能问答 / 填报须知 三个入口；顶部展示管理端存储的企业信息 |
| 填报须知（强制） | 登录后全局门禁 | 每次登录会话强制弹出，须滚动至文末并勾选确认；确认前不渲染任何功能页面，切换账号或退出重登会重新弹出 |
| 填报须知（查看） | `/u/notice`、`/u/home` 功能卡 | 用户须知、用户协议、智能导办流程、8 类主体应填子表单对照 |
| 年度报告列表 | `/u/reports` | 按名称/状态过滤、创建报告（同一模板 + 年份唯一）、点击进入填写 |
| 报告填写 | `/u/filling?report=ID` | 模板驱动字段、必填标记、进度/状态、防抖实时保存、离开未保存提醒、历史数据复制弹窗 |
| 报告助手（填写页右侧） | — | 可拖拽调宽、候选后续问题、字段值推荐、`field_fills` 回填、文件上传、流式输出 |
| 智能问答 | `/u/qa` | 左侧会话列表 + 右侧机器人聊天；流式打印思考过程、工具调用步骤、最终回答；可询问/回填全部报告 |
| 智能问答悬浮球 | `/u/home` 右下角 | 鼠标按住拖动定位（位置持久化），单击展开轻量 Hermes 流式问答面板，可一键跳转完整智能问答页 |
| 演示中心 | `/demo`、`/demo/filling`、`/demo/qa` | 免登录的早期原型页 |

**数据联动**：每份年度报告一一绑定 `filling_flows`（智能填报列表）与 `form_records`（历史填报）；保存时同步两者的 `data_json / progress / status`；删除报告时连带删除流程、记录及聊天数据。

**模板信息项即时生效**：演示端报告以管理端「信息项管理」里的最新配置为准（必填、名称、类型、选项、所属步骤），修改后无需重新发布版本，创建或打开报告立即生效；服务启动时的种子数据只补齐缺失信息项、不覆盖管理端已做的修改。如需用源数据强制重置，执行 `cd backend && python seed_demo_entities.py --force`。填写页的步骤号按当前经营主体实际可见的步骤重新连续编号，企业类型不同不会出现 1、5、9 这类跳号。

**用户隔离**：四种演示登录方式最终都绑定经营主体自身的 API Key（不再共享演示 Key）；年度报告、历史填报、智能填报流程、问答会话均按 `user_id` 过滤，`/api/filling/record/{id}`、报告详情、流程详情、流程会话等单条接口另有归属校验，越权返回 403/404。

### 2.3 后端核心接口（节选）

`/api/health`、`/api/auth/*`、`/api/users/*`、`/api/forms/*`、`/api/filling/*`、`/api/annual-reports/*`、`/api/qa/chat/stream`（Hermes 流式）、`/api/filling/chat/stream`（报告助手流式）、`/api/bots/published`。交互式文档：`/docs`。

---

## 三、代码目录

```
chenzhou-demo/
├── config.yaml                     # 全局配置（端口、数据目录、Hermes、默认管理员、数据库文件名）
├── start.py                        # 本地一键启动：构建前端 + 起 Vite dev + 起后端
├── run_backend.py                  # 仅启动后端（读 config.yaml 端口）
├── start_all.bat                   # Windows 快捷启动脚本
├── .dockerignore                   # Docker 构建上下文忽略清单（排除 DB/日志/node_modules）
├── deploy/
│   ├── Dockerfile                  # 多阶段构建：前端构建 → 后端运行 + 静态托管
│   └── docker-compose.yml          # 编排（端口映射、数据挂载、健康检查）
├── data/                           # 【运行时数据】SQLite app.db、上传文件、知识库（需持久化挂载）
├── frontend/
│   ├── index.html                  # SPA 入口
│   ├── vite.config.js              # 从 config.yaml 读取端口，配置 /api 代理
│   ├── package.json                # 依赖与 build/dev 脚本
│   ├── dist/                       # 构建产物（本地运行 / Docker 阶段 1 生成）
│   └── src/
│       ├── main.jsx                # HashRouter + Antd ConfigProvider + AuthProvider
│       ├── App.jsx                 # 全量路由（PUBLIC_LOGIN=/login，SYSTEM_LOGIN=/system/login）
│       ├── context/index.jsx       # 登录态、API Key、管理端用户资料刷新
│       ├── services/api.js         # axios 实例、SSE 流式解析（streamChat）
│       ├── components/             # 管理端通用布局与弹窗组件
│       ├── pages/                  # 【管理端页面】Login / Dashboard / UserPage / FormManage / FillingPage ...
│       └── pages/demo/             # 【演示 Demo 代码目录】★ 对外演示端全部代码
│           ├── GovShell.jsx / gov.css / demo.css   # 政府门户金色外壳与统一样式
│           ├── UserLogin.jsx / .css               # 4 种登录方式
│           ├── UserHome.jsx / .css                # 门户首页
│           ├── NoticePage / NoticeModal           # 填报须知页与确认弹窗
│           ├── NoticeGate.jsx                    # 登录后强制须知的全局门禁
│           ├── QaFloatBall.jsx / .css            # 首页可拖拽智能问答悬浮球
│           ├── AnnualReportList.jsx / .css        # 年度报告列表与创建
│           ├── AnnualReportForm.jsx / .css        # 报告填写 + 右侧报告助手 + 历史数据复制
│           ├── QaPortal.jsx / .css                # 智能问答（会话列表 + 机器人流式聊天）
│           ├── DemoIndex / FillingDemo / QaDemo   # 早期原型演示页
│           └── ...
│       └── data/
│           ├── enterpriseUsers.js  # 16 个模拟企业账号（8 类各 2 个）
│           ├── marketSupervisionForm.js           # 市监年报 24 分组 / 201 信息项
│           └── validationRules.js  # 15 类字段校验规则
└── backend/
    ├── app.py                      # FastAPI 入口：建表/种子、注册路由、挂载静态资源
    ├── config.py                   # 读取并解析 config.yaml（含相对路径解析规则）
    ├── database.py                 # SQLite 建表、迁移、连接
    ├── seed_data.py                # 基础种子数据
    ├── seed_demo_entities.py       # 演示企业用户 + 市监年报表单入库
    ├── seed_data_files/            # 演示实体 JSON（打包时必须保留）
    ├── requirements.txt
    ├── api/                        # 路由层：routes_auth / forms / filling / qa / annual_reports / bots ...
    ├── services/                   # 业务层：auth / form_service / filing_service / agent_service(Hermes) / ...
    ├── llm_model/                  # 文本/视觉/嵌入/重排模型工厂
    └── constants/prompts.py        # 填报助手、智能问答系统提示词
```

> `frontend/src/pages/demo/` 是本次演示 Demo 的**独立代码目录**，与 `frontend/src/pages/`（管理端）互不依赖，共享的只有 `GovShell` 外壳、`services/api.js` 和 `context`。

---

## 四、本地开发启动（非 Docker）

```bash
# 1) 安装依赖
pip install -r backend/requirements.txt
cd frontend && npm install && cd ..

# 2) 一键启动（自动构建前端 + Vite dev 8300 + 后端 8301）
python start.py

# 常用参数
python start.py --build            # 强制重新构建前端
python start.py --port 8302        # 覆盖后端端口
python start.py --frontend-only    # 只起前端开发服务器

# 只起后端（用已构建的 frontend/dist，访问 http://localhost:8301/#/login）
python run_backend.py
```

> Windows 本机若需 Hermes 智能体能力，请使用带 `hermes-agent` 的 Python 环境（本项目验证环境为 `D:/anaconda/python.exe`）；`D:/Python38` 缺该模块，机器人聊天会失败。

---

## 五、Docker 打包

构建上下文是**项目根目录**，`-f deploy/Dockerfile`，不要在 `deploy/` 目录内执行 build。

### 5.1 打包成 image

```bash
cd /path/to/chenzhou-demo

# 标准构建
docker build -f deploy/Dockerfile -t chenzhou-ai-report:1.0.0 .

# 不使用缓存重新构建
docker build -f deploy/Dockerfile -t chenzhou-ai-report:1.0.0 --no-cache .

# 若 pip 安装较慢，可在 deploy/Dockerfile 的 pip install 行追加国内镜像源
#   --index-url https://mirrors.aliyun.com/pypi/simple/

# 校验 Dockerfile 语法（不产生镜像，Docker 28+）
docker build --check -f deploy/Dockerfile .

docker images | grep chenzhou-ai-report
```

镜像内容：`/app/backend`（后端代码）+ `/app/backend/frontend-dist`（前端构建产物）+ `/app/config.yaml`（默认配置）+ `/app/data`（空数据目录）。容器内**只监听 8301**。

### 5.2 打包成 tar（离线分发）

```bash
# 方式 A：未压缩镜像 tar（推荐，docker load 直接读）
docker save -o chenzhou-ai-report-1.0.0.tar chenzhou-ai-report:1.0.0

# 方式 B：gzip 压缩，体积更小
docker save chenzhou-ai-report:1.0.0 | gzip > chenzhou-ai-report-1.0.0.tar.gz

# 方式 C：多标签一起打包
docker save -o chenzhou-ai-report-all.tar \
  chenzhou-ai-report:1.0.0 chenzhou-ai-report:latest
```

### 5.3 可选：离线整包（镜像 + 配置 + 编排 + 空数据目录）

适合交付给没有源码、只需要部署的环境：

```bash
mkdir -p release/data
cp config.yaml release/config.yaml
cp README.md release/
cp -r deploy release/deploy
cp chenzhou-ai-report-1.0.0.tar release/

tar -czf chenzhou-ai-report-1.0.0-offline.tar.gz -C release .
```

---

## 六、Docker 部署

以下以部署目录 `/opt/chenzhou`、宿主访问端口 `8300` 为例。

### 6.1 解压 tar / 导入镜像

```bash
mkdir -p /opt/chenzhou && cd /opt/chenzhou

# 若收到的是「离线整包」，先解压出镜像 tar、配置与 deploy 目录
tar -xzf chenzhou-ai-report-1.0.0-offline.tar.gz -C /opt/chenzhou

# 导入镜像 tar（docker load 会自动解包镜像层，等价于「解压 tar」）
docker load -i chenzhou-ai-report-1.0.0.tar

# 若收到的是 gzip 压缩的镜像包
gunzip -c chenzhou-ai-report-1.0.0.tar.gz | docker load

docker images | grep chenzhou-ai-report
```

### 6.2 重命名

```bash
# 重命名镜像标签（本地别名 / 推送私有仓库）
docker tag chenzhou-ai-report:1.0.0 chenzhou-ai-report:latest
docker tag chenzhou-ai-report:1.0.0 registry.example.com/chenzhou/ai-report:1.0.0
docker push registry.example.com/chenzhou/ai-report:1.0.0   # 可选

# 删除旧标签（可选）
docker rmi chenzhou-ai-report:1.0.0

# 已运行的容器改名
docker rename chenzhou-ai-report chenzhou-ai-report-prod
```

### 6.3 启动（数据挂载 + 端口映射）

```bash
# 1) 准备持久化数据目录
mkdir -p /opt/chenzhou/data

# 2) 准备容器配置：把 Windows 本机路径改成容器内路径
cp config.yaml config.docker.yaml
#   必须修改：hermes.home -> /app/hermes_data（或实际挂载路径）
#   保持默认：data.dir: "./data"  -> 容器内解析为 /app/data
#   保持默认：database.db_file: "app.db" -> /app/data/app.db

# 3) 启动
docker run -d \
  --name chenzhou-ai-report \
  --restart unless-stopped \
  -p 8300:8301 \
  -v /opt/chenzhou/data:/app/data \
  -v /opt/chenzhou/config.docker.yaml:/app/config.yaml \
  -e TZ=Asia/Shanghai \
  chenzhou-ai-report:1.0.0
```

**参数说明**

| 参数 | 作用 |
|---|---|
| `-p 8300:8301` | 宿主 `8300` → 容器 `8301`。容器内后端固定监听 8301，页面和 API 都从 8300 访问 |
| `-v /opt/chenzhou/data:/app/data` | **数据挂载**：SQLite `app.db`、上传附件、知识库 `kb/`、Hermes 媒体文件全部落盘，容器重建不丢数据 |
| `-v .../config.docker.yaml:/app/config.yaml` | **配置挂载**：必须挂到 `/app/config.yaml`。`config.py` 的 `PROJECT_ROOT` 是 `config.py` 上一级的 `/app`，挂到 `/app/backend/config.yaml` 不会生效 |
| `--restart unless-stopped` | 开机/异常自动拉起 |
| `-e TZ=Asia/Shanghai` | 容器内时区，保证填报时间正确 |

> 如需同时暴露 8301 直连后端，追加 `-p 8301:8301`；若宿主 8301 已被本地开发服务占用，则**不要**加这一条。
>
> 若需要 Hermes 智能体能力，再追加 `-v /path/to/hermes_data:/app/hermes_data`，并让 `hermes.home` 与 `hermes.hermes_bin` 指向容器内有效路径。

### 6.4 使用 docker compose

```bash
cd /opt/chenzhou/deploy        # 或源码仓库的 deploy/ 目录
mkdir -p data

# 构建并后台启动
docker compose up -d --build

docker compose ps
docker compose logs -f
docker compose restart
docker compose down            # 停止并删容器，data/ 与镜像保留
```

`deploy/docker-compose.yml` 已配置 `context: ..`、`dockerfile: deploy/Dockerfile`、端口 `8300:8301` + `8301:8301`、数据卷 `./data:/app/data`、配置卷 `../config.yaml:/app/config.yaml` 及健康检查。按上述用法（在 `deploy/` 内执行），数据实际落在 **`deploy/data/`**，配置读取仓库根目录的 `config.yaml`；与 6.3 的 `docker run` 示例是两套独立的数据目录，不要混用。

> 注意：compose 直接挂载仓库根目录的 `config.yaml`，若其中 `hermes.home` 仍是 Windows 路径，请先在部署机上改成容器内路径。

### 6.5 验证与运维

```bash
curl http://localhost:8300/api/health
curl http://localhost:8300/api/bots/published
docker logs -f chenzhou-ai-report
docker exec -it chenzhou-ai-report ls -l /app/data

# 升级：导入新镜像 → 停旧容器 → 用同一份 data 卷重新启动
docker load -i chenzhou-ai-report-1.0.1.tar
docker stop chenzhou-ai-report && docker rm chenzhou-ai-report
docker run -d --name chenzhou-ai-report --restart unless-stopped \
  -p 8300:8301 -v /opt/chenzhou/data:/app/data \
  -v /opt/chenzhou/config.docker.yaml:/app/config.yaml \
  -e TZ=Asia/Shanghai chenzhou-ai-report:1.0.1
```

首次启动会自动建表并幂等写入种子数据（默认管理员、机器人、市监年报模板 201 个信息项、16 个演示企业账号）；挂载已有 `data/` 时直接复用，不会重复初始化。

---

## 七、配置文件说明（`config.yaml`）

配置位于**项目根目录**，由 `backend/config.py` 读取（优先 PyYAML，缺失时降级为内置简易解析器）。修改后**重启服务生效，无需重新构建前端**。

| 配置项 | 示例值 | 说明 |
|---|---|---|
| `backend.host` | `0.0.0.0` | 后端绑定地址，`start.py` / `run_backend.py` 使用；容器 CMD 固定 `0.0.0.0` |
| `backend.port` | `8301` | 后端 API 端口。`start.py`、`run_backend.py`、Vite dev 代理目标读取它；**容器内由 Dockerfile CMD 的 `--port 8301` 决定，改这里需同步改 CMD 与端口映射** |
| `frontend.port` | `8300` | 仅 `npm run dev` / `start.py` 本地开发时 Vite 端口；生产与容器无独立前端服务 |
| `data.dir` | `./data` | 数据库与上传文件根目录。相对路径按 `PROJECT_ROOT` 解析：本地 = 项目根；容器 = `/app`，即 `/app/data` |
| `database.db_file` | `app.db` | SQLite 文件名，最终路径 `<data.dir>/<db_file>`。改此值等于换库，旧数据不会被自动迁移 |
| `hermes.home` | `F:\hermes_data` | Hermes Agent 工作目录，内含 `profiles/<智能体名>/`（技能、工具、`state.db`）。**Docker 部署必须改成容器内路径**（如 `/app/hermes_data`）并用 volume 挂载，否则机器人聊天/智能问答不可用 |
| `hermes.hermes_bin` | `""` | Hermes CLI 可执行文件路径；留空则使用 Python 解释器同目录下的 `hermes(.exe)`。Linux 容器通常需显式配置 |
| `auth.default_admin.username` | `admin` | 首次启动自动创建的管理员登录名 |
| `auth.default_admin.password` | `123456` | 初始密码；**仅在用户不存在时写入**，改密码需改库或删用户后重启 |
| `auth.default_admin.display_name` | `系统管理员` | 显示名 |
| `auth.default_admin.role` | `admin` | 角色，决定管理端菜单权限 |
| `logging.level` | `INFO` | 日志级别：`DEBUG` / `INFO` / `WARNING` / `ERROR` |
| `logging.file` | `""` | 预留字段，当前版本未读取；日志固定写 `backend/logs/backend.log` |
| `frontend` 代理 | — | `vite.config.js` 直接读取本文件的 `frontend.port` / `backend.port` 生成 `/api` 代理，无需额外配置 |

**容器内的路径规则（最容易踩坑）**

```
config.py 位置        -> /app/backend/config.py
PROJECT_ROOT          -> /app
config.yaml 应放在    -> /app/config.yaml        ← Dockerfile / compose / -v 都挂这里
data.dir = ./data     -> /app/data               ← -v 数据卷挂这里
前端静态资源          -> /app/backend/frontend-dist
```

---

## 八、访问地址与账号

前端是 HashRouter，地址格式为 `http://<host>:<port>/#/<route>`。

| 入口 | 地址（Docker 默认） | 本地开发 |
|---|---|---|
| **演示页登录（对外）** | `http://localhost:8300/#/login` | `http://localhost:8300/#/login`（Vite）或 `http://localhost:8301/#/login` |
| **管理端登录** | `http://localhost:8300/#/system/login` | 同上 |
| 门户首页 | `http://localhost:8300/#/u/home` | — |
| 年度报告列表 | `http://localhost:8300/#/u/reports` | — |
| 智能问答 | `http://localhost:8300/#/u/qa` | — |
| 后端 API 文档 | `http://localhost:8300/docs` | `http://localhost:8301/docs` |
| 健康检查 | `http://localhost:8300/api/health` | `http://localhost:8301/api/health` |

> 根路径 `/` 未登录时：管理端路径（`/users`、`/forms`、`/system/*` 等）跳管理端登录页，其余一律跳演示登录页 `/#/login`。`/u/login` 会重定向到 `/#/login`。

### 8.1 管理员账号

| 项 | 值 |
|---|---|
| 用户名 | `admin` |
| 密码 | `123456` |
| 显示名 / 角色 | 系统管理员 / `admin` |
| 来源 | `config.yaml` → `auth.default_admin`，首次启动由 `ensure_default_admin()` 自动创建 |
| API Key | 创建用户时随机生成并写入 `api_keys` 表，管理端「用户管理」可查看 |

- 用户已存在时**不会覆盖密码**，因此修改 `config.yaml` 里的密码对已有库无效。
- 建议正式演示前在管理端「个人资料 / 用户管理」修改密码，或直接删除 `users` 表中 admin 行后重启让其按新配置重建。

### 8.2 演示端账号（经营主体）

演示登录页**不展示账号列表**，账号由 `frontend/src/data/enterpriseUsers.js` 与 `backend/seed_data_files/enterprise_users.json` 定义，共 **16 个**（8 类经营主体各 2 个），统一密码 `123456`：

| 企业类型 | 统一社会信用代码（登录账号） | 企业名称 |
|---|---|---|
| 私营公司 | `91431000MA4L1ABC2K` | 郴州鑫盛电子有限公司 |
| 私营公司 | `91431002MA4P8R9T0W` | 郴州星河科技有限公司 |
| 非私营公司 | `91431000MA4K2D3E4F` | 郴州湘南水务集团有限公司 |
| 私营其他企业 | `91431000MA4M5N6P7Q` | 郴州永信建材经营部（普通合伙） |

其余 12 个账号（非私营其他企业、私营/非私营分支机构、农民专业合作社、个体工商户等）见 `frontend/src/data/enterpriseUsers.js`。

**4 种登录方式（演示逻辑）**

| 方式 | 输入 | 说明 |
|---|---|---|
| 电子营业执照登录 | 扫码（内置 SVG 二维码） | 点击「模拟扫码」直接登录 |
| 联络员登录 | 证件号码 / 姓名 / 手机号 / 验证码 | 仅验证码、无密码；验证码 `123456`，点击「获取验证码」自动填入 |
| 经营者登录 | 统一社会信用代码或注册号 + 身份证号 + 4 位数字字母图形验证码 | 仅限个体工商户；验证码不区分大小写 |
| CA 证书登录 | 环境检测 + 证书信息 | 点击后模拟登录 |

登录后顶部企业名称、统一社会信用代码、企业类型等均读取**管理端用户表**（`/api/users/me`），字段按企业类型联动决定表单分组可见性。

---

## 九、常见问题

1. **`docker load` 后找不到镜像**：`docker save` 保留了原 tag，执行 `docker images | grep chenzhou` 确认，用 `docker tag` 重命名即可。
2. **改了 `config.yaml` 不生效**：确认挂载目标是 `/app/config.yaml` 而非 `/app/backend/config.yaml`；改完需 `docker restart`（配置在进程启动时缓存）。
3. **容器起来后数据每次重置**：检查 `-v` 是否挂到 `/app/data`；`data/` 空目录会在首次启动时建库。
4. **端口冲突**：容器内固定 8301；宿主 8300/8301 被占用时改 `-p` 左侧宿主端口即可，无需改镜像。
5. **智能问答 / 机器人聊天报错**：镜像内 `hermes-agent` 已安装，但 `hermes.home` 若仍是 Windows 路径会找不到智能体配置；挂载真实 Hermes 数据目录并修正配置。基础填报、报告助手不依赖该目录。
6. **健康检查一直 unhealthy**：compose 已改用 `python urllib` 探测（基础镜像没有 curl）；自定义编排时请勿照抄 `curl` 版本。
7. **页面 404 / 白屏**：确认访问地址带 `#`（`/#/login`）；根路径由后端 `StaticFiles(html=True)` 提供 `index.html`。
