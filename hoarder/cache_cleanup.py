"""Bounded retention and cleanup for Hoardr temporary files and render caches.

Keeps three unbounded growth areas in check without ever touching user sample files:
- Resampler uploaded session directories and in-memory session registry entries
- `%TEMP%/hoarder-link` preview/bounce WAVs
- `cache/serum` offline Serum render WAVs and state conversions
"""

from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from hoarder.paths import serum_cache_dir

DEFAULT_RESAMPLE_SESSION_TTL_S = 3600.0
DEFAULT_RESAMPLE_MAX_SESSIONS = 24

DEFAULT_LINK_MAX_FILES = 64
DEFAULT_LINK_MAX_BYTES = 256 * 1024 * 1024
DEFAULT_LINK_MAX_AGE_S = 7 * 86400.0

DEFAULT_SERUM_MAX_FILES = 200
DEFAULT_SERUM_MAX_BYTES = 512 * 1024 * 1024
DEFAULT_SERUM_MAX_AGE_S = 30 * 86400.0


def default_link_temp_dir() -> Path:
    return Path(tempfile.gettempdir()) / "hoarder-link"


def default_resample_sessions_dir() -> Path:
    return Path(tempfile.gettempdir()) / "hoarder-resample-sessions"


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except (OSError, ValueError):
        return False


def _safe_rmtree(path: Path) -> bool:
    try:
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
            return not path.exists()
        if path.is_file():
            path.unlink(missing_ok=True)
            return not path.exists()
    except OSError:
        return False
    return False


def _prune_files_in_dir(
    directory: Path,
    *,
    pattern: str | None = None,
    max_files: int,
    max_bytes: int,
    max_age_sec: float,
    now: float | None = None,
) -> dict[str, int]:
    """Prune files in `directory` by age, count, and total byte size (oldest mtime first)."""
    if not directory.is_dir():
        return {"removed": 0, "freed_bytes": 0, "kept": 0}

    ts_now = time.time() if now is None else float(now)
    entries: list[tuple[float, int, Path]] = []
    iterator = directory.glob(pattern) if pattern else directory.rglob("*")
    for item in iterator:
        if not item.is_file():
            continue
        try:
            st = item.stat()
        except OSError:
            continue
        entries.append((st.st_mtime, st.st_size, item))

    # Newest first so recent files always survive caps.
    entries.sort(key=lambda row: row[0], reverse=True)

    removed = 0
    freed = 0
    kept = 0
    total_bytes = 0

    for mtime, size, path in entries:
        too_old = max_age_sec >= 0 and (ts_now - mtime) > max_age_sec
        over_count = max_files >= 0 and kept >= max_files
        over_bytes = max_bytes >= 0 and kept > 0 and (total_bytes + size) > max_bytes
        if too_old or over_count or over_bytes:
            try:
                path.unlink()
                removed += 1
                freed += size
            except OSError:
                # File may be locked by a DAW; keep accounting accurate and move on.
                kept += 1
                total_bytes += size
        else:
            kept += 1
            total_bytes += size

    return {"removed": removed, "freed_bytes": freed, "kept": kept}


