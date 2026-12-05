# Live Wallpaper Dashboard

A small PyQt6 gallery for the Steam Wallpaper Engine workshop library on this
machine. It replaces digging through `steamapps/workshop/content/431960` to find
which wallpaper has which ID.

Installed at `~/.local/share/live-wallpaper-dashboard/`. The menu and panel
applet launch it through `~/.local/bin/live-wallpaper-dashboard`.

## What it shows

- Every wallpaper as a visual card with thumbnail, title, workshop ID, type badge (scene/video/web), and audio indicator.
- The active wallpaper highlighted with a green dot.
- Mute and volume (0–100) controls in the detail pane for wallpapers with bundled audio. Audio is detected from `scene.pkg` and video tracks.
- Per-wallpaper FPS override (1–240) with apply/reset and quick presets (30, 60, 120, 144, 200, 240).
- Wheel scrolling moves a fixed 200 px per notch.

## What it does

- **Set as wallpaper** calls the existing `live-wallpaper set <id>` CLI, which
  writes the selection file and restarts `linux-wallpaperengine.service`.
- **Live preview** starts the real engine in a separate normal window at 30 fps,
  using that wallpaper's saved mute and volume. It costs GPU only while that
  window is open. Close it or press the button again.
- **Sound / Mute / Volume / Apply** saves a per-wallpaper audio setting through
  `live-wallpaper audio <id> set <on|off> <0-100>`. For the active wallpaper it
  sends a volume hotswap through the engine's control file, so the wallpaper
  does not restart. An open Live preview gets the same hotswap without a new
  window. Values outside 0-100 are rejected. The engine uses 0-128 internally;
  the UI and CLI use 0-100 with automatic conversion.
- **Folder** opens the wallpaper's workshop folder in the file manager.
- **Copy ID** puts the workshop ID on the clipboard.

## UI

Modern dark theme with elevated panels, custom wallpaper cards, collapsible section cards for Audio/FPS, refined typography, consistent 8px spacing grid, hover/pressed/focus states on all interactive elements, and a clean status bar.

**Themes** — 8 built-in themes (Default, GitHub Dark, Dracula, Nord, Catppuccin Mocha, Tokyo Night, Gruvbox, Rose Pine) selectable from the filter bar. Preference persists in `~/.cache/live-wallpaper-dashboard/theme.json`.

**Quick presets** — FPS (30/60/120/144/200/240) and Volume (0/25/50/75/100) buttons under each section.

No new services, no network, no telemetry, no extra packages. PyQt6 is already
installed for the MSI keyboard GUI.

## Run

```bash
live-wallpaper-dashboard
```

Or launch **Live Wallpaper Dashboard** from the Cinnamon menu.

## Verify

```bash
QT_QPA_PLATFORM=offscreen python3 ~/.local/share/live-wallpaper-dashboard/wallpaper_dashboard.py --check
python3 -m py_compile ~/.local/share/live-wallpaper-dashboard/wallpaper_dashboard.py
```

Expected: `WALLPAPERS=26` (or however many are installed), `WITH_AUDIO=9` and the selected ID.

## Files it touches

Reads:
- `~/.steam/steam/steamapps/workshop/content/431960/*/project.json`
- `~/.config/linux-wallpaperengine/selected-wallpaper`
- `~/.config/linux-wallpaperengine/wallpaper-fps`
- `~/.config/linux-wallpaperengine/wallpaper-audio`

Writes: the preview engine's control file at
`$XDG_RUNTIME_DIR/live-wallpaper-preview-control-<uid>` and its PID file beside
it. Selection, FPS and saved audio settings go through
`~/.local/bin/live-wallpaper`.

Caches audio detection results at `~/.cache/live-wallpaper-dashboard/audio-cache.json`
(keyed by directory + file stat signatures). First launch scans all wallpapers;
subsequent launches load from cache (~0.17s vs ~2s cold). Auto-invalidates on file changes.

## Revert

```bash
rm ~/.local/bin/live-wallpaper-dashboard
rm ~/.local/share/applications/live-wallpaper-dashboard.desktop
rm -rf ~/.local/share/live-wallpaper-dashboard
rm -rf ~/.cache/live-wallpaper-dashboard
```

To undo only the live-volume change, restore the three pre-change copies and
restart the service once:

```bash
cp ~/.local/state/live-wallpaper-dashboard/live-wallpaper.before-live-volume ~/.local/bin/live-wallpaper
cp ~/.local/state/live-wallpaper-dashboard/live-wallpaper-engine.before-live-volume ~/.local/bin/live-wallpaper-engine
cp ~/.local/state/live-wallpaper-dashboard/wallpaper_dashboard.py.before-live-volume ~/.local/share/live-wallpaper-dashboard/wallpaper_dashboard.py
systemctl --user restart linux-wallpaperengine.service
```

To undo the review-fix pass, restore the five `*.before-review-fixes` copies in
`~/.local/state/live-wallpaper-dashboard/` over their originals, then run
`cinnamon --replace`.

To clear the audio detection cache and force a full rescan:

```bash
rm ~/.cache/live-wallpaper-dashboard/audio-cache.json
```
