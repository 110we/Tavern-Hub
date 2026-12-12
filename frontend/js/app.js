import { api } from "./api.js";
import { AnimeBackdrop, renderAvatarHtml, renderStageBackgroundHtml } from "./anime_art.js";
import { Memory3DVault } from "./memory3d.js";
import { VoiceEngine } from "./voice.js";

const $ = (id) => document.getElementById(id);

const state = {
  providers: [],
  presets: [],
  characters: [],
  personas: [],
  lorebooks: [],
  sessions: [],
  messages: [],
  memoryConfig: null,
  memoryGraph: { layers: {}, nodes: [], edges: [] },
  voiceConfig: null,
  activeCharacterId: null,
  activeSessionId: null,
  queuedMemoryIds: new Set(),
  lastRecalledItems: [],
  isGenerating: false,
  modalSaveFn: null,
};

let vault3d = null;
const voice = new VoiceEngine();

function toast(msg) {
  const el = $("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.add("hidden"), 2600);
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderMarkdownLite(text) {
  let s = escapeHtml(text);
  s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
  s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  s = s.replace(/\*([^*]+)\*/g, "<em>$1</em>");
  return s;
}

// ==================== Bootstrap & State Sync ====================
async function init() {
  const bgCanvas = $("anime-bg-canvas");
  if (bgCanvas) new AnimeBackdrop(bgCanvas);
  vault3d = new Memory3DVault($("memory-3d-canvas"), {
    onSelectNode: (node) => populateInspector(node),
  });
  bindUI();
  await reloadAll();
}

async function reloadAll() {
  const data = await api.bootstrap();
  state.providers = data.providers || [];
  state.presets = data.presets || [];
  state.characters = data.characters || [];
  state.personas = data.personas || [];
  state.lorebooks = data.lorebooks || [];
  state.sessions = data.sessions || [];
  state.memoryConfig = data.memory_config;
  state.memoryGraph = data.memory_graph;
  state.voiceConfig = data.voice_config;

  if (!state.activeCharacterId && state.characters.length) {
    state.activeCharacterId = state.characters[0].id;
  }
  const charSessions = state.sessions.filter((s) => s.character_id === state.activeCharacterId);
  if (!state.activeSessionId || !charSessions.some((s) => s.id === state.activeSessionId)) {
    state.activeSessionId = charSessions[0]?.id || null;
  }

  renderProviders();
  renderPresets();
  renderCharacters();
  renderSessions();
  renderPersonaAndLore();
  renderMemoryConfig();
  renderVoiceConfig();
  sync3DVault();
  updateTopbar();

  if (state.activeSessionId) {
    await loadMessages(state.activeSessionId);
  } else {
    state.messages = [];
    renderMessages();
  }
}

function updateTopbar() {
  const char = state.characters.find((c) => c.id === state.activeCharacterId);
  const prov = state.providers.find((p) => p.is_active) || state.providers[0];
  $("active-char-avatar").innerHTML = renderAvatarHtml(char?.avatar, "anime:iris");
  $("active-char-name").textContent = char?.name || "未选择角色";
  const keyBadge = prov?.has_api_key ? "已配置密钥" : "离线演示模式";
  $("active-model-badge").textContent = prov
    ? `${prov.name} · ${prov.model} (${keyBadge})`
    : "未配置模型";
  $("mem-count-pill").textContent = String((state.memoryGraph.nodes || []).length);
  const sceneEl = $("vn-scene-text");
  if (sceneEl) {
    sceneEl.textContent = "✦ " + (char?.scenario || char?.tagline || "银雾星港 · 琥珀灯塔酒馆");
  }
  const stageBg = $("chat-stage-bg");
  if (stageBg) {
    const bgHtml = renderStageBackgroundHtml(char?.background);
    if (bgHtml) {
      stageBg.innerHTML = bgHtml;
      stageBg.classList.remove("hidden");
    } else {
      stageBg.innerHTML = "";
      stageBg.classList.add("hidden");
    }
  }
}

// ==================== Characters & Sessions ====================
function renderCharacters() {
  const wrap = $("character-list");
  wrap.innerHTML = "";
  for (const c of state.characters) {
    const card = document.createElement("div");
    card.className = `item-card ${c.id === state.activeCharacterId ? "active" : ""}`;
    card.innerHTML = `
      <div class="item-card-top">
        <div class="item-card-name"><span class="mini-avatar">${renderAvatarHtml(c.avatar, "anime:iris")}</span><span>${escapeHtml(c.name)}</span></div>
        <div class="btn-group">
          <button class="mini-btn" data-act="edit">编辑</button>
          <button class="mini-btn" data-act="export">导出</button>
        </div>
      </div>
      <div class="item-card-desc">${escapeHtml(c.tagline || c.description.slice(0, 56))}</div>
    `;
    card.addEventListener("click", async (e) => {
      const act = e.target?.dataset?.act;
      if (act === "edit") {
        e.stopPropagation();
        openCharacterModal(c);
        return;
      }
      if (act === "export") {
        e.stopPropagation();
        window.open(api.exportCharacterUrl(c.id), "_blank");
        return;
      }
      state.activeCharacterId = c.id;
      const cs = state.sessions.filter((s) => s.character_id === c.id);
      if (cs.length) {
        state.activeSessionId = cs[0].id;
        await loadMessages(state.activeSessionId);
      } else {
        const created = await api.createSession(c.id);
        state.sessions.unshift(created.session);
        state.activeSessionId = created.session.id;
        state.messages = created.messages;
        renderMessages();
      }
      renderCharacters();
      renderSessions();
      renderVoiceConfig();
      updateTopbar();
    });
    wrap.appendChild(card);
  }
}

function renderSessions() {
  const wrap = $("session-list");
  wrap.innerHTML = "";
  const list = state.sessions.filter((s) => s.character_id === state.activeCharacterId);
  for (const s of list) {
    const row = document.createElement("div");
    row.className = `item-card ${s.id === state.activeSessionId ? "active" : ""}`;
    row.innerHTML = `
      <div class="item-card-top">
        <div class="item-card-name">💬 ${escapeHtml(s.title)}</div>
        <button class="mini-btn" data-del="1">删</button>
      </div>
    `;
    row.addEventListener("click", async (e) => {
      if (e.target?.dataset?.del) {
        e.stopPropagation();
        await api.deleteSession(s.id);
        state.sessions = state.sessions.filter((x) => x.id !== s.id);
        if (state.activeSessionId === s.id) {
          state.activeSessionId = state.sessions.find((x) => x.character_id === state.activeCharacterId)?.id || null;
        }
        renderSessions();
        if (state.activeSessionId) await loadMessages(state.activeSessionId);
        else { state.messages = []; renderMessages(); }
        return;
      }
      state.activeSessionId = s.id;
      renderSessions();
      await loadMessages(s.id);
    });
    wrap.appendChild(row);
  }
}

async function loadMessages(sessionId) {
  const res = await api.listMessages(sessionId);
  state.messages = res.messages || [];
  renderMessages();
}

function renderMessages(forceScroll = false) {
  const box = $("chat-messages");
  const nearBottom = forceScroll || (box.scrollHeight - box.scrollTop - box.clientHeight < 120);
  box.innerHTML = "";
  const char = state.characters.find((c) => c.id === state.activeCharacterId);
  const persona = state.personas.find((p) => p.is_active) || state.personas[0];
  const nodeMap = new Map((state.memoryGraph.nodes || []).map((n) => [n.id, n]));

  for (const m of state.messages) {
    const row = document.createElement("div");
    row.className = `msg-row ${m.role}`;
    const isUser = m.role === "user";
    const avatarHtml = isUser
      ? renderAvatarHtml(persona?.avatar, "anime:traveler")
      : renderAvatarHtml(char?.avatar, "anime:iris");
    const author = isUser ? (persona?.name || "旅人") : (char?.name || "AI");

    let recalledHtml = "";
    if (!isUser && m.recalled_memory_ids && m.recalled_memory_ids.length) {
      const chips = m.recalled_memory_ids
        .map((id) => {
          const node = nodeMap.get(id);
          const title = node ? node.title : id;
          return `<span class="mem-chip" data-focus-mem="${escapeHtml(id)}">🧊 ${escapeHtml(title)}</span>`;
        })
        .join("");
      recalledHtml = `<div class="msg-recalled"><span>✦ 已调用 3D 记忆：</span>${chips}</div>`;
    }

    row.innerHTML = `
      <div class="msg-avatar">${avatarHtml}</div>
      <div class="msg-bubble">
        <div class="msg-header">
          <span class="msg-author-pill">${escapeHtml(author)}</span>
          <div class="msg-actions">
            <button class="mini-btn" data-speak-msg="${escapeHtml(m.id)}" title="朗读此消息">🔊</button>
            <button class="mini-btn" data-edit-msg="${escapeHtml(m.id)}">编辑</button>
            <button class="mini-btn" data-del-msg="${escapeHtml(m.id)}">删除</button>
          </div>
        </div>
        <div class="msg-content">${renderMarkdownLite(m.content)}</div>
        ${recalledHtml}
      </div>
    `;
    box.appendChild(row);
  }

  box.querySelectorAll("[data-focus-mem]").forEach((el) => {
    el.addEventListener("click", () => {
      open3DVault(el.dataset.focusMem);
    });
  });

  box.querySelectorAll("[data-speak-msg]").forEach((el) => {
    el.addEventListener("click", async () => {
      const msg = state.messages.find((x) => x.id === el.dataset.speakMsg);
      if (!msg) return;
      try {
        await voice.speak(msg.content, {
          characterId: state.activeCharacterId || "",
          volume: state.voiceConfig?.volume ?? 0.9,
        });
      } catch (err) {
        toast(`语音播放失败：${err.message}`);
      }
    });
  });

  box.querySelectorAll("[data-del-msg]").forEach((el) => {
    el.addEventListener("click", async () => {
      await api.deleteMessage(el.dataset.delMsg);
      state.messages = state.messages.filter((x) => x.id !== el.dataset.delMsg);
      renderMessages();
    });
  });

  box.querySelectorAll("[data-edit-msg]").forEach((el) => {
    el.addEventListener("click", async () => {
      const msg = state.messages.find((x) => x.id === el.dataset.editMsg);
      if (!msg) return;
      const updated = prompt("编辑消息内容：", msg.content);
      if (updated !== null && updated !== msg.content) {
        await api.updateMessage(msg.id, updated);
        msg.content = updated;
        renderMessages();
      }
    });
  });

  if (nearBottom) {
    box.scrollTop = box.scrollHeight;
  }
}

// ==================== Providers (All Models) ====================
function renderProviders() {
  const sel = $("provider-select");
  const curId = sel.value || state.providers.find((p) => p.is_active)?.id || state.providers[0]?.id;
  sel.innerHTML = "";
  for (const p of state.providers) {
    const opt = document.createElement("option");
    opt.value = p.id;
    opt.textContent = `${p.is_active ? "★ " : ""}${p.name} [${p.protocol}]`;
    sel.appendChild(opt);
  }
  if (curId) sel.value = curId;
  fillProviderForm(sel.value);
}

function fillProviderForm(providerId) {
  const p = state.providers.find((x) => x.id === providerId);
  if (!p) return;
  $("prov-name").value = p.name || "";
  $("prov-protocol").value = p.protocol || "openai";
  $("prov-base-url").value = p.base_url || "";
  $("prov-api-key").value = p.api_key || "";
  $("prov-model").value = p.model || "";
  const dl = $("prov-model-datalist");
  dl.innerHTML = (p.available_models || []).map((m) => `<option value="${escapeHtml(m)}"></option>`).join("");
  $("provider-status").textContent = p.is_active ? "✅ 当前已启用此模型渠道" : "未启用（点击“保存并启用”切换）";
}

// ==================== Presets & Sampling Params ====================
function renderPresets() {
  const sel = $("preset-select");
  const curId = sel.value || state.presets.find((p) => p.is_active)?.id || state.presets[0]?.id;
  sel.innerHTML = "";
  for (const pr of state.presets) {
    const opt = document.createElement("option");
    opt.value = pr.id;
    opt.textContent = `${pr.is_active ? "★ " : ""}${pr.name}`;
    sel.appendChild(opt);
  }
  if (curId) sel.value = curId;
  fillPresetForm(sel.value);
}

function fillPresetForm(presetId) {
  const pr = state.presets.find((x) => x.id === presetId);
  if (!pr) return;
  const p = pr.params || {};
  $("preset-name").value = pr.name || "";
  $("preset-system").value = pr.system_prompt || "";
  $("preset-post").value = pr.post_history_instructions || "";

  const setRange = (id, valId, val, digits = 2) => {
    $(id).value = val;
    $(valId).textContent = Number(val).toFixed(digits);
  };
  setRange("param-temperature", "val-temp", p.temperature ?? 0.85, 2);
  setRange("param-top-p", "val-top-p", p.top_p ?? 0.92, 2);
  setRange("param-top-k", "val-top-k", p.top_k ?? 40, 0);
  setRange("param-min-p", "val-min-p", p.min_p ?? 0.05, 2);
  setRange("param-frequency-penalty", "val-freq", p.frequency_penalty ?? 0.1, 2);
  setRange("param-presence-penalty", "val-pres", p.presence_penalty ?? 0.1, 2);
  setRange("param-repetition-penalty", "val-rep", p.repetition_penalty ?? 1.08, 2);
  $("param-max-tokens").value = p.max_tokens ?? 1024;
  $("param-context-length").value = p.context_length ?? 16384;
  $("param-stop").value = (p.stop_sequences || []).join(", ");
  $("param-stream").checked = p.stream !== false;
}

// ==================== Persona & Lorebook ====================
function renderPersonaAndLore() {
  const pWrap = $("persona-list");
  if (pWrap) {
    pWrap.innerHTML = "";
    for (const pe of state.personas) {
      const card = document.createElement("div");
      card.className = `item-card ${pe.is_active ? "active" : ""}`;
      card.innerHTML = `
        <div class="item-card-top">
          <div class="item-card-name">
            <span class="mini-avatar">${renderAvatarHtml(pe.avatar, "anime:traveler")}</span>
            <span>${pe.is_active ? "★ " : ""}${escapeHtml(pe.name || "旅人")}</span>
          </div>
          <div class="btn-group">
            <button class="mini-btn" data-act="edit">编辑</button>
            ${state.personas.length > 1 ? '<button class="mini-btn" data-act="del">删</button>' : ""}
          </div>
        </div>
        <div class="item-card-desc">${escapeHtml(pe.tagline || (pe.description || "点击切换或编辑人设卡").slice(0, 64))}</div>
      `;
      card.addEventListener("click", async (e) => {
        const act = e.target?.dataset?.act;
        if (act === "edit") {
          e.stopPropagation();
          openPersonaModal(pe);
          return;
        }
        if (act === "del") {
          e.stopPropagation();
          await api.deletePersona(pe.id);
          await reloadAll();
          toast("人设卡已删除");
          return;
        }
        if (!pe.is_active) {
          await api.savePersona({ ...pe, is_active: true });
          await reloadAll();
          toast(`已切换人设：${pe.name}`);
        }
      });
      pWrap.appendChild(card);
    }
  }

  const wrap = $("lorebook-list");
  wrap.innerHTML = "";
  for (const lb of state.lorebooks) {
    const card = document.createElement("div");
    card.className = "item-card";
    card.innerHTML = `
      <div class="item-card-top">
        <div class="item-card-name">${lb.enabled ? "🟢" : "⚪"} ${escapeHtml(lb.name)}</div>
        <div class="btn-group">
          <button class="mini-btn" data-act="toggle">${lb.enabled ? "禁用" : "启用"}</button>
          <button class="mini-btn" data-act="del">删</button>
        </div>
      </div>
      <div class="item-card-desc">关键词：${escapeHtml((lb.keywords || []).join(" / "))}</div>
      <div class="item-card-desc">${escapeHtml(lb.content)}</div>
    `;
    card.addEventListener("click", async (e) => {
      const act = e.target?.dataset?.act;
      if (act === "toggle") {
        await api.saveLorebook({ ...lb, enabled: !lb.enabled });
        lb.enabled = !lb.enabled;
        renderPersonaAndLore();
      } else if (act === "del") {
        await api.deleteLorebook(lb.id);
        state.lorebooks = state.lorebooks.filter((x) => x.id !== lb.id);
        renderPersonaAndLore();
      }
    });
    wrap.appendChild(card);
  }
}

// ==================== Memory Config & Callable 3D Vault ====================
function renderMemoryConfig() {
  const c = state.memoryConfig || {};
  const v3d = c.visual_3d || {};
  $("mcfg-enabled").checked = c.enabled !== false;
  $("mcfg-auto-recall").checked = c.auto_recall !== false;
  $("mcfg-auto-extract").checked = c.auto_extract !== false;
  $("mcfg-mode").value = c.retrieval_mode || "hybrid";
  $("mcfg-topk").value = c.top_k ?? 5;
  $("mcfg-minscore").value = c.min_score ?? 0.12;
  $("mcfg-maxtokens").value = c.max_inject_tokens ?? 1200;
  $("mcfg-decay").value = c.time_decay ?? 0.05;
  $("mcfg-3d-rotate").checked = v3d.auto_rotate !== false;
  $("mcfg-3d-edges").checked = v3d.show_edges !== false;
  $("mcfg-3d-labels").checked = v3d.show_labels !== false;
  $("mcfg-3d-pulse").checked = v3d.pulse_on_recall !== false;
  $("mcfg-emb-enabled").checked = Boolean(c.embedding_enabled);
  $("mcfg-emb-url").value = c.embedding_base_url || "https://api.openai.com/v1";
  $("mcfg-emb-key").value = c.embedding_api_key || "";
  $("mcfg-emb-model").value = c.embedding_model || "text-embedding-3-small";
  $("mcfg-template").value = c.inject_template || "【调用式 3D 记忆库召回】\n{memories}";
}

function renderVoiceConfig() {
  const v = state.voiceConfig || {};
  const amb = v.ambience || {};
  const cv = v.character_voices || {};
  $("vcfg-enabled").checked = v.enabled !== false;
  $("vcfg-auto-play").checked = Boolean(v.auto_play);
  $("vcfg-strip-actions").checked = v.strip_actions !== false;
  $("vcfg-provider").value = v.provider || "browser";
  $("vcfg-base-url").value = v.base_url || "https://api.openai.com/v1";
  $("vcfg-api-key").value = v.api_key || "";
  $("vcfg-model").value = v.model || "tts-1";
  $("vcfg-voice-id").value = v.voice_id || "nova";
  $("vcfg-char-voice").value = state.activeCharacterId ? (cv[state.activeCharacterId] || "") : "";
  $("vcfg-lang").value = v.lang || "zh-CN";
  $("vcfg-speed").value = v.speed ?? 1.0;
  $("val-vspeed").textContent = Number(v.speed ?? 1.0).toFixed(2);
  $("vcfg-pitch").value = v.pitch ?? 1.0;
  $("val-vpitch").textContent = Number(v.pitch ?? 1.0).toFixed(2);
  $("vcfg-volume").value = v.volume ?? 0.9;
  $("val-vvol").textContent = Number(v.volume ?? 0.9).toFixed(2);
  $("vcfg-sovits-url").value = v.gpt_sovits_url || "http://127.0.0.1:9880/tts";
  $("vcfg-sovits-ref").value = v.gpt_sovits_ref_audio || "";
  $("vcfg-sovits-prompt").value = v.gpt_sovits_prompt_text || "";
  $("vcfg-amb-enabled").checked = Boolean(amb.enabled);
  $("vcfg-amb-preset").value = amb.preset || "rain";
  $("vcfg-amb-vol").value = amb.volume ?? 0.25;
  $("val-ambvol").textContent = Number(amb.volume ?? 0.25).toFixed(2);
}

function gatherVoiceConfig() {
  const existingCharVoices = { ...(state.voiceConfig?.character_voices || {}) };
  const charVoiceVal = $("vcfg-char-voice").value.trim();
  if (state.activeCharacterId) {
    if (charVoiceVal) existingCharVoices[state.activeCharacterId] = charVoiceVal;
    else delete existingCharVoices[state.activeCharacterId];
  }
  return {
    enabled: $("vcfg-enabled").checked,
    auto_play: $("vcfg-auto-play").checked,
    strip_actions: $("vcfg-strip-actions").checked,
    provider: $("vcfg-provider").value,
    base_url: $("vcfg-base-url").value.trim(),
    api_key: $("vcfg-api-key").value.trim(),
    model: $("vcfg-model").value.trim(),
    voice_id: $("vcfg-voice-id").value.trim(),
    lang: $("vcfg-lang").value,
    speed: Number($("vcfg-speed").value),
    pitch: Number($("vcfg-pitch").value),
    volume: Number($("vcfg-volume").value),
    gpt_sovits_url: $("vcfg-sovits-url").value.trim(),
    gpt_sovits_ref_audio: $("vcfg-sovits-ref").value.trim(),
    gpt_sovits_prompt_text: $("vcfg-sovits-prompt").value.trim(),
    character_voices: existingCharVoices,
    ambience: {
      enabled: $("vcfg-amb-enabled").checked,
      preset: $("vcfg-amb-preset").value,
      volume: Number($("vcfg-amb-vol").value),
    },
  };
}

function sync3DVault() {
  if (!vault3d) return;
  vault3d.setGraph(state.memoryGraph);
  vault3d.setVisualConfig(state.memoryConfig?.visual_3d);
  vault3d.setQueuedIds(state.queuedMemoryIds);
  renderVaultLegend();
  renderQueuedBar();
  updateTopbar();
}

function renderVaultLegend() {
  const legend = $("vault-legend");
  legend.innerHTML = "";
  for (const [key, meta] of Object.entries(state.memoryGraph.layers || {})) {
    const pill = document.createElement("button");
    pill.className = `legend-pill ${vault3d.hiddenLayers.has(key) ? "dim" : ""}`;
    pill.innerHTML = `<span class="legend-dot" style="background:${meta.color}"></span>${escapeHtml(meta.label)}`;
    pill.addEventListener("click", () => {
      vault3d.toggleLayer(key);
      renderVaultLegend();
    });
    legend.appendChild(pill);
  }
}

function renderQueuedBar() {
  const bar = $("queued-memory-bar");
  const chips = $("queued-memory-chips");
  if (!state.queuedMemoryIds.size) {
    bar.classList.add("hidden");
    return;
  }
  bar.classList.remove("hidden");
  chips.innerHTML = "";
  const nodeMap = new Map((state.memoryGraph.nodes || []).map((n) => [n.id, n]));
  for (const id of state.queuedMemoryIds) {
    const node = nodeMap.get(id);
    const chip = document.createElement("span");
    chip.className = "mem-chip";
    chip.textContent = `🧊 ${node ? node.title : id} ×`;
    chip.addEventListener("click", () => {
      state.queuedMemoryIds.delete(id);
      sync3DVault();
    });
    chips.appendChild(chip);
  }
}

function open3DVault(focusNodeId = null) {
  const overlay = $("vault-overlay");
  overlay.classList.remove("hidden");
  overlay.setAttribute("aria-hidden", "false");
  sync3DVault();
  vault3d.start();
  if (focusNodeId) {
    vault3d.focusNode(focusNodeId);
    const node = (state.memoryGraph.nodes || []).find((n) => n.id === focusNodeId);
    if (node) populateInspector(node);
  }
}

function close3DVault() {
  $("vault-overlay").classList.add("hidden");
  $("vault-overlay").setAttribute("aria-hidden", "true");
  vault3d.stop();
}

function populateInspector(node) {
  $("inspector-empty").classList.add("hidden");
  $("inspector-form").classList.remove("hidden");
  $("insp-heading").textContent = node ? "记忆节点详情" : "新建 3D 记忆节点";
  $("insp-id").value = node?.id || "";
  $("insp-title").value = node?.title || "";
  $("insp-layer").value = node?.layer || "episodic";
  $("insp-content").value = node?.content || "";
  $("insp-tags").value = (node?.tags || []).join(", ");
  $("insp-importance").value = node?.importance ?? 0.8;
  $("insp-imp-val").textContent = Number(node?.importance ?? 0.8).toFixed(2);
  $("insp-pinned").checked = Boolean(node?.pinned);
  $("insp-recall-badge").textContent = `已调用 ${node?.recall_count || 0} 次`;
  const isQueued = node && state.queuedMemoryIds.has(node.id);
  $("btn-insp-invoke").textContent = isQueued ? "✓ 已挂载到下次对话（点击取消）" : "⚡ 立即调用到下次对话";
  $("btn-insp-invoke").classList.toggle("hidden", !node);
  $("btn-insp-delete").classList.toggle("hidden", !node);
}

// ==================== Chat & SSE Streaming ====================
async function sendChat(regenerate = false) {
  if (state.isGenerating) return;
  if (!state.activeSessionId) {
    toast("请先创建一个对话会话");
    return;
  }
  const input = $("chat-input");
  const text = input.value.trim();
  if (!regenerate && !text) return;

  state.isGenerating = true;
  $("btn-send").disabled = true;
  if (!regenerate) {
    input.value = "";
    state.messages.push({ id: "temp-user", role: "user", content: text, recalled_memory_ids: [] });
  }

  const assistantMsg = {
    id: "temp-assistant",
    role: "assistant",
    content: "⏳ 正在检索 3D 记忆库并生成回复...",
    recalled_memory_ids: [],
  };
  state.messages.push(assistantMsg);
  renderMessages();

  const forcedIds = Array.from(state.queuedMemoryIds);
  let started = false;

  try {
    await api.streamChat(
      {
        session_id: state.activeSessionId,
        message: text,
        forced_memory_ids: forcedIds,
        regenerate,
      },
      {
        recall: (info) => {
          state.lastRecalledItems = info.items || [];
          assistantMsg.recalled_memory_ids = state.lastRecalledItems.map((i) => i.id);
          if (vault3d) vault3d.highlightRecalled(state.lastRecalledItems);
          if (state.lastRecalledItems.length) {
            toast(`🧊 3D 记忆库已自动调用 ${state.lastRecalledItems.length} 个节点 (${info.total_tokens} tok)`);
          }
          renderMessages();
        },
        delta: (d) => {
          if (!started) {
            assistantMsg.content = "";
            started = true;
          }
          assistantMsg.content += d.text || "";
          renderMessages();
        },
        done: async (res) => {
          state.queuedMemoryIds.clear();
          await loadMessages(state.activeSessionId);
          state.memoryGraph = await api.getMemoryGraph();
          sync3DVault();
          if (res.auto_memory) {
            toast(`✨ 已自动写入新 3D 记忆节点：${res.auto_memory.title}`);
          }
          if (state.voiceConfig?.enabled && state.voiceConfig?.auto_play && res.message?.content) {
            voice.speak(res.message.content, {
              characterId: state.activeCharacterId || "",
              volume: state.voiceConfig?.volume ?? 0.9,
            }).catch(() => {});
          }
        },
        error: (e) => {
          assistantMsg.content = `❌ 生成失败：${e.error}`;
          renderMessages();
          toast(e.error);
        },
      }
    );
  } catch (err) {
    assistantMsg.content = `❌ 请求异常：${err.message}`;
    renderMessages();
    toast(err.message);
  } finally {
    state.isGenerating = false;
    $("btn-send").disabled = false;
  }
}

// ==================== Modals ====================
function openModal(title, fieldsHtml, onSave) {
  $("modal-title").textContent = title;
  $("modal-body").innerHTML = fieldsHtml;
  state.modalSaveFn = onSave;
  $("modal-overlay").classList.remove("hidden");
}

function closeModal() {
  $("modal-overlay").classList.add("hidden");
  state.modalSaveFn = null;
}

function openCharacterModal(char = null) {
  const initAvatar = char?.avatar || "anime:iris";
  const initBg = char?.background || "";
  openModal(
    char ? `编辑角色：${char.name}` : "新建角色卡",
    `
      <div class="media-preview-row" style="display:flex;align-items:center;gap:12px;margin-bottom:4px;">
        <div id="mc-avatar-preview" class="char-avatar-badge" style="width:52px;height:52px;">${renderAvatarHtml(initAvatar, "anime:iris")}</div>
        <div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:6px;">
          <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
            <label class="mini-btn file-label">📷 上传图片/视频头像<input id="mc-avatar-file" type="file" accept="image/*,video/*" hidden /></label>
            <button type="button" class="mini-btn" data-preset-av="anime:iris">艾莉丝</button>
            <button type="button" class="mini-btn" data-preset-av="anime:sakura">樱姬</button>
            <button type="button" class="mini-btn" data-preset-av="anime:azure">苍蓝</button>
            <button type="button" class="mini-btn" data-preset-av="anime:crimson">绯红</button>
          </div>
          <input id="mc-avatar" type="text" value="${escapeHtml(initAvatar)}" placeholder="立绘代号、图片或 MP4/WebM 视频 URL" />
        </div>
      </div>
      <label>动态背景（可选：上传本地图片/循环视频，或填 URL）
        <div style="display:flex;gap:6px;align-items:center;">
          <input id="mc-bg" type="text" value="${escapeHtml(initBg)}" placeholder="留空使用默认星夜樱花背景" style="flex:1;" />
          <label class="mini-btn file-label">🎬 上传<input id="mc-bg-file" type="file" accept="image/*,video/*" hidden /></label>
          <button type="button" id="mc-bg-clear" class="mini-btn">清空</button>
        </div>
      </label>
      <label>名称<input id="mc-name" type="text" value="${escapeHtml(char?.name || "")}" /></label>
      <label>一句话简介<input id="mc-tagline" type="text" value="${escapeHtml(char?.tagline || "")}" /></label>
      <label>详细设定<textarea id="mc-desc" rows="3">${escapeHtml(char?.description || "")}</textarea></label>
      <label>性格特征<textarea id="mc-pers" rows="2">${escapeHtml(char?.personality || "")}</textarea></label>
      <label>开场场景<textarea id="mc-scen" rows="2">${escapeHtml(char?.scenario || "")}</textarea></label>
      <label>开场白<textarea id="mc-first" rows="3">${escapeHtml(char?.first_message || "")}</textarea></label>
    `,
    async () => {
      const saved = await api.saveCharacter({
        id: char?.id,
        name: $("mc-name").value.trim() || "新角色",
        avatar: $("mc-avatar").value.trim() || "anime:iris",
        background: $("mc-bg").value.trim(),
        tagline: $("mc-tagline").value.trim(),
        description: $("mc-desc").value.trim(),
        personality: $("mc-pers").value.trim(),
        scenario: $("mc-scen").value.trim(),
        first_message: $("mc-first").value.trim(),
      });
      state.activeCharacterId = saved.character.id;
      await reloadAll();
      toast("角色卡已保存");
    }
  );

  const avInput = $("mc-avatar");
  const avPreview = $("mc-avatar-preview");
  avInput.addEventListener("input", () => {
    avPreview.innerHTML = renderAvatarHtml(avInput.value.trim(), "anime:iris");
  });
  document.querySelectorAll("[data-preset-av]").forEach((btn) => {
    btn.addEventListener("click", () => {
      avInput.value = btn.dataset.presetAv;
      avPreview.innerHTML = renderAvatarHtml(avInput.value, "anime:iris");
    });
  });
  $("mc-avatar-file").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      toast("正在上传头像媒体...");
      const res = await api.uploadMedia(file);
      avInput.value = res.url;
      avPreview.innerHTML = renderAvatarHtml(res.url, "anime:iris");
      toast(res.is_video ? "🎬 动态视频头像上传成功" : "🖼️ 头像图片上传成功");
    } catch (err) {
      toast(`上传失败：${err.message}`);
    }
    e.target.value = "";
  });
  $("mc-bg-file").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      toast("正在上传背景媒体...");
      const res = await api.uploadMedia(file);
      $("mc-bg").value = res.url;
      toast(res.is_video ? "🎬 动态视频背景上传成功" : "🖼️ 背景图片上传成功");
    } catch (err) {
      toast(`上传失败：${err.message}`);
    }
    e.target.value = "";
  });
  $("mc-bg-clear").addEventListener("click", () => {
    $("mc-bg").value = "";
  });
}

