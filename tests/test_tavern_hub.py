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

        for asset in ("/", "/css/style.css", "/js/api.js", "/js/memory3d.js", "/js/app.js"):
            with urllib.request.urlopen(self.base + asset, timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                self.assertGreater(len(resp.read()), 100)

    def test_memory_crud_and_chat_sse_flow(self) -> None:
        code, cfg_res = self._req("/api/memory/config", "PUT", {"top_k": 4, "retrieval_mode": "hybrid"})
        self.assertEqual(code, 200)
        self.assertEqual(cfg_res["config"]["top_k"], 4)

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

        code, recall = self._req("/api/memories/recall", "POST", {"query": "星徽金钥匙", "forced_ids": [mem_id]})
        self.assertEqual(code, 200)
        self.assertEqual(recall["items"][0]["id"], mem_id)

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

        char_v2 = export_sillytavern_card(boot["characters"][0])
        parsed = parse_sillytavern_card(char_v2)
        self.assertEqual(parsed["name"], boot["characters"][0]["name"])


if __name__ == "__main__":
    unittest.main()
