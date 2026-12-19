"""Desktop window launcher, stdio setup, and plugin sync for packaged Hoarder builds (Windows & macOS)."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any

from hoarder import __version__
from hoarder.paths import (
    browser_profile_dir,
    bundled_plugins_dir,
    is_frozen,
    log_file_path,
    static_dir,
    user_data_root,
    window_state_path,
)

DEFAULT_PORT = 8770


def ensure_stdio() -> None:
    """Windowless PyInstaller builds on Windows set sys.stdout/stderr to None; uvicorn needs streams."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    stream = None
    try:
        stream = open(log_file_path(), "a", encoding="utf-8", errors="replace")
    except OSError:
        stream = open(os.devnull, "w", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream


def is_server_alive(port: int = DEFAULT_PORT, timeout: float = 0.45) -> bool:
    # Fast TCP pre-check avoids Windows' slow ~0.75-2s HTTP refusal when nothing is listening.
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=min(timeout, 0.12)):
            pass
    except OSError:
        return False
    url = f"http://127.0.0.1:{port}/api/status"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def splash_url(port: int = DEFAULT_PORT) -> str:
    """Return a local file:// URL for the startup splash page that polls and redirects to the app."""
    splash = static_dir() / "splash.html"
    if splash.is_file():
        return f"{splash.as_uri()}?port={port}"
    return f"http://127.0.0.1:{port}"


def save_window_state(payload: dict[str, Any], path: Path | None = None) -> dict[str, Any]:
    """Persist app window bounds, maximized, fullscreen flags, and optional Win32 normal rect."""
    target = path if path is not None else window_state_path()
    clean: dict[str, Any] = {
        "fullscreen": bool(payload.get("fullscreen")),
        "maximized": bool(payload.get("maximized")),
    }
    for key in ("width", "height", "left", "top"):
        val = payload.get(key)
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            clean[key] = int(round(val))
    raw_rect = payload.get("win32_rect")
    if isinstance(raw_rect, dict):
        coords: dict[str, int] = {}
        for k in ("left", "top", "right", "bottom"):
            v = raw_rect.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                coords[k] = int(round(v))
        if (
            len(coords) == 4
            and (coords["right"] - coords["left"]) >= 320
            and (coords["bottom"] - coords["top"]) >= 240
        ):
            clean["win32_rect"] = coords
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(clean, indent=2) + "\n", encoding="utf-8")
    except OSError:
        pass
    return clean


def _win32_visible_chrome_windows() -> list[tuple[int, int, str]]:
    """Return [(hwnd, pid, title)] for visible top-level Chromium app windows on Windows."""
    if sys.platform != "win32":
        return []
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        results: list[tuple[int, int, str]] = []
        enum_proc_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _cb(hwnd: int, _lparam: int) -> bool:
            if not user32.IsWindowVisible(hwnd):
                return True
            cls_buf = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(hwnd, cls_buf, 64)
            if cls_buf.value != "Chrome_WidgetWin_1":
                return True
            title_len = user32.GetWindowTextLengthW(hwnd)
            title = ""
            if title_len > 0:
                title_buf = ctypes.create_unicode_buffer(title_len + 1)
                user32.GetWindowTextW(hwnd, title_buf, title_len + 1)
                title = title_buf.value
            pid = wintypes.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            results.append((int(hwnd), int(pid.value), title))
            return True

        user32.EnumWindows(enum_proc_t(_cb), 0)
        return results
    except Exception:
        return []


