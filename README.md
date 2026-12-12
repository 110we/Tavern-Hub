# Tavern-Hub · AI 酒馆与调用式 3D 记忆库

**Tavern-Hub** 是一个零外部依赖、前后端一体化的 AI 角色扮演酒馆（类似 SillyTavern），内置**全渠道大模型接入与完整采样参数配置**、**世界书 & 角色卡 V2 兼容**、**声音配置与酒馆氛围音**，以及**调用式 3D 记忆星图（Callable 3D Memory Vault）**。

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
- **五层记忆轨道模型**：🟡 `core` / 🩷 `relationship` / 🔵 `episodic` / 🟣 `lore` / 🟢 `working`
- **可配置检索引擎**：混合/关键词/语义检索、Top-K、阈值、Token 预算、时间衰减、分层权重、注入模板、可选外部 Embedding API、JSON 导入导出。
- **调用式 3D 交互体验（Callable 3D Vault）**：顶栏或 `Ctrl + M` 呼出 3D 星图，支持拖拽旋转缩放、按层级过滤、语义连线、实时检索脉冲高亮、一键调用注入下次对话。

### 4. 声音配置与酒馆环境音效
- **多引擎 TTS 语音合成**：浏览器内置 Web Speech（免费离线）、OpenAI / Edge-TTS 兼容 (`/v1/audio/speech`)、ElevenLabs、本地 GPT-SoVITS / Fish Speech / CosyVoice。
- **角色扮演语音细节**：自动朗读回复、自动过滤 `*动作旁白*` 只读台词、语速/音调/音量调节、按角色绑定专属音色、每条消息一键朗读、以及 **🎤 浏览器语音输入**。
- **零依赖酒馆环境氛围音**：Web Audio API 实时合成 **🌧️ 银雾雨夜 / 🔥 琥珀壁炉 / 🛸 星港穹顶** 三种氛围背景音。

### 5. 三环境一键安装包（Linux / Windows / Android）
```bash
python3 scripts/build_packages.py --version 1.1.0
```

| 平台环境 | 安装包产物 | 安装 / 启动方式 |
| :--- | :--- | :--- |
| **Linux** | `dist/Tavern-Hub-1.1.0-linux.tar.gz` | 解压后运行 `bash install.sh`，随后执行 `tavern-hub` |
| **Windows** | `dist/Tavern-Hub-1.1.0-windows.zip` | 解压后双击 `install.bat`，随后双击桌面 `Tavern-Hub.bat` |
| **Android (Termux / AGY)** | `dist/Tavern-Hub-1.1.0-android-termux.tar.gz` | 解压后运行 `bash install-android.sh`，随后执行 `tavern-hub` 或 `bash ~/tavern-hub/start-android.sh` |

---

## 快速启动与测试

```bash
python3 server.py --host 127.0.0.1 --port 8000
python3 -m unittest discover -s tests -v
```
