/**
 * Anime SVG Portraits & Drifting Sakura/Starlight Backdrop for Tavern-Hub
 * Zero external CDN dependencies — runs offline on Desktop, Mobile, and Android APK.
 */

export const ANIME_PORTRAITS = {
  "anime:iris": `
    <svg viewBox="0 0 120 120" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="bgIris" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#2c1e54"/>
          <stop offset="100%" stop-color="#13264d"/>
        </linearGradient>
        <linearGradient id="hairIris" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#f5f8ff"/>
          <stop offset="100%" stop-color="#b8c9f2"/>
        </linearGradient>
        <linearGradient id="eyeIris" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#38bdf8"/>
          <stop offset="100%" stop-color="#6366f1"/>
        </linearGradient>
      </defs>
      <rect width="120" height="120" rx="60" fill="url(#bgIris)"/>
      <circle cx="94" cy="24" r="3" fill="#ffd166" opacity="0.9"/>
      <circle cx="24" cy="30" r="2" fill="#ff7eb6" opacity="0.8"/>
      <!-- Back hair -->
      <path d="M24 62 C22 30 40 16 60 16 C80 16 98 30 96 62 C98 84 90 102 82 110 L38 110 C30 102 22 84 24 62 Z" fill="url(#hairIris)"/>
      <!-- Neck & velvet vest -->
      <rect x="52" y="80" width="16" height="16" rx="6" fill="#ffe5d9"/>
      <path d="M26 118 C30 96 44 92 60 92 C76 92 90 96 94 118 Z" fill="#1e2a5a"/>
      <path d="M50 93 L60 108 L70 93 Z" fill="#f8fafc"/>
      <circle cx="60" cy="103" r="3.5" fill="#ffd166"/>
      <!-- Face -->
      <path d="M37 54 C37 36 47 28 60 28 C73 28 83 36 83 54 C83 72 72 86 60 86 C48 86 37 72 37 54 Z" fill="#fff0e6"/>
      <!-- Blush -->
      <ellipse cx="45" cy="67" rx="5.5" ry="2.8" fill="#ff8fab" opacity="0.5"/>
      <ellipse cx="75" cy="67" rx="5.5" ry="2.8" fill="#ff8fab" opacity="0.5"/>
      <!-- Anime Eyes -->
      <ellipse cx="48" cy="58" rx="5.5" ry="6.5" fill="url(#eyeIris)"/>
      <ellipse cx="72" cy="58" rx="5.5" ry="6.5" fill="url(#eyeIris)"/>
      <circle cx="48" cy="59" r="2.6" fill="#1e1b4b"/>
      <circle cx="72" cy="59" r="2.6" fill="#1e1b4b"/>
      <circle cx="46" cy="55" r="2" fill="#ffffff"/>
      <circle cx="70" cy="55" r="2" fill="#ffffff"/>
      <circle cx="50" cy="61" r="1" fill="#bae6fd"/>
      <circle cx="74" cy="61" r="1" fill="#bae6fd"/>
      <!-- Eyelashes -->
      <path d="M41 53 Q48 49 54 53" stroke="#2d2648" stroke-width="2.2" fill="none" stroke-linecap="round"/>
      <path d="M66 53 Q72 49 79 53" stroke="#2d2648" stroke-width="2.2" fill="none" stroke-linecap="round"/>
      <!-- Gentle smile -->
      <path d="M55 73 Q60 77 65 73" stroke="#d9777f" stroke-width="1.8" fill="none" stroke-linecap="round"/>
      <!-- Front bangs -->
      <path d="M32 52 C34 26 48 20 60 20 C72 20 86 26 88 52 C81 40 74 36 69 47 C66 36 58 34 52 48 C47 36 40 40 32 52 Z" fill="url(#hairIris)"/>
      <!-- Star hairpin & earrings -->
      <polygon points="80,34 82,39 87,39 83,42 84,47 80,44 76,47 77,42 73,39 78,39" fill="#ffd166"/>
      <circle cx="35" cy="72" r="2.4" fill="#ffd166"/>
      <circle cx="85" cy="72" r="2.4" fill="#ffd166"/>
    </svg>`,

  "anime:sakura": `
    <svg viewBox="0 0 120 120" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="bgSak" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#3b1745"/><stop offset="100%" stop-color="#1c1538"/></linearGradient>
        <linearGradient id="hairSak" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ffb3d9"/><stop offset="100%" stop-color="#f472b6"/></linearGradient>
      </defs>
      <rect width="120" height="120" rx="60" fill="url(#bgSak)"/>
      <path d="M22 66 C20 28 38 15 60 15 C82 15 100 28 98 66 C100 90 92 108 84 114 L36 114 C28 108 20 90 22 66 Z" fill="url(#hairSak)"/>
      <path d="M28 118 C32 95 45 92 60 92 C75 92 88 95 92 118 Z" fill="#4c1d95"/>
      <path d="M38 54 C38 36 47 28 60 28 C73 28 82 36 82 54 C82 72 72 86 60 86 C48 86 38 72 38 54 Z" fill="#fff1ea"/>
      <ellipse cx="48" cy="58" rx="5.5" ry="6.2" fill="#fb7185"/>
      <ellipse cx="72" cy="58" rx="5.5" ry="6.2" fill="#fb7185"/>
      <circle cx="46" cy="55" r="2.1" fill="#fff"/><circle cx="70" cy="55" r="2.1" fill="#fff"/>
      <path d="M55 73 Q60 77 65 73" stroke="#e11d48" stroke-width="1.8" fill="none" stroke-linecap="round"/>
      <path d="M33 50 C36 25 48 20 60 20 C72 20 84 25 87 50 C79 39 72 38 66 47 C61 36 55 37 49 47 C43 37 38 41 33 50 Z" fill="url(#hairSak)"/>
      <circle cx="38" cy="36" r="5" fill="#fff0f6"/><circle cx="38" cy="36" r="2" fill="#ffd166"/>
    </svg>`,

  "anime:azure": `
    <svg viewBox="0 0 120 120" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="bgAz" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#0f2544"/><stop offset="100%" stop-color="#1b143b"/></linearGradient>
        <linearGradient id="hairAz" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#38bdf8"/><stop offset="100%" stop-color="#1d4ed8"/></linearGradient>
      </defs>
      <rect width="120" height="120" rx="60" fill="url(#bgAz)"/>
      <path d="M26 60 C26 28 40 16 60 16 C80 16 94 28 94 60 L88 104 L32 104 Z" fill="url(#hairAz)"/>
      <path d="M26 118 C30 95 45 91 60 91 C75 91 90 95 94 118 Z" fill="#0f172a"/>
      <path d="M38 54 C38 36 47 28 60 28 C73 28 82 36 82 54 C82 72 72 86 60 86 C48 86 38 72 38 54 Z" fill="#ffefe5"/>
      <ellipse cx="48" cy="58" rx="5.2" ry="5.8" fill="#fbbf24"/>
      <ellipse cx="72" cy="58" rx="5.2" ry="5.8" fill="#fbbf24"/>
      <circle cx="46" cy="55" r="2" fill="#fff"/><circle cx="70" cy="55" r="2" fill="#fff"/>
      <path d="M55 73 Q60 76 65 73" stroke="#be6a73" stroke-width="1.8" fill="none" stroke-linecap="round"/>
      <path d="M32 50 C36 24 48 19 60 19 C72 19 84 24 88 50 C78 38 71 39 64 48 C59 35 51 39 45 48 C39 39 36 41 32 50 Z" fill="url(#hairAz)"/>
    </svg>`,

  "anime:crimson": `
    <svg viewBox="0 0 120 120" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="bgCr" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#3a1226"/><stop offset="100%" stop-color="#141126"/></linearGradient>
        <linearGradient id="hairCr" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#fb7185"/><stop offset="100%" stop-color="#9f1239"/></linearGradient>
      </defs>
      <rect width="120" height="120" rx="60" fill="url(#bgCr)"/>
      <path d="M23 64 C21 28 38 15 60 15 C82 15 99 28 97 64 L88 112 L32 112 Z" fill="url(#hairCr)"/>
      <path d="M26 118 C30 94 46 90 60 90 C74 90 90 94 94 118 Z" fill="#1f162d"/>
      <path d="M38 54 C38 36 47 28 60 28 C73 28 82 36 82 54 C82 72 72 86 60 86 C48 86 38 72 38 54 Z" fill="#fff0e8"/>
      <ellipse cx="48" cy="58" rx="5.4" ry="6" fill="#34d399"/>
      <ellipse cx="72" cy="58" rx="5.4" ry="6" fill="#34d399"/>
      <circle cx="46" cy="55" r="2" fill="#fff"/><circle cx="70" cy="55" r="2" fill="#fff"/>
      <path d="M55 74 Q60 76 65 73" stroke="#be123c" stroke-width="1.8" fill="none" stroke-linecap="round"/>
      <path d="M32 51 C36 24 48 19 60 19 C72 19 84 24 88 51 C79 38 72 38 66 47 C60 36 53 38 47 48 C41 38 36 41 32 51 Z" fill="url(#hairCr)"/>
    </svg>`,

  "anime:traveler": `
    <svg viewBox="0 0 120 120" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="bgTr" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#1c274d"/><stop offset="100%" stop-color="#2b1b47"/></linearGradient>
        <linearGradient id="hairTr" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#312e81"/><stop offset="100%" stop-color="#1e1b4b"/></linearGradient>
      </defs>
      <rect width="120" height="120" rx="60" fill="url(#bgTr)"/>
      <path d="M28 58 C28 28 42 18 60 18 C78 18 92 28 92 58 L86 96 L34 96 Z" fill="url(#hairTr)"/>
      <path d="M26 118 C32 95 45 92 60 92 C75 92 88 95 94 118 Z" fill="#334155"/>
      <path d="M40 55 C40 38 48 30 60 30 C72 30 80 38 80 55 C80 72 71 85 60 85 C49 85 40 72 40 55 Z" fill="#ffefe6"/>
      <ellipse cx="49" cy="58" rx="4.8" ry="5.5" fill="#60a5fa"/>
      <ellipse cx="71" cy="58" rx="4.8" ry="5.5" fill="#60a5fa"/>
      <circle cx="47.5" cy="55.5" r="1.8" fill="#fff"/><circle cx="69.5" cy="55.5" r="1.8" fill="#fff"/>
      <path d="M55 73 Q60 76 65 73" stroke="#b9727a" stroke-width="1.8" fill="none" stroke-linecap="round"/>
      <path d="M34 49 C38 25 49 21 60 21 C71 21 82 25 86 49 C78 39 71 40 65 46 C59 37 52 38 46 46 C41 39 38 41 34 49 Z" fill="url(#hairTr)"/>
    </svg>`,
};

