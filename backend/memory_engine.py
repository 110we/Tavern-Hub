"""Callable 3D Memory Engine: 5-layer orbital layout, hybrid retrieval, and graph edges."""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
import urllib.request
from collections import Counter
from typing import Any

MEMORY_LAYERS: dict[str, dict[str, Any]] = {
    "core": {"label": "核心设定", "radius": 1.15, "color": "#f5b942"},
    "relationship": {"label": "关系羁绊", "radius": 2.05, "color": "#ff6b9d"},
    "episodic": {"label": "情景记忆", "radius": 2.95, "color": "#38bdf8"},
    "lore": {"label": "世界知识", "radius": 3.85, "color": "#a78bfa"},
    "working": {"label": "短期工作", "radius": 4.65, "color": "#34d399"},
}

TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+|[\u4e00-\u9fff]")


def tokenize(text: str) -> list[str]:
    """Bilingual tokenizer supporting English words and Chinese unigrams + bigrams."""
    if not text:
        return []
    raw = TOKEN_RE.findall(text.lower())
    tokens: list[str] = list(raw)
    cjk_runs = re.findall(r"[\u4e00-\u9fff]{2,}", text)
    for run in cjk_runs:
        for i in range(len(run) - 1):
            tokens.append(run[i : i + 2])
    return tokens


def estimate_tokens(text: str) -> int:
    """Rough token count estimate for Chinese/English mixed text."""
    if not text:
        return 0
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    other = len(text) - cjk
    return max(1, int(cjk * 1.1 + other / 3.8))


def assign_3d_position(layer: str, index: int, total: int, seed_key: str = "") -> tuple[float, float, float]:
    """Place a memory node on a 3D spherical orbital shell according to its memory layer."""
    meta = MEMORY_LAYERS.get(layer, MEMORY_LAYERS["episodic"])
    radius = meta["radius"]
    h = int(hashlib.sha256(f"{layer}:{seed_key}:{index}".encode("utf-8")).hexdigest()[:8], 16)
    golden_angle = math.pi * (3.0 - math.sqrt(5.0))
    n = max(total, 6)
    t = ((index + (h % 97) / 97.0) % n) / n
    y_norm = 1.0 - 2.0 * min(max(t, 0.05), 0.95)
    ring_r = math.sqrt(max(0.0, 1.0 - y_norm * y_norm))
    theta = golden_angle * (index + 1) + (h % 360) * math.pi / 180.0
    jitter = 0.92 + ((h >> 8) % 17) * 0.01
    r = radius * jitter
    return (
        round(math.cos(theta) * ring_r * r, 4),
        round(y_norm * r * 0.72, 4),
        round(math.sin(theta) * ring_r * r, 4),
    )


def cosine_sim(v1: list[float], v2: list[float]) -> float:
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0
    dot = sum(a * b for a, b in zip(v1, v2))
    n1 = math.sqrt(sum(a * a for a in v1))
    n2 = math.sqrt(sum(b * b for b in v2))
    if n1 == 0.0 or n2 == 0.0:
        return 0.0
    return dot / (n1 * n2)


def fetch_embedding(text: str, config: dict[str, Any]) -> list[float]:
    """Optional external OpenAI-compatible embedding call."""
    if not config.get("embedding_enabled") or not config.get("embedding_api_key"):
        return []
    url = config.get("embedding_base_url", "https://api.openai.com/v1").rstrip("/") + "/embeddings"
    payload = json.dumps(
        {"model": config.get("embedding_model", "text-embedding-3-small"), "input": text[:4000]}
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config['embedding_api_key']}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["data"][0]["embedding"]
    except Exception:
        return []


def _tfidf_similarity(query_tokens: list[str], doc_tokens: list[str], idf: dict[str, float]) -> float:
    if not query_tokens or not doc_tokens:
        return 0.0
    qc = Counter(query_tokens)
    dc = Counter(doc_tokens)
    dot = 0.0
    qnorm = 0.0
    dnorm = 0.0
    for term, count in qc.items():
        w = count * idf.get(term, 1.0)
        qnorm += w * w
        if term in dc:
            dot += w * (dc[term] * idf.get(term, 1.0))
    for term, count in dc.items():
        w = count * idf.get(term, 1.0)
        dnorm += w * w
    if qnorm <= 0.0 or dnorm <= 0.0:
        return 0.0
    return dot / math.sqrt(qnorm * dnorm)


