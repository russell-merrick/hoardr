/* Resample options persistence, theme application, and font scaling. */

import {
  applyFontScale as applyStudioFontScale,
  applyTheme as applyStudioTheme,
  currentFontScale as studioFontScale,
} from "../shared/studio.js";

const $ = (id) => document.getElementById(id);

export const PREFS_KEY = "resample-options";
export const FONT_MIN = 0.8;
export const FONT_MAX = 1.6;

export function loadPrefs() {
  try {
    const raw = JSON.parse(localStorage.getItem(PREFS_KEY) || "{}");
    const { autoInspire, ...rest } = raw;
    return {
      theme: "dark",
      bpm: 128,
      loopBars: 1,
      autoResample: false,
      funMode: false,
      triplets: false,
      ...rest,
      autoResample: Boolean(raw.autoResample ?? autoInspire),
    };
  } catch {
    return { theme: "dark", bpm: 128, loopBars: 1, autoResample: false, funMode: false, triplets: false };
  }
}

export function savePrefs(partial) {
  const next = { ...loadPrefs(), ...partial };
  localStorage.setItem(PREFS_KEY, JSON.stringify(next));
  return next;
}

export function applyTheme(theme) {
  applyStudioTheme(theme || "dark", { persist: false });
  if (window.ResampleLive && typeof window.ResampleLive.status === "function") {
    try {
      const st = window.ResampleLive.status();
      if (window.drawWaveform) window.drawWaveform(st);
      if (window.drawStarChart) window.drawStarChart(st);
      if (window.drawHelm) window.drawHelm(st);
      if (window.drawSeqGrid) window.drawSeqGrid(st);
    } catch {}
  }
}

export function currentFontScale() {
  return studioFontScale(["resample-font-scale"]);
}

export function applyFontScale(scale) {
  const next = applyStudioFontScale(scale, { persist: true, extraKeys: ["resample-font-scale"] });
  const label = $("font-size-label");
  if (label) label.textContent = `${Math.round(next * 100)}%`;
  const down = $("font-down");
  const up = $("font-up");
  if (down) down.disabled = next <= FONT_MIN;
  if (up) up.disabled = next >= FONT_MAX;
  return next;
}
