# Tavern-Hub · AI 酒馆与调用式 3D 记忆库

**Tavern-Hub** 是一个零外部依赖、前后端一体化的 AI 角色扮演酒馆（类似 SillyTavern），内置**全渠道大模型接入与完整采样参数配置**、**世界书 & 角色卡 V2 兼容**，以及**调用式 3D 记忆星图（Callable 3D Memory Vault）**。

开箱即用，仅需 Python 3.10+ 标准库即可在 Android（Termux / AGY）、Linux、macOS、Windows 上本地运行。

---

## 核心特性

### 1. 全渠道模型与完整参数配置
- **内置 13 种主流模型渠道 + 自定义代理**：
  - OpenAI 兼容协议：OpenAI、DeepSeek、OpenRouter、SiliconFlow（硅基流动）、Moonshot（Kimi）、Qwen（通义千问）、Zhipu（智谱 GLM）、Groq、Ollama（本地）、LM Studio / vLLM（本地）、自定义 OneAPI / NewAPI 代理
  - Anthropic Claude Messages API
  - Google Gemini API
- **完整模型管理**：支持远程拉取 `/models` 模型列表、连接测试、一键切换当前渠道；未填 API Key 时自动进入离线演示模式，可直接体验完整 UI 与 3D 记忆库交互。
- **全套采样参数与预设**：
  - `temperature`、`top_p`、`top_k`、`min_p`、`frequency_penalty`、`presence_penalty`、`repetition_penalty`、`max_tokens`、`context_length`、`stop_sequences`、`stream`（SSE 流式输出）
  - 支持全局 `System Prompt` 与后置引导 `Post-History Instructions`（JB / 风格控制），可多套预设自由切换。

### 2. 酒馆角色扮演生态
- **角色卡管理**：创建、编辑、切换角色卡，完整支持 **SillyTavern `chara_card_v2` JSON 导入与导出**。
- **多会话与消息操作**：每个角色支持独立多会话，支持消息编辑、删除与重新生成（Regenerate）。
- **用户人设（Persona）与世界书（Lorebook）**：按关键词自动触发世界书条目并按优先级注入上下文。

### 3. 记忆库配置 + 调用式 3D 记忆星图
- **五层记忆轨道模型**：
  - 🟡 `core`（核心设定 · 内核轨）
  - 🩷 `relationship`（关系羁绊 · 第二轨）
  - 🔵 `episodic`（情景记忆 · 第三轨）
  - 🟣 `lore`（世界知识 · 第四轨）
  - 🟢 `working`（短期工作 · 外层轨）
- **可配置检索引擎**：
  - 支持 `hybrid`（混合）/ `keyword`（关键词）/ `semantic`（语义）三种检索模式
  - 支持配置 Top-K、最低相关阈值、最大注入 Token 预算、时间衰减系数、分层权重、注入模板
  - 默认零依赖本地中英文分词 + TF-IDF 余弦相似度，也支持开启外部 OpenAI 兼容 Embedding API
  - 支持自动召回、自动事实提取以及记忆库 JSON 导入/导出
- **调用式 3D 交互体验（Callable 3D Vault）**：
  - 随时点击顶栏 **「🧊 调用 3D 记忆库」** 或按 **`Ctrl + M`** 呼出 3D 星图（支持浮窗与全屏切换）
  - 原生 HTML5 Canvas 3D 透视渲染（零 CDN 依赖）：支持鼠标/触屏拖拽旋转、滚轮缩放、惯性平滑移动、按层级过滤星轨、显示语义关联能量连线
  - **实时调用注入**：在 3D 界面输入关键词实时检索，命中节点脉冲高亮并聚焦视角；点击任意 3D 节点可查看详情、编辑、置顶，或点击 **「⚡ 立即调用到下次对话」** 强制注入下一轮上下文
  - **对话联动**：AI 每轮回复都会展示实际调用的 3D 记忆节点标签，点击标签可直接飞跃聚焦到对应 3D 节点。

---

## 目录结构

```text
Tavern-Hub/
├── server.py                  # 启动入口 (默认 127.0.0.1:8000)
├── start.sh                   # 一键启动脚本
├── backend/
│   ├── db.py                  # SQLite 持久化层与内置初始化数据
│   ├── models_provider.py     # 多协议大模型统一适配器 (OpenAI/Anthropic/Gemini + SSE)
│   ├── memory_engine.py       # 5层记忆库混合检索引擎、3D星轨布局与语义边图
│   └── app.py                 # REST API、SSE 流式对话与静态前端服务
├── frontend/
│   ├── index.html             # 酒馆主界面与调用式 3D 记忆星图浮窗
│   ├── css/style.css          # 深色赛博酒馆样式（适配桌面与手机竖屏）
│   └── js/
│       ├── api.js             # REST 与 SSE 流式客户端
│       ├── memory3d.js        # 零依赖 Canvas 3D 记忆星图引擎
│       └── app.js             # 主控制器
└── tests/
    └── test_tavern_hub.py     # 单元测试与端到端 API 回归测试
```

---

## 快速启动

```bash
# 直接启动（默认监听 127.0.0.1:8000）
python3 server.py

# 或自定义端口
python3 server.py --host 127.0.0.1 --port 8000
# 或使用脚本
bash start.sh
```

启动后在浏览器打开 `http://127.0.0.1:8000/` 即可使用。

## 运行测试

```bash
python3 -m unittest discover -s tests -v
```