def recall_memories(
    query: str,
    memories: list[dict[str, Any]],
    config: dict[str, Any],
    forced_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Hybrid recall for the callable 3D memory vault."""
    forced_set = set(forced_ids or [])
    if not memories:
        return {"items": [], "total_tokens": 0, "formatted": "", "query": query}

    now = time.time()
    mode = config.get("retrieval_mode", "hybrid")
    top_k = max(1, int(config.get("top_k", 5)))
    min_score = float(config.get("min_score", 0.12))
    max_tokens = max(100, int(config.get("max_inject_tokens", 1200)))
    time_decay = max(0.0, float(config.get("time_decay", 0.05)))
    layer_weights = config.get("layer_weights", {})

    doc_tokens_map: dict[str, list[str]] = {}
    df: Counter[str] = Counter()
    for m in memories:
        full_text = f"{m['title']} {' '.join(m.get('tags', []))} {m['content']}"
        toks = tokenize(full_text)
        doc_tokens_map[m["id"]] = toks
        for t in set(toks):
            df[t] += 1
    total_docs = len(memories)
    idf = {t: math.log((total_docs + 1.0) / (c + 1.0)) + 1.0 for t, c in df.items()}

    q_tokens = tokenize(query)
    q_lower = (query or "").lower()
    q_emb = fetch_embedding(query, config) if (query and mode in ("hybrid", "semantic")) else []

    scored: list[dict[str, Any]] = []
    for m in memories:
        mid = m["id"]
        is_forced = mid in forced_set
        is_pinned = bool(m.get("pinned"))
        reasons: list[str] = []

        matched_tags = [tag for tag in m.get("tags", []) if tag and tag.lower() in q_lower]
        title_hit = bool(m["title"] and m["title"].lower() in q_lower)
        kw_score = min(1.0, len(matched_tags) * 0.35 + (0.45 if title_hit else 0.0))
        if matched_tags:
            reasons.append(f"标签命中:{','.join(matched_tags[:3])}")
        if title_hit:
            reasons.append("标题精确命中")

        tfidf = _tfidf_similarity(q_tokens, doc_tokens_map[mid], idf)
        if tfidf >= 0.15:
            reasons.append(f"语义相关:{tfidf:.2f}")

        emb_sim = 0.0
        if q_emb and m.get("embedding"):
            emb_sim = max(0.0, cosine_sim(q_emb, m["embedding"]))
            if emb_sim >= 0.25:
                reasons.append(f"向量相似:{emb_sim:.2f}")

        if mode == "keyword":
            base_sim = max(kw_score, tfidf * 0.5)
        elif mode == "semantic":
            base_sim = emb_sim if emb_sim > 0 else tfidf
        else:
            base_sim = max(kw_score, tfidf * 0.85 + kw_score * 0.45, emb_sim)

        lw = float(layer_weights.get(m.get("layer", "episodic"), 1.0))
        importance = float(m.get("importance", 0.7))
        age_days = max(0.0, (now - float(m.get("updated_at", now))) / 86400.0)
        decay_factor = 1.0 / (1.0 + time_decay * age_days)

        final_score = base_sim * lw * (0.65 + 0.35 * importance) * decay_factor
        if is_pinned:
            final_score = max(final_score, 0.85) + 0.15
            reasons.append("常驻置顶")
        if is_forced:
            final_score = max(final_score, 1.5) + 0.5
            reasons.append("3D记忆库手动调用")

        if is_forced or is_pinned or final_score >= min_score:
            scored.append(
                {
                    **m,
                    "score": round(final_score, 4),
                    "reasons": reasons or ["基础权重召回"],
                    "forced": is_forced,
                    "tokens": estimate_tokens(f"{m['title']}: {m['content']}"),
                }
            )

    scored.sort(key=lambda x: (x["forced"], x["pinned"], x["score"]), reverse=True)

    selected: list[dict[str, Any]] = []
    used_tokens = 0
    for item in scored:
        if not item["forced"] and len(selected) >= top_k:
            continue
        if used_tokens + item["tokens"] > max_tokens and selected and not item["forced"]:
            continue
        selected.append(item)
        used_tokens += item["tokens"]

    lines = []
    for item in selected:
        layer_label = MEMORY_LAYERS.get(item["layer"], {}).get("label", item["layer"])
        tag_str = f" [{', '.join(item['tags'])}]" if item.get("tags") else ""
        lines.append(f"- [{layer_label}] {item['title']}{tag_str}：{item['content']}")

    template = config.get("inject_template") or "【调用式 3D 记忆库召回】\n{memories}"
    formatted = template.replace("{memories}", "\n".join(lines)) if lines else ""
    return {
        "query": query,
        "items": selected,
        "total_tokens": used_tokens,
        "formatted": formatted,
    }


def build_3d_graph(memories: list[dict[str, Any]]) -> dict[str, Any]:
    """Build 3D scene graph (nodes + semantic edges + orbital layer metadata)."""
    nodes = []
    token_sets: dict[str, set[str]] = {}
    for m in memories:
        layer = m.get("layer", "episodic")
        lmeta = MEMORY_LAYERS.get(layer, MEMORY_LAYERS["episodic"])
        nodes.append(
            {
                "id": m["id"],
                "title": m["title"],
                "content": m["content"],
                "layer": layer,
                "layer_label": lmeta["label"],
                "color": lmeta["color"],
                "tags": m.get("tags", []),
                "importance": m.get("importance", 0.7),
                "pinned": bool(m.get("pinned")),
                "recall_count": m.get("recall_count", 0),
                "last_recalled_at": m.get("last_recalled_at", 0),
                "pos": m["pos"],
                "updated_at": m.get("updated_at", 0),
            }
        )
        token_sets[m["id"]] = set(tokenize(f"{m['title']} {' '.join(m.get('tags', []))} {m['content']}"))

    edges = []
    n = len(memories)
    for i in range(n):
        for j in range(i + 1, n):
            a, b = memories[i], memories[j]
            shared_tags = set(a.get("tags", [])) & set(b.get("tags", []))
            ta, tb = token_sets[a["id"]], token_sets[b["id"]]
            jaccard = (len(ta & tb) / len(ta | tb)) if (ta and tb) else 0.0
            strength = min(1.0, len(shared_tags) * 0.45 + jaccard * 1.4)
            if strength >= 0.22:
                edges.append(
                    {
                        "source": a["id"],
                        "target": b["id"],
                        "strength": round(strength, 3),
                        "shared_tags": sorted(shared_tags),
                    }
                )

    return {
        "layers": MEMORY_LAYERS,
        "nodes": nodes,
        "edges": edges,
    }


def auto_extract_memory_candidate(user_text: str, assistant_text: str) -> dict[str, Any] | None:
    """Detect memorable facts/promises/preferences to auto-record into working/episodic memory."""
    text = (user_text or "").strip()
    if len(text) < 8:
        return None
    triggers = [
        ("记住", "core", 0.9),
        ("我叫", "relationship", 0.88),
        ("我喜欢", "relationship", 0.82),
        ("约定", "episodic", 0.85),
        ("秘密", "episodic", 0.86),
        ("密码", "core", 0.85),
        ("暗号", "relationship", 0.9),
        ("计划", "working", 0.78),
        ("remember", "core", 0.88),
    ]
    lower = text.lower()
    for kw, layer, imp in triggers:
        if kw in lower:
            snippet = text[:120]
            reply_hint = (assistant_text or "").strip().splitlines()[0][:80] if assistant_text else ""
            content = snippet + (f"（回应摘要：{reply_hint}）" if reply_hint else "")
            return {
                "title": f"自动提取 · {snippet[:14]}",
                "content": content,
                "layer": layer,
                "tags": ["自动记忆", kw],
                "importance": imp,
                "pinned": False,
            }
    return None
