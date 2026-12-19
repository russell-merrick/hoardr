"""Boot-smoke test for a PyInstaller-packaged Hoardr executable (Windows & macOS).

Launches the frozen binary in an isolated temp HOARDER_DATA directory with
--no-browser on an ephemeral port, verifies key HTTP endpoints and bundled
ffmpeg/librubberband availability, then shuts the process down cleanly.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def default_executable() -> Path:
    if sys.platform == "win32":
        return ROOT / "dist" / "Hoardr" / "Hoardr.exe"
    if sys.platform == "darwin":
        return ROOT / "dist" / "Hoardr.app" / "Contents" / "MacOS" / "Hoardr"
    return ROOT / "dist" / "Hoardr" / "Hoardr"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _http_get(url: str, timeout: float = 5.0) -> tuple[int, bytes]:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return int(resp.status), resp.read()


def smoke_test(exe: Path, *, timeout: float = 30.0, require_ffmpeg: bool = True) -> None:
    if not exe.is_file():
        raise SystemExit(f"[smoke] packaged executable not found: {exe}")

    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryDirectory(prefix="hoardr-smoke-") as tmp:
        data_dir = Path(tmp) / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env["HOARDER_DATA"] = str(data_dir)
        env["HOARDR_NO_TELEMETRY"] = "1"
        env["PYTHONUTF8"] = "1"

        cmd = [str(exe), "--port", str(port), "--no-browser"]
        print(f"[smoke] launching: {' '.join(cmd)}")
        proc = subprocess.Popen(
            cmd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            deadline = time.monotonic() + timeout
            status_payload: dict | None = None
            last_err = ""
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    out = (proc.stdout.read() if proc.stdout else b"").decode("utf-8", "replace")
                    err = (proc.stderr.read() if proc.stderr else b"").decode("utf-8", "replace")
                    raise SystemExit(
                        f"[smoke] process exited early (rc={proc.returncode})\n"
                        f"--- stdout ---\n{out}\n--- stderr ---\n{err}"
                    )
                try:
                    code, raw = _http_get(f"{base}/api/status", timeout=2.0)
                    if code == 200:
                        status_payload = json.loads(raw.decode("utf-8"))
                        break
                except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
                    last_err = str(exc)
                    time.sleep(0.25)

            if status_payload is None:
                raise SystemExit(f"[smoke] timed out after {timeout:.0f}s waiting for /api/status ({last_err})")

            if not status_payload.get("version") or not status_payload.get("pid"):
                raise SystemExit(f"[smoke] unexpected /api/status payload: {status_payload}")
            print(f"[smoke] /api/status OK (version={status_payload['version']}, pid={status_payload['pid']})")

            for route in ("/", "/views/resample", "/views/reroll", "/static/themes.css", "/static/splash.html"):
                code, body = _http_get(f"{base}{route}", timeout=5.0)
                if code != 200 or not body:
                    raise SystemExit(f"[smoke] GET {route} failed: status={code}, bytes={len(body)}")
                print(f"[smoke] GET {route} OK ({len(body)} bytes)")

            code, raw = _http_get(f"{base}/api/resample/health", timeout=5.0)
            health = json.loads(raw.decode("utf-8"))
            if code != 200 or not health.get("ok"):
                raise SystemExit(f"[smoke] /api/resample/health failed: {health}")
            if require_ffmpeg and health.get("stretch") != "ffmpeg-rubberband":
                raise SystemExit(f"[smoke] expected bundled ffmpeg-rubberband, got: {health}")
            print(f"[smoke] /api/resample/health OK ({health})")

            code, raw = _http_get(f"{base}/api/reroll/templates", timeout=5.0)
            tpls = json.loads(raw.decode("utf-8"))
            if code != 200 or not tpls.get("ok") or not tpls.get("templates"):
                raise SystemExit(f"[smoke] /api/reroll/templates failed: {tpls}")
            print(f"[smoke] /api/reroll/templates OK ({len(tpls['templates'])} templates)")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke-test a packaged Hoardr binary.")
    parser.add_argument("--exe", type=Path, default=default_executable(), help="Path to packaged executable")
    parser.add_argument("--timeout", type=float, default=30.0, help="Seconds to wait for startup")
    parser.add_argument("--allow-no-ffmpeg", action="store_true", help="Do not fail if ffmpeg-rubberband is missing")
    args = parser.parse_args(argv)
    smoke_test(args.exe, timeout=args.timeout, require_ffmpeg=not args.allow_no_ffmpeg)
    print("[smoke] PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
