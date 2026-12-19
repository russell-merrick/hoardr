/* Shared musical key, MIME, and formatting helpers across Hoardr views. */

export const MIME = {
  ".wav": "audio/wav",
  ".aif": "audio/aiff",
  ".aiff": "audio/aiff",
  ".flac": "audio/flac",
  ".mp3": "audio/mpeg",
  ".ogg": "audio/ogg",
  ".opus": "audio/ogg",
};

export const ROOTS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
export const FLAT = { Db: "C#", Eb: "D#", Gb: "F#", Ab: "G#", Bb: "A#" };

export function mimeFor(ext) {
  return MIME[ext] || "application/octet-stream";
}

export function rootName(key) {
  const match = /^([A-G])([#b])?/.exec(key || "");
  if (!match) return "";
  if (match[2] === "b") return FLAT[match[1] + "b"] || "";
  return match[1] + (match[2] || "");
}

export function isMinor(key) {
  return /m$/.test(key || "");
}

export function semitonesBetween(from, to) {
  if (!from || !to) return 0;
  let a = ROOTS.indexOf(rootName(from));
  let b = ROOTS.indexOf(rootName(to));
  if (a < 0 || b < 0) return 0;
  if (isMinor(from)) a = (a + 3) % 12;
  if (isMinor(to)) b = (b + 3) % 12;
  let diff = (b - a + 12) % 12;
  if (diff > 6) diff -= 12;
  return diff;
}

export function fillKeys(select) {
  for (const [suffix, title] of [["", "Major"], ["m", "Minor"]]) {
    const group = document.createElement("optgroup");
    group.label = title;
    for (const root of ROOTS) {
      const option = document.createElement("option");
      option.value = root + suffix;
      option.textContent = root + suffix;
      group.append(option);
    }
    select.append(group);
  }
}

export function safeName(name) {
  return String(name || "").replace(/[<>:"/\\|?*]/g, "_");
}

export function fmtDur(seconds) {
  if (seconds == null) return "—";
  if (seconds < 10) return `${seconds.toFixed(1)}s`;
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return m ? `${m}:${String(s).padStart(2, "0")}` : `${Math.round(seconds)}s`;
}

export function fmtClock(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return "0:00";
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

export function pitchRatioFromSemitones(semis) {
  return Math.pow(2, (Number(semis) || 0) / 12);
}
