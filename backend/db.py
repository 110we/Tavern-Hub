"""SQLite storage layer and default seed data for Tavern-Hub."""

from __future__ import annotations

from contextlib import contextmanager
import json
import os
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB_PATH = Path(
    os.environ.get(
        "TAVERN_HUB_DB",
        str(Path(__file__).resolve().parent.parent / "data" / "tavern_hub.db"),
    )
)

DEFAULT_PROVIDERS: list[dict[str, Any]] = [
    {
        "id": "openai",
        "name": "OpenAI",
        "protocol": "openai",
        "base_url": "https://api.openai.com/v1",
        "api_key": "",
        "model": "gpt-4o-mini",
        "available_models": ["gpt-4o", "gpt-4o-mini", "gpt-4.1", "o3-mini"],
        "is_active": 1,
    },
    {
        "id": "deepseek",
        "name": "DeepSeek",
        "protocol": "openai",
        "base_url": "https://api.deepseek.com/v1",
        "api_key": "",
        "model": "deepseek-chat",
        "available_models": ["deepseek-chat", "deepseek-reasoner"],
        "is_active": 0,
    },
    {
        "id": "anthropic",
        "name": "Anthropic Claude",
        "protocol": "anthropic",
        "base_url": "https://api.anthropic.com/v1",
        "api_key": "",
        "model": "claude-3-7-sonnet-20250219",
        "available_models": [
            "claude-3-7-sonnet-20250219",
            "claude-3-5-sonnet-20241022",
            "claude-3-5-haiku-20241022",
        ],
        "is_active": 0,
    },
    {
        "id": "gemini",
        "name": "Google Gemini",
        "protocol": "gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "api_key": "",
        "model": "gemini-2.5-flash",
        "available_models": ["gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.0-flash"],
        "is_active": 0,
    },
    {
        "id": "openrouter",
        "name": "OpenRouter",
        "protocol": "openai",
        "base_url": "https://openrouter.ai/api/v1",
        "api_key": "",
        "model": "anthropic/claude-3.5-sonnet",
        "available_models": [
            "anthropic/claude-3.5-sonnet",
            "openai/gpt-4o",
            "deepseek/deepseek-chat",
            "google/gemini-2.5-flash",
        ],
        "is_active": 0,
    },
    {
        "id": "siliconflow",
        "name": "SiliconFlow (硅基流动)",
        "protocol": "openai",
        "base_url": "https://api.siliconflow.cn/v1",
        "api_key": "",
        "model": "Qwen/Qwen2.5-72B-Instruct",
        "available_models": [
            "Qwen/Qwen2.5-72B-Instruct",
            "deepseek-ai/DeepSeek-V3",
            "deepseek-ai/DeepSeek-R1",
        ],
        "is_active": 0,
    },
    {
        "id": "moonshot",
        "name": "Moonshot (Kimi)",
        "protocol": "openai",
        "base_url": "https://api.moonshot.cn/v1",
        "api_key": "",
        "model": "moonshot-v1-32k",
        "available_models": ["moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k"],
        "is_active": 0,
    },
    {
        "id": "qwen",
        "name": "Qwen (通义千问)",
        "protocol": "openai",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "api_key": "",
        "model": "qwen-plus",
        "available_models": ["qwen-max", "qwen-plus", "qwen-turbo"],
        "is_active": 0,
    },
    {
        "id": "zhipu",
        "name": "Zhipu (智谱 GLM)",
        "protocol": "openai",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "api_key": "",
        "model": "glm-4-plus",
        "available_models": ["glm-4-plus", "glm-4-air", "glm-4-flash"],
        "is_active": 0,
    },
    {
        "id": "groq",
        "name": "Groq",
        "protocol": "openai",
        "base_url": "https://api.groq.com/openai/v1",
        "api_key": "",
        "model": "llama-3.3-70b-versatile",
        "available_models": ["llama-3.3-70b-versatile", "mixtral-8x7b-32768"],
        "is_active": 0,
    },
    {
        "id": "ollama",
        "name": "Ollama (本地)",
        "protocol": "openai",
        "base_url": "http://127.0.0.1:11434/v1",
        "api_key": "ollama",
        "model": "qwen2.5:7b",
        "available_models": ["qwen2.5:7b", "llama3.1:8b", "deepseek-r1:8b"],
        "is_active": 0,
    },
    {
        "id": "lmstudio",
        "name": "LM Studio / vLLM (本地)",
        "protocol": "openai",
        "base_url": "http://127.0.0.1:1234/v1",
        "api_key": "lm-studio",
        "model": "local-model",
        "available_models": ["local-model"],
        "is_active": 0,
    },
    {
        "id": "custom",
        "name": "自定义代理 (OneAPI / NewAPI)",
        "protocol": "openai",
        "base_url": "https://your-proxy.example.com/v1",
        "api_key": "",
        "model": "gpt-4o",
        "available_models": ["gpt-4o"],
        "is_active": 0,
    },
]