def capture_native_window_state() -> dict[str, Any] | None:
    """Read exact Win32 maximized state and normal rect for the standalone Hoardr app window."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class _POINT(ctypes.Structure):
            _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

        class _RECT(ctypes.Structure):
            _fields_ = [
                ("left", wintypes.LONG),
                ("top", wintypes.LONG),
                ("right", wintypes.LONG),
                ("bottom", wintypes.LONG),
            ]

        class _WINDOWPLACEMENT(ctypes.Structure):
            _fields_ = [
                ("length", wintypes.UINT),
                ("flags", wintypes.UINT),
                ("showCmd", wintypes.UINT),
                ("ptMinPosition", _POINT),
                ("ptMaxPosition", _POINT),
                ("rcNormalPosition", _RECT),
            ]

        windows = _win32_visible_chrome_windows()
        target_hwnd = next(
            (hwnd for hwnd, _pid, title in windows if title.strip().lower() == "hoardr"),
            None,
        )
        if not target_hwnd:
            return None

        user32 = ctypes.windll.user32
        wp = _WINDOWPLACEMENT()
        wp.length = ctypes.sizeof(_WINDOWPLACEMENT)
        if not user32.GetWindowPlacement(target_hwnd, ctypes.byref(wp)):
            return None

        # SW_SHOWMAXIMIZED = 3; SW_SHOWMINIMIZED = 2 with WPF_RESTORETOMAXIMIZED = 0x0002
        maximized = (wp.showCmd == 3) or (wp.showCmd == 2 and bool(wp.flags & 0x0002))
        rect = wp.rcNormalPosition
        out: dict[str, Any] = {"maximized": bool(maximized)}
        if (rect.right - rect.left) >= 320 and (rect.bottom - rect.top) >= 240:
            out["win32_rect"] = {
                "left": int(rect.left),
                "top": int(rect.top),
                "right": int(rect.right),
                "bottom": int(rect.bottom),
            }
        return out
    except Exception:
        return None


def _apply_windows_placement(proc_pid: int | None, before_hwnds: set[int], state: dict[str, Any]) -> None:
    """Wait for the newly opened Chromium --app window and apply Win32 maximize/bounds.

    Edge/Chrome --app= mode ignores --start-maximized and often lets cached Preferences
    override --window-size, so applying Win32 placement guarantees faithful restoration.
    """
    if sys.platform != "win32" or not state:
        return
    try:
        import ctypes
        from ctypes import wintypes

        class _POINT(ctypes.Structure):
            _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

        class _RECT(ctypes.Structure):
            _fields_ = [
                ("left", wintypes.LONG),
                ("top", wintypes.LONG),
                ("right", wintypes.LONG),
                ("bottom", wintypes.LONG),
            ]

        class _WINDOWPLACEMENT(ctypes.Structure):
            _fields_ = [
                ("length", wintypes.UINT),
                ("flags", wintypes.UINT),
                ("showCmd", wintypes.UINT),
                ("ptMinPosition", _POINT),
                ("ptMaxPosition", _POINT),
                ("rcNormalPosition", _RECT),
            ]

        user32 = ctypes.windll.user32
        deadline = time.monotonic() + 6.0
        target_hwnd: int | None = None
        while time.monotonic() < deadline:
            for hwnd, pid, title in _win32_visible_chrome_windows():
                if hwnd in before_hwnds:
                    continue
                low = title.strip().lower()
                if (proc_pid and pid == proc_pid) or low == "hoardr" or "127.0.0.1:8770" in low or "splash.html" in low:
                    target_hwnd = hwnd
                    break
            if target_hwnd:
                break
            time.sleep(0.04)

        if not target_hwnd:
            return

        def _set_placement(show_cmd: int, rect_dict: dict[str, Any] | None) -> None:
            if isinstance(rect_dict, dict):
                try:
                    wp = _WINDOWPLACEMENT()
                    wp.length = ctypes.sizeof(_WINDOWPLACEMENT)
                    if user32.GetWindowPlacement(target_hwnd, ctypes.byref(wp)):
                        wp.showCmd = show_cmd
                        wp.rcNormalPosition.left = int(rect_dict["left"])
                        wp.rcNormalPosition.top = int(rect_dict["top"])
                        wp.rcNormalPosition.right = int(rect_dict["right"])
                        wp.rcNormalPosition.bottom = int(rect_dict["bottom"])
                        user32.SetWindowPlacement(target_hwnd, ctypes.byref(wp))
                        return
                except Exception:
                    pass
            user32.ShowWindow(target_hwnd, show_cmd)

        rect_dict = state.get("win32_rect") if isinstance(state.get("win32_rect"), dict) else None
        if state.get("fullscreen"):
            user32.SetForegroundWindow(target_hwnd)
            return
        if state.get("maximized"):
            _set_placement(3, rect_dict)  # SW_SHOWMAXIMIZED
            time.sleep(0.18)
            if not user32.IsZoomed(target_hwnd):
                user32.ShowWindow(target_hwnd, 3)
            user32.SetForegroundWindow(target_hwnd)
            return
        if rect_dict:
            _set_placement(1, rect_dict)  # SW_SHOWNORMAL
            time.sleep(0.18)
            if user32.IsZoomed(target_hwnd):
                _set_placement(1, rect_dict)
    except Exception:
        return


def load_window_state(path: Path | None = None) -> dict[str, Any] | None:
    target = path if path is not None else window_state_path()
    if not target.is_file():
        return None
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _read_chromium_placement(profile: Path) -> dict[str, Any] | None:
    """Read saved placement from Edge/Chrome's Default/Preferences as a fallback."""
    prefs = profile / "Default" / "Preferences"
    if not prefs.is_file():
        return None
    try:
        data = json.loads(prefs.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return None
    browser = data.get("browser") if isinstance(data, dict) else None
    if not isinstance(browser, dict):
        return None
    app_places = browser.get("app_window_placement")
    candidate: dict[str, Any] | None = None
    if isinstance(app_places, dict) and app_places:
        for key, val in app_places.items():
            if isinstance(val, dict) and ("127.0.0.1" in str(key) or "localhost" in str(key)):
                candidate = val
                break
        if candidate is None:
            first = next((v for v in app_places.values() if isinstance(v, dict)), None)
            candidate = first
    if candidate is None and isinstance(browser.get("window_placement"), dict):
        candidate = browser["window_placement"]
    if not isinstance(candidate, dict):
        return None
    out: dict[str, Any] = {"maximized": bool(candidate.get("maximized"))}
    left = candidate.get("left")
    top = candidate.get("top")
    right = candidate.get("right")
    bottom = candidate.get("bottom")
    if all(isinstance(v, (int, float)) for v in (left, top, right, bottom)):
        w = int(round(right - left))
        h = int(round(bottom - top))
        if w >= 320 and h >= 240:
            out.update({"left": int(round(left)), "top": int(round(top)), "width": w, "height": h})
    return out


def saved_window_args(profile: Path, state_path: Path | None = None) -> list[str]:
    """Build Chromium window size/position/maximized/fullscreen CLI args from saved state."""
    state = load_window_state(state_path) or _read_chromium_placement(profile)
    if not state:
        return ["--window-size=1280,800"]
    if state.get("fullscreen"):
        return ["--start-fullscreen"]
    if state.get("maximized"):
        return ["--start-maximized"]
    w = state.get("width")
    h = state.get("height")
    if isinstance(w, int) and isinstance(h, int) and w >= 320 and h >= 240:
        args = [f"--window-size={w},{h}"]
        left = state.get("left")
        top = state.get("top")
        if isinstance(left, int) and isinstance(top, int):
            args.append(f"--window-position={left},{top}")
        return args
    return ["--window-size=1280,800"]


def open_app_window(url: str, *, wait_for_window: bool = False) -> None:
    """Open Hoarder as a standalone chromeless app window in Edge or Chrome, remembering window geometry."""
    profile = browser_profile_dir()
    profile.mkdir(parents=True, exist_ok=True)
    state = load_window_state() or _read_chromium_placement(profile)
    size_args = saved_window_args(profile)

    if sys.platform == "win32":
        candidates = [
            Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            Path(os.environ.get("ProgramFiles", "")) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            Path(os.environ.get("ProgramFiles", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
            Path(os.environ.get("ProgramFiles(x86)", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "Application" / "chrome.exe",
        ]
        exe: str | None = next((str(p) for p in candidates if p.is_file()), None)
        if not exe:
            exe = shutil.which("msedge") or shutil.which("chrome")
        if exe:
            before_hwnds = {hwnd for hwnd, _pid, _title in _win32_visible_chrome_windows()}
            args = [
                exe,
                f"--app={url}",
                f"--user-data-dir={profile}",
                "--disable-extensions",
                "--no-first-run",
                "--no-default-browser-check",
                *size_args,
            ]
            startupinfo = None
            if state and state.get("maximized") and not state.get("fullscreen"):
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 3  # SW_MAXIMIZE
            try:
                proc = subprocess.Popen(
                    args,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    startupinfo=startupinfo,
                    creationflags=getattr(subprocess, "DETACHED_PROCESS", 0x00000008),
                )
                if state and (state.get("maximized") or state.get("fullscreen") or state.get("win32_rect")):
                    if wait_for_window:
                        _apply_windows_placement(proc.pid, before_hwnds, state)
                    else:
                        threading.Thread(
                            target=_apply_windows_placement,
                            args=(proc.pid, before_hwnds, state),
                            daemon=True,
                        ).start()
                return
            except OSError:
                pass
    elif sys.platform == "darwin":
        candidates = [
            Path("/Applications/Microsoft Edge.app"),
            Path.home() / "Applications/Microsoft Edge.app",
            Path("/Applications/Google Chrome.app"),
            Path.home() / "Applications/Google Chrome.app",
        ]
        browser = next((str(p) for p in candidates if p.is_dir()), None)
        if browser:
            args = [
                "open",
                "-na",
                browser,
                "--args",
                f"--app={url}",
                f"--user-data-dir={profile}",
                "--disable-extensions",
                "--no-first-run",
                "--no-default-browser-check",
                *size_args,
            ]
            try:
                subprocess.Popen(
                    args,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return
            except OSError:
                pass

    webbrowser.open(url)


def sync_bundled_plugins_macos() -> None:
    """On macOS frozen builds, copy bundled Hoarder Link VST3/AU plugins into user Plug-Ins folders once per version."""
    if sys.platform != "darwin" or not is_frozen():
        return
    src_root = bundled_plugins_dir()
    if not src_root.is_dir():
        return
    stamp_file = user_data_root() / "plugins-synced-version.txt"
    if stamp_file.is_file():
        try:
            if stamp_file.read_text(encoding="utf-8").strip() == __version__:
                return
        except OSError:
            pass

    targets = (
        ("Hoarder Link.vst3", Path.home() / "Library" / "Audio" / "Plug-Ins" / "VST3" / "Hoarder Link.vst3"),
        ("Hoarder Link.component", Path.home() / "Library" / "Audio" / "Plug-Ins" / "Components" / "Hoarder Link.component"),
    )
    copied_any = False
    for name, dest in targets:
        src = src_root / name
        if not src.exists():
            continue
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(src, dest, symlinks=True)
            copied_any = True
        except OSError:
            pass

    if copied_any:
        try:
            stamp_file.parent.mkdir(parents=True, exist_ok=True)
            stamp_file.write_text(__version__, encoding="utf-8")
        except OSError:
            pass


def pick_folder_dialog(prompt: str = "Choose a sample or preset folder for Hoarder") -> str | None:
    """Open a native OS folder picker on Windows or macOS. Returns chosen path or None if cancelled."""
    if sys.platform == "win32":
        ps_script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$dlg = New-Object System.Windows.Forms.FolderBrowserDialog; "
            f"$dlg.Description = '{prompt.replace(chr(39), chr(39)*2)}'; "
            "$dlg.UseDescriptionForTitle = $true; "
            "$top = New-Object System.Windows.Forms.Form; "
            "$top.TopMost = $true; "
            "if ($dlg.ShowDialog($top) -eq [System.Windows.Forms.DialogResult]::OK) { "
            "Write-Output $dlg.SelectedPath }"
        )
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-STA", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        chosen = (proc.stdout or "").strip()
        return chosen or None

    if sys.platform == "darwin":
        osa = f'POSIX path of (choose folder with prompt "{prompt.replace(chr(34), "")}")'
        proc = subprocess.run(
            ["osascript", "-e", osa],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            check=False,
        )
        if proc.returncode != 0:
            return None
        chosen = (proc.stdout or "").strip().rstrip("/")
        return chosen or None

    return None
