/* Waveform peak extraction and canvas/playhead rendering for Browse. */

import { fmtClock } from "../shared/keys.js";

export function peaksFrom(buffer, bars) {
  const left = buffer.getChannelData(0);
  const right = buffer.numberOfChannels > 1 ? buffer.getChannelData(1) : null;
  const out = new Float32Array(bars);
  const step = Math.max(1, Math.floor(left.length / bars));
  const stride = step > 400 ? 4 : 1;
  for (let i = 0; i < bars; i++) {
    let peak = 0;
    const start = i * step;
    const end = Math.min(left.length, start + step);
    for (let j = start; j < end; j += stride) {
      const value = Math.max(Math.abs(left[j]), right ? Math.abs(right[j]) : 0);
      if (value > peak) peak = value;
    }
    out[i] = peak;
  }
  return out;
}

export function createWaveformController(deps) {
  const { $, wave, audio, getPeaks, isLinkedOn, isLinkedAudible, linkedRatio, linkFileSeconds } = deps;
  let waveRaf = 0;

  function drawWave() {
    const ctx = wave.getContext("2d");
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const width = wave.clientWidth || 600;
    const height = wave.clientHeight || 72;
    const bitmapW = Math.floor(width * dpr);
    const bitmapH = Math.floor(height * dpr);
    if (wave.width !== bitmapW || wave.height !== bitmapH) {
      wave.width = bitmapW;
      wave.height = bitmapH;
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const styles = getComputedStyle(document.documentElement);
    ctx.fillStyle = styles.getPropertyValue("--bg-muted").trim() || "#12141a";
    ctx.fillRect(0, 0, width, height);
    ctx.fillStyle = styles.getPropertyValue("--accent").trim() || "#6ee7b7";
    const data = getPeaks();
    if (data && data.length) {
      const barWidth = width / data.length;
      for (let i = 0; i < data.length; i++) {
        const h = Math.max(1, data[i] * (height - 8));
        ctx.globalAlpha = 0.9;
        ctx.fillRect(i * barWidth, (height - h) / 2, Math.max(1, barWidth - 0.5), h);
      }
    }
    ctx.globalAlpha = 1;
  }

  function placePlayhead() {
    const head = $("playhead");
    if (isLinkedOn()) {
      const ratio = linkedRatio(performance.now());
      const seconds = linkFileSeconds();
      if (ratio == null) {
        head.hidden = true;
        return;
      }
      head.hidden = false;
      const x = Math.round(Math.min(1, Math.max(0, ratio)) * (wave.clientWidth || 0));
      head.style.transform = `translate3d(${x}px,0,0)`;
      if (seconds) {
        const label = `${fmtClock(ratio * seconds)} / ${fmtClock(seconds)}`;
        if ($("now-time").textContent !== label) $("now-time").textContent = label;
      }
      return;
    }
    const ratio = audio.duration ? Math.min(1, Math.max(0, audio.currentTime / audio.duration)) : 0;
    const playing = !audio.paused && !audio.ended;
    if (!playing && ratio <= 0) {
      head.hidden = true;
      return;
    }
    head.hidden = false;
    const x = Math.round(ratio * (wave.clientWidth || 0));
    head.style.transform = `translate3d(${x}px,0,0)`;
    if (audio.duration) {
      const label = `${fmtClock(audio.currentTime)} / ${fmtClock(audio.duration)}`;
      if ($("now-time").textContent !== label) $("now-time").textContent = label;
    }
  }

  function waveFrame() {
    placePlayhead();
    const running = isLinkedOn() ? isLinkedAudible() : !audio.paused && !audio.ended;
    if (running) waveRaf = requestAnimationFrame(waveFrame);
    else waveRaf = 0;
  }

  function startWave() {
    if (waveRaf) return;
    waveRaf = requestAnimationFrame(waveFrame);
  }

  function stopWave() {
    if (waveRaf) cancelAnimationFrame(waveRaf);
    waveRaf = 0;
    placePlayhead();
  }

  return { drawWave, placePlayhead, startWave, stopWave };
}
