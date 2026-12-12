"""Voice / TTS provider adapter and text cleaner for Tavern-Hub."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_VOICE_CONFIG: dict[str, Any] = {
    "enabled": True,
    "auto_play": False,
    "strip_actions": True,
    "provider": "browser",
    "base_url": "https://api.openai.com/v1",
    "api_key": "",
    "model": "tts-1",
    "voice_id": "nova",
    "lang": "zh-CN",
    "speed": 1.0,
    "pitch": 1.0,
    "volume": 0.9,
    "response_format": "mp3",
    "gpt_sovits_url": "http://127.0.0.1:9880/tts",
    "gpt_sovits_ref_audio": "",
    "gpt_sovits_prompt_text": "",
    "elevenlabs_stability": 0.5,
    "elevenlabs_similarity": 0.75,
    "ambience": {
        "enabled": False,
        "preset": "rain",
        "volume": 0.25,
    },
    "character_voices": {},
}

VOICE_PROVIDER_PRESETS: dict[str, dict[str, Any]] = {
    "browser": {
        "name": "浏览器内置语音 (Web Speech · 零配置免费)",
        "voices": ["zh-CN", "zh-TW", "en-US", "ja-JP"],
    },
    "openai": {
        "name": "OpenAI / Edge-TTS 兼容 (/v1/audio/speech)",
        "voices": ["nova", "alloy", "ash", "coral", "echo", "fable", "onyx", "sage", "shimmer"],
    },
    "elevenlabs": {
        "name": "ElevenLabs 高拟真语音",
        "voices": ["21m00Tcm4TlvDq8ikWAM", "EXAVITQu4vr4xnSDxMaL", "ErXwobaYiN019PkySvjV"],
    },
    "gpt_sovits": {
        "name": "本地 GPT-SoVITS / Fish Speech / CosyVoice",
        "voices": ["default"],
    },
}

ACTION_ASTERISK_RE = re.compile(r"\*[^*\n]{1,240}\*")
BRACKET_META_RE = re.compile(r"\[[^\]]{1,120}\]")
CODE_INLINE_RE = re.compile(r"`[^`]+`")


def clean_text_for_tts(text: str, strip_actions: bool = True) -> str:
    """Prepare roleplay text for natural speech synthesis."""
    s = (text or "").strip()
    if not s:
        return ""
    s = CODE_INLINE_RE.sub("", s)
    s = BRACKET_META_RE.sub("", s)
    if strip_actions:
        s = ACTION_ASTERISK_RE.sub("", s)
    s = s.replace("*", "").replace("#", "")
    s = re.sub(r"\s+", " ", s).strip()
    return s[:2000]


def build_tts_request(
    config: dict[str, Any],
    text: str,
    voice_override: str | None = None,
) -> tuple[str, dict[str, str], bytes, str]:
    """Build HTTP request tuple (url, headers, body_bytes, content_type) for external TTS providers."""
    provider = config.get("provider", "browser")
    voice_id = (voice_override or config.get("voice_id") or "nova").strip()
    speed = max(0.25, min(4.0, float(config.get("speed") or 1.0)))

    if provider == "openai":
        base = (config.get("base_url") or "https://api.openai.com/v1").rstrip("/")
        url = f"{base}/audio/speech"
        fmt = config.get("response_format") or "mp3"
        headers = {"Content-Type": "application/json"}
        if config.get("api_key"):
            headers["Authorization"] = f"Bearer {config['api_key']}"
        body = json.dumps(
            {
                "model": config.get("model") or "tts-1",
                "input": text,
                "voice": voice_id,
                "speed": speed,
                "response_format": fmt,
            },
            ensure_ascii=False,
        ).encode("utf-8")
        mime = "audio/wav" if fmt == "wav" else "audio/mpeg"
        return url, headers, body, mime

    if provider == "elevenlabs":
        base = (config.get("base_url") or "https://api.elevenlabs.io/v1").rstrip("/")
        url = f"{base}/text-to-speech/{urllib.parse.quote(voice_id)}"
        headers = {
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
            "xi-api-key": config.get("api_key") or "",
        }
        body = json.dumps(
            {
                "text": text,
                "model_id": config.get("model") or "eleven_multilingual_v2",
                "voice_settings": {
                    "stability": float(config.get("elevenlabs_stability", 0.5)),
                    "similarity_boost": float(config.get("elevenlabs_similarity", 0.75)),
                },
            },
            ensure_ascii=False,
        ).encode("utf-8")
        return url, headers, body, "audio/mpeg"

    if provider == "gpt_sovits":
        url = (config.get("gpt_sovits_url") or "http://127.0.0.1:9880/tts").strip()
        headers = {"Content-Type": "application/json"}
        lang_raw = (config.get("lang") or "zh-CN").lower()
        text_lang = "zh" if lang_raw.startswith("zh") else ("ja" if lang_raw.startswith("ja") else "en")
        body = json.dumps(
            {
                "text": text,
                "text_lang": text_lang,
                "ref_audio_path": config.get("gpt_sovits_ref_audio") or "",
                "prompt_text": config.get("gpt_sovits_prompt_text") or "",
                "prompt_lang": text_lang,
                "speed_factor": speed,
            },
            ensure_ascii=False,
        ).encode("utf-8")
        return url, headers, body, "audio/wav"

    raise ValueError(f"Unsupported external TTS provider: {provider}")


def synthesize_speech(
    config: dict[str, Any],
    text: str,
    character_id: str | None = None,
) -> dict[str, Any]:
    """Synthesize speech or return browser-mode playback instruction."""
    cleaned = clean_text_for_tts(text, strip_actions=bool(config.get("strip_actions", True)))
    if not cleaned:
        return {"mode": "empty", "text": ""}

    char_voices = config.get("character_voices") or {}
    voice_override = char_voices.get(character_id) if character_id else None
    provider = config.get("provider", "browser")

    if provider == "browser":
        return {
            "mode": "browser",
            "text": cleaned,
            "voice_id": voice_override or config.get("voice_id") or "",
            "lang": config.get("lang") or "zh-CN",
            "speed": float(config.get("speed") or 1.0),
            "pitch": float(config.get("pitch") or 1.0),
            "volume": float(config.get("volume") or 0.9),
        }

    url, headers, body, fallback_mime = build_tts_request(config, cleaned, voice_override=voice_override)
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            audio_bytes = resp.read()
            mime = resp.headers.get("Content-Type") or fallback_mime
            return {
                "mode": "audio",
                "audio": audio_bytes,
                "mime": mime.split(";")[0].strip(),
                "text": cleaned,
            }
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="ignore")[:300]
        raise RuntimeError(f"TTS API 返回 HTTP {e.code}: {err}") from e
    except Exception as e:
        raise RuntimeError(f"连接 TTS 服务失败: {e}") from e