export function isVideoUrl(val) {
  const s = String(val || "").trim().toLowerCase();
  if (!s) return false;
  if (s.startsWith("data:video/")) return true;
  const clean = s.split("?")[0].split("#")[0];
  return clean.endsWith(".mp4") || clean.endsWith(".webm") || clean.endsWith(".mov") || clean.endsWith(".m4v");
}

export function isMediaUrl(val) {
  const s = String(val || "").trim();
  return (
    s.startsWith("http://") ||
    s.startsWith("https://") ||
    s.startsWith("/api/media/") ||
    s.startsWith("data:image/") ||
    s.startsWith("data:video/")
  );
}

export function renderAvatarHtml(avatarValue, fallbackKey = "anime:iris") {
  const val = String(avatarValue || "").trim();
  if (isMediaUrl(val)) {
    const safe = val.replace(/"/g, "&quot;");
    if (isVideoUrl(val)) {
      return `<video class="anime-avatar-video" src="${safe}" autoplay loop muted playsinline></video>`;
    }
    return `<img class="anime-avatar-img" src="${safe}" alt="avatar" />`;
  }
  if (ANIME_PORTRAITS[val]) {
    return `<span class="anime-avatar-svg">${ANIME_PORTRAITS[val]}</span>`;
  }
  if (!val || val === "🍸" || val === "🎭") {
    return `<span class="anime-avatar-svg">${ANIME_PORTRAITS[fallbackKey]}</span>`;
  }
  return `<span class="anime-avatar-emoji">${val.replace(/</g, "&lt;")}</span>`;
}

export function renderStageBackgroundHtml(bgUrl) {
  const val = String(bgUrl || "").trim();
  if (!isMediaUrl(val)) return "";
  const safe = val.replace(/"/g, "&quot;");
  if (isVideoUrl(val)) {
    return `<video src="${safe}" autoplay loop muted playsinline></video>`;
  }
  return `<img src="${safe}" alt="stage-bg" />`;
}

/** Lightweight drifting sakura petals & anime starlight backdrop */
export class AnimeBackdrop {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.petals = Array.from({ length: 24 }, () => this._makePetal(true));
    this.sparkles = Array.from({ length: 36 }, () => ({
      x: Math.random(),
      y: Math.random(),
      r: 0.8 + Math.random() * 1.8,
      p: Math.random() * Math.PI * 2,
      c: Math.random() > 0.5 ? "#ffd166" : "#7dd3fc",
    }));
    this.resize();
    window.addEventListener("resize", () => this.resize());
    this._loop(performance.now());
  }

  _makePetal(randomY = false) {
    return {
      x: Math.random() * (window.innerWidth || 800),
      y: randomY ? Math.random() * (window.innerHeight || 600) : -20,
      size: 5 + Math.random() * 6,
      vx: -0.25 + Math.random() * 0.65,
      vy: 0.45 + Math.random() * 0.75,
      rot: Math.random() * Math.PI * 2,
      vrot: (Math.random() - 0.5) * 0.03,
      alpha: 0.22 + Math.random() * 0.35,
    };
  }

  resize() {
    this.w = window.innerWidth || 800;
    this.h = window.innerHeight || 600;
    this.canvas.width = this.w;
    this.canvas.height = this.h;
  }

  _loop(now) {
    const ctx = this.ctx;
    ctx.clearRect(0, 0, this.w, this.h);

    // Twinkling anime stars
    for (const s of this.sparkles) {
      const a = 0.15 + 0.45 * (0.5 + 0.5 * Math.sin(now * 0.0018 + s.p));
      ctx.globalAlpha = a;
      ctx.fillStyle = s.c;
      const sx = s.x * this.w;
      const sy = s.y * this.h;
      ctx.beginPath();
      ctx.arc(sx, sy, s.r, 0, Math.PI * 2);
      ctx.fill();
    }

    // Soft drifting sakura petals
    for (const p of this.petals) {
      p.x += p.vx + Math.sin(now * 0.001 + p.rot) * 0.25;
      p.y += p.vy;
      p.rot += p.vrot;
      if (p.y > this.h + 24 || p.x > this.w + 30 || p.x < -30) {
        Object.assign(p, this._makePetal(false));
      }
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.rot);
      ctx.globalAlpha = p.alpha;
      ctx.fillStyle = "#ff8ec7";
      ctx.beginPath();
      ctx.ellipse(0, 0, p.size, p.size * 0.52, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
    ctx.globalAlpha = 1;
    requestAnimationFrame((t) => this._loop(t));
  }
}
