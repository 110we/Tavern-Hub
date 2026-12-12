"""HTTP server, REST API, SSE streaming chat, and static frontend for Tavern-Hub."""

from __future__ import annotations

import json
import mimetypes
import re
import urllib.parse
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from backend.db import Database
from backend.memory_engine import (
    auto_extract_memory_candidate,
    build_3d_graph,
    estimate_tokens,
    fetch_embedding,
    recall_memories,
)
from backend.models_provider import (
    fetch_remote_models,
    stream_chat,
    test_provider_connection,
)
from backend.voice_provider import VOICE_PROVIDER_PRESETS, synthesize_speech

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


def mask_provider_for_client(p: dict[str, Any]) -> dict[str, Any]:
    """Return provider payload keeping api_key editable while exposing masked preview."""
    key = p.get("api_key") or ""
    masked = (key[:4] + "..." + key[-4:]) if len(key) > 10 else ("***" if key else "")
    return {**p, "api_key_masked": masked}


def match_lorebooks(text: str, lorebooks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Find enabled world-info entries whose keywords appear in text."""
    lower = (text or "").lower()
    hits = []
    for lb in lorebooks:
        if not lb.get("enabled"):
            continue
        for kw in lb.get("keywords", []):
            if kw and kw.lower() in lower:
                hits.append(lb)
                break
    return hits


def assemble_prompt_messages(
    character: dict[str, Any],
    persona: dict[str, Any] | None,
    preset: dict[str, Any],
    lore_hits: list[dict[str, Any]],
    memory_block: str,
    history: list[dict[str, Any]],
    context_length: int,
) -> list[dict[str, str]]:
    """Compose SillyTavern-style structured prompt with System, Persona, Lore, 3D Memory, History, Post-History."""
    sys_sections: list[str] = []
    if preset.get("system_prompt"):
        sys_sections.append(preset["system_prompt"])

    char_block = [f"【角色设定】\n名称：{character['name']}"]
    if character.get("tagline"):
        char_block.append(f"简介：{character['tagline']}")
    if character.get("description"):
        char_block.append(f"详细设定：{character['description']}")
    if character.get("personality"):
        char_block.append(f"性格：{character['personality']}")
    if character.get("scenario"):
        char_block.append(f"当前场景：{character['scenario']}")
    sys_sections.append("\n".join(char_block))

    if persona:
        sys_sections.append(f"【用户人设】\n名称：{persona['name']}\n设定：{persona.get('description', '')}")

    if lore_hits:
        lore_text = "\n".join(f"- {lb['name']}：{lb['content']}" for lb in lore_hits)
        sys_sections.append(f"【世界书触发】\n{lore_text}")

    if memory_block:
        sys_sections.append(memory_block)

    system_content = "\n\n".join(s for s in sys_sections if s.strip())
    messages: list[dict[str, str]] = [{"role": "system", "content": system_content}]

    # Reserve token budget for system + post_history + completion
    budget = max(1024, int(context_length) - estimate_tokens(system_content) - 1024)
    selected_hist: list[dict[str, str]] = []
    used = 0
    for msg in reversed(history):
        if msg["role"] not in ("user", "assistant"):
            continue
        t = estimate_tokens(msg["content"])
        if used + t > budget and selected_hist:
            break
        selected_hist.append({"role": msg["role"], "content": msg["content"]})
        used += t
    selected_hist.reverse()
    messages.extend(selected_hist)

    if preset.get("post_history_instructions"):
        messages.append({"role": "system", "content": preset["post_history_instructions"]})

    return messages


def parse_sillytavern_card(payload: dict[str, Any]) -> dict[str, Any]:
    """Import SillyTavern V2 or flat JSON character card."""
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    return {
        "name": data.get("name") or "导入角色",
        "avatar": data.get("avatar") or "🎭",
        "tagline": data.get("creator_notes") or data.get("tagline") or "",
        "description": data.get("description") or "",
        "personality": data.get("personality") or "",
        "scenario": data.get("scenario") or "",
        "first_message": data.get("first_mes") or data.get("first_message") or "",
        "alternate_greetings": data.get("alternate_greetings") or [],
        "tags": data.get("tags") or ["导入"],
    }


def export_sillytavern_card(char: dict[str, Any]) -> dict[str, Any]:
    """Export character as SillyTavern chara_card_v2 JSON."""
    return {
        "spec": "chara_card_v2",
        "spec_version": "2.0",
        "data": {
            "name": char["name"],
            "description": char["description"],
            "personality": char["personality"],
            "scenario": char["scenario"],
            "first_mes": char["first_message"],
            "mes_example": "",
            "creator_notes": char["tagline"],
            "alternate_greetings": char.get("alternate_greetings", []),
            "tags": char.get("tags", []),
            "extensions": {"tavern_hub_avatar": char.get("avatar", "🎭")},
        },
    }


def create_handler(db: Database):
    """Build a request handler bound to a Database instance."""
    media_dir = db.db_path.parent / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    allowed_media_exts = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".mp4", ".webm", ".mov", ".m4v"}
    video_exts = {".mp4", ".webm", ".mov", ".m4v"}

    class TavernHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args: Any) -> None:
            # Keep server stdout concise
            pass

        def _send_json(self, data: Any, status: int = 200) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))

        def _serve_static(self, req_path: str) -> None:
            rel = "index.html" if req_path in ("/", "") else req_path.lstrip("/")
            target = (FRONTEND_DIR / rel).resolve()
            if not str(target).startswith(str(FRONTEND_DIR.resolve())) or not target.is_file():
                self._send_json({"error": "Not found"}, 404)
                return
            mime, _ = mimetypes.guess_type(str(target))
            body = target.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            try:
                if path == "/api/health":
                    self._send_json({"ok": True, "app": "Tavern-Hub", "version": "1.1.1"})
                    return

                if path == "/api/bootstrap":
                    chars = db.list_characters()
                    sessions = db.list_sessions()
                    self._send_json(
                        {
                            "providers": [mask_provider_for_client(p) for p in db.list_providers()],
                            "presets": db.list_presets(),
                            "characters": chars,
                            "personas": db.list_personas(),
                            "lorebooks": db.list_lorebooks(),
                            "sessions": sessions,
                            "memory_config": db.get_memory_config(),
                            "memory_graph": build_3d_graph(db.list_memories()),
                            "voice_config": db.get_voice_config(),
                            "voice_presets": VOICE_PROVIDER_PRESETS,
                        }
                    )
                    return

                if path == "/api/voice/config":
                    self._send_json({"config": db.get_voice_config(), "presets": VOICE_PROVIDER_PRESETS})
                    return

                if path == "/api/providers":
                    self._send_json({"providers": [mask_provider_for_client(p) for p in db.list_providers()]})
                    return

                if path == "/api/presets":
                    self._send_json({"presets": db.list_presets()})
                    return

                if path == "/api/characters":
                    self._send_json({"characters": db.list_characters()})
                    return

                m = re.fullmatch(r"/api/characters/([^/]+)/export", path)
                if m:
                    char = db.get_character(urllib.parse.unquote(m.group(1)))
                    if not char:
                        self._send_json({"error": "Character not found"}, 404)
                        return
                    self._send_json(export_sillytavern_card(char))
                    return

                if path == "/api/personas":
                    self._send_json({"personas": db.list_personas()})
                    return

                if path == "/api/lorebooks":
                    self._send_json({"lorebooks": db.list_lorebooks()})
                    return

                if path == "/api/sessions":
                    cid = qs.get("character_id", [None])[0]
                    self._send_json({"sessions": db.list_sessions(cid)})
                    return

                m = re.fullmatch(r"/api/sessions/([^/]+)/messages", path)
                if m:
                    sid = urllib.parse.unquote(m.group(1))
                    self._send_json({"messages": db.list_messages(sid)})
                    return

                if path == "/api/memory/config":
                    self._send_json({"config": db.get_memory_config()})
                    return

                if path == "/api/memories":
                    cid = qs.get("character_id", [None])[0]
                    layer = qs.get("layer", [None])[0]
                    self._send_json({"memories": db.list_memories(cid, layer)})
                    return

                if path == "/api/memories/graph":
                    cid = qs.get("character_id", [None])[0]
                    self._send_json(build_3d_graph(db.list_memories(cid)))
                    return

                if path == "/api/memories/export":
                    self._send_json(
                        {
                            "version": "1.0",
                            "config": db.get_memory_config(),
                            "memories": db.list_memories(),
                        }
                    )
                    return

                m = re.fullmatch(r"/api/media/([a-zA-Z0-9._-]+)", path)
                if m:
                    fname = m.group(1)
                    target = (media_dir / fname).resolve()
                    if not str(target).startswith(str(media_dir.resolve())) or not target.is_file():
                        self._send_json({"error": "Media not found"}, 404)
                        return
                    mime, _ = mimetypes.guess_type(str(target))
                    body = target.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", mime or "application/octet-stream")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Cache-Control", "public, max-age=31536000")
                    self.end_headers()
                    self.wfile.write(body)
                    return

                if not path.startswith("/api/"):
                    self._serve_static(path)
                    return

                self._send_json({"error": f"Unknown endpoint: {path}"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path

            try:
                if path == "/api/media/upload":
                    length = int(self.headers.get("Content-Length") or 0)
                    if length <= 0 or length > 50 * 1024 * 1024:
                        self._send_json({"error": "媒体文件大小需在 1B ~ 50MB 之间"}, 400)
                        return
                    raw_name = urllib.parse.unquote(self.headers.get("X-Filename") or "upload.png")
                    ext = Path(raw_name).suffix.lower()
                    if ext not in allowed_media_exts:
                        ctype = (self.headers.get("Content-Type") or "").lower()
                        ext = ".mp4" if "mp4" in ctype else (".webm" if "webm" in ctype else ".png")
                    fname = f"media-{uuid.uuid4().hex[:12]}{ext}"
                    (media_dir / fname).write_bytes(self.rfile.read(length))
                    self._send_json({"url": f"/api/media/{fname}", "filename": fname, "is_video": ext in video_exts})
                    return

                data = self._read_json()

                if path == "/api/providers":
                    p = db.upsert_provider(data)
                    self._send_json({"provider": mask_provider_for_client(p)})
                    return

                m = re.fullmatch(r"/api/providers/([^/]+)/test", path)
                if m:
                    pid = urllib.parse.unquote(m.group(1))
                    p = db.get_provider(pid)
                    if not p:
                        self._send_json({"error": "Provider not found"}, 404)
                        return
                    merged = {**p, **{k: v for k, v in data.items() if v is not None}}
                    self._send_json(test_provider_connection(merged))
                    return

                m = re.fullmatch(r"/api/providers/([^/]+)/models", path)
                if m:
                    pid = urllib.parse.unquote(m.group(1))
                    p = db.get_provider(pid)
                    if not p:
                        self._send_json({"error": "Provider not found"}, 404)
                        return
                    merged = {**p, **{k: v for k, v in data.items() if v is not None}}
                    models = fetch_remote_models(merged)
                    updated = db.upsert_provider({"id": pid, "available_models": models})
                    self._send_json({"models": models, "provider": mask_provider_for_client(updated)})
                    return

                if path == "/api/presets":
                    pr = db.upsert_preset(data)
                    self._send_json({"preset": pr})
                    return

                if path == "/api/characters":
                    ch = db.upsert_character(data)
                    self._send_json({"character": ch})
                    return

                if path == "/api/characters/import":
                    card = parse_sillytavern_card(data)
                    ch = db.upsert_character(card)
                    self._send_json({"character": ch})
                    return

                if path == "/api/personas":
                    pe = db.upsert_persona(data)
                    self._send_json({"persona": pe})
                    return

                if path == "/api/lorebooks":
                    lb = db.upsert_lorebook(data)
                    self._send_json({"lorebook": lb})
                    return

                if path == "/api/sessions":
                    sess = db.create_session(data["character_id"], data.get("title"))
                    self._send_json({"session": sess, "messages": db.list_messages(sess["id"])})
                    return

                if path == "/api/memories":
                    cfg = db.get_memory_config()
                    if cfg.get("embedding_enabled") and data.get("content"):
                        emb = fetch_embedding(f"{data.get('title', '')} {data['content']}", cfg)
                        if emb:
                            data["embedding"] = emb
                    mem = db.upsert_memory(data)
                    self._send_json({"memory": mem, "graph": build_3d_graph(db.list_memories())})
                    return

                if path == "/api/memories/import":
                    items = data.get("memories") or []
                    imported = []
                    for item in items:
                        imported.append(db.upsert_memory(item))
                    self._send_json({"imported_count": len(imported), "graph": build_3d_graph(db.list_memories())})
                    return

                if path == "/api/memories/recall":
                    cfg = db.get_memory_config()
                    mems = db.list_memories(data.get("character_id"))
                    res = recall_memories(
                        data.get("query", ""),
                        mems,
                        cfg,
                        forced_ids=data.get("forced_ids") or [],
                    )
                    self._send_json(res)
                    return

                if path == "/api/chat":
                    self._handle_chat(data)
                    return

                if path == "/api/voice/synthesize":
                    cfg = db.get_voice_config()
                    if isinstance(data.get("config_override"), dict):
                        for k, v in data["config_override"].items():
                            cfg[k] = v
                    result = synthesize_speech(
                        cfg,
                        data.get("text", ""),
                        character_id=data.get("character_id"),
                    )
                    if result["mode"] == "audio":
                        audio_bytes = result["audio"]
                        self.send_response(HTTPStatus.OK)
                        self.send_header("Content-Type", result["mime"])
                        self.send_header("Content-Length", str(len(audio_bytes)))
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        self.wfile.write(audio_bytes)
                        return
                    self._send_json(result)
                    return

                self._send_json({"error": f"Unknown endpoint: {path}"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)

        def do_PUT(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            try:
                data = self._read_json()
                if path == "/api/memory/config":
                    cfg = db.save_memory_config(data)
                    self._send_json({"config": cfg})
                    return

                if path == "/api/voice/config":
                    cfg = db.save_voice_config(data)
                    self._send_json({"config": cfg})
                    return

                m = re.fullmatch(r"/api/messages/([^/]+)", path)
                if m:
                    mid = urllib.parse.unquote(m.group(1))
                    ok = db.update_message(mid, data.get("content", ""))
                    self._send_json({"ok": ok})
                    return

                self._send_json({"error": f"Unknown endpoint: {path}"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            try:
                routes = [
                    (r"/api/providers/([^/]+)", db.delete_provider),
                    (r"/api/presets/([^/]+)", db.delete_preset),
                    (r"/api/characters/([^/]+)", db.delete_character),
                    (r"/api/personas/([^/]+)", db.delete_persona),
                    (r"/api/lorebooks/([^/]+)", db.delete_lorebook),
                    (r"/api/sessions/([^/]+)", db.delete_session),
                    (r"/api/messages/([^/]+)", db.delete_message),
                    (r"/api/memories/([^/]+)", db.delete_memory),
                ]
                for pattern, fn in routes:
                    m = re.fullmatch(pattern, path)
                    if m:
                        ok = fn(urllib.parse.unquote(m.group(1)))
                        self._send_json({"ok": ok})
                        return
                self._send_json({"error": f"Unknown endpoint: {path}"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)

        def _send_sse(self, event: str, payload: dict[str, Any]) -> None:
            chunk = f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8")
            self.wfile.write(chunk)
            self.wfile.flush()

        def _handle_chat(self, data: dict[str, Any]) -> None:
            session_id = data.get("session_id")
            user_text = (data.get("message") or "").strip()
            forced_ids = data.get("forced_memory_ids") or []
            regenerate = bool(data.get("regenerate", False))
            want_sse = bool(data.get("stream", True))

            session = db.get_session(session_id) if session_id else None
            if not session:
                self._send_json({"error": "Session not found"}, 404)
                return

            character = db.get_character(session["character_id"])
            if not character:
                self._send_json({"error": "Character not found"}, 404)
                return

            provider = db.get_provider(data["provider_id"]) if data.get("provider_id") else db.get_active_provider()
            preset = db.get_active_preset()
            persona = db.get_active_persona()
            mem_cfg = db.get_memory_config()

            if not regenerate:
                if not user_text:
                    self._send_json({"error": "Message cannot be empty"}, 400)
                    return
                db.add_message(session_id, "user", user_text)

            history = db.list_messages(session_id)
            if not user_text:
                for msg in reversed(history):
                    if msg["role"] == "user":
                        user_text = msg["content"]
                        break

            # Recall from 3D Memory Vault
            recalled_pack = {"items": [], "total_tokens": 0, "formatted": "", "query": user_text}
            if mem_cfg.get("enabled") and (mem_cfg.get("auto_recall") or forced_ids):
                mems = db.list_memories(character["id"])
                recalled_pack = recall_memories(user_text, mems, mem_cfg, forced_ids=forced_ids)
                if not mem_cfg.get("auto_recall") and forced_ids:
                    recalled_pack["items"] = [i for i in recalled_pack["items"] if i.get("forced")]
                recalled_ids = [i["id"] for i in recalled_pack["items"]]
                db.mark_memories_recalled(recalled_ids)
            else:
                recalled_ids = []

            # World Info / Lorebook trigger
            recent_text = "\n".join(m["content"] for m in history[-4:])
            lore_hits = match_lorebooks(recent_text, db.list_lorebooks())

            params = dict(preset.get("params") or {})
            prompt_messages = assemble_prompt_messages(
                character=character,
                persona=persona,
                preset=preset,
                lore_hits=lore_hits,
                memory_block=recalled_pack["formatted"],
                history=history,
                context_length=int(params.get("context_length") or 16384),
            )

            if not want_sse:
                chunks = list(
                    stream_chat(
                        provider=provider,
                        messages=prompt_messages,
                        params={**params, "stream": False},
                        character_name=character["name"],
                        user_text=user_text,
                        recalled_items=recalled_pack["items"],
                    )
                )
                reply = "".join(chunks)
                saved = db.add_message(
                    session_id,
                    "assistant",
                    reply,
                    recalled_memory_ids=recalled_ids,
                    meta={"provider": provider["id"], "model": provider["model"]},
                )
                auto_mem = None
                if mem_cfg.get("enabled") and mem_cfg.get("auto_extract"):
                    cand = auto_extract_memory_candidate(user_text, reply)
                    if cand:
                        cand["character_id"] = character["id"]
                        auto_mem = db.upsert_memory(cand)
                self._send_json(
                    {
                        "message": saved,
                        "recalled": recalled_pack["items"],
                        "lore_hits": [l["name"] for l in lore_hits],
                        "auto_memory": auto_mem,
                    }
                )
                return

            # SSE streaming response
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()

            self._send_sse(
                "recall",
                {
                    "items": [
                        {
                            "id": i["id"],
                            "title": i["title"],
                            "layer": i["layer"],
                            "score": i["score"],
                            "reasons": i["reasons"],
                            "forced": i.get("forced", False),
                        }
                        for i in recalled_pack["items"]
                    ],
                    "total_tokens": recalled_pack["total_tokens"],
                    "lore_hits": [l["name"] for l in lore_hits],
                },
            )

            full_parts: list[str] = []
            try:
                for piece in stream_chat(
                    provider=provider,
                    messages=prompt_messages,
                    params=params,
                    character_name=character["name"],
                    user_text=user_text,
                    recalled_items=recalled_pack["items"],
                ):
                    full_parts.append(piece)
                    self._send_sse("delta", {"text": piece})

                reply = "".join(full_parts)
                saved = db.add_message(
                    session_id,
                    "assistant",
                    reply,
                    recalled_memory_ids=recalled_ids,
                    meta={"provider": provider["id"], "model": provider["model"]},
                )
                auto_mem = None
                if mem_cfg.get("enabled") and mem_cfg.get("auto_extract"):
                    cand = auto_extract_memory_candidate(user_text, reply)
                    if cand:
                        cand["character_id"] = character["id"]
                        auto_mem = db.upsert_memory(cand)

                self._send_sse(
                    "done",
                    {
                        "message": saved,
                        "recalled_ids": recalled_ids,
                        "auto_memory": auto_mem,
                    },
                )
            except Exception as exc:
                self._send_sse("error", {"error": str(exc)})

    return TavernHandler


def create_server(host: str = "127.0.0.1", port: int = 8000, db_path: str | Path | None = None) -> ThreadingHTTPServer:
    db = Database(db_path)
    handler_cls = create_handler(db)
    server = ThreadingHTTPServer((host, port), handler_cls)
    server.db = db  # type: ignore[attr-defined]
    return server
