"""Unit and end-to-end API integration tests for Tavern-Hub."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from backend.app import create_server, export_sillytavern_card, parse_sillytavern_card
from backend.db import Database
from backend.memory_engine import (
    assign_3d_position,
    auto_extract_memory_candidate,
    build_3d_graph,
    recall_memories,
)
from backend.models_provider import build_provider_request
from backend.voice_provider import build_tts_request, clean_text_for_tts
from scripts.build_packages import build_all


class TestModelsProvider(unittest.TestCase):
    def test_openai_anthropic_gemini_request_builders(self) -> None:
        msgs = [
            {"role": "system", "content": "You are Iris."},
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Welcome!"},
        ]
        params = {
            "temperature": 0.85,
            "top_p": 0.9,
            "top_k": 40,
            "min_p": 0.05,
            "frequency_penalty": 0.1,
            "presence_penalty": 0.2,
            "repetition_penalty": 1.1,
            "max_tokens": 512,
            "stop_sequences": ["###"],
        }

        u1, h1, b1 = build_provider_request(
            {"id": "openrouter", "protocol": "openai", "base_url": "https://openrouter.ai/api/v1", "api_key": "k", "model": "m"},
            msgs,
            params,
            stream=True,
        )
        self.assertTrue(u1.endswith("/chat/completions"))
        self.assertEqual(h1["Authorization"], "Bearer k")
        self.assertEqual(b1["stop"], ["###"])
        self.assertEqual(b1["min_p"], 0.05)

        u2, h2, b2 = build_provider_request(
            {"id": "anthropic", "protocol": "anthropic", "base_url": "https://api.anthropic.com/v1", "api_key": "ak", "model": "claude"},
            msgs,
            params,
            stream=False,
        )
        self.assertTrue(u2.endswith("/messages"))
        self.assertEqual(h2["x-api-key"], "ak")
        self.assertEqual(b2["system"], "You are Iris.")
        self.assertEqual(b2["stop_sequences"], ["###"])

        u3, _, b3 = build_provider_request(
            {"id": "gemini", "protocol": "gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta", "api_key": "gk", "model": "gemini-2.5-flash"},
            msgs,
            params,
            stream=True,
        )
        self.assertIn("streamGenerateContent", u3)
        self.assertIn("systemInstruction", b3)
        self.assertEqual(b3["generationConfig"]["maxOutputTokens"], 512)


class TestMemory3DEngine(unittest.TestCase):
    def test_3d_layout_graph_and_callable_recall(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "test.db")
            mems = db.list_memories()
            self.assertGreaterEqual(len(mems), 8)

            x, y, z = assign_3d_position("core", 0, 8, "seed-1")
            self.assertTrue(all(isinstance(v, float) for v in (x, y, z)))

            graph = build_3d_graph(mems)
            self.assertEqual(len(graph["nodes"]), len(mems))
            self.assertIn("core", graph["layers"])
            self.assertGreater(len(graph["edges"]), 0)

            cfg = db.get_memory_config()
            res = recall_memories("七号泊位 航图 坐标", mems, cfg, forced_ids=["mem-rel-02"])
            ids = [i["id"] for i in res["items"]]
            self.assertIn("mem-rel-02", ids)
            self.assertTrue(res["items"][0]["forced"])
            self.assertIn("【调用式 3D 记忆库召回】", res["formatted"])

            cand = auto_extract_memory_candidate("请记住我最喜欢喝冰美式和星尘特调", "好的，我记下了。")
            self.assertIsNotNone(cand)
            self.assertEqual(cand["layer"], "core")


class TestHTTPServerIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.server = create_server("127.0.0.1", 0, Path(cls._tmp.name) / "api.db")
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls._tmp.cleanup()

    def _req(self, path: str, method: str = "GET", body: dict | None = None) -> tuple[int, dict]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            self.base + path,
            data=data,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_bootstrap_and_static_assets(self) -> None:
        code, health = self._req("/api/health")
        self.assertEqual(code, 200)
        self.assertTrue(health["ok"])

        code, boot = self._req("/api/bootstrap")
        self.assertEqual(code, 200)
        self.assertGreaterEqual(len(boot["providers"]), 12)
        self.assertGreaterEqual(len(boot["presets"]), 3)
        self.assertGreaterEqual(len(boot["memory_graph"]["nodes"]), 8)

        for asset in ("/", "/css/style.css", "/js/api.js", "/js/anime_art.js", "/js/memory3d.js", "/js/voice.js", "/js/app.js"):
            with urllib.request.urlopen(self.base + asset, timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                self.assertGreater(len(resp.read()), 100)

    def test_voice_config_and_synthesize(self) -> None:
        cleaned = clean_text_for_tts("*轻轻微笑* 欢迎来到琥珀灯塔 [系统提示]", strip_actions=True)
        self.assertEqual(cleaned, "欢迎来到琥珀灯塔")

        u1, h1, _, m1 = build_tts_request(
            {"provider": "openai", "base_url": "https://api.openai.com/v1", "api_key": "sk", "voice_id": "nova"},
            "你好",
        )
        self.assertTrue(u1.endswith("/audio/speech"))
        self.assertEqual(h1["Authorization"], "Bearer sk")
        self.assertEqual(m1, "audio/mpeg")

        u2, h2, _, _ = build_tts_request(
            {"provider": "elevenlabs", "api_key": "ek", "voice_id": "v1"},
            "hello",
        )
        self.assertIn("/text-to-speech/v1", u2)
        self.assertEqual(h2["xi-api-key"], "ek")

        u3, _, _, m3 = build_tts_request(
            {"provider": "gpt_sovits", "gpt_sovits_url": "http://127.0.0.1:9880/tts", "lang": "zh-CN"},
            "你好",
        )
        self.assertEqual(u3, "http://127.0.0.1:9880/tts")
        self.assertEqual(m3, "audio/wav")

        code, vcfg = self._req("/api/voice/config", "PUT", {"provider": "browser", "speed": 1.15, "auto_play": True})
        self.assertEqual(code, 200)
        self.assertEqual(vcfg["config"]["speed"], 1.15)
        self.assertTrue(vcfg["config"]["auto_play"])

        code, synth = self._req("/api/voice/synthesize", "POST", {"text": "*举杯* 干杯，旅人！"})
        self.assertEqual(code, 200)
        self.assertEqual(synth["mode"], "browser")
        self.assertEqual(synth["text"], "干杯，旅人！")

    def test_three_platform_packaging(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            built = build_all(Path(tmp), version="1.1.0")
            names = [p.name for p in built]
            self.assertIn("Tavern-Hub-1.1.0-linux.tar.gz", names)
            self.assertIn("Tavern-Hub-1.1.0-windows.zip", names)
            self.assertIn("Tavern-Hub-1.1.0-android-termux.tar.gz", names)
            self.assertIn("SHA256SUMS.txt", names)
            for p in built:
                self.assertGreater(p.stat().st_size, 50)

    def test_memory_crud_and_chat_sse_flow(self) -> None:
        # Update memory config
        code, cfg_res = self._req("/api/memory/config", "PUT", {"top_k": 4, "retrieval_mode": "hybrid"})
        self.assertEqual(code, 200)
        self.assertEqual(cfg_res["config"]["top_k"], 4)

        # Create a 3D memory node
        code, created = self._req(
            "/api/memories",
            "POST",
            {
                "title": "密室金钥匙",
                "content": "吧台第三格抽屉里藏着一把刻有星徽的金钥匙。",
                "layer": "episodic",
                "tags": ["钥匙", "吧台", "线索"],
                "importance": 0.91,
            },
        )
        self.assertEqual(code, 200)
        mem_id = created["memory"]["id"]

        # Callable recall test
        code, recall = self._req("/api/memories/recall", "POST", {"query": "星徽金钥匙", "forced_ids": [mem_id]})
        self.assertEqual(code, 200)
        self.assertEqual(recall["items"][0]["id"], mem_id)

        # SSE Chat flow (uses offline demo mode when no API key is configured)
        _, boot = self._req("/api/bootstrap")
        session_id = boot["sessions"][0]["id"]
        req = urllib.request.Request(
            self.base + "/api/chat",
            data=json.dumps(
                {
                    "session_id": session_id,
                    "message": "请记住我拿到了星徽金钥匙",
                    "forced_memory_ids": [mem_id],
                    "stream": True,
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw_sse = resp.read().decode("utf-8")
        self.assertIn("event: recall", raw_sse)
        self.assertIn("event: delta", raw_sse)
        self.assertIn("event: done", raw_sse)
        self.assertIn(mem_id, raw_sse)

        # Character V2 import/export roundtrip
        char_v2 = export_sillytavern_card(boot["characters"][0])
        parsed = parse_sillytavern_card(char_v2)
        self.assertEqual(parsed["name"], boot["characters"][0]["name"])

    def test_media_upload_and_custom_personas(self) -> None:
        # Upload video avatar
        video_bytes = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"
        req = urllib.request.Request(
            self.base + "/api/media/upload",
            data=video_bytes,
            headers={"Content-Type": "video/mp4", "X-Filename": "avatar_loop.mp4"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            up = json.loads(resp.read().decode("utf-8"))
        self.assertTrue(up["is_video"])
        self.assertTrue(up["url"].startswith("/api/media/"))

        with urllib.request.urlopen(self.base + up["url"], timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.read(), video_bytes)

        # Save custom persona card with video avatar & tagline
        code, p_res = self._req(
            "/api/personas",
            "POST",
            {
                "name": "星渊剑客",
                "avatar": up["url"],
                "tagline": "携带星辉长剑的旅者",
                "description": "曾游历七大星港，擅长解读记忆晶核。",
                "is_active": True,
            },
        )
        self.assertEqual(code, 200)
        pid = p_res["persona"]["id"]
        self.assertEqual(p_res["persona"]["avatar"], up["url"])
        self.assertEqual(p_res["persona"]["tagline"], "携带星辉长剑的旅者")

        # Save character with custom video background
        code, c_res = self._req(
            "/api/characters",
            "POST",
            {
                "name": "测试角色",
                "avatar": up["url"],
                "background": up["url"],
            },
        )
        self.assertEqual(code, 200)
        self.assertEqual(c_res["character"]["background"], up["url"])

        # Delete custom persona
        code, d_res = self._req(f"/api/personas/{pid}", "DELETE")
        self.assertEqual(code, 200)
        self.assertTrue(d_res["ok"])


if __name__ == "__main__":
    unittest.main()
