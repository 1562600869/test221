# 社区论坛系统 技术架构文档

## 1. 系统架构

### 1.1 整体架构
采用前后端一体化架构，所有静态资源由Python HTTP服务器直接提供。

```
┌─────────────────┐
│   浏览器客户端   │
│  HTML+CSS+JS   │
└────────┬────────┘
         │ HTTP
         ▼
┌─────────────────┐
│ Python HTTP Server │
│  (http.server)  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   SQLite DB     │
│  (内置FTS5)     │
└─────────────────┘
```

## 2. 后端架构

### 2.1 核心模块
1. **HTTP服务器模块** (`server.py`)
   - 基于 `http.server.BaseHTTPRequestHandler`
   - 路由分发
   - 请求/响应处理
   - Session管理

2. **数据库模块**
   - 基于 `sqlite3`
   - 连接池管理
   - ORM封装
   - FTS5全文检索

3. **业务逻辑模块**
   - 用户认证
   - 帖子管理
   - 回复管理
   - 积分系统
   - 审核系统

### 2.2 API接口设计
```
GET  /api/boards          - 获取版块列表
POST /api/boards          - 创建版块（管理员）
GET  /api/posts           - 获取帖子列表
POST /api/posts           - 发布帖子
GET  /api/posts/:id       - 获取帖子详情
PUT  /api/posts/:id       - 编辑帖子
POST /api/posts/:id/top   - 置顶帖子（管理员）
POST /api/posts/:id/essence - 加精华（管理员）
POST /api/comments        - 发表回复
GET  /api/comments/:id    - 获取回复
POST /api/likes           - 点赞
POST /api/reports         - 举报
POST /api/blocks          - 屏蔽用户
GET  /api/search          - 搜索
POST /api/auth/register   - 注册
POST /api/auth/login      - 登录
POST /api/auth/logout     - 登出
GET  /api/admin/moderate  - 待审核列表
POST /api/admin/approve   - 审核通过
GET  /api/admin/reports   - 举报列表
```

## 3. 前端架构

### 3.1 文件结构
```
/static/
├── css/
│   └── style.css      - 主样式文件
├── js/
│   ├── app.js         - 主应用逻辑
│   ├── api.js         - API封装
│   └── markdown.js    - Markdown解析
└── index.html         - 单页面入口
```

### 3.2 前端核心功能
1. **路由系统**：单页面应用哈希路由
2. **状态管理**：全局状态对象
3. **模板渲染**：字符串模板函数
4. **事件系统**：事件委托
5. **Markdown解析**：轻量级自定义解析器

## 4. 数据库设计

### 4.1 表结构

#### users 用户表
```sql
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    email TEXT,
    avatar TEXT,
    points INTEGER DEFAULT 0,
    is_admin INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### boards 版块表
```sql
CREATE TABLE boards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT,
    icon TEXT,
    sort_order INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### posts 帖子表
```sql
CREATE TABLE posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    board_id INTEGER,
    user_id INTEGER,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    is_top INTEGER DEFAULT 0,
    is_essence INTEGER DEFAULT 0,
    is_approved INTEGER DEFAULT 1,
    view_count INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (board_id) REFERENCES boards(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

#### comments 回复表
```sql
CREATE TABLE comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id INTEGER,
    user_id INTEGER,
    parent_id INTEGER DEFAULT 0,
    level INTEGER DEFAULT 1,
    content TEXT NOT NULL,
    like_count INTEGER DEFAULT 0,
    is_approved INTEGER DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (post_id) REFERENCES posts(id),
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

#### likes 点赞表
```sql
CREATE TABLE likes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    comment_id INTEGER,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, comment_id)
);
```

#### reports 举报表
```sql
CREATE TABLE reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    post_id INTEGER,
    comment_id INTEGER,
    reason TEXT NOT NULL,
    status INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### blocks 屏蔽表
```sql
CREATE TABLE blocks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    blocked_user_id INTEGER,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, blocked_user_id)
);
```

#### edit_history 编辑历史表
```sql
CREATE TABLE edit_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id INTEGER,
    user_id INTEGER,
    old_title TEXT,
    old_content TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### FTS5全文检索表
```sql
CREATE VIRTUAL TABLE fts_posts USING fts5(title, content, post_id);
CREATE VIRTUAL TABLE fts_comments USING fts5(content, comment_id);
```

## 5. 核心业务逻辑

### 5.1 帖子编辑时间限制
```python
def can_edit_post(post_created_time):
    now = datetime.now()
    diff = now - post_created_time
    return diff.total_seconds() < 24 * 3600
```

### 5.2 回复层级限制
- 一级回复：parent_id=0, level=1
- 二级回复：parent_id=一级回复id, level=2
- 三级回复：parent_id=二级回复id, level=3
- 最多3层嵌套

### 5.3 积分规则
- 发帖：+5分
- 回复：+2分
- 被点赞：+1分（每次点赞）

### 5.4 内容审核
- 配置项：`REQUIRE_MODERATION = True`
- 新帖/新回复默认 `is_approved = 0`
- 管理员审核后设置 `is_approved = 1`

## 6. 安全机制

### 6.1 密码加密
使用Python内置的hashlib进行SHA256加密 + salt

### 6.2 Session管理
- 随机生成session_id
- 存储在内存字典中
- 超时自动清理

### 6.3 SQL注入防护
- 全部使用参数化查询
- 禁止字符串拼接SQL

### 6.4 XSS防护
- 前端HTML转义
- Markdown解析过滤危险标签
