/**
 * Callable 3D Memory Vault Renderer (Zero-dependency Canvas 3D Engine)
 */

export class Memory3DVault {
  constructor(canvas, callbacks = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.onSelectNode = callbacks.onSelectNode || (() => {});

    this.graph = { layers: {}, nodes: [], edges: [] };
    this.visualConfig = {
      auto_rotate: true,
      show_edges: true,
      show_labels: true,
      pulse_on_recall: true,
      orbit_speed: 0.35,
    };

    this.yaw = 0.55;
    this.pitch = 0.34;
    this.distance = 11.2;
    this.targetYaw = null;
    this.targetPitch = null;
    this.targetDistance = null;
    this.velYaw = 0;
    this.velPitch = 0;

    this.dragging = false;
    this.dragMoved = false;
    this.lastX = 0;
    this.lastY = 0;
    this.selectedId = null;
    this.hoveredId = null;
    this.hiddenLayers = new Set();
    this.recalledMap = new Map();
    this.queuedIds = new Set();
    this.projected = [];

    this.stars = Array.from({ length: 130 }, () => ({
      x: (Math.random() - 0.5) * 28,
      y: (Math.random() - 0.5) * 20,
      z: (Math.random() - 0.5) * 28,
      r: 0.6 + Math.random() * 1.4,
      a: 0.2 + Math.random() * 0.5,
    }));

    this.running = false;
    this.rafId = 0;
    this.lastFrame = performance.now();

    this._bindEvents();
  }

  setGraph(graph) {
    this.graph = graph || { layers: {}, nodes: [], edges: [] };
  }

  setVisualConfig(cfg) {
    this.visualConfig = { ...this.visualConfig, ...(cfg || {}) };
  }

  setQueuedIds(idSet) {
    this.queuedIds = new Set(idSet);
  }

  highlightRecalled(items) {
    const now = performance.now();
    this.recalledMap.clear();
    for (const item of items || []) {
      this.recalledMap.set(item.id, { score: item.score || 1, pulseStart: now });
    }
    if (items && items.length > 0) {
      this.focusNode(items[0].id);
    }
  }

  toggleLayer(layerKey) {
    if (this.hiddenLayers.has(layerKey)) {
      this.hiddenLayers.delete(layerKey);
    } else {
      this.hiddenLayers.add(layerKey);
    }
  }

  resetCamera() {
    this.targetYaw = 0.55;
    this.targetPitch = 0.34;
    this.targetDistance = 11.2;
  }

  focusNode(nodeId) {
    this.selectedId = nodeId;
    const node = (this.graph.nodes || []).find((n) => n.id === nodeId);
    if (!node) return;
    const { x, y, z } = node.pos;
    this.targetYaw = Math.atan2(x, z);
    const horiz = Math.hypot(x, z) || 0.001;
    this.targetPitch = Math.max(-1.1, Math.min(1.1, Math.atan2(y, horiz)));
    this.targetDistance = 8.4;
  }

  start() {
    this.resize();
    if (this.running) return;
    this.running = true;
    this.lastFrame = performance.now();
    const tick = (now) => {
      if (!this.running) return;
      const dt = Math.min(0.05, (now - this.lastFrame) / 1000);
      this.lastFrame = now;
      this._update(dt);
      this._render(now);
      this.rafId = requestAnimationFrame(tick);
    };
    this.rafId = requestAnimationFrame(tick);
  }

  stop() {
    this.running = false;
    cancelAnimationFrame(this.rafId);
  }

  resize() {
    const rect = this.canvas.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (rect.width > 0 && rect.height > 0) {
      this.canvas.width = Math.round(rect.width * dpr);
      this.canvas.height = Math.round(rect.height * dpr);
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      this.width = rect.width;
      this.height = rect.height;
    }
  }

