/* Resample fun-mode animations and synthesized sound effects. */

import { savePrefs } from "./prefs.js";

const $ = (id) => document.getElementById(id);

export function applyFunMode(on) {
  savePrefs({ funMode: Boolean(on) });
  const btn = $("fun-mode");
  const toys = $("fun-toys");
  if (btn) btn.classList.toggle("on", on);
  if (toys) toys.classList.toggle("hidden", !on);
}

export function bindCats() {
  const btn = $("cats-best");
  const overlay = $("cats-boom");
  const close = $("cats-close");
  const canvas = $("cats-fireworks");
  if (!btn || !overlay) return;
  let fireworks = null;
  const hide = () => {
    if (fireworks) fireworks.stop();
    fireworks = null;
    overlay.classList.add("hidden");
    overlay.setAttribute("aria-hidden", "true");
  };
  btn.addEventListener("click", () => {
    overlay.classList.remove("hidden");
    overlay.setAttribute("aria-hidden", "false");
    if (canvas) fireworks = startFireworks(canvas);
    playMeow().catch(() => {});
  });
  if (close) close.addEventListener("click", hide);
}

export function runPinkFlash() {
  const el = $("pink-flash");
  const canvas = $("pink-fireworks");
  if (!el) return;
  el.classList.remove("hidden", "to-white");
  el.setAttribute("aria-hidden", "false");
  requestAnimationFrame(() => {
    requestAnimationFrame(() => el.classList.add("to-white"));
  });
  const fw = canvas
    ? startFireworks(canvas, ["#1a4cff", "#3d7dff", "#6ec8ff", "#b8e4ff", "#ffffff", "#7aa8ff"])
    : null;
  setTimeout(() => {
    if (fw) fw.stop();
    el.classList.add("hidden");
    el.classList.remove("to-white");
    el.setAttribute("aria-hidden", "true");
  }, 3200);
}

