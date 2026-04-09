# 白鹿 Web 管理后台使用指南

## 一、访问地址

| 页面 | 地址 | 说明 |
|------|------|------|
| 用户登录 | `http://你的服务器IP:9000/web/login` | 用户查看自己的数据 |
| 管理员后台 | `http://你的服务器IP:9000/web/admin` | 管理员运营中心 |
| 日志监控 | `http://你的服务器IP:9000/web/logs` | 实时日志和错误监控 |

## 二、用户端功能

### 1. 登录方式
1. 在企微中对白鹿说：**「给我查看链接」**
2. 白鹿会回复一个带Token的链接
3. 点击链接自动登录，或手动复制Token到登录页

### 2. 功能页面

| 页面 | 功能 | 路径 |
|------|------|------|
| 📊 概览 | 今日统计、待办进度、连续打卡、情绪曲线 | `/web/dashboard` |
| 📝 速记 | 查看所有Quick-Notes速记记录 | `/web/notes` |
| ✅ 待办 | 待办管理（完成、编辑、删除） | `/web/todos` |
| 📖 日记 | 日报、周报、月报、情绪日记 | `/web/daily` |
| 📁 笔记 | 分类笔记（工作/情感/生活/读书/影视） | `/web/archive` |
| 🧠 记忆 | AI记忆的用户画像和偏好 | `/web/memory` |
| 😊 情绪 | 情绪评分曲线和情绪日记 | `/web/mood` |
| 🎯 决策 | 决策追踪和复盘记录 | `/web/decisions` |
| 🔮 自问 | 深度自问历史记录 | `/web/reflect` |
| 🌱 习惯 | 微习惯实验进度 | `/web/habits` |
| ⚙️ 设置 | 个人信息、推送偏好、AI人格 | `/web/settings` |

## 三、管理员后台功能

### 1. 登录
- 访问 `/web/admin`
- 输入管理员Token（即 `.env` 中的 `ADMIN_TOKEN`）

### 2. 用户运营中心

#### 用户列表
- 查看所有注册用户
- 显示：用户ID、注册时间、最后活跃时间、状态
- 操作：挂起/激活用户

#### 用量监控
- **Token用量趋势**：最近30天的API调用量
- **模型分布**：Flash/Main/Think各模型使用占比
- **延迟分析**：平均响应时间
- **技能热力图**：各Skill调用频率

#### 成本估算
- 本月累计成本
- 预算进度条（超80%告警）

### 3. 日志监控页面 (`/web/logs`)

#### 实时日志流
- 自动刷新（每5秒）
- 级别筛选：INFO / WARN / ERROR
- 关键词搜索

#### 错误聚合
- 按错误类型统计
- 查看详细Traceback
- 最近错误时间

## 四、配置说明

### 环境变量 (`.env`)

```bash
# 管理员配置
ADMIN_TOKEN=your_secure_admin_token_here
ADMIN_USER_ID=你的企微用户ID

# 可选：日志路径
LOG_FILE_BAILU=/app/logs/app.log
```

### Docker部署

日志持久化到宿主机：
```yaml
volumes:
  - ./logs:/app/logs    # 日志持久化
  - ./data:/app/data    # 数据持久化
```

## 五、常见问题

### Q1: 用户无法登录？
- 检查Token是否过期（默认7天）
- 让用户重新在企微说「给我查看链接」

### Q2: 日志文件找不到？
- 检查 `LOG_FILE_BAILU` 路径配置
- 确保 `logs` 目录已挂载到宿主机

### Q3: 管理员Token忘记了？
- 直接修改 `.env` 文件中的 `ADMIN_TOKEN`
- 重启容器生效

## 六、数据目录结构

```
data/
├── _bailu_system/          # 系统数据
│   ├── users.json          # 用户注册表
│   ├── tokens.json         # Web访问令牌
│   └── usage_log.jsonl     # LLM用量日志
│
└── users/{user_id}/        # 用户数据
    ├── 00-Inbox/
    ├── 01-Daily/
    ├── 02-Notes/
    └── _Bailu/             # 系统配置
        ├── memory/
        ├── reflect/
        └── logs/
```