DEFAULT_PRESETS: list[dict[str, Any]] = [
    {
        "id": "preset-rp-balanced",
        "name": "酒馆沉浸角色扮演（均衡）",
        "is_active": 1,
        "system_prompt": (
            "你正在进行沉浸式角色扮演。请严格保持角色设定、口吻与记忆连续性，"
            "结合环境描写与对话自然推进剧情，不要替用户决定行动或台词。"
        ),
        "post_history_instructions": (
            "[系统提示] 优先参考被调用的记忆库节点与世界书设定，保持细节一致。"
        ),
        "params": {
            "temperature": 0.85,
            "top_p": 0.92,
            "top_k": 40,
            "min_p": 0.05,
            "frequency_penalty": 0.1,
            "presence_penalty": 0.1,
            "repetition_penalty": 1.08,
            "max_tokens": 1024,
            "context_length": 16384,
            "stop_sequences": [],
            "stream": True,
        },
    },
    {
        "id": "preset-novel-creative",
        "name": "长文小说创作（高创意）",
        "is_active": 0,
        "system_prompt": (
            "以细腻的文学笔触描写感官细节、光影氛围与人物心理，节奏舒缓且富有画面感。"
        ),
        "post_history_instructions": (
            "[写作指导] 每次回复注重场景连贯与伏笔呼应。"
        ),
        "params": {
            "temperature": 1.05,
            "top_p": 0.95,
            "top_k": 60,
            "min_p": 0.03,
            "frequency_penalty": 0.2,
            "presence_penalty": 0.15,
            "repetition_penalty": 1.12,
            "max_tokens": 2048,
            "context_length": 32768,
            "stop_sequences": [],
            "stream": True,
        },
    },
    {
        "id": "preset-precise",
        "name": "理性精准问答（低温度）",
        "is_active": 0,
        "system_prompt": "清晰、严谨、结构化地回答用户问题，优先引用已有记忆库中的事实。",
        "post_history_instructions": "",
        "params": {
            "temperature": 0.3,
            "top_p": 0.85,
            "top_k": 20,
            "min_p": 0.0,
            "frequency_penalty": 0.0,
            "presence_penalty": 0.0,
            "repetition_penalty": 1.0,
            "max_tokens": 1536,
            "context_length": 16384,
            "stop_sequences": [],
            "stream": True,
        },
    },
]

DEFAULT_MEMORY_CONFIG: dict[str, Any] = {
    "enabled": True,
    "auto_recall": True,
    "auto_extract": True,
    "retrieval_mode": "hybrid",  # hybrid | keyword | semantic
    "top_k": 5,
    "min_score": 0.12,
    "max_inject_tokens": 1200,
    "time_decay": 0.05,
    "embedding_enabled": False,
    "embedding_base_url": "https://api.openai.com/v1",
    "embedding_api_key": "",
    "embedding_model": "text-embedding-3-small",
    "inject_template": "【调用式 3D 记忆库召回】\n{memories}",
    "layer_weights": {
        "core": 1.35,
        "relationship": 1.20,
        "episodic": 1.05,
        "lore": 1.00,
        "working": 0.95,
    },
    "visual_3d": {
        "auto_rotate": True,
        "show_edges": True,
        "show_labels": True,
        "pulse_on_recall": True,
        "orbit_speed": 0.35,
    },
}

SEED_CHARACTER = {
    "id": "char-iris-tavern",
    "name": "艾莉丝 · 星港酒馆老板娘",
    "avatar": "anime:iris",
    "tagline": "银雾星港「琥珀灯塔酒馆」主理人，掌握星域情报与古老记忆晶核",
    "description": (
        "艾莉丝经营着位于轨道空间站第七区的琥珀灯塔酒馆。她留着微卷的银色短发，"
        "总穿着深蓝丝绒马甲，擅长调配带有星尘微光的特饮。她温和机敏，记性极好，"
        "酒馆吧台下方藏着一台全息 3D 记忆星图，用来存放来往旅人的秘密与委托。"
    ),
    "personality": "从容、敏锐、带一点温柔的幽默感，对熟客非常护短。",
    "scenario": "夜色降临，银雾星港的霓虹透过落地窗洒在胡桃木吧台上，琥珀灯塔酒馆正放着舒缓的爵士乐。",
    "first_message": (
        "*吧台后的暖金色吊灯轻轻晃动，艾莉丝擦拭着一只水晶杯，抬眼朝你微笑。*\n\n"
        "「欢迎回到琥珀灯塔，旅人。外面的星港起雾了吧？今晚想喝点什么，还是顺便调出 3D 记忆星图，查查我们上次留下的线索？」"
    ),
    "alternate_greetings": [
        "*全息星图在吧台上方缓缓旋转，数枚金色记忆节点亮起微光。*\n\n「你来得正好，记忆库刚同步完最新一批星港传闻，要现在调用吗？」"
    ],
    "tags": ["酒馆", "科幻", "情报", "默认角色"],
}

SEED_PERSONA = {
    "id": "persona-traveler",
    "name": "星港旅人",
    "avatar": "anime:traveler",
    "tagline": "常驻琥珀灯塔酒馆的独立调查员",
    "description": "常驻琥珀灯塔酒馆的独立调查员，擅长在星域间收集失落记忆碎片。",
    "is_active": 1,
}

SEED_LOREBOOKS = [
    {
        "id": "lore-amber-tavern",
        "name": "琥珀灯塔酒馆",
        "keywords": ["琥珀灯塔", "酒馆", "吧台", "第七区"],
        "content": "琥珀灯塔酒馆位于银雾星港第七区，是中立情报交换点，禁止在室内动武，吧台内置调用式 3D 记忆星图终端。",
        "enabled": 1,
        "priority": 100,
    },
    {
        "id": "lore-memory-crystal",
        "name": "全息记忆星图",
        "keywords": ["记忆星图", "记忆库", "晶核", "3D", "调用"],
        "content": "全息记忆星图将记忆按核心、关系、情景、世界观、短期五层轨道投影在三维空间中，可按关键词或语义实时唤起并注入对话。",
        "enabled": 1,
        "priority": 90,
    },
]

