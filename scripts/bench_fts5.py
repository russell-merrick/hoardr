"""100k-row SQLite FTS5 vs LIKE '%word%' search benchmark for Hoardr.

Usage:
    python scripts/bench_fts5.py
    python scripts/bench_fts5.py --rows 100000 --runs 7
"""

from __future__ import annotations

import argparse
import sqlite3
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hoarder.db import (
    EXCLUDED_CLAUSE,
    connect,
    ensure_fts5,
    init_db,
    text_search_clause,
)

PACKS = (
    "Warehouse_Techno_Vol1",
    "Berlin_Industrial_Tools",
    "Deep_House_Essentials",
    "Psytrance_Rolling_Lab",
    "Melodic_Afterlife_Pack",
    "Jungle_Breakbeats_94",
    "Minimal_Micro_Grooves",
    "Trance_Euphoria_2026",
    "Vocal_Chops_Boutique",
    "Acid_303_Sessions",
)
FOLDERS = (
    "Kicks/Hard",
    "Kicks/Rumble",
    "Bass/Rolling",
    "Bass/Sub",
    "Hats/Closed",
    "Hats/Open",
    "Synths/Leads",
    "Synths/Pads",
    "Vocals/Chops",
    "FX/Textures",
)
ROLES = (
    "kick",
    "bass",
    "hat",
    "clap",
    "lead",
    "pad",
    "vocal",
    "perc",
    "fx",
    "arp",
)
KEYS = ("Am", "Fm", "Cm", "Dm", "Gm", "C#m", "F#m", "Em", "C", "G")
BPMS = (122, 126, 128, 132, 136, 138, 140, 144, 172, 174)

BENCH_QUERIES = (
    "techno kick",
    "warehouse rumble 138",
    "vocal chop c#m",
    "psytrance rolling bass",
    "acid 303",
    "minimal micro",
    "needle_unicorn_99421",
)


def populate_synthetic_db(db_path: Path, n_rows: int = 100_000) -> tuple[float, float]:
    """Create a synthetic n_rows catalog DB. Returns (insert_sec, fts_rebuild_sec)."""
    init_db(db_path)
    conn = connect(db_path)
    try:
        # Drop triggers during bulk load and rebuild FTS once to measure clean index build time.
        conn.execute("DROP TRIGGER IF EXISTS samples_fts_ai")
        conn.execute("DROP TRIGGER IF EXISTS samples_fts_ad")
        conn.execute("DROP TRIGGER IF EXISTS samples_fts_au")
        conn.execute("DROP TABLE IF EXISTS samples_fts")
        conn.execute("DELETE FROM meta WHERE key = 'fts5_version'")

        t0 = time.perf_counter()
        batch: list[tuple] = []
        for i in range(n_rows):
            pack = PACKS[i % len(PACKS)]
            folder = FOLDERS[(i // 3) % len(FOLDERS)]
            role = ROLES[(i // 7) % len(ROLES)]
            key = KEYS[(i // 11) % len(KEYS)]
            bpm = BPMS[(i // 13) % len(BPMS)]
            if i == n_rows - 579:
                name = "TH_Needle_Unicorn_99421_138bpm_Fm.wav"
            else:
                name = f"{pack[:4].upper()}_{role.title()}_{bpm}bpm_{key}_{i:06d}.wav"
            path = f"C:/Samples/{pack}/{folder}/{name}"
            batch.append((path, name, ".wav", "curated", pack, f"{pack}/{folder}", 120_000, float(i), 2.0, key, float(bpm)))
            if len(batch) >= 5000:
                conn.executemany(
                    """
                    INSERT INTO samples (path, name, ext, root, pack, folder, size, mtime, duration, musical_key, bpm)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    batch,
                )
                batch.clear()
        if batch:
            conn.executemany(
                """
                INSERT INTO samples (path, name, ext, root, pack, folder, size, mtime, duration, musical_key, bpm)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                batch,
            )
        conn.commit()
        insert_sec = time.perf_counter() - t0

        t1 = time.perf_counter()
        ok = ensure_fts5(conn, force_rebuild=True)
        conn.commit()
        if not ok:
            raise RuntimeError("SQLite FTS5 trigram is not available")
        fts_sec = time.perf_counter() - t1
        return insert_sec, fts_sec
    finally:
        conn.close()


def _run_query(conn: sqlite3.Connection, q: str, *, use_fts: bool) -> int:
    text_clauses, params = text_search_clause(conn, q, use_fts=use_fts)
    where = " AND ".join(["1=1", EXCLUDED_CLAUSE, *text_clauses])
    total = conn.execute(f"SELECT COUNT(*) AS n FROM samples WHERE {where}", params).fetchone()["n"]
    conn.execute(
        f"SELECT id, name, pack, folder FROM samples WHERE {where} ORDER BY name COLLATE NOCASE ASC LIMIT 80",
        params,
    ).fetchall()
    return int(total)


def benchmark_db(db_path: Path, *, queries: tuple[str, ...] = BENCH_QUERIES, runs: int = 5) -> list[dict]:
    conn = connect(db_path)
    results: list[dict] = []
    try:
        for q in queries:
            # Warmup once
            fts_n = _run_query(conn, q, use_fts=True)
            like_n = _run_query(conn, q, use_fts=False)
            if fts_n != like_n:
                raise AssertionError(f"Count mismatch for {q!r}: FTS5={fts_n} vs LIKE={like_n}")

            fts_times: list[float] = []
            like_times: list[float] = []
            for _ in range(runs):
                t0 = time.perf_counter()
                _run_query(conn, q, use_fts=True)
                fts_times.append((time.perf_counter() - t0) * 1000.0)

                t1 = time.perf_counter()
                _run_query(conn, q, use_fts=False)
                like_times.append((time.perf_counter() - t1) * 1000.0)

            fts_med = statistics.median(fts_times)
            like_med = statistics.median(like_times)
            results.append(
                {
                    "query": q,
                    "matches": fts_n,
                    "fts_ms": round(fts_med, 2),
                    "like_ms": round(like_med, 2),
                    "speedup": round(like_med / max(fts_med, 0.001), 2),
                }
            )
    finally:
        conn.close()
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Benchmark Hoardr SQLite FTS5 vs LIKE search.")
    parser.add_argument("--rows", type=int, default=100_000, help="Number of synthetic sample rows")
    parser.add_argument("--runs", type=int, default=5, help="Timed iterations per query")
    args = parser.parse_args(argv)

    with tempfile.TemporaryDirectory(prefix="hoardr-fts-bench-") as tmp:
        db_path = Path(tmp) / "bench.db"
        insert_s, rebuild_s = populate_synthetic_db(db_path, n_rows=args.rows)
        size_mb = db_path.stat().st_size / (1024 * 1024)
        print(f"Populated {args.rows:,} rows in {insert_s:.2f}s | FTS5 rebuild: {rebuild_s:.2f}s | DB size: {size_mb:.1f} MB")
        print(f"{'Query':<26} {'Matches':>9} {'LIKE (ms)':>11} {'FTS5 (ms)':>11} {'Speedup':>9}")
        print("-" * 70)
        rows = benchmark_db(db_path, runs=args.runs)
        for r in rows:
            print(f"{r['query']:<26} {r['matches']:>9,} {r['like_ms']:>11.2f} {r['fts_ms']:>11.2f} {r['speedup']:>8.1f}x")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
