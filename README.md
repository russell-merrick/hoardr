# Hoardr

![Hoardr pixel-art studio](docs/hoardr-banner.jpg)

Most producers end up as sample hoarders with tens of thousands of samples and synth presets scattered across downloaded packs, user folders, and external drives. Finding the right kick or pad is only half the problem — once you find it, you still want to hear it in context, chop it into a new pattern, or throw a rough groove together before committing to a full DAW session.

Hoardr puts all three steps in one local studio app: **Browse**, **Resample**, and **Reroll**. It reads the folders already on your disk and never moves, renames, or deletes your files.

## What's inside

### Browse
Your sample and preset library in one searchable list.

- **Fast search and tagging:** Match words in the filename, folder, or pack in any order ("techno kick" finds kicks inside a Hard Techno pack). Filter by sound role (kick, clap, bass, 808, pad, keys, loop, and so on), exclude tags with `−`, combine genres, and narrow by length, BPM, or key.
- **Samples and Serum presets together:** Switch between **All**, **Samples**, and **Presets**. Hoardr indexes audio files alongside `.fxp` (Serum 1), `.SerumPreset`, `.vstpreset`, and `.adv` files. Clicking an uncached Serum preset renders a 1-bar preview on demand and caches it for next time.
- **Pitch, tempo, and repeat:** Pitch-shift to a target key (relative keys stay put), switch speed (`½×`, `1×`, `2×`), or set a Repeat grid from a 16th note up to 4 bars.
- **DAW drag and Hoarder Link:** Drag any row straight into Ableton (pitched, tempo-matched, and trimmed to your Repeat setting) or right-click to copy the modified WAV. Connect [Hoarder Link](plugins/hoarder-link/README.md) on a MIDI track in your DAW to lock previews to the live host tempo and playhead.
- **Bundles:** Drag samples and presets into named Bundles in the right sidebar (`Ctrl+Z` / `⌘Z` to undo). Bundles double as saved sessions for Reroll.
- **Hoard folder browser:** Open the folder icon in the header to browse indexed directories, reveal them in Explorer or Finder, or hide folders from search results without touching disk.
- **Keyboard shortcuts:** `Space` play/stop, `↑`/`↓` previous/next, `/` focus search, `F` favorite, `R` random match, `Esc` close menus.

### Resample
A live sample chopper and pitch-aware sequencer for turning any sound into a new loop.

- **One-click handoff:** Click **✂️ Resample** on the Browse player bar (or right-click a sample) to load it straight into Resample, or pull a random pitched sample from your library.
- **Chop, sequence, and bounce:** Detect pitch and transients, reshape the pattern with the sequencer and helm controls, audition live at your target BPM and key, and bounce the result back out.

### Reroll
A groove sketchpad and crate variation generator fed directly by your Hoardr library and Bundles.

- **Crate variations & groove templates:** Load a Bundle/Crate from Browse, pick a genre template (**Techno**, **Psytrance**, **House**, **DnB / Jungle**, **Minimal / Deep**, **Trance**), and spin rapid 4-bar variations using only the elements in your crate — starring winners as you audition.
- **Tied to Bundles:** Swap individual tracks, edit MIDI clips, lock tracks you like, and save the session back to your Bundle.
- **Export:** Bounce individual stems, MIDI clips, or the full loop to drop into your DAW.

### Studio-wide
- **Consistent themes:** Dark Deep House, Red Techno, Lo-Fi Sunset, Amber Jungle, Light House, Neon Trance, and Rainbow Hyperpop — plus font scaling (80% to 160%) — all share a single stylesheet (`themes.css`) and stay in sync across Browse, Resample, and Reroll.
- **Non-destructive catalog:** Everything lives in a local SQLite database (`library.db`) and `roots.json` (neither is tracked in git). Offline drives are skipped cleanly without wiping their catalog entries.

## Install

Download the latest release from [GitHub Releases](https://github.com/russell-merrick/hoardr/releases). Packaged builds bundle `ffmpeg` (with `librubberband`) and require no Python install.

- **Windows:** Run `Hoardr-Setup.exe` (per-user install, no admin/UAC prompt). The installer can also place `Hoarder Link.vst3` into `%LOCALAPPDATA%\Programs\Common\VST3` for DAW tempo/playhead sync. A portable `Hoardr-Windows-x64.zip` is also published.
- **macOS (Apple Silicon):** Open `Hoardr-macOS-arm64.dmg` and drag `Hoardr.app` into Applications. On launch, Hoardr syncs any bundled `Hoarder Link` VST3/AU plugins into `~/Library/Audio/Plug-Ins/`.

Packaged builds store your catalog (`library.db`), folder list (`roots.json`), bounces, and caches outside the app folder—`%LOCALAPPDATA%\Hoardr` on Windows and `~/Library/Application Support/Hoardr` on macOS—so app upgrades keep your Bundles and tags intact.

### Auto-updates

Packaged builds check GitHub Releases for newer versions and show an **Update** button in the top bar (or open **Settings → Check updates**). Clicking it downloads the signed Windows installer or macOS `.dmg` and applies the update in place.

## Run from source

Needs Python 3.12 and [ffmpeg](https://ffmpeg.org/) on `PATH` (used for pitch shifting, time stretching, and format transcoding). Serum preset rendering uses `dawdreamer` and an installed Serum / Serum 2 VST3 if present.

1. Copy `roots.example.json` to `roots.json` and list your sample and preset folders (`~` expands to your home directory), or add folders directly from the Hoard folder dialog in the UI. Keep the `downloads`, `curated`, and `user_library` IDs if you want duplicate priority (`downloads` beats `curated`, and both beat other folders). Leave DAW project folders out.
2. Install dependencies and start the server:

```powershell
python -m pip install -r requirements.txt
python -m hoarder
```

Or run `run.bat`, then open http://127.0.0.1:8770.

### App window launchers
- **Windows:** Run `launch.vbs` (or point a desktop shortcut at it). It starts the server if http://127.0.0.1:8770/api/status is down (restarting automatically if Python files changed) and opens a standalone Edge app window with no tabs or address bar, remembering window size and position. Closing the window leaves the server running.
- **macOS:** Double-click `Hoarder.app`. It starts the server the same way (using the local splash screen and restarting stale source servers) and opens an Edge or Chrome app window, falling back to your default browser. On first run you may need Right-click → Open, or `chmod +x Hoarder.app/Contents/MacOS/launcher`.

## How BPM and key parsing work

Tempo is read from the filename (`125bpm`, `125 BPM`, or a bare `125` on a loop). Key is read from the filename or folder (`Am`, `Amin`, `A minor`). A lone capital letter on a drum hit is treated as a take letter rather than a musical key.

## Privacy & telemetry

Hoardr sends lightweight, anonymous usage counts (app version, OS, CPU architecture, and feature totals such as launches, scans, rerolls, bounces, and exports) tied to a random local install UUID. It never sends sample names, filenames, folder paths, or personal data.

To opt out at any time:
- Uncheck **Anonymous usage stats** in **Settings**, or
- Set `HOARDR_NO_TELEMETRY=1` or `DO_NOT_TRACK=1` in your environment.

## License

The Hoardr app (Python server, web UI, and scripts) is MIT — see [LICENSE](LICENSE). The C++/JUCE plugin in [plugins/hoarder-link/](plugins/hoarder-link/LICENSE) is a separate binary communicating over localhost WebSocket and follows JUCE's licensing terms.
