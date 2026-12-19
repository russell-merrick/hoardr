"""Tests for temp/cache cleanup, preset preview error clarity, and Bundle rename/duplicate."""

from __future__ import annotations

import os
import time
import wave
from pathlib import Path

from fastapi.testclient import TestClient

from hoarder.app import create_app
from hoarder.cache_cleanup import (
    prune_link_temp_wavs,
    prune_resample_sessions,
    prune_serum_cache,
)
from hoarder.db import connect, get_crate, set_crate_session
from hoarder.roots import Root
from hoarder.scan import _run


def _write_wav(path: Path, seconds: float = 0.2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(8000)
        handle.writeframes(b"\x00\x00" * int(8000 * seconds))


def _set_mtime(path: Path, mtime: float) -> None:
    os.utime(path, (mtime, mtime))


def test_prune_resample_sessions_expires_ttl_cap_and_orphans(tmp_path: Path) -> None:
    sessions_root = tmp_path / "sessions"
    sessions_root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    outside_file = outside / "keep.wav"
    outside_file.write_bytes(b"keep")

    now = 10_000.0
    old_dir = sessions_root / "old_upload"
    old_dir.mkdir()
    (old_dir / "source.wav").write_bytes(b"old")

    fresh_dir = sessions_root / "fresh_upload"
    fresh_dir.mkdir()
    (fresh_dir / "source.wav").write_bytes(b"fresh")

    orphan_old = sessions_root / "orphan_old"
    orphan_old.mkdir()
    (orphan_old / "source.wav").write_bytes(b"orphan")
    _set_mtime(orphan_old, now - 7200)

    orphan_new = sessions_root / "orphan_new"
    orphan_new.mkdir()
    (orphan_new / "source.wav").write_bytes(b"orphan2")
    _set_mtime(orphan_new, now - 10)

    reg = {
        "s_old": {"path": old_dir / "source.wav", "created_at": now - 5000, "last_access": now - 5000, "upload_dir": old_dir},
        "s_fresh": {"path": fresh_dir / "source.wav", "created_at": now - 50, "last_access": now - 50, "upload_dir": fresh_dir},
        # Safety check: an entry pointing outside sessions_root must never delete outside files
        "s_outside": {"path": outside_file, "created_at": now - 5000, "last_access": now - 5000, "upload_dir": outside},
    }

    stats = prune_resample_sessions(sessions_root, reg, max_age_sec=3600.0, max_sessions=2, now=now)
    assert stats["expired_sessions"] == 2
    assert "s_fresh" in reg
    assert "s_old" not in reg
    assert "s_outside" not in reg
    assert not old_dir.exists()
    assert not orphan_old.exists()
    assert fresh_dir.exists()
    assert orphan_new.exists()
    assert outside_file.is_file()


def test_prune_link_temp_wavs_enforces_age_count_and_byte_caps(tmp_path: Path) -> None:
    link_dir = tmp_path / "hoarder-link"
    link_dir.mkdir()
    now = 50_000.0

    # Non-wav file should be left untouched
    note = link_dir / "readme.txt"
    note.write_text("keep", encoding="utf-8")

    # 4 wavs of 100 bytes each with descending freshness
    files: list[Path] = []
    for idx, age in enumerate((10, 20, 30, 99999)):
        p = link_dir / f"clip_{idx}.wav"
        p.write_bytes(b"X" * 100)
        _set_mtime(p, now - age)
        files.append(p)

    # Age removes clip_3, byte cap (250) removes clip_2 -> clips 0 and 1 remain (200 bytes)
    stats = prune_link_temp_wavs(link_dir, max_files=10, max_bytes=250, max_age_sec=1000.0, now=now)
    assert stats["removed"] == 2
    assert stats["kept"] == 2
    assert files[0].is_file() and files[1].is_file()
    assert not files[2].exists() and not files[3].exists()
    assert note.is_file()


def test_prune_serum_cache_caps_file_count(tmp_path: Path) -> None:
    cache_dir = tmp_path / "serum"
    nested = cache_dir / "sub"
    nested.mkdir(parents=True)
    now = 80_000.0

    created: list[Path] = []
    for i in range(5):
        p = (nested if i % 2 else cache_dir) / f"render_{i}.wav"
        p.write_bytes(b"A" * 64)
        _set_mtime(p, now - (5 - i) * 10)  # render_4 is newest
        created.append(p)

    stats = prune_serum_cache(cache_dir, max_files=2, max_bytes=10_000, max_age_sec=99999, now=now)
    assert stats["removed"] == 3
    assert stats["kept"] == 2
    assert created[3].is_file() and created[4].is_file()
    assert not any(p.exists() for p in created[:3])


def test_unrendered_non_serum_preset_error_is_clear(tmp_path: Path) -> None:
    lib = tmp_path / "library"
    preset = lib / "Presets" / "Pad.adv"
    preset.parent.mkdir(parents=True, exist_ok=True)
    preset.write_bytes(b"fake-adv")

    db_path = tmp_path / "library.db"
    roots = (Root("curated", "Samples", lib),)
    _run(db_path, roots)
    conn = connect(db_path)
    try:
        sid = int(conn.execute("SELECT id FROM samples WHERE name = 'Pad.adv'").fetchone()["id"])
    finally:
        conn.close()

    app = create_app(db_path, roots, scan_on_start=False)
    with TestClient(app) as client:
        res = client.get(f"/api/samples/{sid}/preview")
        assert res.status_code == 404
        detail = res.json()["detail"]
        assert "abl presets" not in detail.lower()
        assert "preview" in detail.lower()


def test_bundle_rename_and_duplicate_endpoints(tmp_path: Path) -> None:
    lib = tmp_path / "library"
    _write_wav(lib / "Techno" / "Kicks" / "Kick_01.wav")
    _write_wav(lib / "Techno" / "Hats" / "Hat_01.wav")

    db_path = tmp_path / "library.db"
    roots = (Root("curated", "Samples", lib),)
    _run(db_path, roots)
    conn = connect(db_path)
    try:
        ids = [int(r["id"]) for r in conn.execute("SELECT id FROM samples ORDER BY name").fetchall()]
    finally:
        conn.close()

    app = create_app(db_path, roots, scan_on_start=False)
    with TestClient(app) as client:
        c1 = client.post("/api/crates", json={"name": "Warehouse"}).json()
        cid = int(c1["id"])
        for sid in ids:
            assert client.post(f"/api/crates/{cid}/items", json={"sample_id": sid}).status_code == 200

        # Attach a Reroll session so we verify rename/duplicate propagate into session_json
        conn = connect(db_path)
        try:
            set_crate_session(conn, cid, {"name": "Warehouse", "crate_id": cid, "bpm": 138, "track_order": ["kick"]})
        finally:
            conn.close()

        # Rename works and updates embedded session name
        renamed = client.patch(f"/api/crates/{cid}", json={"name": "Warehouse Peak"})
        assert renamed.status_code == 200
        assert renamed.json()["name"] == "Warehouse Peak"
        assert renamed.json()["count"] == 2
        assert renamed.json()["has_session"] is True

        conn = connect(db_path)
        try:
            loaded = get_crate(conn, cid)
            assert loaded is not None and loaded["session"]["name"] == "Warehouse Peak"
        finally:
            conn.close()

        # Reject blank rename & unknown crate ID
        assert client.patch(f"/api/crates/{cid}", json={"name": "   "}).status_code == 400
        assert client.patch("/api/crates/999999", json={"name": "Ghost"}).status_code == 404

        # Duplicate with auto-generated names -> "(copy)", then "(copy 2)"
        dup1 = client.post(f"/api/crates/{cid}/duplicate", json={})
        assert dup1.status_code == 200
        d1 = dup1.json()
        assert d1["name"] == "Warehouse Peak (copy)"
        assert d1["count"] == 2
        assert d1["has_session"] is True
        dup1_items = client.get(f"/api/crates/{d1['id']}/items").json()["items"]
        assert len(dup1_items) == 2

        conn = connect(db_path)
        try:
            cloned_meta = get_crate(conn, d1["id"])
            assert cloned_meta is not None
            assert cloned_meta["session"]["name"] == "Warehouse Peak (copy)"
            assert cloned_meta["session"]["crate_id"] == d1["id"]
        finally:
            conn.close()

        dup2 = client.post(f"/api/crates/{cid}/duplicate", json={})
        assert dup2.status_code == 200
        assert dup2.json()["name"] == "Warehouse Peak (copy 2)"

        # Rename conflict (case-insensitive) and explicit duplicate conflict return 400
        assert client.patch(f"/api/crates/{d1['id']}", json={"name": "warehouse peak"}).status_code == 400
        assert client.post(f"/api/crates/{cid}/duplicate", json={"name": "warehouse peak"}).status_code == 400
        assert client.post("/api/crates/999999/duplicate", json={}).status_code == 404


def test_resample_uploaded_session_prunes_when_expired(tmp_path: Path, monkeypatch) -> None:
    import hoarder.resample.router as r_mod

    sessions_dir = tmp_path / "resample-sessions"
    sessions_dir.mkdir()
    monkeypatch.setattr(r_mod, "SESSION_ROOT", sessions_dir)

    wav_src = tmp_path / "upload_tone.wav"
    _write_wav(wav_src, seconds=0.35)

    app = create_app(tmp_path / "library.db", [], scan_on_start=False)
    with TestClient(app) as client:
        with wav_src.open("rb") as fh:
            up = client.post("/api/resample/upload", files={"file": ("upload_tone.wav", fh, "audio/wav")})
        assert up.status_code == 200
        sid = up.json()["session_id"]
        reg = app.state.resample_sessions
        assert sid in reg
        up_dir = Path(reg[sid]["upload_dir"])
        assert up_dir.is_dir()

        # Simulate expiration past TTL
        reg[sid]["last_access"] = time.time() - 7200
        reg[sid]["created_at"] = time.time() - 7200
        expired = client.get(f"/api/resample/source/{sid}")
        assert expired.status_code == 404
        assert sid not in reg
        assert not up_dir.exists()


def test_batch_bundle_add_and_batch_tag_endpoints(tmp_path: Path) -> None:
    lib = tmp_path / "library"
    _write_wav(lib / "Techno" / "Kicks" / "Kick_01.wav")
    _write_wav(lib / "Techno" / "Hats" / "Hat_01.wav")
    _write_wav(lib / "Techno" / "Pads" / "Pad_01.wav")

    db_path = tmp_path / "library.db"
    roots = (Root("curated", "Samples", lib),)
    _run(db_path, roots)
    conn = connect(db_path)
    try:
        ids = [int(r["id"]) for r in conn.execute("SELECT id FROM samples ORDER BY name").fetchall()]
    finally:
        conn.close()
    assert len(ids) == 3

    app = create_app(db_path, roots, scan_on_start=False)
    with TestClient(app) as client:
        crate = client.post("/api/crates", json={"name": "Batch Pack"}).json()
        cid = int(crate["id"])

        # Batch add all 3 samples, then re-adding reports 0 new
        r1 = client.post(f"/api/crates/{cid}/items/batch", json={"sample_ids": ids})
        assert r1.status_code == 200
        assert r1.json() == {"ok": True, "added": 3}

        r2 = client.post(f"/api/crates/{cid}/items/batch", json={"sample_ids": ids})
        assert r2.status_code == 200
        assert r2.json() == {"ok": True, "added": 0}

        assert client.post("/api/crates/999999/items/batch", json={"sample_ids": ids}).status_code == 404

        # Bulk add role/genre tags across all 3 samples while preserving existing roles
        t_add = client.post(
            "/api/samples/batch-tags",
            json={"sample_ids": ids, "add_roles": ["loop"], "add_genres": ["trance"]},
        )
        assert t_add.status_code == 200
        assert t_add.json()["count"] == 3
        for sid in ids:
            entry = t_add.json()["updated"][str(sid)]
            assert "loop" in entry["roles"]
            assert "trance" in entry["genres"]

        # Bulk remove role/genre tags
        t_rem = client.post(
            "/api/samples/batch-tags",
            json={"sample_ids": ids, "remove_roles": ["loop"], "remove_genres": ["trance"]},
        )
        assert t_rem.status_code == 200
        for sid in ids:
            entry = t_rem.json()["updated"][str(sid)]
            assert "loop" not in entry["roles"]
            assert "trance" not in entry["genres"]

        # Reject empty sample_ids and unknown tag
        assert client.post("/api/samples/batch-tags", json={"sample_ids": []}).status_code == 400
        assert client.post("/api/samples/batch-tags", json={"sample_ids": ids, "add_roles": ["bogus"]}).status_code == 400

