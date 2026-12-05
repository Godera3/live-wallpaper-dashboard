# Live Wallpaper Dashboard

PyQt6 gallery for Steam Wallpaper Engine workshop content on Cinnamon/X11. Replaces digging through `~/.steam/steam/steamapps/workshop/content/431960` to find wallpaper IDs.

## What it does

- Gallery of every installed wallpaper: cropped thumbnail, title, workshop ID, type badge (scene/video/web), audio indicator
- Search by title/ID, filter by type, sort by title/newest/type
- Detail pane: large preview (GIFs animate), per-wallpaper FPS override (1–240), mute/volume (0–100)
- **Set as wallpaper** → calls `live-wallpaper set <id>`
- **Live preview** → opens real engine in separate window at 30 fps with saved audio
- **Panel applet** (Cinnamon): left-click opens/raises, right-click for quick actions
- 8 themes selectable from filter bar, persists to `~/.cache/live-wallpaper-dashboard/theme.json`
- FPS presets (30/60/120/144/200/240) and Volume presets (0/25/50/75/100) as buttons
- Audio detection cached (mtime + size signatures) — cold start ~2s → ~0.17s subsequent
- Single-instance lock via `flock` on `$XDG_RUNTIME_DIR`

No new services, no network, no telemetry. Wraps existing `linux-wallpaperengine.service` and `live-wallpaper` CLI.

## Install

```bash
# 1. Install linux-wallpaperengine (Cinnamon portable)
#    https://github.com/linux-wallpaperengine/linux-wallpaperengine

# 2. Clone + deploy
git clone https://github.com/Godera3/live-wallpaper-dashboard.git
cd live-wallpaper-dashboard

mkdir -p ~/.local/share/live-wallpaper-dashboard
cp dashboard/wallpaper_dashboard.py ~/.local/share/live-wallpaper-dashboard/
cp cli/live-wallpaper ~/.local/bin/
chmod +x ~/.local/bin/live-wallpaper

mkdir -p ~/.local/share/cinnamon/applets
cp -r applet/live-wallpaper-dashboard@Godera3 ~/.local/share/cinnamon/applets/
# Enable in Cinnamon: System Settings → Applets → Live Wallpaper Dashboard
```

## Run

```bash
live-wallpaper-dashboard
# Or from Cinnamon menu: "Live Wallpaper Dashboard"
```

## CLI

```bash
live-wallpaper list                    # List workshop wallpapers (id + title)
live-wallpaper current                 # Show selected wallpaper + FPS
live-wallpaper set <id> [fps]          # Select wallpaper, optional FPS
live-wallpaper fps <fps>               # Set FPS for current
live-wallpaper fps <id> <fps>          # Set FPS for specific
live-wallpaper fps <id> default        # Remove FPS override
live-wallpaper fps list                # Show all FPS overrides
live-wallpaper fps get <id>            # Print effective FPS
live-wallpaper audio <id> set <on|off> <0-100>  # Mute + volume
live-wallpaper audio <id> mute <on|off>         # Toggle mute, keep volume
live-wallpaper audio <id> volume <0-100>        # Set volume, keep mute
live-wallpaper audio list              # Show all audio overrides
live-wallpaper audio state <id>        # Print saved audio state
live-wallpaper start                   # Start service
live-wallpaper stop                    # Stop service
live-wallpaper status                  # Service status
```

Volume is 0–100 in UI/CLI; engine uses 0–128 internally (auto-converted).

## Files

| Purpose | Path |
|---------|------|
| Dashboard | `~/.local/share/live-wallpaper-dashboard/wallpaper_dashboard.py` |
| CLI | `~/.local/bin/live-wallpaper` |
| Engine launcher | `~/.local/bin/live-wallpaper-engine` |
| Panel applet | `~/.local/share/cinnamon/applets/live-wallpaper-dashboard@Godera3/` |
| Config | `~/.config/linux-wallpaperengine/` (selected-wallpaper, wallpaper-fps, wallpaper-audio) |
| Cache | `~/.cache/live-wallpaper-dashboard/` (audio-cache.json, theme.json) |

## Verify

```bash
python3 -m py_compile dashboard/wallpaper_dashboard.py
bash -n cli/live-wallpaper
bash -n engine-launcher/live-wallpaper-engine
node --check applet/live-wallpaper-dashboard@Godera3/applet.js

QT_QPA_PLATFORM=offscreen python3 dashboard/wallpaper_dashboard.py --check
# → WALLPAPERS=27 WITH_AUDIO=10 SELECTED=<id>
```

## Themes

8 built-in: Default, GitHub Dark, Dracula, Nord, Catppuccin Mocha, Tokyo Night, Gruvbox, Rose Pine. Select from filter bar.

## Screenshots

| Gallery view | Detail pane |
|--------------|-------------|
| ![Gallery](docs/screenshots/dashboard-main.png) | ![Detail](docs/screenshots/dashboard-detail.png) |

## License

MIT