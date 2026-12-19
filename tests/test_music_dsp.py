"""Comprehensive unit tests for Reroll and Resample music/DSP modules.

Covers:
- hoarder.reroll.harmony
- hoarder.reroll.variations
- hoarder.reroll.generate
- hoarder.reroll.bundle_bridge
- hoarder.resample.analyze
"""

from __future__ import annotations

import math
import random
import wave
from pathlib import Path

import numpy as np
import pytest

from hoarder.db import add_to_crate, connect, create_crate, init_db
from hoarder.reroll import generate as gen_mod
from hoarder.reroll import harmony as harm_mod
from hoarder.reroll import variations as var_mod
from hoarder.reroll.bundle_bridge import (
    bundle_to_reroll_session,
    infer_track_type,
    sample_to_reroll_slot,
    save_reroll_session_to_bundle,
)
from hoarder.reroll.catalog_bridge import Asset, Catalog
from hoarder.resample import analyze as ana_mod
from hoarder.roots import Root
from hoarder.scan import _run


def _write_wav(path: Path, samples: np.ndarray, *, sr: int = 22050) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _sine_sequence(notes_hz: list[tuple[float, float]], *, sr: int = 22050, amp: float = 0.6) -> np.ndarray:
    chunks: list[np.ndarray] = []
    for hz, dur in notes_hz:
        n = max(1, int(round(sr * dur)))
        t = np.arange(n, dtype=np.float32) / float(sr)
        if hz <= 0:
            chunks.append(np.zeros(n, dtype=np.float32))
            continue
        env = np.ones(n, dtype=np.float32)
        fade = min(int(sr * 0.01), n // 4)
        if fade > 0:
            env[:fade] = np.linspace(0.0, 1.0, fade)
            env[-fade:] = np.linspace(1.0, 0.0, fade)
        chunks.append((amp * np.sin(2.0 * math.pi * hz * t) * env).astype(np.float32))
    return np.concatenate(chunks) if chunks else np.zeros(sr // 2, dtype=np.float32)


def _chord_signal(freqs: list[float], dur_sec: float = 2.0, *, sr: int = 22050) -> np.ndarray:
    n = int(round(sr * dur_sec))
    t = np.arange(n, dtype=np.float32) / float(sr)
    sig = np.zeros(n, dtype=np.float32)
    for hz in freqs:
        sig += np.sin(2.0 * math.pi * hz * t).astype(np.float32)
    return (sig / max(len(freqs), 1) * 0.65).astype(np.float32)


def _pulse_train(bpm: float, dur_sec: float = 6.0, *, sr: int = 22050) -> np.ndarray:
    n = int(round(sr * dur_sec))
    sig = np.zeros(n, dtype=np.float32)
    step = int(round(sr * 60.0 / bpm))
    burst_len = min(int(sr * 0.045), step // 2)
    t = np.arange(burst_len, dtype=np.float32) / float(sr)
    burst = (0.85 * np.sin(2.0 * math.pi * 110.0 * t) * np.exp(-t * 55.0)).astype(np.float32)
    pos = 0
    while pos + burst_len < n:
        sig[pos : pos + burst_len] += burst
        pos += step
    return np.clip(sig, -1.0, 1.0)


def _make_catalog() -> Catalog:
    samples = [
        Asset(path="/lib/TechnoPack/Kicks/TH_Kick_01.wav", name="TH_Kick_01.wav", ext=".wav", kind="sample", role="kick", roles=("kick",), pack="TechnoPack", genres=("techno",)),
        Asset(path="/lib/TechnoPack/Kicks/TH_Kick_Loop.wav", name="TH_Kick_Loop.wav", ext=".wav", kind="sample", role="kick", roles=("kick", "loop"), pack="TechnoPack", genres=("techno",)),
        Asset(path="/lib/TechnoPack/Claps/TH_Clap_01.wav", name="TH_Clap_01.wav", ext=".wav", kind="sample", role="clap", roles=("clap",), pack="TechnoPack", genres=("techno",)),
        Asset(path="/lib/TechnoPack/Hats/TH_Hat_01.wav", name="TH_Hat_01.wav", ext=".wav", kind="sample", role="hats", roles=("hats", "hat"), pack="TechnoPack", genres=("techno",)),
        Asset(path="/lib/TechnoPack/Perc/TH_Perc_01.wav", name="TH_Perc_01.wav", ext=".wav", kind="sample", role="perc", roles=("perc",), pack="TechnoPack", genres=("techno",)),
        Asset(path="/lib/TechnoPack/FX/TH_Riser_Sweep.wav", name="TH_Riser_Sweep.wav", ext=".wav", kind="sample", role="fx", roles=("fx", "riser"), pack="TechnoPack", genres=("techno",)),
        Asset(path="/lib/TechnoPack/FX/TH_Impact_Hit.wav", name="TH_Impact_Hit.wav", ext=".wav", kind="sample", role="fx", roles=("fx",), pack="TechnoPack", genres=("techno",)),
        Asset(path="/lib/HousePack/Kicks/HS_Kick_01.wav", name="HS_Kick_01.wav", ext=".wav", kind="sample", role="kick", roles=("kick",), pack="HousePack", genres=("house",)),
        Asset(path="/lib/HousePack/Leads/HS_Synth_Loop.wav", name="HS_Synth_Loop.wav", ext=".wav", kind="sample", role="lead", roles=("lead", "synth", "loop"), pack="HousePack", genres=("house",)),
    ]
    serum = [
        Asset(path="/serum/User/Bass/Sub_User.fxp", name="Sub_User.fxp", ext=".fxp", kind="serum", role="bass", roles=("bass",), category="bass", pack="User", origin="user"),
        Asset(path="/serum/Splice/Bass/Acid_S2.SerumPreset", name="Acid_S2.SerumPreset", ext=".serumpreset", kind="serum", role="bass", roles=("bass",), category="bass", pack="Splice", origin="splice"),
        Asset(path="/serum/Factory/Bass/Stock_Bass.SerumPreset", name="Stock_Bass.SerumPreset", ext=".serumpreset", kind="serum", role="bass", roles=("bass",), category="bass", pack="Factory", origin="factory"),
        Asset(path="/serum/User/Leads/Lead_User.fxp", name="Lead_User.fxp", ext=".fxp", kind="serum", role="lead", roles=("lead",), category="lead", pack="User", origin="user"),
        Asset(path="/serum/Splice/Leads/Lead_S2.SerumPreset", name="Lead_S2.SerumPreset", ext=".serumpreset", kind="serum", role="lead", roles=("lead",), category="lead", pack="Splice", origin="splice"),
        Asset(path="/serum/User/Pads/Warm_Pad.SerumPreset", name="Warm_Pad.SerumPreset", ext=".serumpreset", kind="serum", role="pad", roles=("pad",), category="pad", pack="User", origin="user"),
    ]
    return Catalog(samples=samples, serum=serum)


# ── 1. hoarder.reroll.harmony ────────────────────────────────────────────────


def test_harmony_roles_and_realize_all_recipes() -> None:
    assert harm_mod.harmony_role("bass") == "bass"
    assert harm_mod.harmony_role("pads") == "pad"
    assert harm_mod.harmony_role("lead") == "lead"
    assert harm_mod.harmony_role("kick") is None
    assert harm_mod.harmony_role(None) is None

    for rid, rec in harm_mod.RECIPES.items():
        for key in ("F minor", "A minor", "C# minor", "C major"):
            prog = harm_mod.realize(rec, key)
            assert prog["bars"] == 4
            assert len(prog["chords"]) == 4
            assert prog["recipe_id"] == rid
            for bar_idx, ch in enumerate(prog["chords"]):
                assert ch["bar"] == bar_idx
                assert 0 <= int(ch["root_pc"]) <= 11
                assert ch["pcs"] and all(0 <= int(p) <= 11 for p in ch["pcs"])

    with pytest.raises(KeyError):
        harm_mod.realize("does_not_exist", "F minor")


def test_harmony_pick_recipe_avoids_previous_and_is_seeded() -> None:
    first = harm_mod.pick_recipe("Techno", rng=random.Random(123))
    again = harm_mod.pick_recipe("Techno", rng=random.Random(123))
    assert first["id"] == again["id"]

    other = harm_mod.pick_recipe("Techno", avoid=first["id"], rng=random.Random(123))
    assert other["id"] != first["id"]


def test_harmony_dice_chords_bass_lead_and_transpose() -> None:
    tracks = [
        {"id": "bass", "type": "bass", "octave": 2},
        {"id": "pads", "type": "pads", "octave": 3},
        {"id": "lead", "type": "lead", "octave": 4},
    ]
    diced = harm_mod.dice_chords(key="F minor", style="Melodic techno", tracks=tracks, seed=42)
    prog = diced["progression"]
    assert prog["bars"] == 4
    assert "bass" in diced["midi"]
    assert "pads" in diced["midi"]
    assert len(diced["midi"]["bass"]["grid"]) == 64
    assert len(diced["midi"]["pads"]["grid"]) == 64

    # Pad voice leading keeps 3+ notes per active bar
    pad_cells = [c for c in diced["midi"]["pads"]["grid"] if c is not None]
    assert len(pad_cells) >= 1
    assert all(isinstance(c.get("voices"), list) and len(c["voices"]) >= 3 for c in pad_cells)

    # Seeded bass & lead dicing is deterministic and respects MIDI constraints
    b1 = harm_mod.dice_bass(key="F minor", progression=prog, tracks=tracks, seed=77, density=0.8, variance=0.4, length=0.6)
    b2 = harm_mod.dice_bass(key="F minor", progression=prog, tracks=tracks, seed=77, density=0.8, variance=0.4, length=0.6)
    assert b1 == b2
    bass_grid = b1["midi"]["bass"]["grid"]
    assert len(bass_grid) == 64
    active_bass = [c for c in bass_grid if c is not None]
    assert len(active_bass) >= 4
    for cell in active_bass:
        assert 1 <= int(cell.get("vel", 100)) <= 127
        assert int(cell.get("length", 1)) >= 1

    l1 = harm_mod.dice_lead(key="F minor", progression=prog, tracks=tracks, seed=99, density=0.6, variance=0.5, length=0.5)
    l2 = harm_mod.dice_lead(key="F minor", progression=prog, tracks=tracks, seed=99, density=0.6, variance=0.5, length=0.5)
    assert l1 == l2
    lead_grid = l1["midi"]["lead"]["grid"]
    assert len(lead_grid) == 64
    assert any(c is not None for c in lead_grid)

    # apply_harmony transposes tonic and restamps progression-sourced lead
    tracks_with_midi = [
        {"id": "bass", "type": "bass", "octave": 2, "midi": b1["midi"]["bass"]},
        {"id": "pads", "type": "pads", "octave": 3, "midi": diced["midi"]["pads"]},
        {"id": "lead", "type": "lead", "octave": 4, "midi": {**l1["midi"]["lead"], "source": "progression"}},
    ]
    transposed = harm_mod.apply_harmony(key="A minor", progression=prog, tracks=tracks_with_midi)
    assert transposed["progression"]["key"].startswith("A")
    assert transposed["progression"]["chords"][0]["root_pc"] != prog["chords"][0]["root_pc"]
    assert set(transposed["midi"].keys()) == {"bass", "pads", "lead"}


def test_harmony_edit_chords_and_validation_errors() -> None:
    prog = harm_mod.realize("i_VI_III_VII", "F minor")
    tracks = [
        {"id": "bass", "type": "bass", "octave": 2},
        {"id": "pads", "type": "pads", "octave": 3},
    ]
    edited = harm_mod.apply_edited_harmony(
        key="F minor",
        progression=prog,
        tracks=tracks,
        bar=1,
        enabled=False,
    )
    eff = harm_mod.effective_chords(edited["progression"])
    assert len(eff) == 4
    # Disabled bar 1 is omitted from the cycle, tiling enabled chords across 4 bars
    assert [c["roman"] for c in eff] == ["i", "III", "VII", "i"]

    edited_roman = harm_mod.edit_chords(prog, key="F minor", bar=2, roman="VII")
    assert edited_roman["chords"][2]["roman"] == "VII"

    validated = harm_mod.validate_progression(edited_roman)
    assert validated["bars"] == 4
    reconciled = harm_mod.reconcile_progression(validated, key="A minor")
    assert reconciled["key"].startswith("A")

    with pytest.raises(ValueError, match="progression"):
        harm_mod.apply_harmony(key="F minor", progression={}, tracks=tracks)
    with pytest.raises(ValueError, match="bars"):
        harm_mod.dice_bass(key="F minor", progression={"bars": 2, "chords": [{}, {}]}, tracks=tracks)
    with pytest.raises(ValueError, match="bars"):
        harm_mod.dice_lead(key="F minor", progression={"bars": 2, "chords": [{}, {}]}, tracks=tracks)


# ── 2. hoarder.reroll.variations ─────────────────────────────────────────────


def test_variations_templates_and_crate_locked_invariants() -> None:
    templates = var_mod.list_templates()
    ids = [t["id"] for t in templates]
    assert set(ids) == {"techno", "psytrance", "house", "dnb", "minimal", "trance"}
    assert var_mod.get_template("unknown-genre")["id"] == "techno"
    for tpl in var_mod.GROOVE_TEMPLATES:
        assert 80 <= tpl["bpm"] <= 200
        assert tpl["bass_feels"]
        for role, pats in tpl["drum_patterns"].items():
            assert pats, f"empty drum_patterns for {tpl['id']}.{role}"
            for p in pats:
                assert len(p) == 16 and set(p).issubset({0, 1})

    slots = {
        "kick": {"id": "kick", "type": "kick", "kind": "sample", "name": "Kick.wav"},
        "hats": {"id": "hats", "type": "hats", "kind": "sample", "name": "Hat.wav"},
        "clap": {"id": "clap", "type": "clap", "kind": "sample", "name": "Clap.wav"},
        "bass": {"id": "bass", "type": "bass", "kind": "serum", "name": "Sub.fxp"},
        "lead": {"id": "lead", "type": "lead", "kind": "serum", "name": "Stab.SerumPreset"},
        "ghost": {"id": "ghost", "type": "fx", "kind": "sample", "empty": True, "name": "empty"},
    }
    order = ["kick", "hats", "clap", "bass", "lead", "ghost"]
    valid_ids = {"kick", "hats", "clap", "bass", "lead"}

    for tid in ids:
        res1 = var_mod.generate_crate_variations(
            slots=slots,
            track_order=order,
            template_id=tid,
            key="F minor",
            bars=4,
            count=8,
            lead_mode="include",
            seed=2026,
        )
        res2 = var_mod.generate_crate_variations(
            slots=slots,
            track_order=order,
            template_id=tid,
            key="F minor",
            bars=4,
            count=8,
            lead_mode="include",
            seed=2026,
        )
        assert res1 == res2
        assert res1["count"] == 8
        assert res1["bars"] == 4
        for v in res1["variations"]:
            assert set(v["slots"].keys()) == valid_ids
            active = [k for k, ov in v["slots"].items() if not ov["muted"]]
            assert len(active) >= 2
            # lead_mode="include" guarantees the lead slot is active
            assert "lead" in active

            # Drum pattern override check
            assert len(v["slots"]["kick"]["pattern"]) == 16
            assert set(v["slots"]["kick"]["pattern"]).issubset({0, 1})

            # Serum bass MIDI bounds
            bass_grid = v["slots"]["bass"]["midi"]["grid"]
            assert len(bass_grid) == 64
            bass_hits = [c for c in bass_grid if c is not None]
            assert len(bass_hits) >= 4
            for c in bass_hits:
                assert 31 <= c["notes"][0] <= 55
                assert 64 <= c["vel"] <= 124

            # Serum lead MIDI bounds
            lead_grid = v["slots"]["lead"]["midi"]["grid"]
            assert len(lead_grid) == 64
            for c in lead_grid:
                if c is not None:
                    assert 55 <= c["notes"][0] <= 84


def test_variations_clamps_count_bars_and_respects_custom_progression() -> None:
    slots = {
        "kick": {"id": "kick", "type": "kick", "kind": "sample", "name": "Kick.wav"},
        "bass": {"id": "bass", "type": "bass", "kind": "serum", "name": "Sub.fxp"},
    }
    custom_prog = harm_mod.realize("pedal_i", "A minor")
    res = var_mod.generate_crate_variations(
        slots=slots,
        track_order=["kick", "bass"],
        template_id="psytrance",
        key="A minor",
        bpm=146,
        bars=99,   # invalid -> defaults to 4
        count=99,  # clamped to 32
        progression=custom_prog,
        seed=5,
    )
    assert res["bpm"] == 146
    assert res["bars"] == 4
    assert res["count"] == 32
    assert all(v["progression"] == custom_prog for v in res["variations"])


# ── 3. hoarder.reroll.generate ───────────────────────────────────────────────


def test_generate_riser_detection_and_slot_kinds() -> None:
    riser = Asset(path="/fx/Big_Uplifter_Sweep.wav", name="Big_Uplifter_Sweep.wav", ext=".wav", kind="sample", role="fx")
    roll = Asset(path="/drums/Snare_Roll_128.wav", name="Snare_Roll_128.wav", ext=".wav", kind="sample", role="clap")
    kick = Asset(path="/drums/Hard_Kick_01.wav", name="Hard_Kick_01.wav", ext=".wav", kind="sample", role="kick")
    assert gen_mod.is_riser_like(riser) is True
    assert gen_mod.is_riser_like(roll) is True
    assert gen_mod.is_riser_like(kick) is False

    assert gen_mod.get_slot_kind("kick") == "sample"
    assert gen_mod.get_slot_kind("lead_audio") == "sample"
    assert gen_mod.get_slot_kind("bass") == "serum"
    assert gen_mod.get_slot_kind("pads") == "serum"


def test_generate_loop_tracks_reroll_and_filters() -> None:
    cat = _make_catalog()

    # Locked slots stay untouched; filter_risers skips riser; engine s1 picks only .fxp
    locked = {
        "kick": {
            "path": "/custom/My_Locked_Kick.wav",
            "name": "My_Locked_Kick.wav",
            "kind": "sample",
            "pack": "Custom",
        }
    }
    loop = gen_mod.generate_loop(
        cat,
        locked=locked,
        bpm=138,
        key="F minor",
        style="Techno",
        include_fx=True,
        serum_engines={"bass": "s1", "lead": "s2"},
        filter_risers=True,
        filter_factory_serum=True,
    )
    assert loop["slots"]["kick"]["locked"] is True
    assert loop["slots"]["kick"]["path"] == "/custom/My_Locked_Kick.wav"
    assert loop["slots"]["bass"]["ext"] == ".fxp"
    assert loop["slots"]["lead"]["ext"] == ".serumpreset"
    if not loop["slots"]["fx"]["empty"]:
        assert "riser" not in loop["slots"]["fx"]["name"].lower()

    # generate_tracks preserves preset_locked and handles multiple slots of same type
    tracks_res = gen_mod.generate_tracks(
        cat,
        [
            {"id": "kick", "type": "kick", "preset_locked": True, "path": "/keep/K.wav", "name": "K.wav", "kind": "sample"},
            {"id": "bass", "type": "bass", "serum_engine": "s2"},
            {"id": "bass__2", "type": "bass", "serum_engine": "none"},
            {"id": "pads", "type": "pads"},
        ],
        filter_factory_serum=True,
    )
    assert tracks_res["slots"]["kick"]["path"] == "/keep/K.wav"
    assert tracks_res["slots"]["bass"]["path"] == "/serum/Splice/Bass/Acid_S2.SerumPreset"
    assert tracks_res["slots"]["bass__2"]["empty"] is True
    assert tracks_res["slots"]["pads"]["path"] == "/serum/User/Pads/Warm_Pad.SerumPreset"

    # reroll_slot avoids current_path when alternatives exist
    rolled = gen_mod.reroll_slot(
        cat,
        "bass",
        current_path="/serum/User/Bass/Sub_User.fxp",
        serum_engine="both",
        filter_factory_serum=True,
    )
    assert rolled["path"] == "/serum/Splice/Bass/Acid_S2.SerumPreset"

    # Style suggestions rank Techno above House (more assets in TechnoPack)
    suggestions = gen_mod.catalog_style_suggestions(cat, limit=5, min_packs=1, min_assets=1)
    labels = [s["label"] for s in suggestions]
    assert "Techno" in labels and "House" in labels
    assert labels.index("Techno") < labels.index("House")


# ── 4. hoarder.reroll.bundle_bridge ──────────────────────────────────────────


def test_bundle_bridge_infer_types_and_roundtrip(tmp_path: Path) -> None:
    assert infer_track_type({"ext": ".wav", "roles": ["kick"]}) == ("kick", "sample")
    assert infer_track_type({"ext": ".wav", "roles": ["snare"]}) == ("clap", "sample")
    assert infer_track_type({"ext": ".wav", "roles": ["hat"]}) == ("hats", "sample")
    assert infer_track_type({"ext": ".wav", "roles": ["808"]}) == ("bass_audio", "sample")
    assert infer_track_type({"ext": ".wav", "roles": ["vocals"]}) == ("vocal", "sample")
    assert infer_track_type({"ext": ".fxp", "preset_category": "pad", "path": "/p/A.fxp"}) == ("pads", "serum")
    assert infer_track_type({"ext": ".serumpreset", "preset_category": "keys", "path": "/p/K.SerumPreset"}) == ("keys", "serum")

    # Unique track IDs on duplicate types
    seen: set[str] = set()
    tid1, slot1 = sample_to_reroll_slot({"id": 1, "name": "K1.wav", "ext": ".wav", "roles": ["kick"], "path": "/k1.wav"}, seen)
    tid2, slot2 = sample_to_reroll_slot({"id": 2, "name": "K2.wav", "ext": ".wav", "roles": ["kick"], "path": "/k2.wav"}, seen)
    assert (tid1, tid2) == ("kick", "kick__2")
    assert slot1["locked"] is True and slot2["locked"] is True

    # Full DB round-trip + merging a newly added Browse sample
    samples_dir = tmp_path / "samples"
    serum_dir = tmp_path / "serum"
    _write_wav(samples_dir / "TechnoPack" / "Kicks" / "TH_134bpm_Kick_Am.wav", _sine_sequence([(65.0, 0.25)]))
    _write_wav(samples_dir / "TechnoPack" / "Hats" / "TH_Hat_01.wav", _sine_sequence([(900.0, 0.2)]))
    s1 = serum_dir / "User" / "Bass" / "Acid_Bass.fxp"
    s1.parent.mkdir(parents=True, exist_ok=True)
    s1.write_bytes(b"CcnK" + b"\x00" * 32)

    db_path = tmp_path / "library.db"
    roots = (Root("curated", "Samples", samples_dir), Root("serum1", "Serum", serum_dir))
    init_db(db_path)
    _run(db_path, roots)

    conn = connect(db_path)
    try:
        rows = conn.execute("SELECT id, name FROM samples").fetchall()
        by_name = {r["name"]: int(r["id"]) for r in rows}

        crate = create_crate(conn, "Warehouse Crate")
        cid = int(crate["id"])
        add_to_crate(conn, cid, by_name["TH_134bpm_Kick_Am.wav"])
        add_to_crate(conn, cid, by_name["Acid_Bass.fxp"])

        # Fresh bundle -> infers BPM=134, key="A minor", style="Techno"
        sess = bundle_to_reroll_session(conn, cid)
        assert sess is not None
        assert sess["bpm"] == 134
        assert sess["key"] == "A minor"
        assert sess["bars"] == 4
        assert set(sess["track_order"]) == {"kick", "bass"}

        # Save Reroll session back onto the bundle
        sess["progression"] = harm_mod.realize("pedal_i", "A minor")
        saved = save_reroll_session_to_bundle(conn, name="Warehouse Crate", session=sess, crate_id=cid)
        assert saved["id"] == cid

        # Add a new sample from Browse -> reopening in Reroll merges it without duplicating existing tracks
        add_to_crate(conn, cid, by_name["TH_Hat_01.wav"])
        merged = bundle_to_reroll_session(conn, cid)
        assert merged is not None
        assert merged["progression"] == sess["progression"]
        assert set(merged["track_order"]) == {"kick", "bass", "hats"}
        assert len(merged["track_order"]) == 3

        assert bundle_to_reroll_session(conn, 999999) is None
        with pytest.raises(ValueError, match="bundle not found"):
            save_reroll_session_to_bundle(conn, name="Ghost", session=sess, crate_id=999999)
    finally:
        conn.close()


# ── 5. hoarder.resample.analyze ──────────────────────────────────────────────


def test_resample_estimate_key_bpm_and_silence(monkeypatch) -> None:
    # Exercise the built-in pure-NumPy analyzer path deterministically
    monkeypatch.setattr(ana_mod, "_get_librosa", lambda: None)
    assert ana_mod.analyzer_backend() == "numpy-yin"

    # Silence returns safe defaults
    silence = np.zeros(22050, dtype=np.float32)
    root, mode, conf, alt = ana_mod.estimate_key(silence, 22050)
    assert (root, mode, conf, alt) == ("C", "minor", 0.0, [])
    assert ana_mod.estimate_bpm(silence, 22050) is None
    assert ana_mod.detect_notes(silence, 22050) == {"notes": [], "unique": [], "count": 0}

    # C major chord + bass -> detects C major (or relative A minor top candidate with positive confidence)
    cmaj = _chord_signal([261.63, 329.63, 392.00, 523.25], dur_sec=2.0, sr=22050)
    k_root, k_mode, k_conf, k_alt = ana_mod.estimate_key(cmaj, 22050)
    assert (k_root, k_mode) == ("C", "major")
    assert k_conf > 0.1 and len(k_alt) == 3

    # 120 BPM pulse train -> estimate_bpm within +/- 3 BPM
    pulse = _pulse_train(120.0, dur_sec=6.0, sr=22050)
    bpm = ana_mod.estimate_bpm(pulse, 22050)
    assert bpm is not None
    assert abs(bpm - 120.0) <= 3.0


def test_resample_detect_notes_48k_merge_and_analyze_file(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(ana_mod, "_get_librosa", lambda: None)

    # 48 kHz melody exercises the >= 40 kHz downsampling branch in _yin_f0_track
    sig_48k = _sine_sequence([(440.0, 0.35), (523.25, 0.35), (659.25, 0.35)], sr=48000)
    notes = ana_mod.detect_notes(sig_48k, 48000)
    assert {"A", "C", "E"}.issubset(set(notes["unique"]))
    assert notes["count"] == len(notes["notes"])

    # _merge_same_pitch combines adjacent segments of same pitch within gap
    merged = ana_mod._merge_same_pitch(
        [
            {"start": 0.0, "end": 0.2, "midi": 69.0, "name": "A4", "pc": "A"},
            {"start": 0.24, "end": 0.5, "midi": 69.1, "name": "A4", "pc": "A"},
            {"start": 0.52, "end": 0.8, "midi": 72.0, "name": "C5", "pc": "C"},
        ],
        gap=0.06,
    )
    assert len(merged) == 2
    assert merged[0]["end"] == 0.5
    assert merged[1]["pc"] == "C"

    # _drop_quiet_starts removes near-silent leading false detections
    quiet_then_loud = np.concatenate(
        [np.zeros(22050 // 2, dtype=np.float32), _sine_sequence([(440.0, 0.5)], sr=22050)]
    )
    kept = ana_mod._drop_quiet_starts(
        quiet_then_loud,
        22050,
        [
            {"start": 0.0, "end": 0.3, "midi": 69.0, "name": "A4", "pc": "A"},
            {"start": 0.52, "end": 0.95, "midi": 69.0, "name": "A4", "pc": "A"},
        ],
    )
    assert len(kept) == 1 and kept[0]["start"] == 0.52

    # analyze_sample_file honors known_key/known_bpm, filename metadata, and fallback estimation
    wav_named = tmp_path / "Synth_132bpm_Fm.wav"
    _write_wav(wav_named, _sine_sequence([(349.23, 0.4), (415.30, 0.4), (523.25, 0.4)], sr=22050))
    analysis, detected = ana_mod.analyze_sample_file(wav_named)
    assert analysis.key_label() == "Fm"
    assert analysis.estimated_bpm == 132.0
    assert analysis.key_confidence == 1.0
    assert detected["count"] >= 3

    analysis_override, _ = ana_mod.analyze_sample_file(wav_named, known_key="Dm", known_bpm=140.0)
    assert analysis_override.key_label() == "Dm"
    assert analysis_override.estimated_bpm == 140.0
