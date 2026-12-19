/* Pure MIDI, progression, macro, and formatting utilities for Reroll. */

export function max01(v) {
  const n = Number(v);
  return Number.isFinite(n) ? Math.max(0, Math.min(1, n)) : 0;
}

export function copyMacros(src) {
  if (!Array.isArray(src) || !src.length) return null;
  return src.slice(0, 8).map(max01);
}

export function cloneMacros(macros) {
  if (!Array.isArray(macros)) return null;
  return macros.slice(0, 8).map(max01);
}

export function cloneMidiCell(c) {
  if (!c) return null;
  const out = { ...c };
  if (Array.isArray(c.voices)) {
    out.voices = c.voices.map((v) => ({ ...v }));
  }
  return out;
}

export function midiShapeFrom(midi) {
  const clamp = (v) => {
    const n = Number(v);
    return Number.isFinite(n) ? Math.max(0, Math.min(1, n)) : 0.5;
  };
  return {
    density: clamp(midi?.density),
    variance: clamp(midi?.variance),
    length: clamp(midi?.length),
  };
}

export function cloneMidi(midi) {
  if (!midi || typeof midi !== "object") return null;
  return {
    patternId: midi.patternId || "custom",
    octave: midi.octave ?? 3,
    key: midi.key || null,
    bars: midi.bars === 4 || (Array.isArray(midi.grid) && midi.grid.length === 64) ? 4 : 1,
    source: midi.source || "pattern",
    locked: Boolean(midi.locked),
    ...midiShapeFrom(midi),
    grid: Array.isArray(midi.grid)
      ? midi.grid.map((c) => {
          if (!c || typeof c !== "object") return null;
          const cell = {
            degree: c.degree,
            length: c.length,
            vel: c.vel,
          };
          if (c.alter) cell.alter = c.alter;
          if (c.oct != null) cell.oct = c.oct;
          if (Array.isArray(c.voices) && c.voices.length) {
            cell.voices = c.voices.map((v) => ({ ...v }));
          }
          return cell;
        })
      : null,
  };
}

export function cloneProgression(prog) {
  if (!prog || typeof prog !== "object") return null;
  return {
    version: prog.version ?? 1,
    bars: prog.bars ?? 4,
    key: prog.key || null,
    recipe_id: prog.recipe_id || null,
    label: prog.label || "",
    locked: Boolean(prog.locked),
    style_used: prog.style_used || "",
    diced_at: prog.diced_at || null,
    chords: Array.isArray(prog.chords)
      ? prog.chords.map((c) => {
          if (!c || typeof c !== "object") return null;
          return {
            bar: c.bar,
            roman: c.roman,
            root_degree: c.root_degree,
            quality: c.quality,
            root_pc: c.root_pc,
            pcs: Array.isArray(c.pcs) ? c.pcs.slice() : [],
            intervals: Array.isArray(c.intervals) ? c.intervals.slice() : [],
            alters: c.alters && typeof c.alters === "object" ? { ...c.alters } : {},
            enabled: c.enabled !== false,
          };
        })
      : [],
  };
}

export function isGenericMacroLabel(name) {
  return !name || /^macro\s*\d+$/i.test(String(name).trim());
}

export function tryParseMacrosFromError(err) {
  const msg = String(err?.message || err || "");
  const brace = msg.indexOf("{");
  if (brace < 0) return null;
  try {
    const obj = JSON.parse(msg.slice(brace));
    if (obj && obj.ok && (Array.isArray(obj.macros) || Array.isArray(obj.all_macros))) {
      return obj;
    }
  } catch {
    /* ignore */
  }
  return null;
}

export function lengthLabel(len) {
  const n = Number(len) || 1;
  const known = window.MidiEngine?.NOTE_LENGTHS?.find((x) => x.value === n);
  return known ? known.label : `${n}/16`;
}

export function formatSavedAt(iso) {
  if (!iso) return "";
  try {
    const d = new Date(iso);
    return d.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}
