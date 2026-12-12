"""HTTP server, REST API, SSE streaming chat, voice TTS endpoints, and static frontend for Tavern-Hub."""

from __future__ import annotations

import json
import mimetypes
import re
import urllib.parse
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
    key = p.get("api_key") or ""
    masked = (key[:4] + "..." + key[-4:]) if len(key) > 10 else ("***" if key else "")
    return {**p, "api_key_masked": masked}


def match_lorebooks(text: str, lorebooks: list[dict[str, Any]]) -> list[dict[str, Any]]:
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
    class TavernHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args: Any) -> None:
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
            return json.loads(self.rfile.read(length).decode("utf-8"))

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
                    self._send_json({"ok": True, "app": "Tavern-Hub", "version": "1.1.0"})
                    return
                if path == "/api/bootstrap":
                    self._send_json(
                        {
                            "providers": [mask_provider_for_client(p) for p in db.list_providers()],
                            "presets": db.list_presets(),
                            "characters": db.list_characters(),
                            "personas": db.list_personas(),
                            "lorebooks": db.list_lorebooks(),
                            "sessions": db.list_sessions(),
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
                    self._send_json({"sessions": db.list_sessions(qs.get("character_id", [None])[0])})
                    return
                m = re.fullmatch(r"/api/sessions/([^/]+)/messages", path)
                if m:
                    self._send_json({"messages": db.list_messages(urllib.parse.unquote(m.group(1)))})
                    return
                if path == "/api/memory/config":
                    self._send_json({"config": db.get_memory_config()})
                    return
                if path == "/api/memories":
                    self._send_json({"memories": db.list_memories(qs.get("character_id", [None])[0], qs.get("layer", [None])[0])})
                    return
                if path == "/api/memories/graph":
                    self._send_json(build_3d_graph(db.list_memories(qs.get("character_id", [None])[0])))
                    return
                if path == "/api/memories/export":
                    self._send_json({"version": "1.0", "config": db.get_memory_config(), "memories": db.list_memories()})
                    return
                if not path.startswith("/api/"):
                    self._serve_static(path)
                    return
                self._send_json({"error": f"Unknown endpoint: {path}"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)

        def do_POST(self) -> None:
            path = urllib.parse.urlparse(self.path).path
            try:
                data = self._read_json()
                if path == "/api/providers":
                    self._send_json({"provider": mask_provider_for_client(db.upsert_provider(data))})
                    return
                m = re.fullmatch(r"/api/providers/([^/]+)/test", path)
                if m:
                    p = db.get_provider(urllib.parse.unquote(m.group(1)))
                    if not p:
                        self._send_json({"error": "Provider not found"}, 404)
                        return
                    self._send_json(test_provider_connection({**p, **{k: v for k, v in data.items() if v is not None}}))
                    return
                m = re.fullmatch(r"/api/providers/([^/]+)/models", path)
                if m:
                    pid = urllib.parse.unquote(m.group(1))
                    p = db.get_provider(pid)
                    if not p:
                        self._send_json({"error": "Provider not found"}, 404)
                        return
                    models = fetch_remote_models({**p, **{k: v for k, v in data.items() if v is not None}})
                    updated = db.upsert_provider({"id": pid, "available_models": models})
                    self._send_json({"models": models, "provider": mask_provider_for_client(updated)})
                    return
                if path == "/api/presets":
                    self._send_json({"preset": db.upsert_preset(data)})
                    return
                if path == "/api/characters":
                    self._send_json({"character": db.upsert_character(data)})
                    return
                if path == "/api/characters/import":
                    self._send_json({"character": db.upsert_character(parse_sillytavern_card(data))})
                    return
                if path == "/api/personas":
                    self._send_json({"persona": db.upsert_persona(data)})
                    return
                if path == "/api/lorebooks":
                    self._send_json({"lorebook": db.upsert_lorebook(data)})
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
                    imported = [db.upsert_memory(item) for item in (data.get("memories") or [])]
                    self._send_json({"imported_count": len(imported), "graph": build_3d_graph(db.list_memories())})
                    return
                if path == "/api/memories/recall":
                    self._send_json(recall_memories(data.get("query", ""), db.list_memories(data.get("character_id")), db.get_memory_config(), forced_ids=data.get("forced_ids") or []))
                    return
                if path == "/api/chat":
                    self._handle_chat(data)
                    return
                if path == "/api/voice/synthesize":
                    cfg = db.get_voice_config()
                    if isinstance(data.get("config_override"), dict):
                        for k, v in data["config_override"].items():
                            cfg[k] = v
                    result = synthesize_speech(cfg, data.get("text", ""), character_id=data.get("character_id"))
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
            path = urllib.parse.urlparse(self.path).path
            try:
                data = self._read_json()
                if path == "/api/memory/config":
                    self._send_json({"config": db.save_memory_config(data)})
                    return
                if path == "/api/voice/config":
                    self._send_json({"config": db.save_voice_config(data)})
                    return
                m = re.fullmatch(r"/api/messages/([^/]+)", path)
                if m:
                    self._send_json({"ok": db.update_message(urllib.parse.unquote(m.group(1)), data.get("content", ""))})
                    return
                self._send_json({"error": f"Unknown endpoint: {path}"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)

        def do_DELETE(self) -> None:
            path = urllib.parse.urlparse(self.path).path
            try:
                routes = [
                    (r"/api/providers/([^/]+)", db.delete_provider),
                    (r"/api/presets/([^/]+)", db.delete_preset),
                    (r"/api/characters/([^/]+)", db.delete_character),
                    (r"/api/lorebooks/([^/]+)", db.delete_lorebook),
                    (r"/api/sessions/([^/]+)", db.delete_session),
                    (r"/api/messages/([^/]+)", db.delete_message),
                    (r"/api/memories/([^/]+)", db.delete_memory),
                ]
                for pattern, fn in routes:
                    m = re.fullmatch(pattern, path)
                    if m:
                        self._send_json({"ok": fn(urllib.parse.unquote(m.group(1)))})
                        return
                self._send_json({"error": f"Unknown endpoint: {path}"}, 404)
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)

        def _send_sse(self, event: str, payload: dict[str, Any]) -> None:
            self.wfile.write(f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8"))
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

            recalled_pack = {"items": [], "total_tokens": 0, "formatted": "", "query": user_text}
            if mem_cfg.get("enabled") and (mem_cfg.get("auto_recall") or forced_ids):
                recalled_pack = recall_memories(user_text, db.list_memories(character["id"]), mem_cfg, forced_ids=forced_ids)
                if not mem_cfg.get("auto_recall") and forced_ids:
                    recalled_pack["items"] = [i for i in recalled_pack["items"] if i.get("forced")]
                recalled_ids = [i["id"] for i in recalled_pack["items"]]
                db.mark_memories_recalled(recalled_ids)
            else:
                recalled_ids = []

            lore_hits = match_lorebooks("\n".join(m["content"] for m in history[-4:]), db.list_lorebooks())
            params = dict(preset.get("params") or {})
            prompt_messages = assemble_prompt_messages(character, persona, preset, lore_hits, recalled_pack["formatted"], history, int(params.get("context_length") or 16384))

            if not want_sse:
                reply = "".join(stream_chat(provider, prompt_messages, {**params, "stream": False}, character["name"], user_text, recalled_pack["items"]))
                saved = db.add_message(session_id, "assistant", reply, recalled_memory_ids=recalled_ids, meta={"provider": provider["id"], "model": provider["model"]})
                auto_mem = None
                if mem_cfg.get("enabled") and mem_cfg.get("auto_extract"):
                    cand = auto_extract_memory_candidate(user_text, reply)
                    if cand:
                        cand["character_id"] = character["id"]
                        auto_mem = db.upsert_memory(cand)
                self._send_json({"message": saved, "recalled": recalled_pack["items"], "lore_hits": [l["name"] for l in lore_hits], "auto_memory": auto_mem})
                return

            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()

            self._send_sse("recall", {"items": [{"id": i["id"], "title": i["title"], "layer": i["layer"], "score": i["score"], "reasons": i["reasons"], "forced": i.get("forced", False)} for i in recalled_pack["items"]], "total_tokens": recalled_pack["total_tokens"], "lore_hits": [l["name"] for l in lore_hits]})
            full_parts: list[str] = []
            try:
                for piece in stream_chat(provider, prompt_messages, params, character["name"], user_text, recalled_pack["items"]):
                    full_parts.append(piece)
                    self._send_sse("delta", {"text": piece})
                reply = "".join(full_parts)
                saved = db.add_message(session_id, "assistant", reply, recalled_memory_ids=recalled_ids, meta={"provider": provider["id"], "model": provider["model"]})
                auto_mem = None
                if mem_cfg.get("enabled") and mem_cfg.get("auto_extract"):
                    cand = auto_extract_memory_candidate(user_text, reply)
                    if cand:
                        cand["character_id"] = character["id"]
                        auto_mem = db.upsert_memory(cand)
                self._send_sse("done", {"message": saved, "recalled_ids": recalled_ids, "auto_memory": auto_mem})
            except Exception as exc:
                self._send_sse("error", {"error": str(exc)})

    return TavernHandler


def create_server(host: str = "127.0.0.1", port: int = 8000, db_path: str | Path | None = None) -> ThreadingHTTPServer:
    db = Database(db_path)
    server = ThreadingHTTPServer((host, port), create_handler(db))
    server.db = db  # type: ignore[attr-defined]
    return server
