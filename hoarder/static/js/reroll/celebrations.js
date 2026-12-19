/* Kid-time celebration dialogs & synthesized sound effects for Reroll. */

const MONKEY_COLORS = {
  1: "purple",
  2: "red",
  3: "green",
  4: "yellow",
  5: "blue",
  6: "purple",
  7: "red",
  8: "green",
  9: "yellow",
  10: "blue",
};

const MONKEY_SLOTS = [
  { x: -150, y: 8 },
  { x: -110, y: -12 },
  { x: -55, y: -22 },
  { x: 0, y: -28 },
  { x: 55, y: -22 },
  { x: 110, y: -12 },
  { x: 150, y: 8 },
  { x: -130, y: 28 },
  { x: 130, y: 28 },
  { x: 0, y: 12 },
];

function playMeow() {
  try {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const ctx = playMeow._ctx || (playMeow._ctx = new AC());
    if (ctx.state === "suspended") ctx.resume();
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    const filter = ctx.createBiquadFilter();
    osc.type = "sawtooth";
    osc.frequency.setValueAtTime(420, now);
    osc.frequency.linearRampToValueAtTime(780, now + 0.12);
    osc.frequency.exponentialRampToValueAtTime(320, now + 0.38);
    filter.type = "bandpass";
    filter.frequency.setValueAtTime(900, now);
    filter.Q.value = 4;
    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.exponentialRampToValueAtTime(0.18, now + 0.04);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.42);
    osc.connect(filter);
    filter.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.45);
  } catch {
    /* ignore audio errors */
  }
}

function playMonkeyOohAhh() {
  try {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const ctx = playMonkeyOohAhh._ctx || (playMonkeyOohAhh._ctx = new AC());
    if (ctx.state === "suspended") ctx.resume();
    const now = ctx.currentTime;

    const phrases = [
      { t: 0.0, f0: 900, f1: 2200, f2: 1100, dur: 0.12, type: "sawtooth", peak: 0.16 },
      { t: 0.11, f0: 1100, f1: 2800, f2: 900, dur: 0.14, type: "sawtooth", peak: 0.18 },
      { t: 0.28, f0: 700, f1: 1900, f2: 600, dur: 0.18, type: "square", peak: 0.1 },
      { t: 0.48, f0: 1200, f1: 3200, f2: 800, dur: 0.2, type: "sawtooth", peak: 0.15 },
      { t: 0.72, f0: 800, f1: 2400, f2: 500, dur: 0.22, type: "sawtooth", peak: 0.14 },
    ];

    for (const p of phrases) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      const filter = ctx.createBiquadFilter();
      const shaper = ctx.createWaveShaper();
      const curve = new Float32Array(256);
      for (let i = 0; i < 256; i++) {
        const x = i / 128 - 1;
        curve[i] = Math.tanh(x * 2.4);
      }
      shaper.curve = curve;

      osc.type = p.type;
      const t0 = now + p.t;
      osc.frequency.setValueAtTime(p.f0, t0);
      osc.frequency.linearRampToValueAtTime(p.f1, t0 + p.dur * 0.25);
      osc.frequency.exponentialRampToValueAtTime(Math.max(120, p.f2), t0 + p.dur);

      const lfo = ctx.createOscillator();
      const lfoGain = ctx.createGain();
      lfo.type = "sine";
      lfo.frequency.setValueAtTime(28, t0);
      lfoGain.gain.setValueAtTime(80, t0);
      lfo.connect(lfoGain);
      lfoGain.connect(osc.frequency);
      lfo.start(t0);
      lfo.stop(t0 + p.dur + 0.02);

      filter.type = "bandpass";
      filter.frequency.setValueAtTime(p.f1 * 0.85, t0);
      filter.frequency.linearRampToValueAtTime(p.f1 * 1.2, t0 + p.dur * 0.4);
      filter.Q.value = 6;
      gain.gain.setValueAtTime(0.0001, t0);
      gain.gain.exponentialRampToValueAtTime(p.peak, t0 + 0.012);
      gain.gain.exponentialRampToValueAtTime(0.0001, t0 + p.dur);

      osc.connect(filter);
      filter.connect(shaper);
      shaper.connect(gain);
      gain.connect(ctx.destination);
      osc.start(t0);
      osc.stop(t0 + p.dur + 0.02);
    }

    const nLen = Math.floor(ctx.sampleRate * 0.35);
    const buf = ctx.createBuffer(1, nLen, ctx.sampleRate);
    const data = buf.getChannelData(0);
    for (let i = 0; i < nLen; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / nLen);
    const noise = ctx.createBufferSource();
    noise.buffer = buf;
    const nFilter = ctx.createBiquadFilter();
    nFilter.type = "highpass";
    nFilter.frequency.value = 1800;
    const nGain = ctx.createGain();
    nGain.gain.setValueAtTime(0.0001, now);
    nGain.gain.exponentialRampToValueAtTime(0.08, now + 0.02);
    nGain.gain.exponentialRampToValueAtTime(0.0001, now + 0.35);
    noise.connect(nFilter);
    nFilter.connect(nGain);
    nGain.connect(ctx.destination);
    noise.start(now);
    noise.stop(now + 0.36);
  } catch {
    /* ignore audio errors */
  }
}

