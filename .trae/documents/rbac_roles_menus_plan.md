# RBAC 角色/菜单管理 实施计划

## Context

当前 `users.role` 是纯字符串（`'user'`/`'admin'`/`agent_admin`/`model_admin`/`bot_admin`/`form_admin`/`supervisor` 等），没有任何角色表和菜单授权机制：

- 前端菜单（[Layout.jsx](file:///e:/project_git/chenzhou-demo/frontend/src/components/Layout.jsx)）是硬编码的 `menuItems`。
- 后端鉴权全部是 `make_apikey_dependency(roles=('admin', 'agent_admin'))` 这类硬编码白名单。

需求：
1. 用户角色初始化数据只保留「普通用户」（`user`）和「超级管理员」（`admin`），删除/收敛其它历史角色。
2. 新增「角色管理」菜单：支持角色的增/改/删/授权菜单权限。
3. 超管看全部菜单；其他角色只能访问其菜单授权集合内的菜单。

## 设计总览

### 数据模型（新增 2 张表）

`backend/database.py` SCHEMA 中追加：

```sql
CREATE TABLE IF NOT EXISTS roles (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL UNIQUE,
    description   TEXT DEFAULT '',
    is_system     INTEGER DEFAULT 0,   -- 1=内置角色，不可删除
    created_at    TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS role_menus (
    role_id       INTEGER NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    menu_key      TEXT NOT NULL,        -- 路由 key，比如 /filling、/qa、/users
    PRIMARY KEY (role_id, menu_key)
);
```

`users.role` 保持 TEXT 不变，值存 `roles.name`（admin / user / 自定义角色名）。这样无需改现有写 `users.role` 的代码。

### 菜单点(seed)

菜单以「路由 key + 标签」清单维护在后端，单一来源：

`backend/services/role_service.py` 内常量：

```python
MENU_REGISTRY = [
  # key           parent      label
  ('/filled',     None,       '智能填报'),
  ...
]
```

超管（`admin`）隐式访问全部，无需写入 `role_menus`。`user` 角色默认菜单清单（可被角色管理页调整）写在 seed 中：通常是 `/qa` + `/users/records`。

### Backend 改动

**1. `backend/database.py`**
- `SCHEMA` 追加 `roles` / `role_menus` 两张表（`CREATE TABLE IF NOT EXISTS`，幂等）。
- `_migrate()` 中追加一次性迁移（用 `PRAGMA user_version` 或检测 `roles` 表是否空）：
  1. 初始化 `roles` 表：插入 `admin`（超级管理员, is_system=1）和 `user`(普通用户, is_system=0)。
  2. 把现有 `users.role` 中除 `admin`/`user` 之外的旧角色（`agent_admin`、`model_admin`、`bot_admin`、`form_admin`、`supervisor` 等）全部 `UPDATE` 成 `'user'`。
  3. 给 `user` 角色写默认 `role_menus`（填空即可；后续角色管理页可改）。

**2. 新文件 `backend/services/role_service.py`**

提供：
- `MENU_REGISTRY`: 所有可授权菜单清单 `(key, parent, label)`。
- `list_roles() -> list[dict]`：返回 `[{id, name, description, is_system, menu_keys, assigned_user_count}]`。
- `get_role(name)`。
- `create_role(name, description, menu_keys)`：校验 name 不重复。
- `update_role(name, description, menu_keys)`：原子替换 `role_menus`。
- `delete_role(name)`：`is_system` 角色拒绝删除；若仍有用户该角色拒绝。
- `get_user_menu_keys(role_name) -> list[str]`：超管返回 ` MENU_REGISTRY` 的全集；其它角色查 `role_menus`。

**3. 新文件 `backend/api/routes_roles.py`**

```
GET    /api/roles                              角色列表（含 menu_keys + 角色用户数）
POST   /api/roles                              创建
PUT    /api/roles/{name}                       修改（描述/菜单）
DELETE /api/roles/{name}                       删除
GET    /api/roles/menus                        返回 MENU_REGISTRY（前端树状展示授权用）
GET    /api/roles/me-menus                     当前用户可见菜单（受 role_menus 约束；admin 返回全集）
GET    /api/menu-tree                          前端左侧菜单树（按角色过滤后返回）
```

全部用 `make_apikey_dependency(roles=('admin',))`，`me-menus`/`menu-tree` 使用 `require_apikey`（无角色限制，所有登录用户都可看自己可见菜单）。

**4. `backend/app.py`** 注册 `routes_roles.router`。

**5. `backend/services/auth.py`**
- `login()` / 任何把 user 返回给前端的入口（`get_me`、`register` 返回）：在返回值中追加 `'menu_keys'`，调用 `role_service.get_user_menu_keys(user['role'])`，让前端 localStorage 与 Context 同步拥有菜单权限。

**6. `backend/app.py` 中 `GET /api/users/me`（cookie 鉴权那条）** 同样追加 `menu_keys`。

### Frontend 改动

**1. `frontend/src/services/api.js`** 新增 `apiClient.roles` 一组（list/create/update/delete/menus/meMenus/menusTree）。

**2. `frontend/src/context/index.jsx`**
- `AuthContext` 暴露 `menus: string[]`（当前用户可见路由 key 集合）。
- `TAB_ITEMS` 改为常量，但 Layout 中渲染要按 `menus` 过滤。

**3. `frontend/src/components/Layout.jsx`**
- `menuItems` 改成从 `apiClient.menusTree()` 拿到（仅首次登录拉一次，缓存在 `useState`）。返回结构 `[{group, label, icon, children: [{key, label, icon}]}]`。
- 渲染前用 `useAuth().menus` 过滤 `children`。超管返回全集，自然看到全部。
- 「用户中心」分组更名为「用户画像」；「管理配置」更名为「系统配置」；「角色管理」(`/roles`) 加入「系统配置」分组；用户管理(`/users`) 也归到「系统配置」分组。

新菜单结构（以超管视角）：
- 场景体验（group）
  - 工作台 `/`
  - 智能填报 `/filling`
  - 智能问答 `/qa`
- 系统配置（group）
  - 填报表单 `/forms`
  - 机器人 `/bots`
  - 智能体 `/agents`
  - 模型库 `/models`
  - 用户管理 `/users`         （从"用户中心"挪过来）
  - **角色管理 `/roles`**     （新增）
- 用户画像（group）
  - 我的信息 `/users/mine`
  - 历史填报 `/users/records`

**4. 新页面 `frontend/src/pages/RolePage.jsx`**：
- 顶部：刷新 + 新建角色按钮
- 表格列：角色名 / 描述 / 类型(系统/自定义 Tag) / 关联用户数 / 菜单数 / 操作（编辑、删除）
- 编辑/新建 Modal：表单（角色名 + 描述 + 菜单 Tree 勾选），菜单源 `apiClient.menusTree()`，回显时按 `menu_keys` 选中。
- 系统角色（`is_system=1`，即 `admin`、`user`）禁删；`admin` 菜单树锁定为全选且不可改。

**5. `frontend/src/App.jsx`** 增加 `Route '/roles': <RolePage />`。

**6. `frontend/src/context/index.jsx` 的 `TAB_ITEMS`** 增加 `{ key: '/roles', label: '角色管理', icon: '🛡', title: '角色管理' }`。

### 路由守卫（细粒度可选，先做菜单级）

第一阶段只做**菜单可见性控制**（后端 `me-menus` 约束），不做 API 级拦截——因为功能上"鉴权放行"是现有 `make_apikey_dependency` 白名单的职责，与菜单授权是两套维度。这样改动最小、行为可预期。

### 存量角色清理

- `users.role` 在 `admin`/`user` 之外的历史值（来自旧 seed 或手工设置）在 `_migrate` 中一次性收敛成 `user`，避免后续 `role_menus` 查不到那条记录时全部菜单变空。
- `backend/seed_data.py` 中 7 个 `CORP_USERS`/`PERSONAL_USERS` 的 `'role': 'user'` 不变（本来就是目标态）。

## 关键文件清单

### 改
- `backend/database.py` — SCHEMA / `_migrate`
- `backend/app.py` — 注册 router；`/api/users/me`（cookie 版）返回增加 `menu_keys`
- `backend/services/auth.py` — `login`/`register`/`get_user_by_api_key` 返回体增加 `menu_keys`（只在新建 `role_service` 后接入）
- `backend/api/routes_auth.py` — `get_me` 增加 `menu_keys` 字段
- `frontend/src/services/api.js`
- `frontend/src/context/index.jsx` — `AuthContext.menus` + `TAB_ITEMS` 增加 `/roles`
- `frontend/src/components/Layout.jsx` — 用远端菜单树 + `useAuth().menus` 过滤
- `frontend/src/pages/UserPage.jsx` — `ROLE_LABELS`/`ROLE_COLORS` 收敛成 `{admin, user}`；角色字段改为 `apiClient.roles.list()` 动态下拉
- `frontend/src/App.jsx` — 增加 `/roles` 路由

### 新增
- `backend/services/role_service.py`
- `backend/api/routes_roles.py`
- `frontend/src/pages/RolePage.jsx`

## 验证

1. 用 `python run_backend.py` 启动后端。
2. POST `POST /api/auth/login` 登录 admin → 检查返回体里 `menu_keys` 长度 == `MENU_REGISTRY` 全集；`user` 登录 → 返回默认子集。
3. 前端登录 admin：左侧菜单显示「系统配置 → 角色管理」「用户画像」（验证菜单重命名）；普通用户登录：看不到系统配置下未授权项。
4. 角色管理页：新建角色 `test_role`，勾选 `/qa` + `/users/records`；建一个用户对应角色，登录后左侧只见工作台 + 智能问答 + 历史填报。
5. 删除角色时的边界：超管/普通用户隐藏删除按钮；系统角色禁用删除；该角色还有用户绑定 → 后端拒绝 400。
6. 启动前备份 old `data/app.db`，验证一次性迁移只跑一次（重启后 `roles` 表行数不变，旧角色已收敛为 `user`）。