  _bindEvents() {
    const getPt = (e) => (e.touches && e.touches[0] ? { x: e.touches[0].clientX, y: e.touches[0].clientY } : { x: e.clientX, y: e.clientY });

    const onDown = (e) => {
      const pt = getPt(e);
      this.dragging = true;
      this.dragMoved = false;
      this.lastX = pt.x;
      this.lastY = pt.y;
      this.targetYaw = null;
      this.targetPitch = null;
      this.targetDistance = null;
    };

    const onMove = (e) => {
      const pt = getPt(e);
      const rect = this.canvas.getBoundingClientRect();
      const lx = pt.x - rect.left;
      const ly = pt.y - rect.top;

      if (this.dragging) {
        const dx = pt.x - this.lastX;
        const dy = pt.y - this.lastY;
        if (Math.hypot(dx, dy) > 3) this.dragMoved = true;
        this.yaw -= dx * 0.0075;
        this.pitch = Math.max(-1.25, Math.min(1.25, this.pitch + dy * 0.0075));
        this.velYaw = -dx * 0.003;
        this.velPitch = dy * 0.003;
        this.lastX = pt.x;
        this.lastY = pt.y;
      } else {
        const hit = this._hitTest(lx, ly);
        this.hoveredId = hit ? hit.node.id : null;
        this.canvas.style.cursor = hit ? "pointer" : "grab";
      }
    };

    const onUp = (e) => {
      if (!this.dragging) return;
      this.dragging = false;
      if (!this.dragMoved) {
        const rect = this.canvas.getBoundingClientRect();
        const client = e.changedTouches && e.changedTouches[0] ? e.changedTouches[0] : e;
        const hit = this._hitTest(client.clientX - rect.left, client.clientY - rect.top);
        if (hit) {
          this.focusNode(hit.node.id);
          this.onSelectNode(hit.node);
        }
      }
    };

    this.canvas.addEventListener("mousedown", onDown);
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
    this.canvas.addEventListener("touchstart", onDown, { passive: true });
    this.canvas.addEventListener("touchmove", onMove, { passive: true });
    this.canvas.addEventListener("touchend", onUp);

    this.canvas.addEventListener(
      "wheel",
      (e) => {
        e.preventDefault();
        this.targetDistance = null;
        this.distance = Math.max(4.5, Math.min(20, this.distance + e.deltaY * 0.008));
      },
      { passive: false }
    );

    window.addEventListener("resize", () => {
      if (this.running) this.resize();
    });
  }

  _update(dt) {
    if (!this.dragging) {
      if (this.targetYaw !== null) {
        const diffYaw = Math.atan2(Math.sin(this.targetYaw - this.yaw), Math.cos(this.targetYaw - this.yaw));
        this.yaw += diffYaw * Math.min(1, dt * 6);
        this.pitch += (this.targetPitch - this.pitch) * Math.min(1, dt * 6);
        this.distance += (this.targetDistance - this.distance) * Math.min(1, dt * 6);
        if (Math.abs(diffYaw) < 0.01 && Math.abs(this.targetPitch - this.pitch) < 0.01) {
          this.targetYaw = null;
        }
      } else {
        this.yaw += this.velYaw;
        this.pitch = Math.max(-1.25, Math.min(1.25, this.pitch + this.velPitch));
        this.velYaw *= 0.92;
        this.velPitch *= 0.92;
        if (this.visualConfig.auto_rotate) {
          this.yaw += dt * (this.visualConfig.orbit_speed || 0.35) * 0.45;
        }
      }
    }
  }

  _project(x, y, z) {
    const cy = Math.cos(this.yaw);
    const sy = Math.sin(this.yaw);
    const cp = Math.cos(this.pitch);
    const sp = Math.sin(this.pitch);

    const rx = x * cy - z * sy;
    const rz = x * sy + z * cy;
    const ry = y * cp - rz * sp;
    const fz = y * sp + rz * cp + this.distance;

    if (fz <= 0.4) return null;
    const fov = Math.min(this.width || 600, this.height || 400) * 1.12;
    const scale = fov / fz;
    return {
      sx: (this.width || 600) * 0.5 + rx * scale,
      sy: (this.height || 400) * 0.5 - ry * scale,
      depth: fz,
      scale,
    };
  }

  _hitTest(mx, my) {
    for (let i = this.projected.length - 1; i >= 0; i--) {
      const p = this.projected[i];
      if (Math.hypot(mx - p.sx, my - p.sy) <= p.radius + 8) {
        return p;
      }
    }
    return null;
  }