function openPersonaModal(persona = null) {
  const initAvatar = persona?.avatar || "anime:traveler";
  openModal(
    persona ? `编辑用户人设卡：${persona.name}` : "新建用户人设卡",
    `
      <div class="media-preview-row" style="display:flex;align-items:center;gap:12px;margin-bottom:4px;">
        <div id="mp-avatar-preview" class="char-avatar-badge" style="width:52px;height:52px;">${renderAvatarHtml(initAvatar, "anime:traveler")}</div>
        <div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:6px;">
          <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
            <label class="mini-btn file-label">📷 上传图片/视频头像<input id="mp-avatar-file" type="file" accept="image/*,video/*" hidden /></label>
            <button type="button" class="mini-btn" data-preset-pav="anime:traveler">旅人</button>
            <button type="button" class="mini-btn" data-preset-pav="anime:azure">苍蓝</button>
            <button type="button" class="mini-btn" data-preset-pav="anime:sakura">樱姬</button>
            <button type="button" class="mini-btn" data-preset-pav="anime:crimson">绯红</button>
          </div>
          <input id="mp-avatar" type="text" value="${escapeHtml(initAvatar)}" placeholder="立绘代号、图片或 MP4/WebM 视频 URL" />
        </div>
      </div>
      <label>人设称呼<input id="mp-name" type="text" value="${escapeHtml(persona?.name || "")}" placeholder="如：星港旅人 / 炼金学徒" /></label>
      <label>人设头衔 / 一句话标签<input id="mp-tagline" type="text" value="${escapeHtml(persona?.tagline || "")}" placeholder="如：来自第七星区的独立调查员" /></label>
      <label>完整人设设定（会注入对话上下文，让角色认识你的身份与背景）
        <textarea id="mp-desc" rows="5" placeholder="可自由编写外貌、身份、性格、能力、与角色的关系等...">${escapeHtml(persona?.description || "")}</textarea>
      </label>
    `,
    async () => {
      await api.savePersona({
        id: persona?.id,
        name: $("mp-name").value.trim() || "星港旅人",
        avatar: $("mp-avatar").value.trim() || "anime:traveler",
        tagline: $("mp-tagline").value.trim(),
        description: $("mp-desc").value.trim(),
        is_active: true,
      });
      await reloadAll();
      toast("用户人设卡已保存并启用");
    }
  );

  const avInput = $("mp-avatar");
  const avPreview = $("mp-avatar-preview");
  avInput.addEventListener("input", () => {
    avPreview.innerHTML = renderAvatarHtml(avInput.value.trim(), "anime:traveler");
  });
  document.querySelectorAll("[data-preset-pav]").forEach((btn) => {
    btn.addEventListener("click", () => {
      avInput.value = btn.dataset.presetPav;
      avPreview.innerHTML = renderAvatarHtml(avInput.value, "anime:traveler");
    });
  });
  $("mp-avatar-file").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      toast("正在上传人设头像...");
      const res = await api.uploadMedia(file);
      avInput.value = res.url;
      avPreview.innerHTML = renderAvatarHtml(res.url, "anime:traveler");
      toast(res.is_video ? "🎬 动态视频头像上传成功" : "🖼️ 头像图片上传成功");
    } catch (err) {
      toast(`上传失败：${err.message}`);
    }
    e.target.value = "";
  });
}

