/**
 * Callable 3D Memory Vault Renderer (Zero-dependency Canvas 3D Engine)
 * Pinch-to-zoom, orbit inertia, flowing pulse particles, twinkling starfield, hover tooltip.
 */

export class Memory3DVault {
  constructor(canvas, callbacks = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.onSelectNode = callbacks.onSelectNode || (() => {});
    this.graph = { layers: {}, nodes: [], edges: [] };
    this.visualConfig = { auto_rotate: true, show_edges: true, show_labels: true, pulse_on_recall: true, orbit_speed: 0.35 };
    this.yaw = 0.55; this.pitch = 0.34; this.distance = 11.2;
    this.targetYaw = null; this.targetPitch = null; this.targetDistance = null;
    this.velYaw = 0; this.velPitch = 0;
    this.dragging = false; this.dragMoved = false; this.lastX = 0; this.lastY = 0; this.pinchDist = 0;
    this.mouseX = 0; this.mouseY = 0; this.selectedId = null; this.hoveredId = null;
    this.hiddenLayers = new Set(); this.recalledMap = new Map(); this.queuedIds = new Set(); this.projected = [];
    this.stars = Array.from({ length: 140 }, () => ({ x: (Math.random() - 0.5) * 28, y: (Math.random() - 0.5) * 20, z: (Math.random() - 0.5) * 28, r: 0.6 + Math.random() * 1.4, a: 0.2 + Math.random() * 0.5, phase: Math.random() * Math.PI * 2 }));
    this.running = false; this.rafId = 0; this.lastFrame = performance.now();
    this._bindEvents();
  }

