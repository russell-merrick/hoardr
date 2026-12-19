/* Reroll instrument definitions, constants, and pure type helpers. */

import { VALID_THEMES } from "../shared/studio.js";

export const THEME_IDS = VALID_THEMES;

export const INSTRUMENT_DEFS = [
  { id: "kick", label: "Kick", type: "kick", defaultOn: true, tip: "Kick samples" },
  { id: "hats", label: "Hats", type: "hats", defaultOn: false, tip: "Hi-hat samples" },
  { id: "clap", label: "Clap", type: "clap", defaultOn: false, tip: "Clap / snare samples" },
  {
    id: "lead_audio",
    label: "Lead (audio)",
    type: "lead_audio",
    defaultOn: false,
    tip: "Lead / synth audio samples (not Serum)",
  },
  {
    id: "bass",
    label: "Bass (Serum)",
    type: "bass",
    defaultOn: true,
    tip: "Serum bass presets + MIDI",
  },
  {
    id: "lead",
    label: "Lead (Serum)",
    type: "lead",
    defaultOn: false,
    tip: "Serum lead presets + MIDI",
  },
  {
    id: "bass_audio",
    label: "Bass (audio)",
    type: "bass_audio",
    defaultOn: false,
    tip: "Bass / sub audio samples (not Serum)",
  },
  { id: "brass", label: "Brass", type: "brass", defaultOn: false, tip: "Serum brass" },
  { id: "chorus", label: "Chorus", type: "chorus", defaultOn: false, tip: "Serum chords / chorus-like" },
  { id: "pads", label: "Pads", type: "pad", defaultOn: false, tip: "Serum pads" },
  { id: "vocals", label: "Vocals", type: "vocal", defaultOn: false, tip: "Vocal samples" },
  { id: "guitar", label: "Guitar", type: "guitar", defaultOn: false, tip: "Serum guitar" },
  { id: "keys", label: "Keys", type: "keys", defaultOn: false, tip: "Serum keys / piano" },
  { id: "strings", label: "Strings", type: "strings", defaultOn: false, tip: "Serum strings / pads" },
];

export const SAMPLE_TYPES = new Set([
  "kick",
  "clap",
  "hats",
  "perc",
  "fx",
  "snare",
  "vocal",
  "loop",
  "lead_audio",
  "bass_audio",
]);

export const ALL_ROLES = ["kick", "clap", "hats", "bass", "lead_audio", "bass_audio"];

export function defaultInstrumentsMap() {
  const out = {};
  for (const d of INSTRUMENT_DEFS) out[d.id] = Boolean(d.defaultOn);
  return out;
}

export function isSerumType(type) {
  return !SAMPLE_TYPES.has(type);
}

export function isSerumPresetPath(path) {
  return /\.(fxp|serumpreset|vstpreset)$/i.test(String(path || ""));
}
