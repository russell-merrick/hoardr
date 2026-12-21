# Hoarder Link

A browser preview plays on its own clock, so a loop auditioned outside your DAW never sits on the downbeat while the transport is running. **Hoarder Link** solves that: it is a lightweight VST3 and Audio Unit (AU) instrument plugin that reads the host's live tempo and playhead position and plays Hoardr's previews straight through a DAW track.

The plugin is the piece a desktop app cannot do by itself: read unsaved tempo changes and sample-accurate PPQ (*pulses per quarter note*, the DAW's beat position) from the host, and output audio inside the DAW's mixer and effects chain.

## How it works

```
DAW (Ableton Live, Logic Pro, FL Studio, Studio One, GarageBand)
  Hoarder Link (VST3 / AU instrument)
    reads host BPM, PPQ, play/record state, time signature, sample rate
    plays the rendered preview WAV on the host clock
        │
        │  localhost WebSocket (127.0.0.1:8771 only)
        ▼
Hoardr (Python server + web UI on 127.0.0.1:8770)
  hoarder/link.py
    renders pitch-shifted / tempo-matched WAV via ffmpeg + librubberband
    sends the WAV path and grid metadata to the plugin
```

The plugin does no time-stretching or key detection. Hoardr renders a WAV at the target key, stretch (`½×`, `1×`, `2×`), and project tempo, then hands the local file path to the plugin. The plugin loads the WAV off the audio thread and plays it inside `processBlock`, locking loops and note repeats directly to host PPQ while the transport is running. Host state is stored in atomics and sent back to Hoardr at ~20 Hz.

### Behavior

| Feature | Behavior |
|---|---|
| Tempo | Follows the live host BPM, including unsaved tempo changes. |
| Transport | Loops lock to the beat grid while playing; stopping the transport stops the preview and resumes it when you press play again. |
| Key & pitch | Controlled in Hoardr (`To key` and manual semitone shift). |
| Time stretch | Matched to host BPM plus `½×` / `1×` / `2×` in Hoardr. |
| One-shots & repeat | One-shots play once, or retrigger on the grid (`1/16`, `1/8`, `1/4`, `1/2`, `1bar`, `2bar`, `4bar`). |
| Drag & copy | Dragging from Browse drops the original file while linked; right-click Copy puts the pitched/stretched WAV on the clipboard. |
| Disconnect | Clicking the link indicator in Hoardr sends `clear` and switches previews back to the browser without unloading the plugin. |

One plugin instance owns the active link at a time; a newly loaded instance replaces the previous connection.

### Protocol (`127.0.0.1:8771`)

Plugin → Hoardr:
- `hello`: `format` (`vst3`, `au`, or `stand-in`), `host`, `session`
- `host`: `bpm`, `ppq`, `playing`, `recording`, `meter` (`[num, den]`), `sample_rate`
- `bye`: sent on plugin unload

Hoardr → Plugin:
- `preview`: `path` (local WAV), `loop` (bool), `beats` (float or null), `bpm` (float or null), `repeat` (rate string or null)
- `stop`: stop current playback
- `clear`: unload current clip when Hoardr disarms the link

The server rejects non-loopback connections (`hoarder/link.py`).

## Platforms & install paths

| | Windows 10+ | macOS 11+ |
|---|---|---|
| Formats | VST3 | VST3 and AU |
| Install path | `%LOCALAPPDATA%\Programs\Common\VST3` | `~/Library/Audio/Plug-Ins/VST3` and `~/Library/Audio/Plug-Ins/Components` |

No AAX build (Pro Tools is out of scope). Packaged Hoardr releases bundle the built plugins automatically: `Hoardr-Setup.exe` installs `Hoarder Link.vst3` on Windows, and `Hoardr.app` syncs both `Hoarder Link.vst3` and `Hoarder Link.component` into `~/Library/Audio/Plug-Ins/` on first launch per version.

## Building from source

Requires CMake 3.22+ and a C++17 compiler (Visual Studio on Windows, Xcode Command Line Tools on macOS). CMake fetches JUCE 9.0.5 automatically on first configure.

```powershell
cmake -S plugins/hoarder-link -B plugins/hoarder-link/build -DCMAKE_BUILD_TYPE=Release
cmake --build plugins/hoarder-link/build --config Release --parallel
```

By default (`HOARDER_LINK_COPY_AFTER_BUILD=ON`), the build copies the plugin directly into your user Plug-Ins folder. Pass `-DHOARDER_LINK_COPY_AFTER_BUILD=OFF` to skip that copy (as CI and release builds do).

To build and stage the plugin into `bundle/<target>/plugins/` for PyInstaller packaging:

```powershell
python scripts/bundle_deps.py --build-link --require-link
```

## Protocol stand-in

You can test the localhost WebSocket protocol without opening a DAW:

```powershell
python plugins/hoarder-link/standin.py --bpm 126 --playing
python plugins/hoarder-link/standin.py --bpm 126 --until-preview
```

`standin.py` sends `hello` and `host` at 20 Hz and validates that every `preview` message points to a real RIFF/WAVE file on disk.

## License

See [LICENSE](LICENSE) in this directory for the JUCE licensing notice covering the C++ plugin binary.