SEED_MEMORIES = [
    {
        "id": "mem-core-01",
        "title": "琥珀灯塔酒馆中立誓约",
        "content": "任何踏入琥珀灯塔酒馆的访客都受中立协议保护，情报交易以信任或记忆碎片结算。",
        "layer": "core",
        "tags": ["酒馆", "规则", "中立"],
        "importance": 0.98,
        "pinned": 1,
    },
    {
        "id": "mem-core-02",
        "title": "艾莉丝的银蓝特调习惯",
        "content": "艾莉丝会记住每位常客的口味偏好；旅人偏爱少冰的「星尘琥珀」，每次回来她都会提前温杯。",
        "layer": "core",
        "tags": ["艾莉丝", "特调", "习惯"],
        "importance": 0.90,
        "pinned": 0,
    },
    {
        "id": "mem-rel-01",
        "title": "与旅人的初次合作",
        "content": "三个月前旅人帮艾莉丝修好了吧台下方的 3D 记忆晶核投影仪，从此成为酒馆最信任的伙伴。",
        "layer": "relationship",
        "tags": ["旅人", "信任", "3D记忆库"],
        "importance": 0.92,
        "pinned": 0,
    },
    {
        "id": "mem-rel-02",
        "title": "暗号「雾散见灯」",
        "content": "当旅人说出暗号「雾散见灯」时，艾莉丝会开启地下档案室并调出加密记忆层。",
        "layer": "relationship",
        "tags": ["暗号", "加密", "档案室"],
        "importance": 0.85,
        "pinned": 0,
    },
    {
        "id": "mem-epi-01",
        "title": "雨夜失落航图委托",
        "content": "上周雨夜一位穿灰色风衣的船长留下了半张破损的星域航图，声称另一半藏在旧灯塔遗迹。",
        "layer": "episodic",
        "tags": ["航图", "委托", "线索"],
        "importance": 0.82,
        "pinned": 0,
    },
    {
        "id": "mem-epi-02",
        "title": "七号泊位异常信号",
        "content": "昨晚星港七号泊位检测到短暂的脉冲频率，与失落记忆晶核的共振频率高度吻合。",
        "layer": "episodic",
        "tags": ["泊位", "信号", "晶核"],
        "importance": 0.78,
        "pinned": 0,
    },
    {
        "id": "mem-lore-01",
        "title": "银雾星港三层架构",
        "content": "银雾星港分为上层观测穹顶、中层商业港湾（第七区所在地）和下层旧引擎维护通道。",
        "layer": "lore",
        "tags": ["银雾星港", "地理", "世界观"],
        "importance": 0.80,
        "pinned": 0,
    },
    {
        "id": "mem-work-01",
        "title": "当前待办：核对航图坐标",
        "content": "今晚准备和艾莉丝一起比对破损航图与七号泊位信号的坐标交点。",
        "layer": "working",
        "tags": ["待办", "航图", "坐标"],
        "importance": 0.75,
        "pinned": 0,
    },
]


