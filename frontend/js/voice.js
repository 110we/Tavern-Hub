/**
 * Voice Engine for Tavern-Hub:
 * - Multi-engine TTS playback (Browser Web Speech + Backend Audio Stream)
 * - Web Speech Recognition (Voice Input)
 * - Zero-dependency Web Audio API procedural Tavern Ambience (Rain / Fireplace / Starport)
 */

export class VoiceEngine {
  constructor() {
    this.currentAudio = null;
    this.recognition = null;
    this.isListening = false;
    this.audioCtx = null;
    this.ambienceNode = null;
    this.ambienceGain = null;
  }

  stop() {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    if (this.currentAudio) {
      this.currentAudio.pause();
      if (this.currentAudio._objUrl) {
        URL.revokeObjectURL(this.currentAudio._objUrl);
      }
      this.currentAudio = null;
    }
  }

  async speak(text, { characterId = "", configOverride = null, volume = 0.9 } = {}) {
    this.stop();
    const res = await fetch("/api/voice/synthesize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, character_id: characterId, config_override: configOverride }),
    });
    const contentType = res.headers.get("Content-Type") || "";
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error || `TTS HTTP ${res.status}`);
    }

    if (contentType.startsWith("audio/")) {
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audio._objUrl = url;
      audio.volume = Math.max(0, Math.min(1, Number(volume)));
      this.currentAudio = audio;
      await audio.play();
      return { mode: "audio" };
    }

    const data = await res.json();
    if (data.mode === "empty" || !data.text) {
      return { mode: "empty" };
    }
    if (data.mode === "browser") {
      if (!("speechSynthesis" in window)) {
        throw new Error("当前浏览器不支持 Web Speech 语音合成，请切换到 OpenAI/ElevenLabs/GPT-SoVITS");
      }
      const utter = new SpeechSynthesisUtterance(data.text);
      utter.lang = data.lang || "zh-CN";
      utter.rate = Math.max(0.5, Math.min(2.0, Number(data.speed || 1.0)));
      utter.pitch = Math.max(0.5, Math.min(2.0, Number(data.pitch || 1.0)));
      utter.volume = Math.max(0, Math.min(1, Number(data.volume ?? volume)));

      const voices = window.speechSynthesis.getVoices() || [];
      const wanted = (data.voice_id || "").toLowerCase();
      const match =
        voices.find((v) => v.name.toLowerCase().includes(wanted) && wanted) ||
        voices.find((v) => v.lang.toLowerCase().startsWith((data.lang || "zh").toLowerCase().slice(0, 2)));
      if (match) utter.voice = match;

      window.speechSynthesis.speak(utter);
      return { mode: "browser", text: data.text };
    }
    return data;
  }

  toggleListening(lang, onTranscript, onStateChange) {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      throw new Error("当前浏览器不支持语音输入（Web Speech Recognition）");
    }
    if (this.isListening && this.recognition) {
      this.recognition.stop();
      return false;
    }
    const rec = new SpeechRec();
    rec.lang = lang || "zh-CN";
    rec.interimResults = false;
    rec.continuous = false;
    rec.onstart = () => {
      this.isListening = true;
      if (onStateChange) onStateChange(true);
    };
    rec.onresult = (e) => {
      const txt = e.results?.[0]?.[0]?.transcript || "";
      if (txt && onTranscript) onTranscript(txt);
    };
    rec.onerror = () => {
      this.isListening = false;
      if (onStateChange) onStateChange(false);
    };
    rec.onend = () => {
      this.isListening = false;
      if (onStateChange) onStateChange(false);
    };
    this.recognition = rec;
    rec.start();
    return true;
  }

  setAmbience(enabled, preset = "rain", volume = 0.25) {
    this.stopAmbience();
    if (!enabled) return;
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    if (!this.audioCtx) this.audioCtx = new AudioCtx();
    if (this.audioCtx.state === "suspended") this.audioCtx.resume();

    const ctx = this.audioCtx;
    const gain = ctx.createGain();
    gain.gain.value = Math.max(0.01, Math.min(0.6, Number(volume || 0.25)));
    gain.connect(ctx.destination);
    this.ambienceGain = gain;

    if (preset === "starport") {
      const osc1 = ctx.createOscillator();
      const osc2 = ctx.createOscillator();
      osc1.type = "sine";
      osc2.type = "triangle";
      osc1.frequency.value = 72;
      osc2.frequency.value = 108;
      const gSub = ctx.createGain();
      gSub.gain.value = 0.22;
      osc1.connect(gSub);
      osc2.connect(gSub);
      gSub.connect(gain);
      osc1.start();
      osc2.start();
      this.ambienceNode = { stop: () => { osc1.stop(); osc2.stop(); } };
      return;
    }

    const bufferSize = ctx.sampleRate * 2;
    const buffer = ctx.createBuffer(1, bufferSize, ctx.sampleRate);
    const out = buffer.getChannelData(0);
    let b0 = 0, b1 = 0, b2 = 0;
    for (let i = 0; i < bufferSize; i++) {
      const white = Math.random() * 2 - 1;
      b0 = 0.997 * b0 + white * 0.029;
      b1 = 0.985 * b1 + white * 0.032;
      b2 = 0.950 * b2 + white * 0.048;
      out[i] = (b0 + b1 + b2 + white * 0.015) * 1.4;
    }
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.loop = true;

    const filter = ctx.createBiquadFilter();
    filter.type = preset === "fireplace" ? "lowpass" : "bandpass";
    filter.frequency.value = preset === "fireplace" ? 260 : 920;
    filter.Q.value = preset === "fireplace" ? 0.8 : 0.45;

    src.connect(filter);
    filter.connect(gain);
    src.start();
    this.ambienceNode = src;
  }

  stopAmbience() {
    if (this.ambienceNode) {
      try {
        this.ambienceNode.stop();
      } catch {
        // already stopped
      }
      this.ambienceNode = null;
    }
    if (this.ambienceGain) {
      try {
        this.ambienceGain.disconnect();
      } catch {
        // ignore
      }
      this.ambienceGain = null;
    }
  }
}