  _render(now) {
    const ctx = this.ctx;
    const w = this.width || 600;
    const h = this.height || 400;
    ctx.clearRect(0, 0, w, h);

    for (const s of this.stars) {
      const p = this._project(s.x, s.y, s.z);
      if (!p) continue;
      ctx.fillStyle = `rgba(186, 214, 255, ${s.a * Math.min(1, 10 / p.depth)})`;
      ctx.beginPath();
      ctx.arc(p.sx, p.sy, Math.max(0.5, s.r * (7 / p.depth)), 0, Math.PI * 2);
      ctx.fill();
    }

    const center = this._project(0, 0, 0);
    if (center) {
      const pulse = 1 + Math.sin(now * 0.003) * 0.12;
      const g = ctx.createRadialGradient(center.sx, center.sy, 2, center.sx, center.sy, 28 * pulse);
      g.addColorStop(0, "rgba(245, 185, 66, 0.7)");
      g.addColorStop(0.5, "rgba(56, 189, 248, 0.22)");
      g.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(center.sx, center.sy, 28 * pulse, 0, Math.PI * 2);
      ctx.fill();
    }

    const layers = this.graph.layers || {};
    for (const [key, meta] of Object.entries(layers)) {
      if (this.hiddenLayers.has(key)) continue;
      ctx.strokeStyle = this._hexAlpha(meta.color, 0.18);
      ctx.lineWidth = 1;
      ctx.beginPath();
      const steps = 64;
      let started = false;
      for (let i = 0; i <= steps; i++) {
        const ang = (i / steps) * Math.PI * 2;
        const p = this._project(Math.cos(ang) * meta.radius, 0, Math.sin(ang) * meta.radius);
        if (!p) continue;
        if (!started) {
          ctx.moveTo(p.sx, p.sy);
          started = true;
        } else {
          ctx.lineTo(p.sx, p.sy);
        }
      }
      ctx.stroke();
    }

    const projMap = new Map();
    const list = [];
    for (const node of this.graph.nodes || []) {
      if (this.hiddenLayers.has(node.layer)) continue;
      const p = this._project(node.pos.x, node.pos.y, node.pos.z);
      if (!p) continue;
      const baseR = 5.5 + (node.importance || 0.7) * 6.5;
      const radius = Math.max(4.5, Math.min(22, baseR * (p.scale / 68)));
      const item = { node, ...p, radius };
      projMap.set(node.id, item);
      list.push(item);
    }

    if (this.visualConfig.show_edges) {
      for (const edge of this.graph.edges || []) {
        const a = projMap.get(edge.source);
        const b = projMap.get(edge.target);
        if (!a || !b) continue;
        const activeEdge =
          this.selectedId === edge.source ||
          this.selectedId === edge.target ||
          (this.recalledMap.has(edge.source) && this.recalledMap.has(edge.target));
        ctx.strokeStyle = activeEdge
          ? `rgba(56, 189, 248, ${0.42 + edge.strength * 0.4})`
          : `rgba(148, 163, 184, ${0.09 + edge.strength * 0.18})`;
        ctx.lineWidth = activeEdge ? 1.8 : 0.9;
        ctx.beginPath();
        ctx.moveTo(a.sx, a.sy);
        ctx.lineTo(b.sx, b.sy);
        ctx.stroke();
      }
    }

    list.sort((a, b) => b.depth - a.depth);
    this.projected = list;

    for (const item of list) {
      const { node, sx, sy, radius } = item;
      const isSelected = node.id === this.selectedId;
      const isHovered = node.id === this.hoveredId;
      const isQueued = this.queuedIds.has(node.id);
      const recallInfo = this.recalledMap.get(node.id);

      if ((recallInfo || isQueued) && this.visualConfig.pulse_on_recall) {
        const phase = (now * 0.0022) % 1;
        const waveR = radius + 6 + phase * 24;
        ctx.strokeStyle = isQueued
          ? `rgba(56, 189, 248, ${(1 - phase) * 0.85})`
          : `rgba(245, 185, 66, ${(1 - phase) * 0.8})`;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(sx, sy, waveR, 0, Math.PI * 2);
        ctx.stroke();
      }

      const haloR = radius * (isSelected || recallInfo ? 3.1 : 2.2);
      const grad = ctx.createRadialGradient(sx, sy, radius * 0.2, sx, sy, haloR);
      grad.addColorStop(0, this._hexAlpha(node.color, isSelected ? 0.95 : 0.65));
      grad.addColorStop(0.5, this._hexAlpha(node.color, 0.22));
      grad.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(sx, sy, haloR, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = isSelected ? "#ffffff" : node.color;
      ctx.beginPath();
      ctx.arc(sx, sy, radius, 0, Math.PI * 2);
      ctx.fill();

      if (node.pinned || isQueued || isSelected || isHovered) {
        ctx.strokeStyle = isQueued ? "#38bdf8" : "#ffffff";
        ctx.lineWidth = isSelected ? 2.2 : 1.4;
        ctx.beginPath();
        ctx.arc(sx, sy, radius + 3.5, 0, Math.PI * 2);
        ctx.stroke();
      }

      if (this.visualConfig.show_labels || isSelected || isHovered || recallInfo || isQueued) {
        ctx.font = isSelected || recallInfo ? "600 12px sans-serif" : "11px sans-serif";
        ctx.fillStyle = isSelected || recallInfo || isQueued ? "#ffffff" : "rgba(226, 232, 240, 0.84)";
        ctx.textAlign = "center";
        const badge = isQueued ? "⚡ " : node.pinned ? "📌 " : "";
        const label = badge + (node.title.length > 14 ? node.title.slice(0, 14) + "…" : node.title);
        ctx.fillText(label, sx, sy + radius + 15);
      }
    }
  }

  _hexAlpha(hex, alpha) {
    const clean = (hex || "#38bdf8").replace("#", "");
    const r = parseInt(clean.slice(0, 2), 16) || 56;
    const g = parseInt(clean.slice(2, 4), 16) || 189;
    const b = parseInt(clean.slice(4, 6), 16) || 248;
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }
}
