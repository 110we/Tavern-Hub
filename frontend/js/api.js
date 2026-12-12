/** REST & SSE API client for Tavern-Hub */

async function request(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `HTTP ${res.status}`);
  }
  return data;
}

export const api = {
  bootstrap: () => request("/api/bootstrap"),

  // Providers
  saveProvider: (payload) => request("/api/providers", { method: "POST", body: JSON.stringify(payload) }),
  testProvider: (id, payload = {}) =>
    request(`/api/providers/${encodeURIComponent(id)}/test`, { method: "POST", body: JSON.stringify(payload) }),
  fetchModels: (id, payload = {}) =>
    request(`/api/providers/${encodeURIComponent(id)}/models`, { method: "POST", body: JSON.stringify(payload) }),

  // Presets
  savePreset: (payload) => request("/api/presets", { method: "POST", body: JSON.stringify(payload) }),
  deletePreset: (id) => request(`/api/presets/${encodeURIComponent(id)}`, { method: "DELETE" }),

  // Characters
  saveCharacter: (payload) => request("/api/characters", { method: "POST", body: JSON.stringify(payload) }),
  deleteCharacter: (id) => request(`/api/characters/${encodeURIComponent(id)}`, { method: "DELETE" }),
  importCharacter: (card) => request("/api/characters/import", { method: "POST", body: JSON.stringify(card) }),
  exportCharacterUrl: (id) => `/api/characters/${encodeURIComponent(id)}/export`,

  // Personas & Lorebooks
  savePersona: (payload) => request("/api/personas", { method: "POST", body: JSON.stringify(payload) }),
  deletePersona: (id) => request(`/api/personas/${encodeURIComponent(id)}`, { method: "DELETE" }),
  saveLorebook: (payload) => request("/api/lorebooks", { method: "POST", body: JSON.stringify(payload) }),
  deleteLorebook: (id) => request(`/api/lorebooks/${encodeURIComponent(id)}`, { method: "DELETE" }),

  // Media Upload (Images & Videos for Avatars / Stage Backgrounds)
  async uploadMedia(file) {
    const res = await fetch("/api/media/upload", {
      method: "POST",
      headers: {
        "Content-Type": file.type || "application/octet-stream",
        "X-Filename": encodeURIComponent(file.name || "upload.png"),
      },
      body: file,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.error || `上传失败 (HTTP ${res.status})`);
    }
    return data;
  },

  // Sessions & Messages
  createSession: (characterId, title) =>
    request("/api/sessions", { method: "POST", body: JSON.stringify({ character_id: characterId, title }) }),
  deleteSession: (id) => request(`/api/sessions/${encodeURIComponent(id)}`, { method: "DELETE" }),
  listMessages: (sessionId) => request(`/api/sessions/${encodeURIComponent(sessionId)}/messages`),
  updateMessage: (id, content) =>
    request(`/api/messages/${encodeURIComponent(id)}`, { method: "PUT", body: JSON.stringify({ content }) }),
  deleteMessage: (id) => request(`/api/messages/${encodeURIComponent(id)}`, { method: "DELETE" }),

  // Memory Vault
  saveMemoryConfig: (cfg) => request("/api/memory/config", { method: "PUT", body: JSON.stringify(cfg) }),
  getMemoryGraph: (characterId = "") =>
    request(`/api/memories/graph${characterId ? `?character_id=${encodeURIComponent(characterId)}` : ""}`),
  saveMemory: (payload) => request("/api/memories", { method: "POST", body: JSON.stringify(payload) }),
  deleteMemory: (id) => request(`/api/memories/${encodeURIComponent(id)}`, { method: "DELETE" }),
  recallMemories: (query, characterId = "", forcedIds = []) =>
    request("/api/memories/recall", {
      method: "POST",
      body: JSON.stringify({ query, character_id: characterId, forced_ids: forcedIds }),
    }),
  importMemories: (payload) => request("/api/memories/import", { method: "POST", body: JSON.stringify(payload) }),
  exportMemoriesUrl: () => "/api/memories/export",

  // Voice
  saveVoiceConfig: (cfg) => request("/api/voice/config", { method: "PUT", body: JSON.stringify(cfg) }),

  // SSE Streaming Chat
  async streamChat(payload, handlers = {}) {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...payload, stream: true }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error || `HTTP ${res.status}`);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    let currentEvent = "message";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";
      for (const raw of lines) {
        const line = raw.trimEnd();
        if (!line) {
          currentEvent = "message";
          continue;
        }
        if (line.startsWith("event:")) {
          currentEvent = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          const jsonStr = line.slice(5).trim();
          if (!jsonStr) continue;
          try {
            const parsed = JSON.parse(jsonStr);
            if (handlers[currentEvent]) handlers[currentEvent](parsed);
          } catch {
            // ignore malformed chunk
          }
        }
      }
    }
  },
};