export function bindRerollCelebrations($) {
  function openSierraPopup() {
    const dlg = $("#sierra-dialog");
    const stage = $("#sierra-fireworks");
    if (!dlg) return;
    if (stage) {
      stage.innerHTML = "";
      const colors = ["#ff4d9a", "#ff8fab", "#e879f9", "#fbbf24", "#67e8f9", "#f472b6", "#fff"];
      for (let i = 0; i < 14; i++) {
        const el = document.createElement("span");
        el.className = "sierra-fw";
        el.style.left = `${8 + Math.random() * 84}%`;
        el.style.top = `${10 + Math.random() * 70}%`;
        el.style.color = colors[i % colors.length];
        el.style.animationDelay = `${(i * 0.12).toFixed(2)}s`;
        stage.appendChild(el);
      }
    }
    if (typeof dlg.showModal === "function") dlg.showModal();
    else dlg.setAttribute("open", "");
  }
  $("#btn-sierra")?.addEventListener("click", () => openSierraPopup());
  $("#sierra-close")?.addEventListener("click", () => $("#sierra-dialog")?.close());
  $("#sierra-dialog")?.addEventListener("click", (ev) => {
    if (ev.target === $("#sierra-dialog")) $("#sierra-dialog")?.close();
  });

  function openCatsPopup() {
    const dlg = $("#cats-dialog");
    if (!dlg) return;
    dlg.querySelectorAll(".cat-face").forEach((face, i) => {
      face.style.animation = "none";
      void face.offsetWidth;
      face.style.animation = "";
      face.style.animationDelay = i ? "0.08s" : "0s";
    });
    playMeow();
    if (typeof dlg.showModal === "function") dlg.showModal();
    else dlg.setAttribute("open", "");
  }
  $("#btn-cats")?.addEventListener("click", () => openCatsPopup());
  $("#cats-close")?.addEventListener("click", () => {
    playMeow();
    $("#cats-dialog")?.close();
  });
  $("#cats-dialog")?.addEventListener("click", (ev) => {
    if (ev.target === $("#cats-dialog")) $("#cats-dialog")?.close();
  });

  function openUnicornPopup() {
    const dlg = $("#unicorn-dialog");
    if (!dlg) return;
    const fig = dlg.querySelector(".uni-figure");
    if (fig) {
      fig.style.animation = "none";
      void fig.offsetWidth;
      fig.style.animation = "";
    }
    if (typeof dlg.showModal === "function") dlg.showModal();
    else dlg.setAttribute("open", "");
  }
  $("#btn-unicorn")?.addEventListener("click", () => openUnicornPopup());
  $("#unicorn-close")?.addEventListener("click", () => $("#unicorn-dialog")?.close());
  $("#unicorn-dialog")?.addEventListener("click", (ev) => {
    if (ev.target === $("#unicorn-dialog")) $("#unicorn-dialog")?.close();
  });

  function buildMonkeys() {
    const swarm = $("#monkey-swarm");
    if (!swarm) return;
    swarm.innerHTML = "";
    for (let n = 1; n <= 10; n++) {
      const slot = MONKEY_SLOTS[n - 1];
      const color = MONKEY_COLORS[n];
      const el = document.createElement("div");
      el.className = `monkey monkey-${color}`;
      el.style.setProperty("--mx", `${slot.x}px`);
      el.style.setProperty("--my", `${slot.y}px`);
      el.style.animationDelay = `${(n - 1) * 0.07}s`;
      el.innerHTML = `
        <div class="monkey-ear l"></div>
        <div class="monkey-ear r"></div>
        <div class="monkey-arm l"></div>
        <div class="monkey-arm r"></div>
        <div class="monkey-body"></div>
        <div class="monkey-head">
          <div class="monkey-face"></div>
          <div class="monkey-eye l"></div>
          <div class="monkey-eye r"></div>
        </div>
        <div class="monkey-leg l"></div>
        <div class="monkey-leg r"></div>
        <span class="monkey-num c-${color}">${n}</span>
      `;
      swarm.appendChild(el);
    }
  }

  function openMonkeysPopup() {
    const dlg = $("#monkeys-dialog");
    if (!dlg) return;
    buildMonkeys();
    playMonkeyOohAhh();
    if (typeof dlg.showModal === "function") dlg.showModal();
    else dlg.setAttribute("open", "");
    requestAnimationFrame(() => {
      $("#monkey-swarm")?.querySelectorAll(".monkey").forEach((m) => {
        m.classList.remove("pop");
        void m.offsetWidth;
        m.classList.add("pop");
      });
    });
  }
  $("#btn-monkeys")?.addEventListener("click", () => openMonkeysPopup());
  $("#monkeys-close")?.addEventListener("click", () => $("#monkeys-dialog")?.close());
  $("#monkeys-dialog")?.addEventListener("click", (ev) => {
    if (ev.target === $("#monkeys-dialog")) $("#monkeys-dialog")?.close();
  });
}
