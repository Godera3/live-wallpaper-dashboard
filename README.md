# Live Wallpaper Dashboard

A lightweight PyQt6 gallery for managing Steam Wallpaper Engine workshop wallpapers on Linux (Cinnamon/X11). Replaces the need to dig through `~/.steam/steam/steamapps/workshop/content/431960` to find wallpaper IDs.

## Features

- **Visual gallery** — Every wallpaper as a card with thumbnail, title, workshop ID, type badge (scene/video/web), and audio indicator
- **Search & filter** — Search by title/ID, filter by type, sort by title/newest/type
- **Per-wallpaper settings** — FPS override (1-240), mute/volume (0-100), live audio hotswap without restart
- **Live preview** — Opens the real engine in a separate window at 30 FPS with saved audio settings
- **Panel applet** — Cinnamon panel integration: left-click to open/raise, right-click for quick actions
- **Themes** — 8 built-in themes (Default, GitHub Dark, Dracula, Nord, Catppuccin Mocha, Tokyo Night, Gruvbox, Rose Pine)
- **Quick presets** — FPS (30/60/120/144/200/240) and Volume (0/25/50/75/100) buttons
- **Persistent cache** — Audio detection cached to `~/.cache/live-wallpaper-dashboard/` for fast startup (~0.17s vs ~2s cold)
- **No bloat** — No new services, no network, no telemetry. Wraps existing `linux-wallpaperengine` service and `live-wallpaper` CLI

## Requirements

- Linux with Cinnamon desktop (X11)
- Steam + Wallpaper Engine installed
- `linux-wallpaperengine` (Cinnamon portable build)
- Python 3.8+ with PyQt6
- `xdotool`, `wmctrl`, `systemd` (user)

## Installation

```bash
# 1. Install linux-wallpaperengine (Cinnamon portable)
#    See: https://github.com/linux-wallpaperengine/linux-wallpaperengine

# 2. Clone this repo
git clone https://github.com/YOUR_USERNAME/live-wallpaper-dashboard.git
cd live-wallpaper-dashboard

# 3. Install dashboard
mkdir -p ~/.local/share/live-wallpaper-dashboard
cp dashboard/wallpaper_dashboard.py ~/.local/share/live-wallpaper-dashboard/
cp cli/live-wallpaper ~/.local/bin/
chmod +x ~/.local/bin/live-wallpaper

# 4. Install panel applet (Cinnamon)
mkdir -p ~/.local/share/cinnamon/applets
cp -r applet/live-wallpaper-dashboard@Godera3 ~/.local/share/cinnamon/applets/
# Enable in Cinnamon: System Settings > Applets > Live Wallpaper Dashboard

# 5. Run
live-wallpaper-dashboard
# Or launch "Live Wallpaper Dashboard" from the Cinnamon menu
```

## Usage

- **Gallery**: Browse all installed workshop wallpapers with thumbnails
- **Detail pane**: Select a wallpaper to see preview, set FPS, toggle mute, adjust volume
- **Set as wallpaper**: Applies immediately via systemd service
- **Live preview**: Opens engine in separate window (GPU only while open)
- **Panel applet**: Left-click opens/raises dashboard, right-click for quick actions

## Themes

8 built-in themes selectable from the filter bar:
- Default
- GitHub Dark
- Dracula
- Nord
- Catppuccin Mocha
- Tokyo Night
- Gruvbox
- Rose Pine

Preference persists in `~/.cache/live-wallpaper-dashboard/theme.json`.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Live Wallpaper Dashboard                  │
│  (PyQt6 GUI)                                                │
└─────────────────────┬───────────────────────────────────────┘
                      │ calls
                      ▼
┌─────────────────────────────────────────────────────────────┐
│                    live-wallpaper (CLI)                      │
│  - Selection, FPS, Audio config                             │
│  - Writes to ~/.config/linux-wallpaperengine/               │
└─────────────────────┬───────────────────────────────────────┘
                      │ reads
                      ▼
┌─────────────────────────────────────────────────────────────┐
│              linux-wallpaperengine.service                   │
│  (systemd user service, draws wallpaper on desktop)         │
└─────────────────────────────────────────────────────────────┘
```

## Files

| Purpose | Path |
|---------|------|
| Dashboard | `~/.local/share/live-wallpaper-dashboard/wallpaper_dashboard.py` |
| CLI | `~/.local/bin/live-wallpaper` |
| Engine launcher | `~/.local/bin/live-wallpaper-engine` (service uses this) |
| Panel applet | `~/.local/share/cinnamon/applets/live-wallpaper-dashboard@Godera3/` |
| Config | `~/.config/linux-wallpaperengine/` |
| Cache | `~/.cache/live-wallpaper-dashboard/` |

## Development

```bash
# Syntax checks
python3 -m py_compile dashboard/wallpaper_dashboard.py
bash -n cli/live-wallpaper
bash -n engine-launcher/live-wallpaper-engine
node --check applet/live-wallpaper-dashboard@Godera3/applet.js

# Offscreen test
QT_QPA_PLATFORM=offscreen python3 dashboard/wallpaper_dashboard.py --check
```

## License

MIT License — see [LICENSE](LICENSE)

## Credits

- [linux-wallpaperengine](https://github.com/linux-wallpaperengine/linux-wallpaperengine) — the rendering engine
- [Wallpaper Engine](https://store.steampowered.com/app/431960/Wallpaper_Engine/) — workshop content