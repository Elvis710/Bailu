# 🦌 白鹿 — 多用户 AI 生活助手

> 基于企业微信的 AI 生活助手，温柔体贴、善解人意、细心周到。
> 支持多人共享一套部署，每人拥有独立的数据空间。
> 
> 记速记、管待办、写日记、追情绪、养习惯——通过对话完成一切。

---

## ✨ 功能一览

### 📝 日常记录
- **全类型消息存档**：文字、语音、图片、视频 → 自动存到 Quick-Notes
- **智能分类归档**：自动归类到工作笔记 / 情感日记 / 生活趣事 / 碎碎念
- **语音日记**：长语音（>30秒）自动整理为结构化日记

### ✅ 待办与习惯
- **待办管理**：自然语言增删改查，支持截止日期和精准定时提醒（分钟级）
- **精准提醒**：设定具体时间（如"14:10提醒吃药"），独立 1 分钟检查通道，到点准时推送
- **循环提醒**：每天 / 工作日 / 每周X / 每月X日 / 自定义周期
- **微习惯实验**：基于行为模式自动提议微习惯，触发词检测，实验周期跟踪
- **决策复盘**：记录重要决策，N 天后自动提醒复盘结果

### 📊 复盘与洞察
- **每日打卡**：4 个问题引导复盘，写入日记
- **情绪日记**：每天自动从消息中提取情绪脉络，生成分析
- **日报 / 周报 / 月报**：自动总结、情绪曲线、成长轨迹
- **深度自问（Reflect）**：定期引导深度自我探索，200 题 10 维度
- **主题深潜**：跨时间线搜索全历史，生成深度分析报告

### 🤝 主动陪伴
- **智能关怀**：有事才发，没事不发（五层防骚扰）
- **沉默检测 / 情绪跟进 / 待办轻推**
- **时间胶囊**：早报中回顾 7天/30天/365天 前的记录

### 🌐 Web 查看 & 管理
- 用户 Web 页面：概览、速记、待办、日记、笔记、情绪、习惯、反思、设置
- 管理员后台：用户列表、LLM 用量监控、成本估算、系统配置
- 📖 [查看完整使用指南 →](./docs/admin-guide.md)

---

## 🏗️ 核心架构

```
企业微信 → Flask 网关（解密/去重/ASR/异步转发）
    ↓
brain.process()
    ├── 加载 State + Memory（三级缓存）
    ├── 三层模型路由 → JSON 决策
    │   ├── Flash (Qwen)       — 陪伴关怀、轻量生成
    │   ├── Main  (DeepSeek)   — 日常路由、Skill 分发
    │   └── Think (DeepSeek)   — 深度分析、主题深潜
    ├── Skill 分发 → 执行操作 → 写回数据
    └── Memory 更新 + 决策日志

内置调度器（APScheduler）
    ├── 精准提醒              （每 1 分钟，独立通道）
    ├── 缓存刷新              （每 10 分钟，O-002优化）
    ├── 晨报                  （每天 08:00，高优先级准时推送）
    ├── 待办提醒              （每天 09:00/14:00/18:00）
    ├── 深度自问              （每天 ~20:30）
    ├── 晚间签到              （每天 21:00）
    ├── 周回顾                （每周日 21:30）
    ├── 情绪日记              （每天 22:00）
    ├── 日报生成              （每天 22:30，Flash模型加速）
    └── 月度成长回顾          （每月末 22:00）
```

---

## 📋 完整 Skill 列表

共 **25 个 Skill 命令**，分布在 12 个功能模块中：

| 分类 | Skill | 说明 |
|---|---|---|
| **笔记** | `note.save` | 保存到 Quick-Notes |
| | `classify.archive` | 智能归档（工作/情感/趣事/碎碎念） |
| **打卡** | `checkin.start/answer/skip/cancel` | 每日 4 问打卡流程 |
| **待办** | `todo.add/done/list/edit/delete/remind_cancel` | 待办管理（支持循环/截止日期/精准提醒） |
| **复盘** | `daily.generate` `mood.generate` `weekly.review` `monthly.review` | 日/周/月报 + 情绪日记 |
| **深潜** | `deep.dive` | 跨时间线主题深度分析 |
| **反思** | `reflect.push/answer/skip/history` | 深度自问（200 道题库，10 个维度） |
| **习惯** | `habit.propose/nudge/status/complete` | 微习惯实验（触发词检测 + 周期跟踪） |
| **决策** | `decision.record/review/list` | 决策记录 + 定期复盘 |
| **语音** | `voice.journal` | 长语音自动整理为结构化日记 |
| **设置** | `settings.nickname/ai_name/soul/info/skills` | 个性化设置 + Skill 开关管理 |
| **Web** | `web.token` | 生成 Web 查看链接 |

