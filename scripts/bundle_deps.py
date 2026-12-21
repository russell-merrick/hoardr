"""Stage platform dependencies (ffmpeg with librubberband + Hoarder Link plugin).

Stages into:
  bundle/<target>/bin/ffmpeg[.exe]
  bundle/<target>/plugins/Hoarder Link.vst3        (Windows & macOS, when built)
  bundle/<target>/plugins/Hoarder Link.component   (macOS, when built)

Usage:
  python scripts/bundle_deps.py --target windows-x64
  python scripts/bundle_deps.py --target darwin-arm64 --build-link --require-link
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USER_AGENT = "Hoarder-Builder/1.0"
PLUGIN_SOURCE_DIR = ROOT / "plugins" / "hoarder-link"

FFMPEG_URLS = {
    "windows-x64": "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip",
    "darwin-arm64": "https://ffmpeg.martin-riedl.de/redirect/latest/macos/arm64/release/ffmpeg.zip",
    "darwin-x64": "https://ffmpeg.martin-riedl.de/redirect/latest/macos/amd64/release/ffmpeg.zip",
}


def default_target() -> str:
    system = platform.system().lower()
    machine = platform.machine().lower()
    if system == "windows":
        return "windows-x64"
    if system == "darwin":
        return "darwin-arm64" if machine in {"arm64", "aarch64"} else "darwin-x64"
    raise SystemExit(f"Unsupported build host: {system}-{machine} (Windows and macOS only)")


def _download(url: str, dest: Path, *, token: str | None = None) -> None:
    headers = {"User-Agent": USER_AGENT}
    if token and "github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=240) as resp, dest.open("wb") as out:
        shutil.copyfileobj(resp, out, length=256 * 1024)


def _verify_ffmpeg_rubberband(ffmpeg_bin: Path) -> bool:
    if not ffmpeg_bin.is_file():
        return False
    try:
        proc = subprocess.run(
            [str(ffmpeg_bin), "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
        return proc.returncode == 0 and "rubberband" in (proc.stdout or "")
    except OSError:
        return False


def _bundle_macos_homebrew_ffmpeg(src: Path, bin_dir: Path) -> Path:
    """Copy Homebrew ffmpeg and relocate its dylibs into bin_dir/lib for standalone bundling."""
    dest = bin_dir / "ffmpeg"
    lib_dir = bin_dir / "lib"
    if lib_dir.exists():
        shutil.rmtree(lib_dir)
    shutil.copy2(src, dest)
    dest.chmod(0o755)

    dylibbundler = shutil.which("dylibbundler")
    if dylibbundler:
        lib_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                dylibbundler,
                "-od",
                "-b",
                "-x",
                str(dest),
                "-d",
                str(lib_dir),
                "-p",
                "@executable_path/lib/",
            ],
            check=True,
        )
        for dylib in sorted(lib_dir.glob("*.dylib")):
            dylib.chmod(0o755)
            subprocess.run(["codesign", "--force", "--sign", "-", str(dylib)], check=True)
    subprocess.run(["codesign", "--force", "--sign", "-", str(dest)], check=True)
    return dest


def stage_ffmpeg(target: str, bin_dir: Path, *, allow_system: bool = False) -> Path:
    bin_dir.mkdir(parents=True, exist_ok=True)
    exe_name = "ffmpeg.exe" if target.startswith("windows") else "ffmpeg"
    dest = bin_dir / exe_name

    if dest.is_file() and _verify_ffmpeg_rubberband(dest):
        print(f"[bundle] reusing staged {dest}")
        return dest

    if target.startswith("darwin") and sys.platform == "darwin":
        candidates = [
            "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg",
            "/usr/local/opt/ffmpeg-full/bin/ffmpeg",
            shutil.which("ffmpeg"),
            "/opt/homebrew/bin/ffmpeg",
            "/usr/local/bin/ffmpeg",
        ]
        sys_ff = next((c for c in candidates if c and Path(c).is_file() and _verify_ffmpeg_rubberband(Path(c))), None)
        if sys_ff:
            print(f"[bundle] bundling macOS ffmpeg with librubberband from {sys_ff}")
            _bundle_macos_homebrew_ffmpeg(Path(sys_ff), bin_dir)
            if not _verify_ffmpeg_rubberband(dest):
                raise SystemExit(f"Bundled {dest} failed librubberband verification after dylib relocation.")
            print(f"[bundle] verified librubberband in {dest}")
            return dest

    if allow_system:
        sys_ff = shutil.which("ffmpeg")
        if sys_ff and _verify_ffmpeg_rubberband(Path(sys_ff)):
            shutil.copy2(sys_ff, dest)
            print(f"[bundle] copied system ffmpeg with librubberband -> {dest}")
            return dest

    url = FFMPEG_URLS.get(target)
    if not url:
        raise SystemExit(f"No ffmpeg download URL configured for target: {target}")

    print(f"[bundle] downloading ffmpeg for {target} from {url}")
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "ffmpeg.zip"
        _download(url, archive, token=os.environ.get("GITHUB_TOKEN"))
        with zipfile.ZipFile(archive) as zf:
            match = None
            for info in zf.infolist():
                if info.is_dir():
                    continue
                if Path(info.filename).name.lower() == exe_name:
                    match = info
                    break
            if match is None:
                raise SystemExit(f"{exe_name} not found inside downloaded archive from {url}")
            with zf.open(match) as src, dest.open("wb") as out:
                shutil.copyfileobj(src, out, length=256 * 1024)

    if not target.startswith("windows"):
        dest.chmod(dest.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        if sys.platform == "darwin":
            subprocess.run(["xattr", "-dr", "com.apple.quarantine", str(dest)], check=False)

    if target == default_target():
        if not _verify_ffmpeg_rubberband(dest):
            raise SystemExit(f"Staged {dest} does not support the rubberband audio filter.")
        print(f"[bundle] verified librubberband in {dest}")
    return dest


def _copy_plugin_bundle(src: Path, dest: Path) -> None:
    if dest.exists():
        if dest.is_dir():
            shutil.rmtree(dest)
        else:
            dest.unlink()
    if src.is_dir():
        shutil.copytree(src, dest, symlinks=True)
    else:
        shutil.copy2(src, dest)


def _wanted_plugins(target: str) -> tuple[str, ...]:
    if target.startswith("windows"):
        return ("Hoarder Link.vst3",)
    return ("Hoarder Link.vst3", "Hoarder Link.component")


def build_hoarder_link(source_dir: Path = PLUGIN_SOURCE_DIR, *, copy_after_build: bool = False) -> Path:
    """Configure and build the in-repo Hoarder Link CMake project in Release mode."""
    if not (source_dir / "CMakeLists.txt").is_file():
        raise SystemExit(f"[bundle] Hoarder Link CMakeLists.txt not found in {source_dir}")
    build_dir = source_dir / "build"
    copy_flag = "ON" if copy_after_build else "OFF"
    print(f"[bundle] building Hoarder Link from {source_dir}")
    subprocess.run(
        [
            "cmake",
            "-S",
            str(source_dir),
            "-B",
            str(build_dir),
            f"-DHOARDER_LINK_COPY_AFTER_BUILD={copy_flag}",
            "-DCMAKE_BUILD_TYPE=Release",
        ],
        check=True,
    )
    subprocess.run(
        ["cmake", "--build", str(build_dir), "--config", "Release", "--parallel"],
        check=True,
    )
    return build_dir


def _stage_local_hoarder_link(target: str, plugins_dir: Path) -> list[Path]:
    staged: list[Path] = []
    override = os.environ.get("HOARDER_LINK_DIR")
    roots = (
        [Path(override)]
        if override
        else [
            PLUGIN_SOURCE_DIR / "build" / "HoarderLink_artefacts" / "Release",
            PLUGIN_SOURCE_DIR / "build" / "HoarderLink_artefacts",
            ROOT.parent / "hoarder-link" / "build" / "HoarderLink_artefacts" / "Release",
        ]
    )
    wanted = _wanted_plugins(target)
    found_names: set[str] = set()

    for base in roots:
        if len(found_names) == len(wanted):
            break
        try:
            if not base.is_dir():
                continue
        except OSError:
            continue
        for name in wanted:
            if name in found_names:
                continue
            for candidate in base.rglob(name):
                # Skip inner binary inside VST3/Contents/.../Hoarder Link.vst3
                if candidate.parent.name.lower() in {"x86_64-win", "macos"}:
                    continue
                if candidate.is_dir():
                    dest = plugins_dir / name
                    _copy_plugin_bundle(candidate, dest)
                    staged.append(dest)
                    found_names.add(name)
                    break
    return staged


def stage_hoarder_link(
    target: str,
    plugins_dir: Path,
    *,
    require: bool = False,
    build: bool = False,
) -> list[Path]:
    plugins_dir.mkdir(parents=True, exist_ok=True)
    if build:
        build_hoarder_link()

    wanted = _wanted_plugins(target)
    staged = _stage_local_hoarder_link(target, plugins_dir)
    for path in staged:
        print(f"[bundle] staged local plugin -> {path}")

    staged_names = {path.name for path in staged}
    missing = [name for name in wanted if name not in staged_names]
    if missing:
        msg = (
            f"[bundle] Hoarder Link plugin(s) not built locally ({', '.join(missing)}). "
            "Build plugins/hoarder-link with CMake or pass --build-link."
        )
        if require:
            raise SystemExit(msg)
        if not staged:
            print(f"[bundle] skipping Hoarder Link (not built locally; pass --build-link to build {PLUGIN_SOURCE_DIR})")
        else:
            print(msg)
    return staged


def main() -> int:
    parser = argparse.ArgumentParser(description="Stage bundled runtime binaries and plugins for Hoardr.")
    parser.add_argument("--target", default=default_target(), choices=sorted(FFMPEG_URLS))
    parser.add_argument("--allow-system-ffmpeg", action="store_true", help="Reuse system ffmpeg if it has librubberband")
    parser.add_argument("--skip-ffmpeg", action="store_true", help="Skip staging ffmpeg")
    parser.add_argument("--build-link", action="store_true", help="Build plugins/hoarder-link via CMake before staging")
    parser.add_argument("--require-link", action="store_true", help="Fail if Hoarder Link plugin(s) cannot be staged")
    args = parser.parse_args()

    out_root = ROOT / "bundle" / args.target
    if not args.skip_ffmpeg:
        stage_ffmpeg(args.target, out_root / "bin", allow_system=args.allow_system_ffmpeg)
    stage_hoarder_link(args.target, out_root / "plugins", require=args.require_link, build=args.build_link)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
