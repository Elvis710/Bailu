# 🚀 白鹿 部署指南

> 本文档涵盖 Docker 部署、腾讯云 SCF 部署、以及定时调度器配置。

---

## 📋 环境变量配置

在 `src/.env` 文件中配置以下变量：

```bash
# ============ 大模型 API ============
# DeepSeek (主模型，用于日常路由和深度思考)
DEEPSEEK_API_KEY=your_deepseek_key
DEEPSEEK_BASE_URL=https://api.deepseek.com/v1
DEEPSEEK_MODEL=deepseek-v3.2

# Qwen Flash (极速模型，用于陪伴关怀和轻量生成)
# O-002优化：配置此项可大幅降低响应延迟
QWEN_API_KEY=your_qwen_key
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
QWEN_MODEL=qwen-flash

# Qwen VL (视觉理解，可选)
QWEN_VL_MODEL=qwen-vl-max

# ============ 企业微信 ============
WEWORK_CORP_ID=your_corp_id
WEWORK_AGENT_ID=your_agent_id
WEWORK_CORP_SECRET=your_secret
WEWORK_TOKEN=your_token
WEWORK_ENCODING_AES_KEY=your_aes_key

# ============ 阿里云信息查询服务 IQS (联网搜索) ============
# 开通地址：https://help.aliyun.com/zh/iqs/
# 推荐使用 Generic 引擎，支持实时联网搜索
IQS_API_KEY=your_iqs_api_key

# ============ 腾讯云 ASR (语音转文字) ============
# 开通地址：https://console.cloud.tencent.com/asr
# ⚠️ TENCENT_APPID 是账号的 APPID（纯数字，在右上角账号信息里查看）
TENCENT_APPID=your_appid
TENCENT_SECRET_ID=your_secret_id
TENCENT_SECRET_KEY=your_secret_key

# ============ 心知天气 ============
# 开通地址：https://www.seniverse.com/products（免费版 400次/小时）
SENIVERSE_KEY=your_weather_key
WEATHER_CITY=北京

# ============ 数据存储 ============
# 本地模式：留空或填 local
# OneDrive模式：填 onedrive
STORAGE_MODE=local
DATA_DIR=/app/data

# OneDrive 配置（如使用 OneDrive 存储）
ONEDRIVE_CLIENT_ID=your_client_id
ONEDRIVE_CLIENT_SECRET=your_client_secret
ONEDRIVE_REDIRECT_URI=http://localhost:9000/web/onedrive/callback
ONEDRIVE_REFRESH_TOKEN=your_refresh_token

# ============ 可选功能开关 ============
# 调试模式
DEBUG=false
```

---

## 🐳 Docker 部署（推荐）

### 1. 准备工作

```bash
# 克隆代码
git clone <your-repo-url>
cd bailu

# 配置环境变量
cp .env.example src/.env
nano src/.env  # 填入你的配置
```

### 2. 启动服务

```bash
cd deploy
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

### 3. 配置企业微信回调

启动后将公网地址 + `/wework` 填入企微后台「接收消息」的 URL。

例如：`https://your-domain.com/wework`

---

## ☁️ 腾讯云 SCF 部署

### 方案一：Web 函数（主服务）

1. 创建 SCF Web 函数
2. 运行环境：Python 3.9
3. 上传代码或关联 Git 仓库
4. 配置环境变量（同上）
5. 开启公网访问，记录 URL

### 方案二：Event 函数（定时调度器）

见 `deploy/scheduler/` 目录：

```bash
cd deploy/scheduler

# 安装 Serverless Framework
npm install -g serverless

# 配置环境变量
export BAILU_SYSTEM_URL=https://your-scf-url.tencentscf.com/system

# 部署
sls deploy
```

**定时触发器配置：**

| 任务 | Cron 表达式 | 说明 |
|------|-------------|------|
| 缓存刷新 | `0 */10 * * * ? *` | 每10分钟（O-002优化） |
| 晨报推送 | `0 0 8 * * ? *` | 每天 08:00 |
| 晚间打卡 | `0 0 21 * * ? *` | 每天 21:00 |
| 待办提醒 | `0 0 9,14,18 * * ? *` | 每天 9/14/18点 |
| 情绪日记 | `0 0 22 * * ? *` | 每天 22:00 |
| 日报生成 | `0 30 22 * * ? *` | 每天 22:30 |
| 周回顾 | `0 30 21 ? * 1 *` | 每周日 21:30 |
| 月度回顾 | `0 0 22 L * ? *` | 每月最后一天 22:00 |

---

## ⚡ 性能优化（O-002 / O-003）

### O-002: 异步保存优化

- **Quick-Notes 写入**：改为 fire-and-forget 后台线程
- **State/Memory 保存**：用户收到回复后异步保存，不等结果
- **效果**：用户感知延迟 = 纯 LLM 时间（5-8秒），不再叠加保存时间

### O-003: SWR 缓存策略

- **Memory 缓存**：TTL 5分钟 → SWR 窗口 10分钟
- **State 缓存**：TTL 1分钟 → SWR 窗口 2分钟
- **效果**：首次请求直接返回缓存（<1ms），后台异步刷新

### 配置建议

1. **强烈建议配置 `QWEN_API_KEY`**：Flash 模型响应速度是 DeepSeek 的 5-10 倍
2. **Docker 部署推荐**：1C1G 配置即可流畅运行
3. **SCF 部署注意**：内存建议 512MB+，超时时间 60秒+

---

## 🔧 故障排查

### 问题：AI 回复延迟高（>10秒）

**排查步骤：**
1. 检查是否配置了 `QWEN_API_KEY`（Flash 模型可大幅降低延迟）
2. 查看日志 `[Brain][耗时]` 确认瓶颈在哪一步
3. 检查网络连接（DeepSeek API 偶尔不稳定）
4. 如 Qwen 持续超时，系统会自动降级到 DeepSeek（O-004优化）

### 问题：晨报没有准时推送

**排查步骤：**
1. 检查调度器是否正常运行（查看 SCF 日志或 Docker 日志）
2. 确认 `SCHEDULER_TICK_MINUTES=10` 配置已生效
3. 检查用户设置中的起床时间是否正确

### 问题：数据没有保存

**排查步骤：**
1. 检查 `DATA_DIR` 是否有写入权限
2. 查看日志 `[Brain][AsyncSave]` 是否有保存失败错误
3. 检查存储模式（local/onedrive）配置是否正确

---

## 📁 目录结构

```
deploy/
├── Dockerfile              # Docker 镜像构建
├── docker-compose.yml      # Docker Compose 配置
├── scf_bootstrap           # SCF 启动脚本
├── scheduler/              # 定时调度器（SCF Event 函数）
│   ├── index.py           # 调度器入口
│   ├── serverless.yml     # Serverless Framework 配置
│   └── requirements.txt   # 依赖
└── README.md              # 本文档
```

---

*温柔陪伴，见证你的每一天 🦌*
