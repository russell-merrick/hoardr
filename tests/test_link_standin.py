"""Tests for the in-repo Hoarder Link stand-in and plugin staging helper."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from scripts import bundle_deps

ROOT = Path(__file__).resolve().parents[1]
STANDIN_PATH = ROOT / "plugins" / "hoarder-link" / "standin.py"


def _load_standin():
    spec = importlib.util.spec_from_file_location("hoarder_link_standin", STANDIN_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_standin_protocol_constants_match_server() -> None:
    from hoarder import link

    standin = _load_standin()
    assert standin.FORMATS == link.FORMATS
    assert standin.REPEATS == link.REPEATS


def test_standin_check_preview_accepts_a_wav(tmp_path: Path) -> None:
    standin = _load_standin()
    path = tmp_path / "kick.wav"
    path.write_bytes(b"RIFF" + b"\x00\x00\x00\x00" + b"WAVE" + b"rest")
    found = standin.check_preview(
        {"type": "preview", "path": str(path), "loop": False, "beats": 1, "repeat": None}
    )
    assert found == path


def test_standin_check_preview_rejects_missing_or_non_wav(tmp_path: Path) -> None:
    standin = _load_standin()
    other = tmp_path / "kick.aif"
    other.write_bytes(b"FORM")
    with pytest.raises(ValueError):
        standin.check_preview({"type": "preview", "path": str(other), "loop": False, "beats": None, "repeat": None})
    wav = tmp_path / "not.wav"
    wav.write_bytes(b"not-a-wav-file!!")
    with pytest.raises(ValueError):
        standin.check_preview({"type": "preview", "path": str(wav), "loop": True, "beats": None, "repeat": "1/16"})


def test_stage_hoarder_link_windows_and_macos(tmp_path: Path, monkeypatch) -> None:
    artefacts = tmp_path / "plugins" / "hoarder-link" / "build" / "HoarderLink_artefacts" / "Release"
    vst3_inner = artefacts / "VST3" / "Hoarder Link.vst3" / "Contents" / "x86_64-win"
    vst3_inner.mkdir(parents=True)
    (vst3_inner / "Hoarder Link.vst3").write_bytes(b"MZ-fake-dll")
    au_inner = artefacts / "AU" / "Hoarder Link.component" / "Contents" / "MacOS"
    au_inner.mkdir(parents=True)
    (au_inner / "Hoarder Link").write_bytes(b"mach-o-fake")

    monkeypatch.delenv("HOARDER_LINK_DIR", raising=False)
    monkeypatch.setattr(bundle_deps, "PLUGIN_SOURCE_DIR", tmp_path / "plugins" / "hoarder-link")
    monkeypatch.setattr(bundle_deps, "ROOT", tmp_path)

    win_out = tmp_path / "out-win"
    win_staged = bundle_deps.stage_hoarder_link("windows-x64", win_out, require=True)
    assert [p.name for p in win_staged] == ["Hoarder Link.vst3"]
    assert (win_out / "Hoarder Link.vst3" / "Contents" / "x86_64-win" / "Hoarder Link.vst3").is_file()

    mac_out = tmp_path / "out-mac"
    mac_staged = bundle_deps.stage_hoarder_link("darwin-arm64", mac_out, require=True)
    assert {p.name for p in mac_staged} == {"Hoarder Link.vst3", "Hoarder Link.component"}
    assert (mac_out / "Hoarder Link.component" / "Contents" / "MacOS" / "Hoarder Link").is_file()


def test_stage_hoarder_link_require_fails_when_missing(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("HOARDER_LINK_DIR", raising=False)
    monkeypatch.setattr(bundle_deps, "PLUGIN_SOURCE_DIR", tmp_path / "plugins" / "hoarder-link")
    monkeypatch.setattr(bundle_deps, "ROOT", tmp_path)

    assert bundle_deps.stage_hoarder_link("windows-x64", tmp_path / "out-opt", require=False) == []
    with pytest.raises(SystemExit):
        bundle_deps.stage_hoarder_link("windows-x64", tmp_path / "out-req", require=True)