// ==================== Event Bindings ====================
function bindUI() {
  // Sidebar tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      $(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });

  $("btn-toggle-sidebar").addEventListener("click", () => $("sidebar").classList.toggle("open"));
  $("btn-close-sidebar").addEventListener("click", () => $("sidebar").classList.remove("open"));

  // Characters & sessions
  $("btn-new-char").addEventListener("click", () => openCharacterModal(null));
  $("input-import-char").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const json = JSON.parse(await file.text());
      const res = await api.importCharacter(json);
      state.activeCharacterId = res.character.id;
      await reloadAll();
      toast(`已导入角色卡：${res.character.name}`);
    } catch (err) {
      toast(`导入失败：${err.message}`);
    }
    e.target.value = "";
  });

  $("btn-new-session").addEventListener("click", async () => {
    if (!state.activeCharacterId) return;
    const res = await api.createSession(state.activeCharacterId);
    state.sessions.unshift(res.session);
    state.activeSessionId = res.session.id;
    state.messages = res.messages;
    renderSessions();
    renderMessages();
    toast("已开启新对话");
  });

  // Providers
  $("provider-select").addEventListener("change", (e) => fillProviderForm(e.target.value));
  $("btn-add-provider").addEventListener("click", () => {
    openModal(
      "添加自定义模型渠道",
      `
        <label>渠道名称<input id="np-name" type="text" placeholder="如 My-NewAPI" /></label>
        <label>协议<select id="np-proto"><option value="openai">OpenAI 兼容</option><option value="anthropic">Anthropic</option><option value="gemini">Gemini</option></select></label>
        <label>Base URL<input id="np-url" type="url" placeholder="https://api.example.com/v1" /></label>
        <label>默认模型<input id="np-model" type="text" placeholder="gpt-4o" /></label>
      `,
      async () => {
        const res = await api.saveProvider({
          name: $("np-name").value.trim() || "自定义渠道",
          protocol: $("np-proto").value,
          base_url: $("np-url").value.trim(),
          model: $("np-model").value.trim() || "gpt-4o",
          is_active: true,
        });
        await reloadAll();
        $("provider-select").value = res.provider.id;
        fillProviderForm(res.provider.id);
        toast("自定义模型渠道已创建并启用");
      }
    );
  });

  const gatherProviderForm = () => ({
    id: $("provider-select").value,
    name: $("prov-name").value.trim(),
    protocol: $("prov-protocol").value,
    base_url: $("prov-base-url").value.trim(),
    api_key: $("prov-api-key").value.trim(),
    model: $("prov-model").value.trim(),
    is_active: true,
  });

  $("btn-save-provider").addEventListener("click", async () => {
    const payload = gatherProviderForm();
    await api.saveProvider(payload);
    await reloadAll();
    $("provider-select").value = payload.id;
    fillProviderForm(payload.id);
    toast("模型渠道已保存并启用");
  });

  $("btn-fetch-models").addEventListener("click", async () => {
    const payload = gatherProviderForm();
    $("provider-status").textContent = "⏳ 正在拉取远程模型列表...";
    try {
      const res = await api.fetchModels(payload.id, payload);
      await reloadAll();
      $("provider-select").value = payload.id;
      fillProviderForm(payload.id);
      $("provider-status").textContent = `✅ 成功拉取 ${res.models.length} 个模型，可在模型输入框下拉选择`;
    } catch (err) {
      $("provider-status").textContent = `❌ 拉取失败：${err.message}`;
    }
  });

  $("btn-test-provider").addEventListener("click", async () => {
    const payload = gatherProviderForm();
    $("provider-status").textContent = "⏳ 正在测试连接...";
    const res = await api.testProvider(payload.id, payload);
    $("provider-status").textContent = res.ok
      ? `✅ 连接正常！检测到 ${res.models_count} 个可用模型`
      : `❌ 连接失败：${res.error}`;
  });

  // Presets & sliders
  $("preset-select").addEventListener("change", (e) => fillPresetForm(e.target.value));
  const sliderPairs = [
    ["param-temperature", "val-temp", 2],
    ["param-top-p", "val-top-p", 2],
    ["param-top-k", "val-top-k", 0],
    ["param-min-p", "val-min-p", 2],
    ["param-frequency-penalty", "val-freq", 2],
    ["param-presence-penalty", "val-pres", 2],
    ["param-repetition-penalty", "val-rep", 2],
  ];
  for (const [sid, vid, d] of sliderPairs) {
    $(sid).addEventListener("input", () => {
      $(vid).textContent = Number($(sid).value).toFixed(d);
    });
  }

  $("btn-new-preset").addEventListener("click", async () => {
    const res = await api.savePreset({ name: "新自定义预设", is_active: true });
    await reloadAll();
    $("preset-select").value = res.preset.id;
    fillPresetForm(res.preset.id);
    toast("已新建预设");
  });

  $("btn-save-preset").addEventListener("click", async () => {
    const stopStr = $("param-stop").value.trim();
    const payload = {
      id: $("preset-select").value,
      name: $("preset-name").value.trim() || "未命名预设",
      system_prompt: $("preset-system").value,
      post_history_instructions: $("preset-post").value,
      is_active: true,
      params: {
        temperature: Number($("param-temperature").value),
        top_p: Number($("param-top-p").value),
        top_k: Number($("param-top-k").value),
        min_p: Number($("param-min-p").value),
        frequency_penalty: Number($("param-frequency-penalty").value),
        presence_penalty: Number($("param-presence-penalty").value),
        repetition_penalty: Number($("param-repetition-penalty").value),
        max_tokens: Number($("param-max-tokens").value),
        context_length: Number($("param-context-length").value),
        stop_sequences: stopStr ? stopStr.split(",").map((s) => s.trim()).filter(Boolean) : [],
        stream: $("param-stream").checked,
      },
    };
    await api.savePreset(payload);
    await reloadAll();
    toast("生成预设与采样参数已保存并启用");
  });

  $("btn-delete-preset").addEventListener("click", async () => {
    const id = $("preset-select").value;
    if (!id) return;
    await api.deletePreset(id);
    await reloadAll();
    toast("预设已删除");
  });

  // Persona & Lorebook
  $("btn-new-persona").addEventListener("click", () => openPersonaModal(null));

  $("btn-add-lore").addEventListener("click", () => {
    openModal(
      "添加世界书条目",
      `
        <label>条目标题<input id="lb-name" type="text" placeholder="如 星港法则" /></label>
        <label>触发关键词（逗号分隔）<input id="lb-kw" type="text" placeholder="星港, 法则, 禁令" /></label>
        <label>设定内容<textarea id="lb-content" rows="3"></textarea></label>
        <label>优先级<input id="lb-prio" type="number" value="80" /></label>
      `,
      async () => {
        await api.saveLorebook({
          name: $("lb-name").value.trim() || "新世界书",
          keywords: $("lb-kw").value,
          content: $("lb-content").value.trim(),
          priority: Number($("lb-prio").value || 50),
          enabled: true,
        });
        await reloadAll();
        toast("世界书条目已添加");
      }
    );
  });

  // Memory config
  $("btn-save-memcfg").addEventListener("click", async () => {
    const cfg = {
      enabled: $("mcfg-enabled").checked,
      auto_recall: $("mcfg-auto-recall").checked,
      auto_extract: $("mcfg-auto-extract").checked,
      retrieval_mode: $("mcfg-mode").value,
      top_k: Number($("mcfg-topk").value),
      min_score: Number($("mcfg-minscore").value),
      max_inject_tokens: Number($("mcfg-maxtokens").value),
      time_decay: Number($("mcfg-decay").value),
      embedding_enabled: $("mcfg-emb-enabled").checked,
      embedding_base_url: $("mcfg-emb-url").value.trim(),
      embedding_api_key: $("mcfg-emb-key").value.trim(),
      embedding_model: $("mcfg-emb-model").value.trim(),
      inject_template: $("mcfg-template").value,
      visual_3d: {
        auto_rotate: $("mcfg-3d-rotate").checked,
        show_edges: $("mcfg-3d-edges").checked,
        show_labels: $("mcfg-3d-labels").checked,
        pulse_on_recall: $("mcfg-3d-pulse").checked,
      },
    };
    const res = await api.saveMemoryConfig(cfg);
    state.memoryConfig = res.config;
    sync3DVault();
    toast("记忆库配置已保存");
  });

  $("btn-export-memories").addEventListener("click", () => {
    window.open(api.exportMemoriesUrl(), "_blank");
  });

  $("input-import-memories").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const json = JSON.parse(await file.text());
      const res = await api.importMemories(json);
      state.memoryGraph = res.graph;
      sync3DVault();
      toast(`已导入 ${res.imported_count} 条 3D 记忆节点`);
    } catch (err) {
      toast(`导入失败：${err.message}`);
    }
    e.target.value = "";
  });

  // Callable 3D Vault controls
  $("btn-invoke-3d").addEventListener("click", () => open3DVault());
  $("btn-open-3d-from-cfg").addEventListener("click", () => open3DVault());
  $("btn-vault-close").addEventListener("click", close3DVault);
  $("btn-vault-reset-cam").addEventListener("click", () => vault3d.resetCamera());
  $("btn-vault-fullscreen").addEventListener("click", () => {
    $("vault-window").classList.toggle("fullscreen");
    setTimeout(() => vault3d.resize(), 60);
  });
  $("btn-vault-add").addEventListener("click", () => populateInspector(null));
  $("btn-inspector-new").addEventListener("click", () => populateInspector(null));
  $("insp-importance").addEventListener("input", () => {
    $("insp-imp-val").textContent = Number($("insp-importance").value).toFixed(2);
  });

  $("btn-vault-recall").addEventListener("click", async () => {
    const q = $("vault-search-input").value.trim();
    const res = await api.recallMemories(q, state.activeCharacterId || "");
    const items = res.items || [];
    vault3d.highlightRecalled(items);
    const tele = $("vault-telemetry");
    if (!items.length) {
      tele.classList.remove("hidden");
      tele.innerHTML = `未检索到匹配「${escapeHtml(q)}」的记忆节点。`;
      return;
    }
    tele.classList.remove("hidden");
    tele.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px;">
        <strong>⚡ 检索命中 ${items.length} 个节点（约 ${res.total_tokens} tokens）</strong>
        <button id="btn-tele-queue-all" class="mini-btn glow-btn">全部调用到对话</button>
      </div>
      <div>${items.map((i) => `• <strong>${escapeHtml(i.title)}</strong> (${i.score.toFixed(2)}) — ${escapeHtml(i.reasons.join(" / "))}`).join("<br/>")}</div>
    `;
    $("btn-tele-queue-all").addEventListener("click", () => {
      items.forEach((i) => state.queuedMemoryIds.add(i.id));
      sync3DVault();
      toast(`已将 ${items.length} 个 3D 记忆节点挂载到下次对话`);
    });
    populateInspector(items[0]);
  });

  $("vault-search-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") $("btn-vault-recall").click();
  });

  $("btn-insp-invoke").addEventListener("click", () => {
    const id = $("insp-id").value;
    if (!id) return;
    if (state.queuedMemoryIds.has(id)) {
      state.queuedMemoryIds.delete(id);
      toast("已取消该记忆节点挂载");
    } else {
      state.queuedMemoryIds.add(id);
      toast("⚡ 已调用该 3D 记忆节点，将在下一轮对话强制注入");
    }
    sync3DVault();
    const node = (state.memoryGraph.nodes || []).find((n) => n.id === id);
    if (node) populateInspector(node);
  });

  $("btn-insp-save").addEventListener("click", async () => {
    const payload = {
      id: $("insp-id").value || undefined,
      character_id: state.activeCharacterId || "",
      title: $("insp-title").value.trim() || "新记忆节点",
      layer: $("insp-layer").value,
      content: $("insp-content").value.trim(),
      tags: $("insp-tags").value,
      importance: Number($("insp-importance").value),
      pinned: $("insp-pinned").checked,
    };
    const res = await api.saveMemory(payload);
    state.memoryGraph = res.graph;
    sync3DVault();
    const saved = state.memoryGraph.nodes.find((n) => n.id === res.memory.id);
    if (saved) {
      vault3d.focusNode(saved.id);
      populateInspector(saved);
    }
    toast("3D 记忆节点已保存");
  });

  $("btn-insp-delete").addEventListener("click", async () => {
    const id = $("insp-id").value;
    if (!id) return;
    await api.deleteMemory(id);
    state.queuedMemoryIds.delete(id);
    state.memoryGraph = await api.getMemoryGraph();
    sync3DVault();
    $("inspector-form").classList.add("hidden");
    $("inspector-empty").classList.remove("hidden");
    toast("记忆节点已删除");
  });

  $("btn-clear-queued").addEventListener("click", () => {
    state.queuedMemoryIds.clear();
    sync3DVault();
  });

  // Chat composer
  $("btn-send").addEventListener("click", () => sendChat(false));
  $("btn-regenerate").addEventListener("click", () => sendChat(true));
  $("btn-voice-input").addEventListener("click", () => {
    try {
      voice.toggleListening(
        state.voiceConfig?.lang || "zh-CN",
        (txt) => {
          const inp = $("chat-input");
          inp.value = (inp.value ? inp.value + " " : "") + txt;
          toast(`🎤 已识别：${txt}`);
        },
        (listening) => {
          $("btn-voice-input").textContent = listening ? "🔴 聆听中..." : "🎤 语音";
        }
      );
    } catch (err) {
      toast(err.message);
    }
  });

  // Voice configuration & ambience
  const vSliders = [
    ["vcfg-speed", "val-vspeed"],
    ["vcfg-pitch", "val-vpitch"],
    ["vcfg-volume", "val-vvol"],
    ["vcfg-amb-vol", "val-ambvol"],
  ];
  for (const [sid, vid] of vSliders) {
    $(sid).addEventListener("input", () => {
      $(vid).textContent = Number($(sid).value).toFixed(2);
    });
  }

  $("btn-voice-stop").addEventListener("click", () => {
    voice.stop();
    voice.stopAmbience();
    $("vcfg-amb-enabled").checked = false;
    toast("已停止语音与背景氛围音");
  });

  $("btn-save-voice").addEventListener("click", async () => {
    const cfg = gatherVoiceConfig();
    const res = await api.saveVoiceConfig(cfg);
    state.voiceConfig = res.config;
    voice.setAmbience(cfg.ambience.enabled, cfg.ambience.preset, cfg.ambience.volume);
    $("voice-status").textContent = "✅ 声音配置已保存";
    toast("声音配置已保存");
  });

  $("btn-test-voice").addEventListener("click", async () => {
    const cfg = gatherVoiceConfig();
    $("voice-status").textContent = "⏳ 正在合成试听语音...";
    try {
      await voice.speak("*轻轻晃动水晶杯* 欢迎回到琥珀灯塔酒馆，声音与 3D 记忆星图已准备就绪。", {
        characterId: state.activeCharacterId || "",
        configOverride: cfg,
        volume: cfg.volume,
      });
      $("voice-status").textContent = "🔊 正在播放试听语音";
    } catch (err) {
      $("voice-status").textContent = `❌ 试听失败：${err.message}`;
    }
  });

  $("vcfg-amb-enabled").addEventListener("change", () => {
    const cfg = gatherVoiceConfig();
    voice.setAmbience(cfg.ambience.enabled, cfg.ambience.preset, cfg.ambience.volume);
  });
  $("vcfg-amb-preset").addEventListener("change", () => {
    const cfg = gatherVoiceConfig();
    if (cfg.ambience.enabled) voice.setAmbience(true, cfg.ambience.preset, cfg.ambience.volume);
  });
  $("vcfg-amb-vol").addEventListener("input", () => {
    const cfg = gatherVoiceConfig();
    if (cfg.ambience.enabled) voice.setAmbience(true, cfg.ambience.preset, cfg.ambience.volume);
  });
  $("btn-quick-memorize").addEventListener("click", async () => {
    const text = $("chat-input").value.trim();
    if (!text) {
      toast("请先在输入框填写要存入 3D 记忆库的内容");
      return;
    }
    const res = await api.saveMemory({
      character_id: state.activeCharacterId || "",
      title: text.slice(0, 16),
      content: text,
      layer: "episodic",
      tags: ["手动记录"],
      importance: 0.85,
    });
    state.memoryGraph = res.graph;
    sync3DVault();
    toast(`💾 已存入 3D 记忆库：${res.memory.title}`);
  });

  $("chat-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendChat(false);
    }
  });

  // Modal controls
  $("btn-modal-close").addEventListener("click", closeModal);
  $("btn-modal-cancel").addEventListener("click", closeModal);
  $("btn-modal-save").addEventListener("click", async () => {
    if (state.modalSaveFn) {
      await state.modalSaveFn();
      closeModal();
    }
  });

  // Global keyboard shortcuts: Ctrl+M / Cmd+M to invoke 3D Vault, Esc to close
  window.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "m") {
      e.preventDefault();
      if ($("vault-overlay").classList.contains("hidden")) open3DVault();
      else close3DVault();
    } else if (e.key === "Escape") {
      if (!$("vault-overlay").classList.contains("hidden")) close3DVault();
      else if (!$("modal-overlay").classList.contains("hidden")) closeModal();
    }
  });
}

init().catch((err) => {
  console.error(err);
  toast(`初始化失败：${err.message}`);
});