class Database:
    """Thread-safe SQLite manager for Tavern-Hub."""

    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()
        self._seed_defaults()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS providers (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    protocol TEXT NOT NULL DEFAULT 'openai',
                    base_url TEXT NOT NULL,
                    api_key TEXT NOT NULL DEFAULT '',
                    model TEXT NOT NULL,
                    available_models TEXT NOT NULL DEFAULT '[]',
                    extra_headers TEXT NOT NULL DEFAULT '{}',
                    is_active INTEGER NOT NULL DEFAULT 0,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS presets (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    system_prompt TEXT NOT NULL DEFAULT '',
                    post_history_instructions TEXT NOT NULL DEFAULT '',
                    params TEXT NOT NULL DEFAULT '{}',
                    is_active INTEGER NOT NULL DEFAULT 0,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS characters (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    avatar TEXT NOT NULL DEFAULT 'anime:iris',
                    background TEXT NOT NULL DEFAULT '',
                    tagline TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '',
                    personality TEXT NOT NULL DEFAULT '',
                    scenario TEXT NOT NULL DEFAULT '',
                    first_message TEXT NOT NULL DEFAULT '',
                    alternate_greetings TEXT NOT NULL DEFAULT '[]',
                    tags TEXT NOT NULL DEFAULT '[]',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS personas (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    avatar TEXT NOT NULL DEFAULT 'anime:traveler',
                    tagline TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '',
                    is_active INTEGER NOT NULL DEFAULT 0,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS lorebooks (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    keywords TEXT NOT NULL DEFAULT '[]',
                    content TEXT NOT NULL DEFAULT '',
                    enabled INTEGER NOT NULL DEFAULT 1,
                    priority INTEGER NOT NULL DEFAULT 50,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    character_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    recalled_memory_ids TEXT NOT NULL DEFAULT '[]',
                    meta TEXT NOT NULL DEFAULT '{}',
                    created_at REAL NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    character_id TEXT NOT NULL DEFAULT '',
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    layer TEXT NOT NULL DEFAULT 'episodic',
                    tags TEXT NOT NULL DEFAULT '[]',
                    importance REAL NOT NULL DEFAULT 0.7,
                    pinned INTEGER NOT NULL DEFAULT 0,
                    recall_count INTEGER NOT NULL DEFAULT 0,
                    last_recalled_at REAL NOT NULL DEFAULT 0,
                    embedding TEXT NOT NULL DEFAULT '[]',
                    pos_x REAL NOT NULL DEFAULT 0,
                    pos_y REAL NOT NULL DEFAULT 0,
                    pos_z REAL NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );
                """
            )
            # Lightweight schema migration for existing DBs
            for stmt in (
                "ALTER TABLE characters ADD COLUMN background TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE personas ADD COLUMN avatar TEXT NOT NULL DEFAULT 'anime:traveler'",
                "ALTER TABLE personas ADD COLUMN tagline TEXT NOT NULL DEFAULT ''",
            ):
                try:
                    conn.execute(stmt)
                except sqlite3.OperationalError:
                    pass

    def _seed_defaults(self) -> None:
        now = time.time()
        with self._lock, self._connect() as conn:
            if conn.execute("SELECT COUNT(*) FROM providers").fetchone()[0] == 0:
                for p in DEFAULT_PROVIDERS:
                    conn.execute(
                        """
                        INSERT INTO providers
                        (id, name, protocol, base_url, api_key, model, available_models, extra_headers, is_active, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, '{}', ?, ?)
                        """,
                        (
                            p["id"],
                            p["name"],
                            p["protocol"],
                            p["base_url"],
                            p["api_key"],
                            p["model"],
                            json.dumps(p["available_models"], ensure_ascii=False),
                            p["is_active"],
                            now,
                        ),
                    )

            if conn.execute("SELECT COUNT(*) FROM presets").fetchone()[0] == 0:
                for pr in DEFAULT_PRESETS:
                    conn.execute(
                        """
                        INSERT INTO presets
                        (id, name, system_prompt, post_history_instructions, params, is_active, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            pr["id"],
                            pr["name"],
                            pr["system_prompt"],
                            pr["post_history_instructions"],
                            json.dumps(pr["params"], ensure_ascii=False),
                            pr["is_active"],
                            now,
                        ),
                    )

            if conn.execute("SELECT COUNT(*) FROM personas").fetchone()[0] == 0:
                conn.execute(
                    "INSERT INTO personas (id, name, avatar, tagline, description, is_active, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        SEED_PERSONA["id"],
                        SEED_PERSONA["name"],
                        SEED_PERSONA["avatar"],
                        SEED_PERSONA["tagline"],
                        SEED_PERSONA["description"],
                        SEED_PERSONA["is_active"],
                        now,
                    ),
                )

            if conn.execute("SELECT COUNT(*) FROM characters").fetchone()[0] == 0:
                c = SEED_CHARACTER
                conn.execute(
                    """
                    INSERT INTO characters
                    (id, name, avatar, tagline, description, personality, scenario, first_message, alternate_greetings, tags, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        c["id"],
                        c["name"],
                        c["avatar"],
                        c["tagline"],
                        c["description"],
                        c["personality"],
                        c["scenario"],
                        c["first_message"],
                        json.dumps(c["alternate_greetings"], ensure_ascii=False),
                        json.dumps(c["tags"], ensure_ascii=False),
                        now,
                        now,
                    ),
                )
                session_id = "session-welcome"
                conn.execute(
                    "INSERT INTO sessions (id, character_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (session_id, c["id"], "琥珀灯塔初遇", now, now),
                )
                conn.execute(
                    """
                    INSERT INTO messages (id, session_id, role, content, recalled_memory_ids, meta, created_at)
                    VALUES (?, ?, 'assistant', ?, '[]', '{"greeting": true}', ?)
                    """,
                    ("msg-welcome-1", session_id, c["first_message"], now),
                )

            if conn.execute("SELECT COUNT(*) FROM lorebooks").fetchone()[0] == 0:
                for lb in SEED_LOREBOOKS:
                    conn.execute(
                        """
                        INSERT INTO lorebooks (id, name, keywords, content, enabled, priority, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            lb["id"],
                            lb["name"],
                            json.dumps(lb["keywords"], ensure_ascii=False),
                            lb["content"],
                            lb["enabled"],
                            lb["priority"],
                            now,
                        ),
                    )

            if conn.execute("SELECT COUNT(*) FROM settings WHERE key = 'memory_config'").fetchone()[0] == 0:
                conn.execute(
                    "INSERT INTO settings (key, value, updated_at) VALUES ('memory_config', ?, ?)",
                    (json.dumps(DEFAULT_MEMORY_CONFIG, ensure_ascii=False), now),
                )

            if conn.execute("SELECT COUNT(*) FROM settings WHERE key = 'voice_config'").fetchone()[0] == 0:
                from backend.voice_provider import DEFAULT_VOICE_CONFIG

                conn.execute(
                    "INSERT INTO settings (key, value, updated_at) VALUES ('voice_config', ?, ?)",
                    (json.dumps(DEFAULT_VOICE_CONFIG, ensure_ascii=False), now),
                )

            if conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0] == 0:
                from backend.memory_engine import assign_3d_position

                for idx, m in enumerate(SEED_MEMORIES):
                    x, y, z = assign_3d_position(m["layer"], idx, len(SEED_MEMORIES), m["id"])
                    conn.execute(
                        """
                        INSERT INTO memories
                        (id, character_id, title, content, layer, tags, importance, pinned, recall_count, last_recalled_at, embedding, pos_x, pos_y, pos_z, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0, '[]', ?, ?, ?, ?, ?)
                        """,
                        (
                            m["id"],
                            SEED_CHARACTER["id"],
                            m["title"],
                            m["content"],
                            m["layer"],
                            json.dumps(m["tags"], ensure_ascii=False),
                            m["importance"],
                            m["pinned"],
                            x,
                            y,
                            z,
                            now - (len(SEED_MEMORIES) - idx) * 600,
                            now,
                        ),
                    )

    # ---------- Providers ----------
    def list_providers(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM providers ORDER BY is_active DESC, name ASC").fetchall()
            return [self._row_provider(r) for r in rows]

    def get_provider(self, provider_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM providers WHERE id = ?", (provider_id,)).fetchone()
            return self._row_provider(row) if row else None

    def get_active_provider(self) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM providers WHERE is_active = 1 LIMIT 1").fetchone()
            if not row:
                row = conn.execute("SELECT * FROM providers LIMIT 1").fetchone()
            return self._row_provider(row)

    def upsert_provider(self, data: dict[str, Any]) -> dict[str, Any]:
        now = time.time()
        pid = (data.get("id") or f"custom-{uuid.uuid4().hex[:8]}").strip()
        with self._lock, self._connect() as conn:
            existing = conn.execute("SELECT * FROM providers WHERE id = ?", (pid,)).fetchone()
            if data.get("is_active"):
                conn.execute("UPDATE providers SET is_active = 0")
            name = data.get("name") or (existing["name"] if existing else pid)
            protocol = data.get("protocol") or (existing["protocol"] if existing else "openai")
            base_url = (data.get("base_url") or (existing["base_url"] if existing else "")).rstrip("/")
            api_key = data["api_key"] if "api_key" in data else (existing["api_key"] if existing else "")
            model = data.get("model") or (existing["model"] if existing else "")
            avail = data.get("available_models")
            if avail is None:
                avail = json.loads(existing["available_models"]) if existing else ([model] if model else [])
            headers = data.get("extra_headers")
            if headers is None:
                headers = json.loads(existing["extra_headers"]) if existing else {}
            is_active = int(bool(data["is_active"])) if "is_active" in data else (existing["is_active"] if existing else 0)
            conn.execute(
                """
                INSERT INTO providers (id, name, protocol, base_url, api_key, model, available_models, extra_headers, is_active, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    protocol=excluded.protocol,
                    base_url=excluded.base_url,
                    api_key=excluded.api_key,
                    model=excluded.model,
                    available_models=excluded.available_models,
                    extra_headers=excluded.extra_headers,
                    is_active=excluded.is_active,
                    updated_at=excluded.updated_at
                """,
                (
                    pid,
                    name,
                    protocol,
                    base_url,
                    api_key,
                    model,
                    json.dumps(avail, ensure_ascii=False),
                    json.dumps(headers, ensure_ascii=False),
                    is_active,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM providers WHERE id = ?", (pid,)).fetchone()
            return self._row_provider(row)

    def delete_provider(self, provider_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM providers WHERE id = ?", (provider_id,))
            if conn.execute("SELECT COUNT(*) FROM providers WHERE is_active = 1").fetchone()[0] == 0:
                conn.execute("UPDATE providers SET is_active = 1 WHERE id = (SELECT id FROM providers LIMIT 1)")
            return cur.rowcount > 0

    def _row_provider(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "protocol": row["protocol"],
            "base_url": row["base_url"],
            "api_key": row["api_key"],
            "has_api_key": bool(row["api_key"]),
            "model": row["model"],
            "available_models": json.loads(row["available_models"]),
            "extra_headers": json.loads(row["extra_headers"]),
            "is_active": bool(row["is_active"]),
            "updated_at": row["updated_at"],
        }

    # ---------- Presets ----------
    def list_presets(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM presets ORDER BY is_active DESC, updated_at DESC").fetchall()
            return [self._row_preset(r) for r in rows]

    def get_active_preset(self) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM presets WHERE is_active = 1 LIMIT 1").fetchone()
            if not row:
                row = conn.execute("SELECT * FROM presets LIMIT 1").fetchone()
            return self._row_preset(row)

    def upsert_preset(self, data: dict[str, Any]) -> dict[str, Any]:
        now = time.time()
        pid = (data.get("id") or f"preset-{uuid.uuid4().hex[:8]}").strip()
        with self._lock, self._connect() as conn:
            existing = conn.execute("SELECT * FROM presets WHERE id = ?", (pid,)).fetchone()
            if data.get("is_active"):
                conn.execute("UPDATE presets SET is_active = 0")
            name = data.get("name") or (existing["name"] if existing else "自定义预设")
            sys_prompt = data["system_prompt"] if "system_prompt" in data else (existing["system_prompt"] if existing else "")
            post_hist = data["post_history_instructions"] if "post_history_instructions" in data else (existing["post_history_instructions"] if existing else "")
            params = data.get("params") if "params" in data else (json.loads(existing["params"]) if existing else DEFAULT_PRESETS[0]["params"])
            is_active = int(bool(data["is_active"])) if "is_active" in data else (existing["is_active"] if existing else 0)
            conn.execute(
                """
                INSERT INTO presets (id, name, system_prompt, post_history_instructions, params, is_active, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    system_prompt=excluded.system_prompt,
                    post_history_instructions=excluded.post_history_instructions,
                    params=excluded.params,
                    is_active=excluded.is_active,
                    updated_at=excluded.updated_at
                """,
                (pid, name, sys_prompt, post_hist, json.dumps(params, ensure_ascii=False), is_active, now),
            )
            row = conn.execute("SELECT * FROM presets WHERE id = ?", (pid,)).fetchone()
            return self._row_preset(row)

    def delete_preset(self, preset_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM presets WHERE id = ?", (preset_id,))
            if conn.execute("SELECT COUNT(*) FROM presets WHERE is_active = 1").fetchone()[0] == 0:
                conn.execute("UPDATE presets SET is_active = 1 WHERE id = (SELECT id FROM presets LIMIT 1)")
            return cur.rowcount > 0

    def _row_preset(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "system_prompt": row["system_prompt"],
            "post_history_instructions": row["post_history_instructions"],
            "params": json.loads(row["params"]),
            "is_active": bool(row["is_active"]),
            "updated_at": row["updated_at"],
        }

    # ---------- Characters ----------
    def list_characters(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM characters ORDER BY updated_at DESC").fetchall()
            return [self._row_character(r) for r in rows]

    def get_character(self, char_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM characters WHERE id = ?", (char_id,)).fetchone()
            return self._row_character(row) if row else None

    def upsert_character(self, data: dict[str, Any]) -> dict[str, Any]:
        now = time.time()
        cid = (data.get("id") or f"char-{uuid.uuid4().hex[:8]}").strip()
        with self._lock, self._connect() as conn:
            existing = conn.execute("SELECT * FROM characters WHERE id = ?", (cid,)).fetchone()
            conn.execute(
                """
                INSERT INTO characters
                (id, name, avatar, background, tagline, description, personality, scenario, first_message, alternate_greetings, tags, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    avatar=excluded.avatar,
                    background=excluded.background,
                    tagline=excluded.tagline,
                    description=excluded.description,
                    personality=excluded.personality,
                    scenario=excluded.scenario,
                    first_message=excluded.first_message,
                    alternate_greetings=excluded.alternate_greetings,
                    tags=excluded.tags,
                    updated_at=excluded.updated_at
                """,
                (
                    cid,
                    data.get("name") or (existing["name"] if existing else "未命名角色"),
                    data.get("avatar") or (existing["avatar"] if existing else "anime:iris"),
                    data.get("background", existing["background"] if existing else ""),
                    data.get("tagline", existing["tagline"] if existing else ""),
                    data.get("description", existing["description"] if existing else ""),
                    data.get("personality", existing["personality"] if existing else ""),
                    data.get("scenario", existing["scenario"] if existing else ""),
                    data.get("first_message", existing["first_message"] if existing else ""),
                    json.dumps(
                        data.get("alternate_greetings", json.loads(existing["alternate_greetings"]) if existing else []),
                        ensure_ascii=False,
                    ),
                    json.dumps(
                        data.get("tags", json.loads(existing["tags"]) if existing else []),
                        ensure_ascii=False,
                    ),
                    existing["created_at"] if existing else now,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM characters WHERE id = ?", (cid,)).fetchone()
            return self._row_character(row)

    def delete_character(self, char_id: str) -> bool:
        with self._lock, self._connect() as conn:
            return conn.execute("DELETE FROM characters WHERE id = ?", (char_id,)).rowcount > 0

    def _row_character(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "avatar": row["avatar"],
            "background": row["background"] if "background" in row.keys() else "",
            "tagline": row["tagline"],
            "description": row["description"],
            "personality": row["personality"],
            "scenario": row["scenario"],
            "first_message": row["first_message"],
            "alternate_greetings": json.loads(row["alternate_greetings"]),
            "tags": json.loads(row["tags"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    # ---------- Personas ----------
    def list_personas(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM personas ORDER BY is_active DESC, updated_at DESC").fetchall()
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "avatar": r["avatar"] if "avatar" in r.keys() else "anime:traveler",
                    "tagline": r["tagline"] if "tagline" in r.keys() else "",
                    "description": r["description"],
                    "is_active": bool(r["is_active"]),
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]

    def get_active_persona(self) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM personas WHERE is_active = 1 LIMIT 1").fetchone()
            if not row:
                return None
            return {
                "id": row["id"],
                "name": row["name"],
                "avatar": row["avatar"] if "avatar" in row.keys() else "anime:traveler",
                "tagline": row["tagline"] if "tagline" in row.keys() else "",
                "description": row["description"],
                "is_active": True,
            }

    def upsert_persona(self, data: dict[str, Any]) -> dict[str, Any]:
        now = time.time()
        pid = (data.get("id") or f"persona-{uuid.uuid4().hex[:8]}").strip()
        with self._lock, self._connect() as conn:
            existing = conn.execute("SELECT * FROM personas WHERE id = ?", (pid,)).fetchone()
            if data.get("is_active"):
                conn.execute("UPDATE personas SET is_active = 0")
            conn.execute(
                """
                INSERT INTO personas (id, name, avatar, tagline, description, is_active, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    avatar=excluded.avatar,
                    tagline=excluded.tagline,
                    description=excluded.description,
                    is_active=excluded.is_active,
                    updated_at=excluded.updated_at
                """,
                (
                    pid,
                    data.get("name") or (existing["name"] if existing else "旅人"),
                    data.get("avatar") if "avatar" in data else (existing["avatar"] if existing else "anime:traveler"),
                    data.get("tagline") if "tagline" in data else (existing["tagline"] if existing else ""),
                    data.get("description") if "description" in data else (existing["description"] if existing else ""),
                    int(bool(data.get("is_active", True))),
                    now,
                ),
            )
            r = conn.execute("SELECT * FROM personas WHERE id = ?", (pid,)).fetchone()
            return {
                "id": r["id"],
                "name": r["name"],
                "avatar": r["avatar"],
                "tagline": r["tagline"],
                "description": r["description"],
                "is_active": bool(r["is_active"]),
            }

    def delete_persona(self, persona_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM personas WHERE id = ?", (persona_id,))
            if conn.execute("SELECT COUNT(*) FROM personas WHERE is_active = 1").fetchone()[0] == 0:
                conn.execute("UPDATE personas SET is_active = 1 WHERE id = (SELECT id FROM personas LIMIT 1)")
            return cur.rowcount > 0

    # ---------- Lorebooks ----------
    def list_lorebooks(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM lorebooks ORDER BY priority DESC, updated_at DESC").fetchall()
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "keywords": json.loads(r["keywords"]),
                    "content": r["content"],
                    "enabled": bool(r["enabled"]),
                    "priority": r["priority"],
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]

    def upsert_lorebook(self, data: dict[str, Any]) -> dict[str, Any]:
        now = time.time()
        lid = (data.get("id") or f"lore-{uuid.uuid4().hex[:8]}").strip()
        kws = data.get("keywords", [])
        if isinstance(kws, str):
            kws = [k.strip() for k in kws.replace("，", ",").split(",") if k.strip()]
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO lorebooks (id, name, keywords, content, enabled, priority, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    keywords=excluded.keywords,
                    content=excluded.content,
                    enabled=excluded.enabled,
                    priority=excluded.priority,
                    updated_at=excluded.updated_at
                """,
                (
                    lid,
                    data.get("name", "世界书条目"),
                    json.dumps(kws, ensure_ascii=False),
                    data.get("content", ""),
                    int(bool(data.get("enabled", True))),
                    int(data.get("priority", 50)),
                    now,
                ),
            )
            r = conn.execute("SELECT * FROM lorebooks WHERE id = ?", (lid,)).fetchone()
            return {
                "id": r["id"],
                "name": r["name"],
                "keywords": json.loads(r["keywords"]),
                "content": r["content"],
                "enabled": bool(r["enabled"]),
                "priority": r["priority"],
            }

    def delete_lorebook(self, lore_id: str) -> bool:
        with self._lock, self._connect() as conn:
            return conn.execute("DELETE FROM lorebooks WHERE id = ?", (lore_id,)).rowcount > 0

    # ---------- Sessions & Messages ----------
    def list_sessions(self, character_id: str | None = None) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            if character_id:
                rows = conn.execute(
                    "SELECT * FROM sessions WHERE character_id = ? ORDER BY updated_at DESC",
                    (character_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM sessions ORDER BY updated_at DESC").fetchall()
            return [dict(r) for r in rows]

    def create_session(self, character_id: str, title: str | None = None) -> dict[str, Any]:
        now = time.time()
        sid = f"sess-{uuid.uuid4().hex[:10]}"
        char = self.get_character(character_id)
        if not char:
            raise ValueError(f"Character not found: {character_id}")
        sess_title = title or f"与 {char['name']} 的对话"
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO sessions (id, character_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (sid, character_id, sess_title, now, now),
            )
            if char.get("first_message"):
                conn.execute(
                    "INSERT INTO messages (id, session_id, role, content, recalled_memory_ids, meta, created_at) VALUES (?, ?, 'assistant', ?, '[]', '{\"greeting\":true}', ?)",
                    (f"msg-{uuid.uuid4().hex[:10]}", sid, char["first_message"], now),
                )
        return {"id": sid, "character_id": character_id, "title": sess_title, "created_at": now, "updated_at": now}

    def delete_session(self, session_id: str) -> bool:
        with self._lock, self._connect() as conn:
            return conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,)).rowcount > 0

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            return dict(row) if row else None

    def list_messages(self, session_id: str) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE session_id = ? ORDER BY created_at ASC",
                (session_id,),
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "session_id": r["session_id"],
                    "role": r["role"],
                    "content": r["content"],
                    "recalled_memory_ids": json.loads(r["recalled_memory_ids"]),
                    "meta": json.loads(r["meta"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        recalled_memory_ids: list[str] | None = None,
        meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = time.time()
        mid = f"msg-{uuid.uuid4().hex[:10]}"
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO messages (id, session_id, role, content, recalled_memory_ids, meta, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mid,
                    session_id,
                    role,
                    content,
                    json.dumps(recalled_memory_ids or [], ensure_ascii=False),
                    json.dumps(meta or {}, ensure_ascii=False),
                    now,
                ),
            )
            conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id))
        return {
            "id": mid,
            "session_id": session_id,
            "role": role,
            "content": content,
            "recalled_memory_ids": recalled_memory_ids or [],
            "meta": meta or {},
            "created_at": now,
        }

    def update_message(self, message_id: str, content: str) -> bool:
        with self._lock, self._connect() as conn:
            return conn.execute("UPDATE messages SET content = ? WHERE id = ?", (content, message_id)).rowcount > 0

    def delete_message(self, message_id: str) -> bool:
        with self._lock, self._connect() as conn:
            return conn.execute("DELETE FROM messages WHERE id = ?", (message_id,)).rowcount > 0

    # ---------- Memory Config & Memories ----------
    def get_memory_config(self) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = 'memory_config'").fetchone()
            if not row:
                return json.loads(json.dumps(DEFAULT_MEMORY_CONFIG))
            merged = json.loads(json.dumps(DEFAULT_MEMORY_CONFIG))
            stored = json.loads(row["value"])
            for k, v in stored.items():
                if isinstance(v, dict) and isinstance(merged.get(k), dict):
                    merged[k].update(v)
                else:
                    merged[k] = v
            return merged

    def save_memory_config(self, config: dict[str, Any]) -> dict[str, Any]:
        current = self.get_memory_config()
        for k, v in config.items():
            if isinstance(v, dict) and isinstance(current.get(k), dict):
                current[k].update(v)
            else:
                current[k] = v
        now = time.time()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at) VALUES ('memory_config', ?, ?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
                """,
                (json.dumps(current, ensure_ascii=False), now),
            )
        return current

    # ---------- Voice Config ----------
    def get_voice_config(self) -> dict[str, Any]:
        from backend.voice_provider import DEFAULT_VOICE_CONFIG

        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = 'voice_config'").fetchone()
            merged = json.loads(json.dumps(DEFAULT_VOICE_CONFIG))
            if not row:
                return merged
            stored = json.loads(row["value"])
            for k, v in stored.items():
                if isinstance(v, dict) and isinstance(merged.get(k), dict):
                    merged[k].update(v)
                else:
                    merged[k] = v
            return merged

    def save_voice_config(self, config: dict[str, Any]) -> dict[str, Any]:
        current = self.get_voice_config()
        for k, v in config.items():
            if isinstance(v, dict) and isinstance(current.get(k), dict):
                current[k].update(v)
            else:
                current[k] = v
        now = time.time()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at) VALUES ('voice_config', ?, ?)
                ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
                """,
                (json.dumps(current, ensure_ascii=False), now),
            )
        return current

    def list_memories(self, character_id: str | None = None, layer: str | None = None) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            sql = "SELECT * FROM memories WHERE 1=1"
            args: list[Any] = []
            if character_id:
                sql += " AND (character_id = ? OR character_id = '')"
                args.append(character_id)
            if layer:
                sql += " AND layer = ?"
                args.append(layer)
            sql += " ORDER BY pinned DESC, importance DESC, updated_at DESC"
            rows = conn.execute(sql, args).fetchall()
            return [self._row_memory(r) for r in rows]

    def get_memory(self, mem_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM memories WHERE id = ?", (mem_id,)).fetchone()
            return self._row_memory(row) if row else None

    def upsert_memory(self, data: dict[str, Any]) -> dict[str, Any]:
        from backend.memory_engine import assign_3d_position

        now = time.time()
        mid = (data.get("id") or f"mem-{uuid.uuid4().hex[:10]}").strip()
        tags = data.get("tags", [])
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.replace("，", ",").split(",") if t.strip()]
        with self._lock, self._connect() as conn:
            existing = conn.execute("SELECT * FROM memories WHERE id = ?", (mid,)).fetchone()
            layer = data.get("layer") or (existing["layer"] if existing else "episodic")
            if existing and "pos_x" not in data and existing["layer"] == layer:
                x, y, z = existing["pos_x"], existing["pos_y"], existing["pos_z"]
            elif "pos_x" in data and "pos_y" in data and "pos_z" in data:
                x, y, z = float(data["pos_x"]), float(data["pos_y"]), float(data["pos_z"])
            else:
                total = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0] + 1
                x, y, z = assign_3d_position(layer, total, max(total, 8), mid)
            conn.execute(
                """
                INSERT INTO memories
                (id, character_id, title, content, layer, tags, importance, pinned, recall_count, last_recalled_at, embedding, pos_x, pos_y, pos_z, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    character_id=excluded.character_id,
                    title=excluded.title,
                    content=excluded.content,
                    layer=excluded.layer,
                    tags=excluded.tags,
                    importance=excluded.importance,
                    pinned=excluded.pinned,
                    embedding=excluded.embedding,
                    pos_x=excluded.pos_x,
                    pos_y=excluded.pos_y,
                    pos_z=excluded.pos_z,
                    updated_at=excluded.updated_at
                """,
                (
                    mid,
                    data.get("character_id", existing["character_id"] if existing else ""),
                    data.get("title") or (existing["title"] if existing else "新记忆节点"),
                    data.get("content", existing["content"] if existing else ""),
                    layer,
                    json.dumps(tags if "tags" in data else (json.loads(existing["tags"]) if existing else []), ensure_ascii=False),
                    float(data.get("importance", existing["importance"] if existing else 0.75)),
                    int(bool(data["pinned"])) if "pinned" in data else (existing["pinned"] if existing else 0),
                    existing["recall_count"] if existing else 0,
                    existing["last_recalled_at"] if existing else 0,
                    json.dumps(data.get("embedding", json.loads(existing["embedding"]) if existing else [])),
                    x,
                    y,
                    z,
                    existing["created_at"] if existing else now,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM memories WHERE id = ?", (mid,)).fetchone()
            return self._row_memory(row)

    def mark_memories_recalled(self, memory_ids: list[str]) -> None:
        if not memory_ids:
            return
        now = time.time()
        with self._lock, self._connect() as conn:
            for mid in memory_ids:
                conn.execute(
                    "UPDATE memories SET recall_count = recall_count + 1, last_recalled_at = ? WHERE id = ?",
                    (now, mid),
                )

    def delete_memory(self, mem_id: str) -> bool:
        with self._lock, self._connect() as conn:
            return conn.execute("DELETE FROM memories WHERE id = ?", (mem_id,)).rowcount > 0

    def _row_memory(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "character_id": row["character_id"],
            "title": row["title"],
            "content": row["content"],
            "layer": row["layer"],
            "tags": json.loads(row["tags"]),
            "importance": row["importance"],
            "pinned": bool(row["pinned"]),
            "recall_count": row["recall_count"],
            "last_recalled_at": row["last_recalled_at"],
            "embedding": json.loads(row["embedding"]),
            "pos": {"x": row["pos_x"], "y": row["pos_y"], "z": row["pos_z"]},
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
