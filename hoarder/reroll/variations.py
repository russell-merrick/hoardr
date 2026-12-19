"""Genre groove templates and crate-locked variation generator for Reroll.

Focuses Reroll on taking the exact sounds in a Bundle/Crate and spinning rapid
4-bar rhythmic, bassline, and layer-arrangement variations without swapping out
the user's chosen samples or Serum presets.
"""

from __future__ import annotations

import random
from typing import Any

from hoarder.reroll.harmony import (
    harmony_role,
    pick_recipe,
    realize,
)
from hoarder.reroll.midi_util import parse_key
from hoarder.reroll.timing import STEPS_PER_BAR

# ── Genre groove templates ───────────────────────────────────────────────────

GROOVE_TEMPLATES: list[dict[str, Any]] = [
    {
        "id": "techno",
        "name": "Techno",
        "style": "Techno",
        "bpm": 138,
        "bars": 4,
        "lead_mode": "simple",
        "description": "4-on-the-floor kick, driving offbeat/rolling bass, hypnotic perc, sparse or muted lead.",
        "bass_feels": ["offbeat", "rumble_16", "driving_8", "syncopated_tech"],
        "drum_patterns": {
            "kick": [
                [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0],
                [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1],
            ],
            "hats": [
                [0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0],
                [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0],
                [0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 1],
                [1, 0, 1, 1, 0, 0, 1, 0, 1, 0, 1, 1, 0, 0, 1, 0],
            ],
            "clap": [
                [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
                [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1],
            ],
            "perc": [
                [0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0],
                [0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0, 1],
                [0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1],
            ],
        },
    },
    {
        "id": "psytrance",
        "name": "Psytrance",
        "style": "Peak-time techno",
        "bpm": 144,
        "bars": 4,
        "lead_mode": "simple",
        "description": "Tight rolling 16th K-B-B-B basslines, crisp offbeat hats, minimal hypnotic stabs.",
        "bass_feels": ["psy_rolling", "psy_gallop", "psy_triplet_feel", "offbeat"],
        "drum_patterns": {
            "kick": [
                [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0],
            ],
            "hats": [
                [0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0],
                [0, 0, 1, 0, 0, 1, 1, 0, 0, 0, 1, 0, 0, 1, 1, 0],
                [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0],
                [0, 1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1],
            ],
            "clap": [
                [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
            ],
            "perc": [
                [0, 0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 1, 0, 1, 0, 1],
                [0, 1, 0, 1, 0, 0, 1, 0, 0, 1, 0, 1, 0, 0, 1, 0],
                [0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0],
            ],
        },
    },
    {
        "id": "house",
        "name": "House",
        "style": "House",
        "bpm": 126,
        "bars": 4,
        "lead_mode": "simple",
        "description": "Warm 4/4 pocket, syncopated bass grooves, crisp 2 & 4 claps, offbeat hats.",
        "bass_feels": ["house_sync", "offbeat", "driving_8"],
        "drum_patterns": {
            "kick": [
                [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0],
            ],
            "hats": [
                [0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0],
                [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 1],
                [0, 0, 1, 0, 0, 0, 1, 1, 0, 0, 1, 0, 0, 0, 1, 0],
            ],
            "clap": [
                [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
                [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 0],
            ],
            "perc": [
                [0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0],
                [0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0],
            ],
        },
    },
    {
        "id": "dnb",
        "name": "DnB / Jungle",
        "style": "No preference",
        "bpm": 172,
        "bars": 4,
        "lead_mode": "simple",
        "description": "Two-step kick/snare breakbeat, deep sub-pulse & syncopated rollers.",
        "bass_feels": ["sub_pulse", "house_sync", "syncopated_tech"],
        "drum_patterns": {
            "kick": [
                [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0],
                [1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0],
                [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1],
            ],
            "clap": [
                [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
                [0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0],
            ],
            "hats": [
                [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0],
                [1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 0, 1, 1, 0, 1, 0],
            ],
            "perc": [
                [0, 0, 1, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0],
                [0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 1, 0, 0],
            ],
        },
    },
    {
        "id": "minimal",
        "name": "Minimal / Deep",
        "style": "Melodic techno",
        "bpm": 128,
        "bars": 4,
        "lead_mode": "none",
        "description": "Stripped-back kick, sub-pulse bass, tight micro-percussion, lots of space.",
        "bass_feels": ["sub_pulse", "offbeat", "syncopated_tech"],
        "drum_patterns": {
            "kick": [
                [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0],
            ],
            "hats": [
                [0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0],
                [0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 1],
            ],
            "clap": [
                [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
                [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
            ],
            "perc": [
                [0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0],
                [0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0],
            ],
        },
    },
    {
        "id": "trance",
        "name": "Trance",
        "style": "Trance",
        "bpm": 138,
        "bars": 4,
        "lead_mode": "simple",
        "description": "Rolling offbeat/16th basslines, energetic hats, simple uplifting hook.",
        "bass_feels": ["psy_rolling", "offbeat", "driving_8"],
        "drum_patterns": {
            "kick": [
                [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0],
            ],
            "hats": [
                [0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0],
                [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 1],
            ],
            "clap": [
                [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
            ],
            "perc": [
                [0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0],
            ],
        },
    },
]

TEMPLATES_BY_ID: dict[str, dict[str, Any]] = {t["id"]: t for t in GROOVE_TEMPLATES}


def list_templates() -> list[dict[str, Any]]:
    return [
        {
            "id": t["id"],
            "name": t["name"],
            "style": t["style"],
            "bpm": t["bpm"],
            "bars": t["bars"],
            "lead_mode": t["lead_mode"],
            "description": t["description"],
        }
        for t in GROOVE_TEMPLATES
    ]


def get_template(template_id: str | None) -> dict[str, Any]:
    tid = str(template_id or "techno").strip().lower()
    return TEMPLATES_BY_ID.get(tid, TEMPLATES_BY_ID["techno"])


# ── Musical bass & sparse lead pattern builders ──────────────────────────────

def _parse_tonic_midi(key: str, octave: int = 2) -> int:
    tonic_pc, _ = parse_key(key or "F minor")
    # MIDI octave 2 => C2=36, F2=41, F#2=42
    midi = 12 * (octave + 1) + tonic_pc
    while midi < 33:
        midi += 12
    while midi > 48:
        midi -= 12
    return midi


def _scale_intervals(key: str) -> tuple[int, ...]:
    if "major" in (key or "").lower():
        return (0, 2, 4, 5, 7, 9, 11)
    # Natural minor / Phrygian-friendly minor for techno & psy
    return (0, 2, 3, 5, 7, 8, 10)


def _bar_roots(progression: dict[str, Any] | None, key: str, bars: int) -> list[int]:
    base = _parse_tonic_midi(key, octave=2)
    chords = list((progression or {}).get("chords") or [])
    if not chords:
        return [base] * bars
    out: list[int] = []
    for b in range(bars):
        ch = chords[b % len(chords)]
        pc = ch.get("root_pc")
        if pc is None:
            out.append(base)
            continue
        midi = 36 + int(pc)
        while midi < 33:
            midi += 12
        while midi > 47:
            midi -= 12
        out.append(midi)
    return out


# Bass rhythm definitions: list of (step_in_bar, length_steps, velocity, interval_tag)
# interval_tag: "root", "oct", "fifth", "flat2", "minor3", "flat7"
_BASS_FEEL_PATTERNS: dict[str, list[list[tuple[int, int, int, str]]]] = {
    "psy_rolling": [
        # Classic K-B-B-B rolling 16th psytrance
        [(1, 1, 96, "root"), (2, 1, 108, "root"), (3, 1, 114, "root"),
         (5, 1, 96, "root"), (6, 1, 108, "root"), (7, 1, 114, "root"),
         (9, 1, 96, "root"), (10, 1, 108, "root"), (11, 1, 114, "root"),
         (13, 1, 96, "root"), (14, 1, 108, "oct"), (15, 1, 116, "root")],
        # Rolling with octave pops on last beat
        [(1, 1, 94, "root"), (2, 1, 110, "root"), (3, 1, 104, "root"),
         (5, 1, 94, "root"), (6, 1, 110, "root"), (7, 1, 104, "oct"),
         (9, 1, 94, "root"), (10, 1, 110, "root"), (11, 1, 104, "root"),
         (13, 1, 94, "root"), (14, 1, 112, "fifth"), (15, 1, 106, "root")],
    ],
    "psy_gallop": [
        # K - B B gallop
        [(2, 1, 108, "root"), (3, 1, 116, "root"),
         (6, 1, 108, "root"), (7, 1, 116, "root"),
         (10, 1, 108, "root"), (11, 1, 116, "root"),
         (14, 1, 110, "oct"), (15, 1, 116, "root")],
        # Gallop with Phrygian b2 tension on bar end
        [(2, 1, 108, "root"), (3, 1, 115, "root"),
         (6, 1, 108, "root"), (7, 1, 115, "root"),
         (10, 1, 108, "root"), (11, 1, 115, "root"),
         (14, 1, 112, "flat2"), (15, 1, 106, "root")],
    ],
    "psy_triplet_feel": [
        # Syncopated 3-3-3-3-4 polymetric psy groove
        [(1, 1, 105, "root"), (3, 1, 114, "root"), (4, 1, 96, "root"),
         (6, 1, 112, "oct"), (7, 1, 102, "root"),
         (9, 1, 108, "root"), (10, 1, 114, "root"),
         (12, 1, 98, "root"), (14, 1, 112, "fifth"), (15, 1, 106, "root")],
    ],
    "offbeat": [
        # Classic driving offbeat techno/trance bass
        [(2, 2, 114, "root"), (6, 2, 114, "root"), (10, 2, 114, "root"), (14, 2, 116, "root")],
        [(2, 2, 114, "root"), (6, 2, 114, "root"), (10, 2, 114, "root"), (14, 1, 116, "oct"), (15, 1, 104, "root")],
    ],
    "rumble_16": [
        # Dense low techno pulse ducking the kick
        [(1, 1, 88, "root"), (2, 1, 108, "root"), (3, 1, 98, "root"),
         (5, 1, 88, "root"), (6, 1, 108, "root"), (7, 1, 98, "root"),
         (9, 1, 88, "root"), (10, 1, 108, "root"), (11, 1, 98, "root"),
         (13, 1, 88, "root"), (14, 1, 108, "root"), (15, 1, 104, "flat2")],
    ],
    "driving_8": [
        [(0, 2, 106, "root"), (2, 2, 114, "root"), (4, 2, 104, "root"), (6, 2, 114, "oct"),
         (8, 2, 106, "root"), (10, 2, 114, "root"), (12, 2, 104, "root"), (14, 2, 114, "fifth")],
    ],
    "syncopated_tech": [
        # Hypnotic Berlin/warehouse syncopation
        [(0, 2, 108, "root"), (3, 2, 114, "root"), (6, 2, 110, "root"), (10, 2, 112, "oct"), (14, 2, 108, "flat7")],
        [(2, 2, 112, "root"), (5, 1, 100, "root"), (7, 2, 114, "root"), (10, 2, 108, "fifth"), (14, 2, 112, "root")],
    ],
    "house_sync": [
        [(0, 2, 112, "root"), (3, 2, 108, "root"), (6, 2, 114, "minor3"), (10, 2, 110, "fifth"), (14, 2, 106, "flat7")],
        [(0, 3, 114, "root"), (6, 2, 110, "root"), (10, 2, 114, "oct"), (13, 2, 106, "fifth")],
    ],
    "sub_pulse": [
        [(0, 4, 112, "root"), (6, 2, 102, "root"), (10, 4, 110, "root")],
        [(0, 6, 114, "root"), (10, 4, 110, "fifth"), (14, 2, 102, "flat7")],
    ],
}

_INTERVAL_OFFSETS = {
    "root": 0,
    "flat2": 1,
    "minor3": 3,
    "fifth": 7,
    "flat7": 10,
    "oct": 12,
}


def _build_bass_midi(
    *,
    feel: str,
    progression: dict[str, Any] | None,
    key: str,
    bars: int,
    rng: random.Random,
    octave_shift: int = 0,
) -> dict[str, Any]:
    pool = _BASS_FEEL_PATTERNS.get(feel, _BASS_FEEL_PATTERNS["offbeat"])
    base_pat = rng.choice(pool)
    roots = _bar_roots(progression, key, bars)
    total_steps = max(16, bars * STEPS_PER_BAR)
    grid: list[dict[str, Any] | None] = [None] * total_steps

    # Keep techno/psy mostly locked to bar 1 root on 60% of variations for hypnotic drive
    hypnotic_root_lock = feel in {"psy_rolling", "psy_gallop", "psy_triplet_feel", "rumble_16"} and rng.random() < 0.65

    for b in range(bars):
        root = roots[0] if hypnotic_root_lock else roots[b]
        # Optional turnaround lift on bar 4
        if hypnotic_root_lock and b == bars - 1 and rng.random() < 0.5:
            turn_offset = rng.choice([1, 3, 5, 7])  # b2, b3, 4th, or 5th
        else:
            turn_offset = 0

        for step_in_bar, length, vel, tag in base_pat:
            idx = b * STEPS_PER_BAR + step_in_bar
            if idx >= total_steps:
                continue
            off = _INTERVAL_OFFSETS.get(tag, 0)
            if turn_offset and step_in_bar >= 8:
                off = turn_offset
            pitch = root + off + (12 * octave_shift)
            while pitch < 31:
                pitch += 12
            while pitch > 55:
                pitch -= 12
            jitter = rng.randint(-5, 5)
            grid[idx] = {
                "notes": [int(pitch)],
                "vel": max(64, min(124, vel + jitter)),
                "length": length,
            }

    return {
        "pattern": f"tpl_{feel}",
        "bars": bars,
        "octave": 2 + octave_shift,
        "grid": grid,
    }


def _build_simple_lead_midi(
    *,
    progression: dict[str, Any] | None,
    key: str,
    bars: int,
    rng: random.Random,
) -> dict[str, Any]:
    """Minimal, hypnotic 1-3 note techno/psy stab or pulse — never busy."""
    roots = _bar_roots(progression, key, bars)
    scale = _scale_intervals(key)
    total_steps = max(16, bars * STEPS_PER_BAR)
    grid: list[dict[str, Any] | None] = [None] * total_steps

    # Pick 2-3 pitches in the mid-high register (octave 4)
    root_lead = roots[0] + 24
    while root_lead < 55:
        root_lead += 12
    while root_lead > 72:
        root_lead -= 12
    palette = [root_lead, root_lead + scale[2], root_lead + scale[4]]  # root, 3rd, 5th
    if rng.random() < 0.45:
        palette[1] = root_lead + 1  # Phrygian b2 tension for techno/psy

    # Sparse rhythmic placements (only 2-4 hits per 2 bars)
    motifs = [
        [(0, 2), (6, 2), (14, 1)],
        [(2, 2), (10, 2)],
        [(0, 3), (12, 2)],
        [(3, 1), (6, 2), (11, 1)],
    ]
    motif = rng.choice(motifs)
    every_other_bar = rng.random() < 0.5

    for b in range(bars):
        if every_other_bar and b % 2 == 1:
            continue
        for i, (st, ln) in enumerate(motif):
            idx = b * STEPS_PER_BAR + st
            if idx >= total_steps:
                continue
            note = palette[0] if i == 0 else rng.choice(palette)
            grid[idx] = {
                "notes": [int(note)],
                "vel": rng.randint(84, 108),
                "length": ln,
            }

    return {
        "pattern": "tpl_simple_lead",
        "bars": bars,
        "octave": 4,
        "grid": grid,
    }


def _base_type(slot_id: str, slot: dict[str, Any]) -> str:
    t = str(slot.get("type") or slot.get("role") or slot_id).split("__", 1)[0].strip().lower()
    return t


def _is_lead_like(ttype: str) -> bool:
    return ttype in {"lead", "lead_audio", "arp", "pluck", "synth", "seq", "brass", "guitar", "keys", "hoover"}


def _is_bass_like(ttype: str) -> bool:
    return ttype in {"bass", "bass_audio"}


def _is_drum_or_perc(ttype: str) -> bool:
    return ttype in {"kick", "clap", "hats", "perc", "snare"}


def generate_crate_variations(
    *,
    slots: dict[str, dict[str, Any]],
    track_order: list[str],
    template_id: str = "techno",
    key: str = "F minor",
    bpm: int | None = None,
    bars: int = 4,
    count: int = 16,
    lead_mode: str = "simple",
    progression: dict[str, Any] | None = None,
    seed: int | None = None,
) -> dict[str, Any]:
    """Generate `count` playable variations strictly from the elements in `slots`."""
    tpl = get_template(template_id)
    eff_bpm = int(bpm) if bpm else int(tpl["bpm"])
    eff_bars = 4 if bars not in (1, 2, 4) else int(bars)
    eff_count = max(1, min(32, int(count)))
    eff_lead = (lead_mode or tpl.get("lead_mode") or "simple").strip().lower()
    if eff_lead not in {"none", "simple", "include"}:
        eff_lead = "simple"

    rng = random.Random(seed)
    order = [tid for tid in track_order if tid in slots and not slots[tid].get("empty")]
    if not order:
        order = [tid for tid, s in slots.items() if not s.get("empty")]

    # Categorize crate slots
    kicks = [tid for tid in order if _base_type(tid, slots[tid]) == "kick"]
    basses = [tid for tid in order if _base_type(tid, slots[tid]) in {"bass", "bass_audio"}]
    percs = [tid for tid in order if _base_type(tid, slots[tid]) in {"hats", "clap", "perc", "snare"}]
    vocals_fx = [tid for tid in order if _base_type(tid, slots[tid]) in {"vocal", "fx"}]
    leads = [tid for tid in order if _is_lead_like(_base_type(tid, slots[tid]))]
    others = [
        tid
        for tid in order
        if tid not in set(kicks + basses + percs + vocals_fx + leads)
    ]

    bass_feels = list(tpl["bass_feels"])
    drum_pats = tpl["drum_patterns"]
    style = tpl["style"]

    variations: list[dict[str, Any]] = []
    for idx in range(eff_count):
        # Pick a chord progression (keep single-chord / dark techno progressions mostly)
        if progression and progression.get("chords"):
            var_prog = progression
        else:
            rec = pick_recipe(style=style, rng=rng)
            var_prog = realize(rec, key)

        feel = bass_feels[idx % len(bass_feels)] if idx < len(bass_feels) else rng.choice(bass_feels)
        octave_shift = 0 if rng.random() < 0.8 else 1

        # Decide which layers are active in this variation (always keep a solid core!)
        active: set[str] = set()

        # Kick: active in ~90% of variations (10% breakdown / bass+perc only)
        if kicks and (idx == 0 or rng.random() < 0.9):
            active.add(rng.choice(kicks))

        # Bass: if multiple bass presets in crate, usually pick 1 (occasionally layer 2)
        if basses:
            chosen_bass = basses[idx % len(basses)] if len(basses) > 1 else basses[0]
            active.add(chosen_bass)
            if len(basses) > 1 and rng.random() < 0.25:
                active.add(rng.choice(basses))

        # Percs / hats / claps: pick 1..all for variety
        if percs:
            n_perc = rng.randint(1, len(percs))
            for pid in rng.sample(percs, n_perc):
                active.add(pid)

        # Vocals / FX: sprinkle in on ~45% of variations
        for vid in vocals_fx:
            if rng.random() < 0.45:
                active.add(vid)

        # Leads / top loops: respect lead_mode
        if leads:
            if eff_lead == "none":
                # Keep audio top loops (if misclassified as lead_audio with "drum"/"top" in name!)
                for lid in leads:
                    nm = str(slots[lid].get("name") or "").lower()
                    if any(w in nm for w in ("drum", "top", "perc", "hat", "loop")):
                        if rng.random() < 0.65:
                            active.add(lid)
            elif eff_lead == "simple":
                # Include a simple lead or top loop on ~55% of variations
                for lid in leads:
                    nm = str(slots[lid].get("name") or "").lower()
                    prob = 0.7 if any(w in nm for w in ("drum", "top", "perc", "hat")) else 0.4
                    if rng.random() < prob:
                        active.add(lid)
            else:
                # Include at least one lead
                active.add(rng.choice(leads))

        for oid in others:
            if rng.random() < 0.5:
                active.add(oid)

        # Guarantee at least 2 tracks active if crate has >= 2
        if len(active) < min(2, len(order)):
            for tid in order:
                active.add(tid)
                if len(active) >= min(2, len(order)):
                    break

        # Build per-slot overrides (muted, pattern, midi)
        slot_overrides: dict[str, dict[str, Any]] = {}
        active_labels: list[str] = []

        for tid in order:
            s = slots[tid]
            ttype = _base_type(tid, s)
            kind = str(s.get("kind") or "")
            muted = tid not in active
            ov: dict[str, Any] = {"muted": muted}

            # Drum / sample 16-step pattern
            if kind != "serum" and ttype in drum_pats:
                ov["pattern"] = list(rng.choice(drum_pats[ttype]))

            # Serum MIDI pattern
            if kind == "serum":
                hrole = harmony_role(ttype)
                if hrole == "bass" or _is_bass_like(ttype):
                    ov["midi"] = _build_bass_midi(
                        feel=feel,
                        progression=var_prog,
                        key=key,
                        bars=eff_bars,
                        rng=rng,
                        octave_shift=octave_shift,
                    )
                else:
                    ov["midi"] = _build_simple_lead_midi(
                        progression=var_prog,
                        key=key,
                        bars=eff_bars,
                        rng=rng,
                    )

            slot_overrides[tid] = ov
            if not muted:
                active_labels.append(ttype)

        feel_label = feel.replace("_", " ")
        summary = f"{feel_label} · " + " + ".join(dict.fromkeys(active_labels))
        variations.append(
            {
                "index": idx,
                "label": f"Var {idx + 1}",
                "feel": feel,
                "summary": summary,
                "bpm": eff_bpm,
                "bars": eff_bars,
                "key": key,
                "style": style,
                "progression": var_prog,
                "slots": slot_overrides,
            }
        )

    return {
        "template": tpl["id"],
        "template_name": tpl["name"],
        "bpm": eff_bpm,
        "bars": eff_bars,
        "key": key,
        "style": style,
        "count": len(variations),
        "variations": variations,
    }