  setGraph(g) { this.graph = g || { layers: {}, nodes: [], edges: [] }; }
  setVisualConfig(c) { this.visualConfig = { ...this.visualConfig, ...(c || {}) }; }
  setQueuedIds(s) { this.queuedIds = new Set(s); }
  highlightRecalled(items) {
    const now = performance.now();
    this.recalledMap.clear();
    for (const item of items || []) this.recalledMap.set(item.id, { score: item.score || 1, pulseStart: now });
    if (items && items.length > 0) this.focusNode(items[0].id);
  }
  toggleLayer(k) { if (this.hiddenLayers.has(k)) this.hiddenLayers.delete(k); else this.hiddenLayers.add(k); }
  resetCamera() { this.targetYaw = 0.55; this.targetPitch = 0.34; this.targetDistance = 11.2; }
  focusNode(nodeId) {
    this.selectedId = nodeId;
    const node = (this.graph.nodes || []).find((n) => n.id === nodeId);
    if (!node) return;
    const { x, y, z } = node.pos;
    this.targetYaw = Math.atan2(x, z);
    this.targetPitch = Math.max(-1.1, Math.min(1.1, Math.atan2(y, Math.hypot(x, z) || 0.001)));
    this.targetDistance = 8.4;
  }
  start() {
    this.resize();
    if (this.running) return;
    this.running = true; this.lastFrame = performance.now();
    const tick = (now) => { if (!this.running) return; const dt = Math.min(0.05, (now - this.lastFrame) / 1000); this.lastFrame = now; this._update(dt); this._render(now); this.rafId = requestAnimationFrame(tick); };
    this.rafId = requestAnimationFrame(tick);
  }
  stop() { this.running = false; cancelAnimationFrame(this.rafId); }
  resize() {
    const rect = this.canvas.getBoundingClientRect(), dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (rect.width > 0 && rect.height > 0) { this.canvas.width = Math.round(rect.width * dpr); this.canvas.height = Math.round(rect.height * dpr); this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0); this.width = rect.width; this.height = rect.height; }
  }

  _bindEvents() {
    const touchDist = (t1, t2) => Math.hypot(t1.clientX - t2.clientX, t1.clientY - t2.clientY);
    const getPt = (e) => (e.touches && e.touches[0] ? { x: e.touches[0].clientX, y: e.touches[0].clientY } : { x: e.clientX, y: e.clientY });
    const onDown = (e) => {
      if (e.touches && e.touches.length === 2) { this.pinchDist = touchDist(e.touches[0], e.touches[1]); this.dragging = false; return; }
      const pt = getPt(e); this.dragging = true; this.dragMoved = false; this.lastX = pt.x; this.lastY = pt.y; this.targetYaw = null; this.targetPitch = null; this.targetDistance = null;
    };
    const onMove = (e) => {
      if (e.touches && e.touches.length === 2) { const d = touchDist(e.touches[0], e.touches[1]); if (this.pinchDist > 0) this.distance = Math.max(4.5, Math.min(20, this.distance - (d - this.pinchDist) * 0.02)); this.pinchDist = d; return; }
      const pt = getPt(e), rect = this.canvas.getBoundingClientRect();
      this.mouseX = pt.x - rect.left; this.mouseY = pt.y - rect.top;
      if (this.dragging) {
        const dx = pt.x - this.lastX, dy = pt.y - this.lastY;
        if (Math.hypot(dx, dy) > 3) this.dragMoved = true;
        this.yaw -= dx * 0.0075; this.pitch = Math.max(-1.25, Math.min(1.25, this.pitch + dy * 0.0075));
        this.velYaw = -dx * 0.003; this.velPitch = dy * 0.003; this.lastX = pt.x; this.lastY = pt.y;
      } else {
        const hit = this._hitTest(this.mouseX, this.mouseY);
        this.hoveredId = hit ? hit.node.id : null; this.canvas.style.cursor = hit ? "pointer" : "grab";
      }
    };
    const onUp = (e) => {
      this.pinchDist = 0; if (!this.dragging) return; this.dragging = false;
      if (!this.dragMoved) {
        const rect = this.canvas.getBoundingClientRect(), c = e.changedTouches && e.changedTouches[0] ? e.changedTouches[0] : e;
        const hit = this._hitTest(c.clientX - rect.left, c.clientY - rect.top);
        if (hit) { this.focusNode(hit.node.id); this.onSelectNode(hit.node); }
      }
    };
    this.canvas.addEventListener("mousedown", onDown); window.addEventListener("mousemove", onMove); window.addEventListener("mouseup", onUp);
    this.canvas.addEventListener("touchstart", onDown, { passive: true }); this.canvas.addEventListener("touchmove", onMove, { passive: true }); this.canvas.addEventListener("touchend", onUp);
    this.canvas.addEventListener("wheel", (e) => { e.preventDefault(); this.targetDistance = null; this.distance = Math.max(4.5, Math.min(20, this.distance + e.deltaY * 0.008)); }, { passive: false });
    window.addEventListener("resize", () => { if (this.running) this.resize(); });
  }

  _update(dt) {
    if (!this.dragging) {
      if (this.targetYaw !== null) {
        const dy = Math.atan2(Math.sin(this.targetYaw - this.yaw), Math.cos(this.targetYaw - this.yaw));
        this.yaw += dy * Math.min(1, dt * 6); this.pitch += (this.targetPitch - this.pitch) * Math.min(1, dt * 6); this.distance += (this.targetDistance - this.distance) * Math.min(1, dt * 6);
        if (Math.abs(dy) < 0.01 && Math.abs(this.targetPitch - this.pitch) < 0.01) this.targetYaw = null;
      } else {
        this.yaw += this.velYaw; this.pitch = Math.max(-1.25, Math.min(1.25, this.pitch + this.velPitch)); this.velYaw *= 0.92; this.velPitch *= 0.92;
        if (this.visualConfig.auto_rotate) this.yaw += dt * (this.visualConfig.orbit_speed || 0.35) * 0.45;
      }
    }
  }

  _project(x, y, z) {
    const cy = Math.cos(this.yaw), sy = Math.sin(this.yaw), cp = Math.cos(this.pitch), sp = Math.sin(this.pitch);
    const rx = x * cy - z * sy, rz = x * sy + z * cy, ry = y * cp - rz * sp, fz = y * sp + rz * cp + this.distance;
    if (fz <= 0.4) return null;
    const scale = (Math.min(this.width || 600, this.height || 400) * 1.12) / fz;
    return { sx: (this.width || 600) * 0.5 + rx * scale, sy: (this.height || 400) * 0.5 - ry * scale, depth: fz, scale };
  }

  _hitTest(mx, my) { for (let i = this.projected.length - 1; i >= 0; i--) { const p = this.projected[i]; if (Math.hypot(mx - p.sx, my - p.sy) <= p.radius + 9) return p; } return null; }

  _render(now) {
    const ctx = this.ctx, w = this.width || 600, h = this.height || 400;
    ctx.clearRect(0, 0, w, h);
    for (const s of this.stars) {
      const p = this._project(s.x, s.y, s.z); if (!p) continue;
      ctx.fillStyle = `rgba(186, 214, 255, ${s.a * (0.65 + 0.35 * Math.sin(now * 0.002 + s.phase)) * Math.min(1, 10 / p.depth)})`;
      ctx.beginPath(); ctx.arc(p.sx, p.sy, Math.max(0.5, s.r * (7 / p.depth)), 0, Math.PI * 2); ctx.fill();
    }
    const center = this._project(0, 0, 0);
    if (center) {
      const pulse = 1 + Math.sin(now * 0.003) * 0.12;
      const g = ctx.createRadialGradient(center.sx, center.sy, 2, center.sx, center.sy, 28 * pulse);
      g.addColorStop(0, "rgba(255, 209, 102, 0.72)"); g.addColorStop(0.5, "rgba(255, 126, 182, 0.24)"); g.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(center.sx, center.sy, 28 * pulse, 0, Math.PI * 2); ctx.fill();
    }
    for (const [key, meta] of Object.entries(this.graph.layers || {})) {
      if (this.hiddenLayers.has(key)) continue;
      ctx.strokeStyle = this._hexAlpha(meta.color, 0.18); ctx.lineWidth = 1; ctx.beginPath();
      let started = false;
      for (let i = 0; i <= 64; i++) { const ang = (i / 64) * Math.PI * 2, p = this._project(Math.cos(ang) * meta.radius, 0, Math.sin(ang) * meta.radius); if (!p) continue; if (!started) { ctx.moveTo(p.sx, p.sy); started = true; } else ctx.lineTo(p.sx, p.sy); }
      ctx.stroke();
    }
    const projMap = new Map(), list = [];
    for (const node of this.graph.nodes || []) {
      if (this.hiddenLayers.has(node.layer)) continue;
      const p = this._project(node.pos.x, node.pos.y, node.pos.z); if (!p) continue;
      const radius = Math.max(4.5, Math.min(22, (5.5 + (node.importance || 0.7) * 6.5) * (p.scale / 68)));
      const item = { node, ...p, radius }; projMap.set(node.id, item); list.push(item);
    }
    if (this.visualConfig.show_edges) {
      const flowT = (now * 0.00075) % 1;
      for (const edge of this.graph.edges || []) {
        const a = projMap.get(edge.source), b = projMap.get(edge.target); if (!a || !b) continue;
        const active = this.selectedId === edge.source || this.selectedId === edge.target || this.recalledMap.has(edge.source) || this.recalledMap.has(edge.target) || this.queuedIds.has(edge.source) || this.queuedIds.has(edge.target);
        ctx.strokeStyle = active ? `rgba(103, 232, 249, ${0.42 + edge.strength * 0.4})` : `rgba(186, 174, 214, ${0.09 + edge.strength * 0.18})`;
        ctx.lineWidth = active ? 1.8 : 0.9; ctx.beginPath(); ctx.moveTo(a.sx, a.sy); ctx.lineTo(b.sx, b.sy); ctx.stroke();
        if (active && this.visualConfig.pulse_on_recall) {
          ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(a.sx + (b.sx - a.sx) * flowT, a.sy + (b.sy - a.sy) * flowT, 2.6, 0, Math.PI * 2); ctx.fill();
        }
      }
    }
    list.sort((a, b) => b.depth - a.depth); this.projected = list;
    let hoveredItem = null;
    for (const item of list) {
      const { node, sx, sy, radius } = item;
      const isSel = node.id === this.selectedId, isHov = node.id === this.hoveredId, isQ = this.queuedIds.has(node.id), rec = this.recalledMap.get(node.id);
      if (isHov) hoveredItem = item;
      if ((rec || isQ) && this.visualConfig.pulse_on_recall) {
        const ph = (now * 0.0022) % 1;
        ctx.strokeStyle = isQ ? `rgba(103, 232, 249, ${(1 - ph) * 0.85})` : `rgba(255, 209, 102, ${(1 - ph) * 0.8})`;
        ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(sx, sy, radius + 6 + ph * 24, 0, Math.PI * 2); ctx.stroke();
      }
      const haloR = radius * (isSel || rec ? 3.1 : 2.2);
      const grad = ctx.createRadialGradient(sx, sy, radius * 0.2, sx, sy, haloR);
      grad.addColorStop(0, this._hexAlpha(node.color, isSel ? 0.95 : 0.65)); grad.addColorStop(0.5, this._hexAlpha(node.color, 0.22)); grad.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = grad; ctx.beginPath(); ctx.arc(sx, sy, haloR, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = isSel ? "#fff" : node.color; ctx.beginPath(); ctx.arc(sx, sy, radius, 0, Math.PI * 2); ctx.fill();
      if (node.pinned || isQ || isSel || isHov) { ctx.strokeStyle = isQ ? "#67e8f9" : "#fff"; ctx.lineWidth = isSel ? 2.2 : 1.4; ctx.beginPath(); ctx.arc(sx, sy, radius + 3.5, 0, Math.PI * 2); ctx.stroke(); }
      if (this.visualConfig.show_labels || isSel || isHov || rec || isQ) {
        ctx.font = isSel || rec ? "600 12px sans-serif" : "11px sans-serif";
        ctx.fillStyle = isSel || rec || isQ ? "#fff" : "rgba(245, 243, 255, 0.86)"; ctx.textAlign = "center";
        ctx.fillText((isQ ? "⚡ " : node.pinned ? "📌 " : "") + (node.title.length > 14 ? node.title.slice(0, 14) + "…" : node.title), sx, sy + radius + 15);
      }
    }
    if (hoveredItem) {
      const { node, sx, sy } = hoveredItem;
      const title = `[${node.layer_label || node.layer}] ${node.title}`;
      const snippet = (node.content || "").slice(0, 34) + ((node.content || "").length > 34 ? "…" : "");
      const boxW = Math.min(260, Math.max(150, Math.max(title.length, snippet.length) * 8 + 20)), boxH = 44;
      const bx = Math.min(w - boxW - 10, Math.max(10, sx + 14)), by = Math.min(h - boxH - 10, Math.max(10, sy - boxH - 10));
      ctx.fillStyle = "rgba(18, 13, 40, 0.92)"; ctx.strokeStyle = this._hexAlpha(node.color, 0.7); ctx.lineWidth = 1;
      ctx.beginPath(); ctx.roundRect(bx, by, boxW, boxH, 8); ctx.fill(); ctx.stroke();
      ctx.textAlign = "left"; ctx.font = "600 11px sans-serif"; ctx.fillStyle = node.color; ctx.fillText(title.slice(0, 26), bx + 9, by + 17);
      ctx.font = "11px sans-serif"; ctx.fillStyle = "#e2e8f0"; ctx.fillText(snippet, bx + 9, by + 34);
    }
  }

  _hexAlpha(hex, a) { const c = (hex || "#67e8f9").replace("#", ""); return `rgba(${parseInt(c.slice(0, 2), 16) || 103}, ${parseInt(c.slice(2, 4), 16) || 232}, ${parseInt(c.slice(4, 6), 16) || 249}, ${a})`; }
}