export function startFireworks(canvas, palette) {
  const ctx = canvas.getContext("2d");
  const colors = palette || ["#fff36a", "#ff4da6", "#ff9ad4", "#7ec8ff", "#ffffff", "#ffd14a"];
  let rockets = [];
  let sparks = [];
  let running = true;
  let nextAt = 0;
  const resize = () => {
    canvas.width = canvas.clientWidth;
    canvas.height = canvas.clientHeight;
  };
  resize();
  const burst = (x, y, color) => {
    const n = 36 + Math.floor(Math.random() * 24);
    for (let i = 0; i < n; i += 1) {
      const a = (Math.PI * 2 * i) / n + Math.random() * 0.2;
      const s = 1.6 + Math.random() * 3.8;
      sparks.push({
        x,
        y,
        vx: Math.cos(a) * s,
        vy: Math.sin(a) * s,
        life: 1,
        decay: 0.012 + Math.random() * 0.018,
        color: Math.random() < 0.35 ? "#fff7c2" : color,
        r: 1.4 + Math.random() * 1.8,
      });
    }
  };
  const launch = () => {
    const w = canvas.width;
    const h = canvas.height;
    rockets.push({
      x: w * (0.12 + Math.random() * 0.76),
      y: h + 8,
      vx: (Math.random() - 0.5) * 1.4,
      vy: -(4.8 + Math.random() * 3.2),
      color: colors[Math.floor(Math.random() * colors.length)],
      fuse: 0.42 + Math.random() * 0.22,
    });
  };
  const tick = () => {
    if (!running) return;
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    const now = performance.now();
    if (now > nextAt) {
      launch();
      if (Math.random() < 0.45) launch();
      nextAt = now + 280 + Math.random() * 420;
    }
    rockets = rockets.filter((rk) => {
      rk.x += rk.vx;
      rk.y += rk.vy;
      rk.vy += 0.045;
      rk.fuse -= 0.016;
      ctx.fillStyle = rk.color;
      ctx.fillRect(rk.x, rk.y, 2, 8);
      if (rk.fuse <= 0 || rk.vy > -0.4) {
        burst(rk.x, rk.y, rk.color);
        return false;
      }
      return rk.y > -20;
    });
    sparks = sparks.filter((sp) => {
      sp.x += sp.vx;
      sp.y += sp.vy;
      sp.vy += 0.04;
      sp.vx *= 0.985;
      sp.life -= sp.decay;
      if (sp.life <= 0) return false;
      ctx.globalAlpha = Math.max(0, sp.life);
      ctx.fillStyle = sp.color;
      ctx.beginPath();
      ctx.arc(sp.x, sp.y, sp.r, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = 1;
      return true;
    });
    requestAnimationFrame(tick);
  };
  window.addEventListener("resize", resize);
  requestAnimationFrame(tick);
  return {
    stop() {
      running = false;
      window.removeEventListener("resize", resize);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
    },
  };
}

export async function playMeow() {
  const ctx = new AudioContext();
  if (ctx.state === "suspended") await ctx.resume();
  const now = ctx.currentTime;
  const dur = 0.55;
  const osc = ctx.createOscillator();
  osc.type = "sawtooth";
  osc.frequency.setValueAtTime(980, now);
  osc.frequency.exponentialRampToValueAtTime(420, now + 0.22);
  osc.frequency.exponentialRampToValueAtTime(620, now + 0.38);
  osc.frequency.exponentialRampToValueAtTime(280, now + dur);
  const filt = ctx.createBiquadFilter();
  filt.type = "bandpass";
  filt.Q.value = 6;
  filt.frequency.setValueAtTime(1400, now);
  filt.frequency.exponentialRampToValueAtTime(700, now + dur);
  const gain = ctx.createGain();
  gain.gain.setValueAtTime(0.0001, now);
  gain.gain.exponentialRampToValueAtTime(0.28, now + 0.04);
  gain.gain.exponentialRampToValueAtTime(0.12, now + 0.28);
  gain.gain.exponentialRampToValueAtTime(0.0001, now + dur);
  osc.connect(filt);
  filt.connect(gain);
  gain.connect(ctx.destination);
  osc.start(now);
  osc.stop(now + dur + 0.02);
  await new Promise((r) => setTimeout(r, dur * 1000));
}

export function bindCreeper() {
  const btn = $("creeper-hiss");
  const overlay = $("creeper-boom");
  if (!btn || !overlay) return;
  let busy = false;
  btn.addEventListener("click", async () => {
    if (busy) return;
    busy = true;
    overlay.classList.remove("hidden", "kaboom");
    overlay.setAttribute("aria-hidden", "false");
    try {
      await playCreeperHissThenBoom();
    } catch {
      await new Promise((r) => setTimeout(r, 1400));
    }
    overlay.classList.add("kaboom");
    await new Promise((r) => setTimeout(r, 380));
    overlay.classList.add("hidden");
    overlay.classList.remove("kaboom");
    overlay.setAttribute("aria-hidden", "true");
    busy = false;
  });
}

export async function playCreeperHissThenBoom() {
  const ctx = new AudioContext();
  if (ctx.state === "suspended") await ctx.resume();
  const now = ctx.currentTime;
  const hissDur = 1.45;

  const hiss = ctx.createBufferSource();
  const n = ctx.sampleRate * hissDur;
  const buf = ctx.createBuffer(1, n, ctx.sampleRate);
  const data = buf.getChannelData(0);
  for (let i = 0; i < n; i += 1) data[i] = (Math.random() * 2 - 1) * 0.55;
  hiss.buffer = buf;
  const filter = ctx.createBiquadFilter();
  filter.type = "bandpass";
  filter.frequency.setValueAtTime(1800, now);
  filter.frequency.exponentialRampToValueAtTime(5200, now + hissDur);
  filter.Q.value = 1.2;
  const hissGain = ctx.createGain();
  hissGain.gain.setValueAtTime(0.0001, now);
  hissGain.gain.exponentialRampToValueAtTime(0.35, now + 0.15);
  hissGain.gain.exponentialRampToValueAtTime(0.7, now + hissDur - 0.08);
  hiss.connect(filter);
  filter.connect(hissGain);
  hissGain.connect(ctx.destination);
  hiss.start(now);
  hiss.stop(now + hissDur);

  const boomAt = now + hissDur;
  const boom = ctx.createBufferSource();
  const bn = Math.floor(ctx.sampleRate * 0.7);
  const bbuf = ctx.createBuffer(1, bn, ctx.sampleRate);
  const bd = bbuf.getChannelData(0);
  for (let i = 0; i < bn; i += 1) {
    const env = Math.pow(1 - i / bn, 2.4);
    bd[i] = (Math.random() * 2 - 1) * env;
  }
  boom.buffer = bbuf;
  const boomFilter = ctx.createBiquadFilter();
  boomFilter.type = "lowpass";
  boomFilter.frequency.setValueAtTime(900, boomAt);
  boomFilter.frequency.exponentialRampToValueAtTime(80, boomAt + 0.45);
  const boomGain = ctx.createGain();
  boomGain.gain.setValueAtTime(0.95, boomAt);
  boomGain.gain.exponentialRampToValueAtTime(0.0001, boomAt + 0.65);
  const thump = ctx.createOscillator();
  thump.type = "sine";
  thump.frequency.setValueAtTime(70, boomAt);
  thump.frequency.exponentialRampToValueAtTime(28, boomAt + 0.4);
  const thumpGain = ctx.createGain();
  thumpGain.gain.setValueAtTime(0.7, boomAt);
  thumpGain.gain.exponentialRampToValueAtTime(0.0001, boomAt + 0.45);
  boom.connect(boomFilter);
  boomFilter.connect(boomGain);
  boomGain.connect(ctx.destination);
  thump.connect(thumpGain);
  thumpGain.connect(ctx.destination);
  boom.start(boomAt);
  boom.stop(boomAt + 0.7);
  thump.start(boomAt);
  thump.stop(boomAt + 0.5);

  await new Promise((r) => setTimeout(r, hissDur * 1000));
}
