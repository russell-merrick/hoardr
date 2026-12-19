"""Tests for SQLite FTS5 trigram search, triggers, DB migration, and 100k-row performance."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from hoarder.db import (
    SCHEMA,
    catalog_folder_samples,
    catalog_tree,
    connect,
    delete_missing,
    fts5_available,
    init_db,
    query_samples,
    text_search_clause,
    upsert_many,
)
from hoarder.roots import Root
from scripts.bench_fts5 import benchmark_db, populate_synthetic_db


def _sample_row(path: str, name: str, pack: str, folder: str) -> dict:
    return {
        "path": path,
        "name": name,
        "ext": ".wav",
        "root": "curated",
        "pack": pack,
        "folder": folder,
        "size": 4096,
        "mtime": 1.0,
        "duration": 1.5,
        "sample_rate": 44100,
        "channels": 2,
        "bit_depth": 16,
    }


def test_fts5_triggers_sync_insert_update_and_delete(tmp_path: Path) -> None:
    db_path = tmp_path / "library.db"
    init_db(db_path)
    conn = connect(db_path)
    try:
        assert fts5_available(conn) is True

        # INSERT trigger populates FTS5
        upsert_many(
            conn,
            [
                _sample_row("/lib/Techno/TH_HardKick_01.wav", "TH_HardKick_01.wav", "Techno", "Techno/Kicks"),
                _sample_row("/lib/House/HS_WarmPad_C#m.wav", "HS_WarmPad_C#m.wav", "House", "House/Pads"),
            ],
        )
        total, rows = query_samples(conn, q="hardkick")
        assert total == 1 and rows[0]["name"] == "TH_HardKick_01.wav"

        # UPDATE trigger removes old text and indexes new text on upsert conflict
        upsert_many(
            conn,
            [
                _sample_row("/lib/Techno/TH_HardKick_01.wav", "TH_RumbleSub_99.wav", "Industrial", "Industrial/Bass"),
            ],
        )
        assert query_samples(conn, q="hardkick")[0] == 0
        total_new, rows_new = query_samples(conn, q="industrial rumblesub")
        assert total_new == 1 and rows_new[0]["name"] == "TH_RumbleSub_99.wav"

        # DELETE trigger removes row from FTS5 via delete_missing
        delete_missing(conn, "curated", {"/lib/House/HS_WarmPad_C#m.wav"})
        assert query_samples(conn, q="rumblesub")[0] == 0
        assert query_samples(conn, q="warmpad c#m")[0] == 1
    finally:
        conn.close()


def test_fts5_migrates_existing_pre_fts_database(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.db"
    # Build a legacy DB with only the base SCHEMA (no samples_fts, no triggers, no fts5_version)
    raw = sqlite3.connect(str(db_path))
    try:
        raw.executescript(SCHEMA)
        raw.execute(
            """
            INSERT INTO samples (path, name, ext, root, pack, folder, size, mtime)
            VALUES ('/old/Acid_303_Loop.wav', 'Acid_303_Loop.wav', '.wav', 'curated', 'AcidPack', 'AcidPack/Loops', 1024, 1.0)
            """
        )
        raw.commit()
    finally:
        raw.close()

    # Running init_db migrates and rebuilds samples_fts cleanly
    init_db(db_path)
    conn = connect(db_path)
    try:
        assert fts5_available(conn) is True
        stamp = conn.execute("SELECT value FROM meta WHERE key = 'fts5_version'").fetchone()
        assert stamp is not None and stamp["value"] == "trigram-v1"
        total, rows = query_samples(conn, q="acid 303")
        assert total == 1 and rows[0]["name"] == "Acid_303_Loop.wav"
    finally:
        conn.close()

    # Second init_db is idempotent and keeps data intact
    init_db(db_path)
    conn = connect(db_path)
    try:
        assert query_samples(conn, q="acid 303")[0] == 1
    finally:
        conn.close()


def test_fts5_query_parity_substrings_short_tokens_and_punctuation(tmp_path: Path) -> None:
    db_path = tmp_path / "parity.db"
    init_db(db_path)
    conn = connect(db_path)
    try:
        upsert_many(
            conn,
            [
                _sample_row("/lib/a.wav", "VOX_128bpm_Hook_Am.wav", "TechnoPack", "TechnoPack/Vocals"),
                _sample_row("/lib/b.wav", "Pad_C#m_100%_Wet.wav", "TrancePack", "TrancePack/Pads"),
                _sample_row("/lib/c.wav", 'Weird_"Quote"_FX.wav', "FXPack", "FXPack/Impacts"),
                _sample_row("/lib/d.wav", "TH_Kick_01.wav", "TechnoPack", "TechnoPack/Kicks"),
            ],
        )

        queries = [
            "techno kick",
            "kick techno",
            "128bpm am",
            "fx",
            "c#m 100%",
            '"quote"',
            "hook vocals",
            "th_kick",
        ]
        for q in queries:
            fts_clauses, fts_params = text_search_clause(conn, q, use_fts=True)
            like_clauses, like_params = text_search_clause(conn, q, use_fts=False)
            fts_ids = {
                r["id"]
                for r in conn.execute(
                    f"SELECT id FROM samples WHERE {' AND '.join(fts_clauses)}", fts_params
                ).fetchall()
            }
            like_ids = {
                r["id"]
                for r in conn.execute(
                    f"SELECT id FROM samples WHERE {' AND '.join(like_clauses)}", like_params
                ).fetchall()
            }
            assert fts_ids == like_ids, f"Parity mismatch for {q!r}: FTS={fts_ids} vs LIKE={like_ids}"

        # Catalog tree & folder samples also use FTS5 cleanly
        roots = (Root("curated", "Samples", tmp_path),)
        tree = catalog_tree(conn, roots, q="techno kick")
        assert tree["included_samples"] == 1
        n_folder, folder_rows = catalog_folder_samples(conn, "curated", "TechnoPack/Kicks", q="kick")
        assert n_folder == 1 and folder_rows[0]["name"] == "TH_Kick_01.wav"

        # Verify SQLite's query planner actually uses the FTS5 virtual table index
        fts_clauses, fts_params = text_search_clause(conn, "techno kick", use_fts=True)
        plan = " ".join(
            row["detail"]
            for row in conn.execute(
                f"EXPLAIN QUERY PLAN SELECT id FROM samples WHERE {' AND '.join(fts_clauses)}",
                fts_params,
            ).fetchall()
        )
        assert "samples_fts" in plan.lower()
    finally:
        conn.close()


def test_fts5_100k_row_search_benchmark(tmp_path: Path) -> None:
    db_path = tmp_path / "bench_100k.db"
    populate_synthetic_db(db_path, n_rows=100_000)

    # Run targeted selective + multi-word queries and verify exact parity + clear speedup
    results = benchmark_db(
        db_path,
        queries=("needle_unicorn_99421", "warehouse rumble 138", "vocal chop c#m"),
        runs=3,
    )
    by_q = {r["query"]: r for r in results}
    assert by_q["needle_unicorn_99421"]["matches"] == 1
    assert by_q["needle_unicorn_99421"]["fts_ms"] < by_q["needle_unicorn_99421"]["like_ms"]
    assert by_q["needle_unicorn_99421"]["speedup"] >= 5.0
    assert by_q["warehouse rumble 138"]["fts_ms"] < by_q["warehouse rumble 138"]["like_ms"]