---

## 🚀 快速开始

### 准备工作

1. **大模型 API Key**：推荐 [DeepSeek](https://platform.deepseek.com/)（性价比高，支持联网搜索）
2. **企业微信应用**：https://work.weixin.qq.com/ 注册企业 → 创建应用 → 记下 Corp ID / AgentId / Secret / Token / EncodingAESKey
3. **服务器**：腾讯云轻量 1C1G 即可

### 可选功能配置

| 功能 | 配置项 | 开通地址 |
|------|--------|----------|
| **联网搜索** | `IQS_API_KEY` | [阿里云信息查询服务](https://help.aliyun.com/zh/iqs/) |
| **天气查询** | `SENIVERSE_KEY` | [心知天气](https://www.seniverse.com/products)（免费版 400次/小时） |
| **语音识别** | `TENCENT_APPID`, `SECRET_ID`, `SECRET_KEY` | [腾讯云 ASR](https://console.cloud.tencent.com/asr) |

> 💡 **配置说明**：
> - **联网搜索**：使用阿里云信息查询服务（IQS），独立 API-KEY，[点击开通](https://help.aliyun.com/zh/iqs/)
> - **语音识别**：`TENCENT_APPID` 是账号的 APPID（纯数字，在右上角账号信息里查看），不是 API 密钥的 AppId

### Docker 部署（推荐）

```bash
# 1. 克隆代码
git clone <your-repo-url>
cd bailu

# 2. 配置环境变量
cp .env.example src/.env
nano src/.env  # 填入你的配置

# 3. 启动服务
cd deploy
docker-compose up -d

# 4. 查看日志
docker-compose logs -f
```

📖 [查看完整部署指南 →](./deploy/README.md)

### 配置企微回调

启动后将公网地址 + `/wework` 填入企微后台「接收消息」的 URL。

### 访问 Web 管理后台

| 页面 | 地址 | 说明 |
|------|------|------|
| 用户登录 | `http://你的服务器IP:9000/web/login` | 查看个人数据 |
| 管理员后台 | `http://你的服务器IP:9000/web/admin` | 运营监控中心 |
| 日志监控 | `http://你的服务器IP:9000/web/logs` | 实时日志查看 |

📖 [查看完整使用指南 →](./docs/admin-guide.md)

---

## 📁 项目结构

```
bailu/
├── deploy/
│   ├── Dockerfile           # Docker 镜像构建
│   └── docker-compose.yml   # Docker Compose 配置
├── src/                     # 核心代码
│   ├── app.py               # Flask 网关 + V8智能调度引擎
│   ├── brain.py             # AI 大脑（O-002/003/004优化）
│   ├── prompts.py           # Prompt 统一管理
│   ├── config.py            # 配置管理
│   ├── user_context.py      # 多用户管理
│   ├── web_routes.py        # Web API + 页面路由
│   ├── memory.py            # 记忆系统（O-003: SWR缓存策略）
│   ├── skill_loader.py      # Skill 自动发现
│   ├── skills/              # 12 个功能模块 → 25 个 Skill
│   ├── web_static/          # Web 前端页面
│   └── .env.example         # 环境变量配置模板
├── deploy/                  # 部署配置
│   ├── Dockerfile
│   ├── docker-compose.yml
│   ├── scheduler/           # SCF 定时调度器
│   └── README.md            # 部署指南
└── README.md                # 本文档
```

---

## 💰 成本估算

以 2-3 人日常使用：

| 项目 | 月费用 |
|---|---|
| DeepSeek API | ¥15-50 |
| 服务器（1C1G） | ¥30-60 |
| 其他（Qwen/ASR/天气） | ¥0-20 |
| **合计** | **¥45-130/月** |

---

## 🔒 数据隔离

- **文件系统**：`users/{user_id}/` 独立目录
- **缓存**：State 缓存按 `user_id` 分区
- **定时任务**：遍历活跃用户逐一执行
- **Web 访问**：Token → user_id 映射，只能查看自己的数据

---

## 📝 License

MIT

---

*温柔陪伴，见证你的每一天 🦌*