def prune_resample_sessions(
    sessions_dir: Path | None = None,
    registry: dict[str, dict[str, Any]] | None = None,
    *,
    max_age_sec: float = DEFAULT_RESAMPLE_SESSION_TTL_S,
    max_sessions: int = DEFAULT_RESAMPLE_MAX_SESSIONS,
    now: float | None = None,
) -> dict[str, int]:
    """Expire stale in-memory Resampler sessions and orphaned upload temp directories."""
    root = sessions_dir if sessions_dir is not None else default_resample_sessions_dir()
    ts_now = time.time() if now is None else float(now)
    expired_mem = 0
    removed_dirs = 0

    active_dirs: set[Path] = set()
    if registry is not None:
        # Sort newest-accessed first so we evict the stalest sessions when over capacity.
        ordered = sorted(
            registry.items(),
            key=lambda kv: float(kv[1].get("last_access") or kv[1].get("created_at") or 0.0),
            reverse=True,
        )
        kept = 0
        for sid, entry in ordered:
            last_ts = float(entry.get("last_access") or entry.get("created_at") or ts_now)
            too_old = max_age_sec >= 0 and (ts_now - last_ts) > max_age_sec
            over_cap = max_sessions >= 0 and kept >= max_sessions
            if too_old or over_cap:
                registry.pop(sid, None)
                expired_mem += 1
                upload_dir = entry.get("upload_dir")
                if upload_dir:
                    up = Path(upload_dir)
                    if _is_within(up, root) and up.resolve() != root.resolve():
                        if _safe_rmtree(up):
                            removed_dirs += 1
            else:
                kept += 1
                upload_dir = entry.get("upload_dir")
                if upload_dir:
                    try:
                        active_dirs.add(Path(upload_dir).resolve())
                    except OSError:
                        pass

    # Clean up orphaned upload folders left on disk (e.g. from prior server runs).
    if root.is_dir():
        disk_dirs: list[tuple[float, Path]] = []
        for child in root.iterdir():
            if not child.is_dir():
                continue
            try:
                resolved = child.resolve()
                if resolved in active_dirs:
                    continue
                disk_dirs.append((child.stat().st_mtime, child))
            except OSError:
                continue
        disk_dirs.sort(key=lambda row: row[0], reverse=True)
        kept_disk = len(active_dirs)
        for mtime, child in disk_dirs:
            too_old = max_age_sec >= 0 and (ts_now - mtime) > max_age_sec
            over_cap = max_sessions >= 0 and kept_disk >= max_sessions
            if too_old or over_cap:
                if _safe_rmtree(child):
                    removed_dirs += 1
            else:
                kept_disk += 1

    return {"expired_sessions": expired_mem, "removed_dirs": removed_dirs}


def prune_link_temp_wavs(
    link_dir: Path | None = None,
    *,
    max_files: int = DEFAULT_LINK_MAX_FILES,
    max_bytes: int = DEFAULT_LINK_MAX_BYTES,
    max_age_sec: float = DEFAULT_LINK_MAX_AGE_S,
    now: float | None = None,
) -> dict[str, int]:
    """Cap `%TEMP%/hoarder-link/*.wav` by age, count, and total size."""
    directory = link_dir if link_dir is not None else default_link_temp_dir()
    return _prune_files_in_dir(
        directory,
        pattern="*.wav",
        max_files=max_files,
        max_bytes=max_bytes,
        max_age_sec=max_age_sec,
        now=now,
    )


def prune_serum_cache(
    cache_dir: Path | None = None,
    *,
    max_files: int = DEFAULT_SERUM_MAX_FILES,
    max_bytes: int = DEFAULT_SERUM_MAX_BYTES,
    max_age_sec: float = DEFAULT_SERUM_MAX_AGE_S,
    now: float | None = None,
) -> dict[str, int]:
    """Cap `cache/serum` render artifacts by age, count, and total size."""
    directory = cache_dir if cache_dir is not None else serum_cache_dir()
    return _prune_files_in_dir(
        directory,
        pattern=None,
        max_files=max_files,
        max_bytes=max_bytes,
        max_age_sec=max_age_sec,
        now=now,
    )


def cleanup_all_caches(
    *,
    link_dir: Path | None = None,
    sessions_dir: Path | None = None,
    serum_dir: Path | None = None,
) -> dict[str, dict[str, int]]:
    """Run startup retention cleanup across all Hoardr temp and cache directories."""
    return {
        "resample_sessions": prune_resample_sessions(sessions_dir=sessions_dir),
        "link_wavs": prune_link_temp_wavs(link_dir=link_dir),
        "serum_cache": prune_serum_cache(cache_dir=serum_dir),
    }
