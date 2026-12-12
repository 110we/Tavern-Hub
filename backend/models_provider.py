"""Unified multi-protocol LLM provider adapter (OpenAI-compatible, Anthropic, Gemini)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Generator


def build_openai_request(
    provider: dict[str, Any],
    messages: list[dict[str, str]],
    params: dict[str, Any],
    stream: bool = True,
) -> tuple[str, dict[str, str], dict[str, Any]]:
    url = provider["base_url"].rstrip("/") + "/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream" if stream else "application/json",
    }
    if provider.get("api_key"):
        headers["Authorization"] = f"Bearer {provider['api_key']}"
    headers.update(provider.get("extra_headers") or {})

    body: dict[str, Any] = {
        "model": provider["model"],
        "messages": messages,
        "stream": bool(stream),
    }
    for key in ("temperature", "top_p", "max_tokens", "frequency_penalty", "presence_penalty"):
        if params.get(key) is not None:
            body[key] = params[key]
    if params.get("stop_sequences"):
        body["stop"] = params["stop_sequences"]
    # Optional extended samplers supported by OpenRouter/vLLM/Ollama/Kobold
    for ext_key in ("top_k", "min_p", "repetition_penalty"):
        val = params.get(ext_key)
        if val is not None and provider.get("id") in ("openrouter", "ollama", "lmstudio", "siliconflow", "custom"):
            if ext_key == "repetition_penalty" and float(val) == 1.0:
                continue
            if ext_key == "min_p" and float(val) <= 0.0:
                continue
            body[ext_key] = val
    return url, headers, body


def build_anthropic_request(
    provider: dict[str, Any],
    messages: list[dict[str, str]],
    params: dict[str, Any],
    stream: bool = True,
) -> tuple[str, dict[str, str], dict[str, Any]]:
    url = provider["base_url"].rstrip("/") + "/messages"
    headers = {
        "Content-Type": "application/json",
        "anthropic-version": "2023-06-01",
        "x-api-key": provider.get("api_key", ""),
    }
    headers.update(provider.get("extra_headers") or {})

    system_parts = [m["content"] for m in messages if m["role"] == "system"]
    chat_msgs = [
        {"role": m["role"], "content": m["content"]}
        for m in messages
        if m["role"] in ("user", "assistant")
    ]
    if not chat_msgs:
        chat_msgs = [{"role": "user", "content": "Hello"}]

    body: dict[str, Any] = {
        "model": provider["model"],
        "messages": chat_msgs,
        "max_tokens": int(params.get("max_tokens") or 1024),
        "stream": bool(stream),
    }
    if system_parts:
        body["system"] = "\n\n".join(system_parts)
    if params.get("temperature") is not None:
        body["temperature"] = min(1.0, max(0.0, float(params["temperature"])))
    if params.get("top_p") is not None:
        body["top_p"] = float(params["top_p"])
    if params.get("top_k") is not None and int(params["top_k"]) > 0:
        body["top_k"] = int(params["top_k"])
    if params.get("stop_sequences"):
        body["stop_sequences"] = params["stop_sequences"]
    return url, headers, body


def build_gemini_request(
    provider: dict[str, Any],
    messages: list[dict[str, str]],
    params: dict[str, Any],
    stream: bool = True,
) -> tuple[str, dict[str, str], dict[str, Any]]:
    action = "streamGenerateContent?alt=sse&" if stream else "generateContent?"
    model = provider["model"]
    api_key = provider.get("api_key", "")
    url = f"{provider['base_url'].rstrip('/')}/models/{model}:{action}key={api_key}"
    headers = {"Content-Type": "application/json"}
    headers.update(provider.get("extra_headers") or {})

    system_parts = [m["content"] for m in messages if m["role"] == "system"]
    contents = []
    for m in messages:
        if m["role"] == "system":
            continue
        role = "model" if m["role"] == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": m["content"]}]})
    if not contents:
        contents = [{"role": "user", "parts": [{"text": "Hello"}]}]

    gen_cfg: dict[str, Any] = {}
    if params.get("temperature") is not None:
        gen_cfg["temperature"] = float(params["temperature"])
    if params.get("top_p") is not None:
        gen_cfg["topP"] = float(params["top_p"])
    if params.get("top_k") is not None and int(params["top_k"]) > 0:
        gen_cfg["topK"] = int(params["top_k"])
    if params.get("max_tokens") is not None:
        gen_cfg["maxOutputTokens"] = int(params["max_tokens"])
    if params.get("stop_sequences"):
        gen_cfg["stopSequences"] = params["stop_sequences"]

    body: dict[str, Any] = {"contents": contents, "generationConfig": gen_cfg}
    if system_parts:
        body["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
    return url, headers, body


def build_provider_request(
    provider: dict[str, Any],
    messages: list[dict[str, str]],
    params: dict[str, Any],
    stream: bool = True,
) -> tuple[str, dict[str, str], dict[str, Any]]:
    proto = provider.get("protocol", "openai")
    if proto == "anthropic":
        return build_anthropic_request(provider, messages, params, stream=stream)
    if proto == "gemini":
        return build_gemini_request(provider, messages, params, stream=stream)
    return build_openai_request(provider, messages, params, stream=stream)


def _offline_demo_reply(
    character_name: str,
    user_text: str,
    recalled_items: list[dict[str, Any]],
) -> str:
    mem_hint = ""
    if recalled_items:
        titles = "、".join(f"「{m['title']}」" for m in recalled_items[:4])
        mem_hint = f"\n\n*[3D 记忆星图脉冲闪烁 — 已自动调用节点：{titles}]*\n"
    return (
        f"*（当前处于本地离线演示模式：尚未填写 `{character_name}` 对应模型渠道的 API Key，可在左侧「模型配置」中填入任意 OpenAI/DeepSeek/Claude/Gemini/Ollama 密钥后即刻接入真实大模型）*"
        f"{mem_hint}\n"
        f"{character_name}听完你说的「{user_text[:80]}」，轻轻点亮吧台上的全息 3D 记忆终端，微笑着回应道：\n"
        f"「我已经收到你的消息，并同步检索了 3D 记忆库。你可以在右上角随时呼出 3D 记忆星图，点击任意节点强制注入下一轮对话。」"
    )


def stream_chat(
    provider: dict[str, Any],
    messages: list[dict[str, str]],
    params: dict[str, Any],
    character_name: str = "AI",
    user_text: str = "",
    recalled_items: list[dict[str, Any]] | None = None,
) -> Generator[str, None, None]:
    """Stream text chunks from the configured LLM provider (falls back to offline demo if no API key)."""
    proto = provider.get("protocol", "openai")
    is_local = provider.get("id") in ("ollama", "lmstudio") or "127.0.0.1" in provider.get("base_url", "") or "localhost" in provider.get("base_url", "")
    if not provider.get("api_key") and not is_local:
        demo = _offline_demo_reply(character_name, user_text, recalled_items or [])
        for i in range(0, len(demo), 12):
            yield demo[i : i + 12]
        return

    use_stream = bool(params.get("stream", True))
    url, headers, body = build_provider_request(provider, messages, params, stream=use_stream)
    req = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            if not use_stream:
                raw = json.loads(resp.read().decode("utf-8"))
                yield _extract_non_stream_text(proto, raw)
                return

            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="ignore").strip()
                if not line or not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                try:
                    event = json.loads(payload)
                except json.JSONDecodeError:
                    continue
                chunk = _extract_stream_chunk(proto, event)
                if chunk:
                    yield chunk
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")[:500]
        raise RuntimeError(f"模型 API 返回 HTTP {e.code}: {err_body}") from e
    except Exception as e:
        raise RuntimeError(f"连接模型 API 失败: {e}") from e


def _extract_stream_chunk(proto: str, event: dict[str, Any]) -> str:
    if proto == "anthropic":
        if event.get("type") == "content_block_delta":
            return event.get("delta", {}).get("text", "")
        return ""
    if proto == "gemini":
        cands = event.get("candidates") or []
        if cands:
            parts = cands[0].get("content", {}).get("parts") or []
            return "".join(p.get("text", "") for p in parts)
        return ""
    choices = event.get("choices") or []
    if choices:
        delta = choices[0].get("delta") or {}
        return delta.get("content") or ""
    return ""


def _extract_non_stream_text(proto: str, data: dict[str, Any]) -> str:
    if proto == "anthropic":
        return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    if proto == "gemini":
        cands = data.get("candidates") or []
        if cands:
            parts = cands[0].get("content", {}).get("parts") or []
            return "".join(p.get("text", "") for p in parts)
        return ""
    choices = data.get("choices") or []
    if choices:
        return choices[0].get("message", {}).get("content", "")
    return ""


def fetch_remote_models(provider: dict[str, Any]) -> list[str]:
    """Fetch available model IDs from provider's /models endpoint."""
    proto = provider.get("protocol", "openai")
    base = provider["base_url"].rstrip("/")
    api_key = provider.get("api_key", "")
    if proto == "gemini":
        url = f"{base}/models?key={api_key}"
        headers = {}
    elif proto == "anthropic":
        url = f"{base}/models"
        headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
    else:
        url = f"{base}/models"
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        if proto == "gemini":
            return sorted(
                m["name"].replace("models/", "")
                for m in data.get("models", [])
                if "name" in m
            )
        return sorted(m["id"] for m in data.get("data", []) if "id" in m)


def test_provider_connection(provider: dict[str, Any]) -> dict[str, Any]:
    """Quick connectivity & credential check against the provider."""
    try:
        models = fetch_remote_models(provider)
        return {"ok": True, "models_count": len(models), "sample_models": models[:12]}
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")[:300]
        return {"ok": False, "error": f"HTTP {e.code}: {detail}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}
