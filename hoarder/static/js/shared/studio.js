/* Shared studio UI utilities across Browse, Resample, and Reroll. */

export const VALID_THEMES = [
  "dark",
  "techno",
  "lofi",
  "amber",
  "light",
  "neon",
  "rainbow",
];

export const THEME_KEY = "hoarder-theme";
export const FONT_SCALE_KEY = "hoarder-font-scale";

export function isMacPlatform() {
  return /Mac|iPhone|iPad|iPod/i.test(navigator.platform || navigator.userAgent || "");
}

export function normalizeTheme(id, fallback = "dark") {
  return VALID_THEMES.includes(id) ? id : fallback;
}

export function applyTheme(id, { persist = true } = {}) {
  const next = normalizeTheme(id);
  document.documentElement.dataset.theme = next;
  if (persist) {
    try {
      localStorage.setItem(THEME_KEY, next);
    } catch (_) {}
  }
  return next;
}

export function currentFontScale(fallbackKeys = []) {
  try {
    let raw = localStorage.getItem(FONT_SCALE_KEY);
    if (!raw) {
      for (const key of fallbackKeys) {
        raw = localStorage.getItem(key);
        if (raw) break;
      }
    }
    const n = Number(raw);
    if (Number.isFinite(n) && n >= 0.8 && n <= 1.6) {
      return Math.round(n * 10) / 10;
    }
  } catch (_) {}
  return 1;
}

export function applyFontScale(scale, { persist = true, extraKeys = [] } = {}) {
  const next = Math.round(Math.min(1.6, Math.max(0.8, Number(scale) || 1)) * 10) / 10;
  document.documentElement.style.setProperty("--font-scale", String(next));
  if (persist) {
    try {
      localStorage.setItem(FONT_SCALE_KEY, String(next));
      for (const key of extraKeys) {
        localStorage.setItem(key, String(next));
      }
    } catch (_) {}
  }
  return next;
}

export function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[ch]));
}

export function escapeAttr(value) {
  return escapeHtml(value).replace(/`/g, "&#96;");
}

export function isTextEntryTarget(el) {
  if (!el || !el.tagName) return false;
  const tag = el.tagName.toUpperCase();
  if (tag === "TEXTAREA" || tag === "SELECT") return true;
  if (tag === "INPUT") {
    const type = String(el.type || "text").toLowerCase();
    return !["checkbox", "radio", "button", "submit", "range", "color"].includes(type);
  }
  return Boolean(el.isContentEditable);
}

export async function fetchJson(url, options = {}) {
  const res = await fetch(url, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = data?.detail || data?.error || `${res.status} ${res.statusText}`;
    const err = new Error(msg);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}
