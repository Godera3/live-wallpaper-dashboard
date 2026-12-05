#!/usr/bin/env python3
"""
Live Wallpaper Dashboard — a small gallery front-end for the Steam Wallpaper
Engine workshop library on Cinnamon X11.

It reads each workshop wallpaper's project.json and preview image, then drives
the existing `live-wallpaper` CLI for selection and FPS. No new services, no
network, no telemetry, no extra packages (PyQt6 is already installed).
"""

from __future__ import annotations

import json
import os
import re
import signal
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QProcess, QSize, Qt, QTimer, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QIcon, QImageReader, QMovie, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

HOME = Path.home()
WORKSHOP_DIR = HOME / ".steam/steam/steamapps/workshop/content/431960"
CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / "linux-wallpaperengine"
SELECTION_FILE = CONFIG_DIR / "selected-wallpaper"
FPS_FILE = CONFIG_DIR / "wallpaper-fps"
AUDIO_FILE = CONFIG_DIR / "wallpaper-audio"
CLI = HOME / ".local/bin/live-wallpaper"
ENGINE_WRAPPER = HOME / ".local/share/linux-wallpaperengine-cinnamon-portable/linux-wallpaperengine"
ENGINE_DIR = ENGINE_WRAPPER.parent
SERVICE = "linux-wallpaperengine.service"
RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))
PREVIEW_CONTROL = RUNTIME_DIR / f"live-wallpaper-preview-control-{os.getuid()}"
PREVIEW_PID_FILE = RUNTIME_DIR / f"live-wallpaper-preview-pid-{os.getuid()}"
CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME", HOME / ".cache")) / "live-wallpaper-dashboard"
AUDIO_CACHE_FILE = CACHE_DIR / "audio-cache.json"
AUDIO_CHUNK_SIZE = 1 << 20
AUDIO_CHUNK_OVERLAP = 4096
PREVIEW_READY_MS = 100
PREVIEW_READY_ATTEMPTS = 60
DEFAULT_FPS = 30
DEFAULT_VOLUME = 15              # engine scale 0-128
DEFAULT_VOLUME_UI = 12           # UI scale 0-100 (round(15 * 100 / 128))
THUMB_W, THUMB_H = 256, 144
DETAIL_W, DETAIL_H = 400, 225

ACCENT = "#7aa2f7"
ACCENT_HOVER = "#93b4ff"
ACCENT_PRESSED = "#5d8ae6"
BG = "#12141a"
PANEL = "#181b22"
PANEL_ELEVATED = "#1e2129"
BORDER = "#2a2f3c"
BORDER_LIGHT = "#353b4a"
MUTED = "#7a8296"
TEXT = "#d6dbe7"
TEXT_SECONDARY = "#a8b0c0"
SUCCESS = "#8ae234"
WARNING = "#f5a70a"
ERROR = "#f54d4d"

# Theme definitions
THEMES: dict[str, dict[str, str]] = {
    "Default": {
        "ACCENT": "#7aa2f7", "ACCENT_HOVER": "#93b4ff", "ACCENT_PRESSED": "#5d8ae6",
        "BG": "#12141a", "PANEL": "#181b22", "PANEL_ELEVATED": "#1e2129",
        "BORDER": "#2a2f3c", "BORDER_LIGHT": "#353b4a", "MUTED": "#7a8296",
        "TEXT": "#d6dbe7", "TEXT_SECONDARY": "#a8b0c0",
        "SUCCESS": "#8ae234", "WARNING": "#f5a70a", "ERROR": "#f54d4d",
    },
    "GitHub Dark": {
        "ACCENT": "#58a6ff", "ACCENT_HOVER": "#79c0ff", "ACCENT_PRESSED": "#388bfd",
        "BG": "#0d1117", "PANEL": "#161b22", "PANEL_ELEVATED": "#21262d",
        "BORDER": "#30363d", "BORDER_LIGHT": "#484f58", "MUTED": "#8b949e",
        "TEXT": "#e6edf3", "TEXT_SECONDARY": "#a5adba",
        "SUCCESS": "#3fb950", "WARNING": "#d29922", "ERROR": "#f85149",
    },
    "Dracula": {
        "ACCENT": "#bd93f9", "ACCENT_HOVER": "#caa9fa", "ACCENT_PRESSED": "#a87df7",
        "BG": "#282a36", "PANEL": "#343746", "PANEL_ELEVATED": "#44475a",
        "BORDER": "#6272a4", "BORDER_LIGHT": "#7282b4", "MUTED": "#6272a4",
        "TEXT": "#f8f8f2", "TEXT_SECONDARY": "#c8c8c2",
        "SUCCESS": "#50fa7b", "WARNING": "#ffb86c", "ERROR": "#ff5555",
    },
    "Nord": {
        "ACCENT": "#88c0d0", "ACCENT_HOVER": "#98d0e0", "ACCENT_PRESSED": "#78b0c0",
        "BG": "#2e3440", "PANEL": "#3b4252", "PANEL_ELEVATED": "#434c5e",
        "BORDER": "#4c566a", "BORDER_LIGHT": "#5e6a82", "MUTED": "#616e88",
        "TEXT": "#eceff4", "TEXT_SECONDARY": "#d8dee9",
        "SUCCESS": "#a3be8c", "WARNING": "#ebcb8b", "ERROR": "#bf616a",
    },
    "Catppuccin Mocha": {
        "ACCENT": "#cba6f7", "ACCENT_HOVER": "#dbb6f7", "ACCENT_PRESSED": "#ba96f7",
        "BG": "#1e1e2e", "PANEL": "#313244", "PANEL_ELEVATED": "#45475a",
        "BORDER": "#585b70", "BORDER_LIGHT": "#6c6f85", "MUTED": "#6c6f85",
        "TEXT": "#cdd6f4", "TEXT_SECONDARY": "#bac2de",
        "SUCCESS": "#a6e3a1", "WARNING": "#f9e2af", "ERROR": "#f38ba8",
    },
    "Tokyo Night": {
        "ACCENT": "#7aa2f7", "ACCENT_HOVER": "#8ab2f7", "ACCENT_PRESSED": "#6a92f7",
        "BG": "#1a1b26", "PANEL": "#24283b", "PANEL_ELEVATED": "#2f334d",
        "BORDER": "#414868", "BORDER_LIGHT": "#515778", "MUTED": "#565f89",
        "TEXT": "#a9b1d6", "TEXT_SECONDARY": "#9aa5ce",
        "SUCCESS": "#9ece6a", "WARNING": "#e0af68", "ERROR": "#f7768e",
    },
    "Gruvbox": {
        "ACCENT": "#83a598", "ACCENT_HOVER": "#93b5a8", "ACCENT_PRESSED": "#739588",
        "BG": "#282828", "PANEL": "#3c3836", "PANEL_ELEVATED": "#504945",
        "BORDER": "#665c54", "BORDER_LIGHT": "#7c6f64", "MUTED": "#928374",
        "TEXT": "#ebdbb2", "TEXT_SECONDARY": "#d5c4a1",
        "SUCCESS": "#b8bb26", "WARNING": "#fabd2f", "ERROR": "#fb4934",
    },
    "Rose Pine": {
        "ACCENT": "#ebbcba", "ACCENT_HOVER": "#fbcbc8", "ACCENT_PRESSED": "#dbacac",
        "BG": "#191724", "PANEL": "#1f1d2e", "PANEL_ELEVATED": "#26233a",
        "BORDER": "#403d52", "BORDER_LIGHT": "#504d62", "MUTED": "#6e6a86",
        "TEXT": "#e0def4", "TEXT_SECONDARY": "#c0c0d4",
        "SUCCESS": "#9ccfd8", "WARNING": "#f6c177", "ERROR": "#eb6f92",
    },
}

THEME_FILE = CACHE_DIR / "theme.json"
CURRENT_THEME = "Default"


def load_theme() -> str:
    global CURRENT_THEME
    try:
        if THEME_FILE.is_file():
            data = json.loads(THEME_FILE.read_text(encoding="utf-8"))
            name = data.get("theme", "Default")
            if name in THEMES:
                CURRENT_THEME = name
    except (OSError, ValueError):
        pass
    return CURRENT_THEME


def save_theme(name: str) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        THEME_FILE.write_text(json.dumps({"theme": name}), encoding="utf-8")
    except OSError:
        pass


def get_theme_colors() -> dict[str, str]:
    return THEMES.get(CURRENT_THEME, THEMES["Default"])


@dataclass
class Wallpaper:
    wid: str
    path: Path
    title: str
    kind: str
    preview: Path | None = None
    mtime: float = 0.0
    has_audio: bool = False


SOUND_ASSET = re.compile(
    rb"[A-Za-z0-9 _\-./()\[\]]+\.(?:mp3|ogg|wav|flac|m4a|aac)", re.IGNORECASE
)
VIDEO_SUFFIXES = {".mp4", ".webm", ".mkv", ".mov"}
AUDIO_SUFFIXES = VIDEO_SUFFIXES | {".pkg", ".json"}
ASCII_DIGITS = re.compile(r"[0-9]+")

# Cache keyed by directory and file stat signatures, so refresh does not rescan bytes.
_audio_cache: dict[Path, tuple[tuple[tuple[str, int, int], ...], bool]] = {}
_audio_cache_loaded = False


def _load_audio_cache() -> None:
    global _audio_cache_loaded
    if _audio_cache_loaded:
        return
    _audio_cache_loaded = True
    try:
        if AUDIO_CACHE_FILE.is_file():
            data = json.loads(AUDIO_CACHE_FILE.read_text(encoding="utf-8"))
            for dir_str, entry in data.items():
                dir_path = Path(dir_str)
                sig = tuple(tuple(x) for x in entry["signature"])
                _audio_cache[dir_path] = (sig, entry["has_audio"])
    except (OSError, ValueError):
        pass


def _save_audio_cache() -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        data = {}
        for dir_path, (sig, has_audio) in _audio_cache.items():
            data[str(dir_path)] = {"signature": [list(x) for x in sig], "has_audio": has_audio}
        AUDIO_CACHE_FILE.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass


def _parse_int(text: str) -> int | None:
    if not ASCII_DIGITS.fullmatch(text):
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _chunks(path: Path) -> Iterator[bytes]:
    """Bounded reads with overlap, so tokens split across a boundary still match."""
    overlap = b""
    with path.open("rb") as handle:
        while True:
            block = handle.read(AUDIO_CHUNK_SIZE)
            if not block:
                break
            data = overlap + block
            yield data
            overlap = data[-AUDIO_CHUNK_OVERLAP:]


def has_sound_asset(data: bytes) -> bool:
    for match in SOUND_ASSET.finditer(data):
        name = match.group().decode("utf-8", "replace").strip()
        if "//" in name or name.lower().startswith("www."):
            continue
        if sum(char.isalnum() for char in name.rsplit(".", 1)[0]) < 3:
            continue
        return True
    return False


def _video_has_audio(path: Path) -> bool:
    seen: set[bytes] = set()
    for chunk in _chunks(path):
        if b"mp4a" in chunk:
            seen.add(b"mp4a")
        if b"soun" in chunk:
            seen.add(b"soun")
        if len(seen) == 2:
            return True
    return False


def _audio_files(directory: Path) -> list[tuple[str, Path, int, int]]:
    files: list[tuple[str, Path, int, int]] = []
    for path in directory.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in AUDIO_SUFFIXES:
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        files.append((str(path.relative_to(directory)), path, stat.st_mtime_ns, stat.st_size))
    files.sort()
    return files


def detect_audio(directory: Path) -> bool:
    """Heuristic: video byte tracks plus sound-asset paths in pkg and JSON files."""
    _load_audio_cache()
    files = _audio_files(directory)
    signature = tuple((name, mtime_ns, size) for name, _path, mtime_ns, size in files)
    cached = _audio_cache.get(directory)
    if cached is not None and cached[0] == signature:
        return cached[1]

    found = False
    for _name, path, _mtime_ns, _size in files:
        try:
            if path.suffix.lower() in VIDEO_SUFFIXES:
                found = _video_has_audio(path)
            else:
                for chunk in _chunks(path):
                    if has_sound_asset(chunk):
                        found = True
                        break
        except OSError:
            continue
        if found:
            break

    _audio_cache[directory] = (signature, found)
    _save_audio_cache()
    return found


def _latest_mtime(directory: Path, project_json: Path, preview: Path | None) -> float:
    newest = 0.0
    candidates: list[Path] = [project_json]
    if preview is not None:
        candidates.append(preview)
    try:
        candidates.extend(path for path in directory.rglob("*") if path.is_file())
    except OSError:
        pass
    for path in candidates:
        try:
            newest = max(newest, path.stat().st_mtime)
        except OSError:
            continue
    return newest


def load_wallpapers() -> list[Wallpaper]:
    out: list[Wallpaper] = []
    if not WORKSHOP_DIR.is_dir():
        return out
    try:
        directories = sorted(WORKSHOP_DIR.iterdir())
    except OSError:
        return out
    for directory in directories:
        if not directory.is_dir():
            continue
        project_json = directory / "project.json"
        if not project_json.is_file():
            continue
        try:
            data = json.loads(project_json.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            data = {}

        preview: Path | None = None
        declared = data.get("preview")
        if isinstance(declared, str) and declared and (directory / declared).is_file():
            preview = directory / declared
        else:
            for name in ("preview.jpg", "preview.png", "preview.gif", "preview.webp"):
                if (directory / name).is_file():
                    preview = directory / name
                    break

        out.append(
            Wallpaper(
                wid=directory.name,
                path=directory,
                title=str(data.get("title") or directory.name),
                kind=str(data.get("type") or "unknown").lower(),
                preview=preview,
                mtime=_latest_mtime(directory, project_json, preview),
                has_audio=detect_audio(directory),
            )
        )
    return out


def thumbnail(path: Path | None, width: int = THUMB_W, height: int = THUMB_H) -> QPixmap:
    canvas = QPixmap(width, height)
    canvas.fill(QColor("#101218"))
    if path is None:
        return canvas
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        return canvas
    pixmap = QPixmap.fromImage(image).scaled(
        width,
        height,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    x = max(0, (pixmap.width() - width) // 2)
    y = max(0, (pixmap.height() - height) // 2)
    return pixmap.copy(x, y, width, height)


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except (OSError, UnicodeError):
        return ""


def read_selection() -> str | None:
    return _read_text(SELECTION_FILE).strip() or None


def read_fps_map() -> dict[str, str]:
    mapping: dict[str, str] = {}
    for line in _read_text(FPS_FILE).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        mapping[key.strip()] = value.strip()
    return mapping


def read_audio_map() -> dict[str, tuple[bool, int]]:
    """Returns wid -> (muted, volume_ui). Missing entries default to sound on at 15 (engine) -> 12 (UI)."""
    mapping: dict[str, tuple[bool, int]] = {}
    for line in _read_text(AUDIO_FILE).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        parts = value.strip().split(":")
        if len(parts) != 2:
            continue
        muted = parts[0].strip() == "muted"
        volume_eng = _parse_int(parts[1].strip())
        if volume_eng is None:
            volume_eng = DEFAULT_VOLUME
        # Convert engine 0-128 to UI 0-100
        volume_ui = round(volume_eng * 100 / 128)
        mapping[key.strip()] = (muted, max(0, min(100, volume_ui)))
    return mapping


def fps_for(wid: str, mapping: dict[str, str]) -> int:
    value = mapping.get(wid)
    number = _parse_int(value) if value else None
    if number is not None and 1 <= number <= 240:
        return number
    return DEFAULT_FPS


def engine_ready(pid: int) -> bool:
    """The wrapper is a shell script; only signal after exec of the real engine."""
    try:
        comm = Path(f"/proc/{pid}/comm").read_bytes().strip()
        argv = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\x00")
    except OSError:
        return False
    return comm == b"linux-wallpaperengine.bin" or any(
        arg == b"linux-wallpaperengine.bin" or arg.endswith(b"/linux-wallpaperengine.bin")
        for arg in argv
    )


def cleanup_orphan_preview(
    pid_file: Path = PREVIEW_PID_FILE, control: Path = PREVIEW_CONTROL
) -> None:
    """Kill only a recorded PID whose cmdline still names this preview control file."""
    try:
        pid = _parse_int(pid_file.read_text(encoding="ascii").strip())
        argv = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\x00") if pid else []
        if str(control).encode("utf-8") in argv:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
    except (OSError, UnicodeError):
        pass
    finally:
        try:
            pid_file.unlink(missing_ok=True)
        except OSError:
            pass


class GalleryList(QListWidget):
    """Pixel-stepped wheel scrolling, so one notch moves a predictable distance."""

    WHEEL_STEP = 200

    def __init__(self) -> None:
        super().__init__()
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def wheelEvent(self, event) -> None:  # noqa: N802 (Qt name)
        delta = event.angleDelta()
        pixels = delta.y() or delta.x()
        if not pixels:
            return
        bar = self.verticalScrollBar()
        bar.setValue(round(bar.value() - (pixels / 120) * self.WHEEL_STEP))
        event.accept()


class _WallpaperCard(QWidget):
    """Custom widget for a wallpaper grid item."""

    def __init__(self, wallpaper: Wallpaper, is_active: bool) -> None:
        super().__init__()
        self.setObjectName("WallpaperCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # Thumbnail
        self.thumb = QLabel()
        self.thumb.setFixedSize(THUMB_W, THUMB_H)
        self.thumb.setObjectName("CardThumb")
        self.thumb.setPixmap(thumbnail(wallpaper.preview))
        layout.addWidget(self.thumb, 0, Qt.AlignmentFlag.AlignHCenter)

        # Active indicator dot
        self.active_dot = QLabel()
        self.active_dot.setFixedSize(8, 8)
        self.active_dot.setObjectName("ActiveDot")
        self.active_dot.setVisible(is_active)
        layout.addWidget(self.active_dot, 0, Qt.AlignmentFlag.AlignHCenter)

        # Title
        title = QLabel(wallpaper.title)
        title.setObjectName("CardTitle")
        title.setWordWrap(True)
        title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(title)

        # Meta row: ID + type + sound
        meta_row = QHBoxLayout()
        meta_row.setSpacing(6)
        meta_row.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        id_label = QLabel(wallpaper.wid)
        id_label.setObjectName("CardMeta")
        meta_row.addWidget(id_label)

        kind = wallpaper.kind.capitalize() if wallpaper.kind != "unknown" else "?"
        type_badge = QLabel(kind)
        type_badge.setObjectName("TypeBadge")
        meta_row.addWidget(type_badge)

        if wallpaper.has_audio:
            sound_badge = QLabel("🔊")
            sound_badge.setObjectName("SoundBadge")
            sound_badge.setToolTip("Has audio")
            meta_row.addWidget(sound_badge)

        layout.addLayout(meta_row)

    def set_active(self, active: bool) -> None:
        self.active_dot.setVisible(active)
        self.style().polish(self)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Live Wallpaper Dashboard")
        self.setWindowIcon(self.style().standardIcon(self.style().StandardPixmap.SP_DesktopIcon))
        self.resize(1180, 720)

        self.wallpapers: list[Wallpaper] = []
        self.by_id: dict[str, Wallpaper] = {}
        self.selection: str | None = None
        self.fps_map: dict[str, str] = {}
        self.audio_map: dict[str, tuple[bool, int]] = {}
        self.current: Wallpaper | None = None
        self._movie: QMovie | None = None
        self._preview: QProcess | None = None
        self._preview_control: Path | None = None
        self._preview_wid: str | None = None
        self._preview_generation = 0
        self._audio_retry = QTimer(self)
        self._audio_retry.setSingleShot(True)
        self._audio_retry.timeout.connect(self._signal_preview_when_ready)
        self._audio_retry_left = 0
        self._audio_retry_generation = -1
        self._cli_process: QProcess | None = None
        self._cli_busy = False
        self._service_proc: QProcess | None = None
        self._service_active = False

        load_theme()

        self._build_ui()
        self._apply_style()
        self.refresh()

    # ---------- UI ----------

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 8)
        root.setSpacing(12)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(1)
        root.addWidget(splitter)

        # Gallery side
        gallery = QWidget()
        gallery.setObjectName("Gallery")
        gv = QVBoxLayout(gallery)
        gv.setContentsMargins(0, 0, 0, 0)
        gv.setSpacing(10)

        # Header with title and count
        header = QHBoxLayout()
        header.setSpacing(10)
        title = QLabel("Live Wallpaper")
        title.setObjectName("PageTitle")
        self.count_label = QLabel("")
        self.count_label.setObjectName("CountBadge")
        header.addWidget(title)
        header.addWidget(self.count_label)
        header.addStretch(1)
        gv.addLayout(header)

        # Filter bar
        filter_bar = QFrame()
        filter_bar.setObjectName("FilterBar")
        filters = QHBoxLayout(filter_bar)
        filters.setContentsMargins(10, 8, 10, 8)
        filters.setSpacing(8)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search title or ID…")
        self.search.setClearButtonEnabled(True)
        self.search.setObjectName("SearchBox")
        self.search.textChanged.connect(self._populate)
        filters.addWidget(self.search, 1)

        self.type_filter = QComboBox()
        self.type_filter.setObjectName("FilterCombo")
        self.type_filter.addItems(["All types", "Scene", "Video", "Web"])
        self.type_filter.currentTextChanged.connect(self._populate)
        self.type_filter.setMinimumWidth(110)
        filters.addWidget(self.type_filter)

        self.sort_box = QComboBox()
        self.sort_box.setObjectName("FilterCombo")
        self.sort_box.addItems(["Title A–Z", "Newest first", "Type"])
        self.sort_box.currentTextChanged.connect(self._populate)
        self.sort_box.setMinimumWidth(110)
        filters.addWidget(self.sort_box)

        self.theme_box = QComboBox()
        self.theme_box.setObjectName("FilterCombo")
        self.theme_box.addItems(list(THEMES.keys()))
        self.theme_box.setCurrentText(CURRENT_THEME)
        self.theme_box.currentTextChanged.connect(self._on_theme_change)
        self.theme_box.setMinimumWidth(130)
        filters.addWidget(self.theme_box)

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setObjectName("SecondaryButton")
        self.refresh_button.clicked.connect(self.refresh)
        filters.addWidget(self.refresh_button)
        gv.addWidget(filter_bar)

        # Gallery list
        self.list = GalleryList()
        self.list.setObjectName("WallpaperGrid")
        self.list.setViewMode(QListView.ViewMode.IconMode)
        self.list.setIconSize(QSize(THUMB_W, THUMB_H))
        self.list.setGridSize(QSize(THUMB_W + 16, THUMB_H + 72))
        self.list.setResizeMode(QListView.ResizeMode.Adjust)
        self.list.setMovement(QListView.Movement.Static)
        self.list.setSpacing(8)
        self.list.setUniformItemSizes(False)
        self.list.setWordWrap(True)
        self.list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.list.currentItemChanged.connect(self._on_select)
        self.list.itemDoubleClicked.connect(self._on_double_click)
        gv.addWidget(self.list, 1)

        splitter.addWidget(gallery)

        # Detail side
        detail = QFrame()
        detail.setObjectName("DetailPanel")
        detail.setMinimumWidth(420)
        detail.setMaximumWidth(480)
        dv = QVBoxLayout(detail)
        dv.setContentsMargins(18, 18, 18, 18)
        dv.setSpacing(14)

        # Preview area
        preview_container = QFrame()
        preview_container.setObjectName("PreviewContainer")
        pv = QVBoxLayout(preview_container)
        pv.setContentsMargins(0, 0, 0, 0)

        self.preview_label = QLabel("Select a wallpaper")
        self.preview_label.setObjectName("PreviewImage")
        self.preview_label.setFixedSize(DETAIL_W, DETAIL_H)
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pv.addWidget(self.preview_label, 0, Qt.AlignmentFlag.AlignHCenter)
        dv.addWidget(preview_container, 0, Qt.AlignmentFlag.AlignHCenter)

        # Title & meta
        self.detail_title = QLabel("")
        self.detail_title.setObjectName("DetailTitle")
        self.detail_title.setWordWrap(True)
        dv.addWidget(self.detail_title)

        self.detail_meta = QLabel("")
        self.detail_meta.setObjectName("DetailMeta")
        self.detail_meta.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        dv.addWidget(self.detail_meta)

        # Audio section (collapsible card)
        self.audio_card = QFrame()
        self.audio_card.setObjectName("SectionCard")
        av = QVBoxLayout(self.audio_card)
        av.setContentsMargins(14, 12, 14, 12)
        av.setSpacing(10)

        audio_header = QHBoxLayout()
        audio_header.setSpacing(8)
        audio_icon = QLabel("🔊")
        audio_icon.setObjectName("SectionIcon")
        audio_header.addWidget(audio_icon)
        audio_title = QLabel("Audio")
        audio_title.setObjectName("SectionTitle")
        audio_header.addWidget(audio_title)
        audio_header.addStretch(1)
        av.addLayout(audio_header)

        # Main audio row
        audio_main = QHBoxLayout()
        audio_main.setSpacing(10)
        self.audio_mute = QCheckBox("Mute")
        self.audio_mute.setObjectName("ToggleCheck")
        audio_main.addWidget(self.audio_mute)

        vol_label = QLabel("Volume")
        vol_label.setObjectName("ControlLabel")
        audio_main.addWidget(vol_label)

        self.volume_spin = QSpinBox()
        self.volume_spin.setObjectName("VolumeSpin")
        self.volume_spin.setRange(0, 100)
        self.volume_spin.setFixedWidth(80)
        self.volume_spin.setToolTip("Volume 0–100. Applies live without restarting the wallpaper.")
        audio_main.addWidget(self.volume_spin)

        self.audio_apply = QPushButton("Apply")
        self.audio_apply.setObjectName("SecondaryButton")
        self.audio_apply.clicked.connect(self._apply_audio)
        audio_main.addWidget(self.audio_apply)
        audio_main.addStretch(1)
        av.addLayout(audio_main)

        # Volume presets row
        audio_presets = QHBoxLayout()
        audio_presets.setSpacing(6)
        audio_presets.addStretch(1)
        for preset in (0, 25, 50, 75, 100):
            btn = QPushButton(str(preset))
            btn.setObjectName("PresetButton")
            btn.setFixedWidth(36)
            btn.setToolTip(f"Set volume {preset}")
            btn.clicked.connect(lambda _checked, p=preset: self.volume_spin.setValue(p))
            audio_presets.addWidget(btn)
        audio_presets.addStretch(1)
        av.addLayout(audio_presets)

        self.audio_card.setVisible(False)
        dv.addWidget(self.audio_card)

        # FPS section
        self.fps_card = QFrame()
        self.fps_card.setObjectName("SectionCard")
        fv = QVBoxLayout(self.fps_card)
        fv.setContentsMargins(14, 12, 14, 12)
        fv.setSpacing(10)

        fps_header = QHBoxLayout()
        fps_header.setSpacing(8)
        fps_icon = QLabel("⚡")
        fps_icon.setObjectName("SectionIcon")
        fps_header.addWidget(fps_icon)
        fps_title = QLabel("Frame Rate")
        fps_title.setObjectName("SectionTitle")
        fps_header.addWidget(fps_title)
        fps_header.addStretch(1)
        fv.addLayout(fps_header)

        # Main FPS row
        fps_main = QHBoxLayout()
        fps_main.setSpacing(10)
        fps_label = QLabel("FPS")
        fps_label.setObjectName("ControlLabel")
        fps_main.addWidget(fps_label)

        self.fps_spin = QSpinBox()
        self.fps_spin.setObjectName("FpsSpin")
        self.fps_spin.setRange(1, 240)
        self.fps_spin.setValue(DEFAULT_FPS)
        self.fps_spin.setFixedWidth(80)
        fps_main.addWidget(self.fps_spin)

        self.fps_apply = QPushButton("Apply")
        self.fps_apply.setObjectName("SecondaryButton")
        self.fps_apply.clicked.connect(self._apply_fps)
        fps_main.addWidget(self.fps_apply)

        self.fps_reset = QPushButton("Default")
        self.fps_reset.setObjectName("SecondaryButton")
        self.fps_reset.clicked.connect(self._reset_fps)
        fps_main.addWidget(self.fps_reset)
        fps_main.addStretch(1)
        fv.addLayout(fps_main)

        # FPS presets row
        fps_presets = QHBoxLayout()
        fps_presets.setSpacing(6)
        fps_presets.addStretch(1)
        for preset in (30, 60, 120, 144, 200, 240):
            btn = QPushButton(str(preset))
            btn.setObjectName("PresetButton")
            btn.setFixedWidth(44)
            btn.setToolTip(f"Set {preset} fps")
            btn.clicked.connect(lambda _checked, p=preset: self.fps_spin.setValue(p))
            fps_presets.addWidget(btn)
        fps_presets.addStretch(1)
        fv.addLayout(fps_presets)
        dv.addWidget(self.fps_card)

        # Primary action
        self.set_button = QPushButton("Set as wallpaper")
        self.set_button.setObjectName("PrimaryButton")
        self.set_button.setMinimumHeight(42)
        self.set_button.clicked.connect(self._set_selected)
        dv.addWidget(self.set_button)

        # Secondary actions
        action_row = QHBoxLayout()
        action_row.setSpacing(8)

        self.preview_button = QPushButton("Live preview")
        self.preview_button.setObjectName("SecondaryButton")
        self.preview_button.setToolTip("Opens the real engine in a separate window at 30 fps. Costs GPU while open.")
        self.preview_button.clicked.connect(self._live_preview)
        action_row.addWidget(self.preview_button, 1)

        self.folder_button = QPushButton("Folder")
        self.folder_button.setObjectName("SecondaryButton")
        self.folder_button.clicked.connect(self._open_folder)
        action_row.addWidget(self.folder_button, 1)

        self.copy_button = QPushButton("Copy ID")
        self.copy_button.setObjectName("SecondaryButton")
        self.copy_button.clicked.connect(self._copy_id)
        action_row.addWidget(self.copy_button, 1)
        dv.addLayout(action_row)

        # Hint text at bottom
        self.detail_hint = QLabel("")
        self.detail_hint.setObjectName("DetailHint")
        self.detail_hint.setWordWrap(True)
        dv.addWidget(self.detail_hint, 1)

        splitter.addWidget(detail)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)

        # Status bar
        self.status = self.statusBar()
        self.status.setObjectName("StatusBar")
        self.status_label = QLabel("")
        self.status_label.setObjectName("StatusText")
        self.status.addWidget(self.status_label, 1)
        self.current_label = QLabel("")
        self.current_label.setObjectName("StatusText")
        self.status.addPermanentWidget(self.current_label)

        self._set_detail_enabled(False)

    def _apply_style(self) -> None:
        t = get_theme_colors()
        self.setStyleSheet(f"""
            /* Base */
            QMainWindow {{ background: {t['BG']}; color: {t['TEXT']}; font-family: "Inter", "Segoe UI", "Noto Sans", sans-serif; font-size: 13px; border: none; }}
            QWidget#Gallery {{ background: transparent; }}

            /* Gallery */
            QWidget#Gallery {{ background: transparent; }}
            QLabel#PageTitle {{ font-size: 22px; font-weight: 700; color: {t['TEXT']}; letter-spacing: -0.5px; }}
            QLabel#CountBadge {{ background: {t['PANEL_ELEVATED']}; color: {t['TEXT_SECONDARY']}; padding: 4px 10px; border-radius: 12px; font-size: 11px; font-weight: 600; }}

            /* Filter bar */
            QFrame#FilterBar {{ background: {t['PANEL']}; border: 1px solid {t['BORDER']}; border-radius: 10px; }}
            QLineEdit#SearchBox {{ background: {t['BG']}; border: 1px solid {t['BORDER']}; border-radius: 8px; padding: 8px 12px; color: {t['TEXT']}; font-size: 13px; min-height: 20px; }}
            QLineEdit#SearchBox:focus {{ border-color: {t['ACCENT']}; }}
            QComboBox#FilterCombo {{ background: {t['PANEL_ELEVATED']}; border: 1px solid {t['BORDER']}; border-radius: 8px; padding: 6px 12px; color: {t['TEXT']}; min-width: 110px; }}
            QComboBox#FilterCombo:hover {{ border-color: {t['BORDER_LIGHT']}; }}
            QComboBox#FilterCombo::drop-down {{ border: none; width: 24px; }}
            QComboBox#FilterCombo QAbstractItemView {{ background: {t['PANEL_ELEVATED']}; border: 1px solid {t['BORDER']}; selection-background-color: {t['ACCENT']}; color: {t['TEXT']}; padding: 4px; }}

            /* Wallpaper grid */
            QListWidget#WallpaperGrid {{ background: transparent; border: none; outline: none; }}
            QListWidget#WallpaperGrid::item {{ background: transparent; border: none; margin: 2px; }}
            QListWidget#WallpaperGrid::item:selected {{ background: transparent; }}
            QListWidget#WallpaperGrid::item:hover {{ background: transparent; }}

            /* Wallpaper card */
            QWidget#WallpaperCard {{ background: transparent; }}
            QWidget#WallpaperCard:hover {{ background: {t['PANEL_ELEVATED']}; border-radius: 10px; }}
            QLabel#CardThumb {{ background: transparent; border: none; }}
            QLabel#CardTitle {{ background: transparent; color: {t['TEXT']}; font-size: 12px; font-weight: 600; }}
            QLabel#CardMeta {{ background: transparent; color: {t['TEXT_SECONDARY']}; font-size: 10px; font-family: "JetBrains Mono", "Fira Code", monospace; }}
            QLabel#TypeBadge {{ background: {t['PANEL_ELEVATED']}; color: {t['ACCENT']}; font-size: 9px; font-weight: 600; padding: 2px 6px; border-radius: 4px; }}
            QLabel#SoundBadge {{ background: transparent; font-size: 11px; }}
            QLabel#ActiveDot {{ background: {t['SUCCESS']}; border-radius: 4px; }}

            /* Detail panel */
            QFrame#DetailPanel {{ background: {t['PANEL']}; border: 1px solid {t['BORDER']}; border-radius: 14px; }}

            /* Preview */
            QFrame#PreviewContainer {{ background: transparent; }}
            QLabel#PreviewImage {{ background: {t['BG']}; border: 1px solid {t['BORDER']}; border-radius: 10px; }}

            /* Typography */
            QLabel#DetailTitle {{ background: transparent; font-size: 18px; font-weight: 700; color: {t['TEXT']}; letter-spacing: -0.3px; }}
            QLabel#DetailMeta {{ background: transparent; font-size: 12px; color: {t['TEXT_SECONDARY']}; font-weight: 500; }}
            QLabel#DetailHint {{ background: transparent; font-size: 12px; color: {t['MUTED']}; line-height: 1.5; }}
            QLabel#ControlLabel {{ background: transparent; font-size: 12px; color: {t['TEXT_SECONDARY']}; font-weight: 500; min-width: 48px; }}
            QLabel#SectionTitle {{ background: transparent; font-size: 13px; font-weight: 600; color: {t['TEXT']}; }}
            QLabel#SectionIcon {{ background: transparent; font-size: 14px; }}
            QLabel#StatusText {{ background: transparent; color: {t['MUTED']}; }}
            QLabel#CountBadge {{ background: {t['PANEL_ELEVATED']}; color: {t['TEXT_SECONDARY']}; padding: 4px 10px; border-radius: 12px; font-size: 11px; font-weight: 600; }}
            QLabel#PageTitle {{ background: transparent; font-size: 22px; font-weight: 700; color: {t['TEXT']}; letter-spacing: -0.5px; }}

            /* Section cards */
            QFrame#SectionCard {{ background: {t['PANEL_ELEVATED']}; border: 1px solid {t['BORDER']}; border-radius: 10px; }}

            /* Inputs */
            QSpinBox#VolumeSpin, QSpinBox#FpsSpin {{ background: {t['BG']}; border: 1px solid {t['BORDER']}; border-radius: 8px; padding: 6px 10px; color: {t['TEXT']}; font-size: 13px; }}
            QSpinBox#VolumeSpin:focus, QSpinBox#FpsSpin:focus {{ border-color: {t['ACCENT']}; }}
            QSpinBox::up-button, QSpinBox::down-button {{ width: 18px; background: transparent; border: none; }}
            QSpinBox::up-arrow, QSpinBox::down-arrow {{ width: 8px; height: 8px; }}

            /* Buttons */
            QPushButton#PrimaryButton {{ background: {t['ACCENT']}; color: #101218; font-weight: 600; border: none; border-radius: 8px; padding: 10px 16px; font-size: 13px; }}
            QPushButton#PrimaryButton:hover {{ background: {t['ACCENT_HOVER']}; }}
            QPushButton#PrimaryButton:pressed {{ background: {t['ACCENT_PRESSED']}; }}
            QPushButton#PrimaryButton:disabled {{ background: {t['BORDER']}; color: {t['MUTED']}; }}

            QPushButton#SecondaryButton {{ background: {t['PANEL_ELEVATED']}; color: {t['TEXT']}; border: 1px solid {t['BORDER']}; border-radius: 8px; padding: 8px 14px; font-size: 12px; font-weight: 500; }}
            QPushButton#SecondaryButton:hover {{ background: {t['BORDER_LIGHT']}; border-color: {t['ACCENT']}; }}
            QPushButton#SecondaryButton:pressed {{ background: {t['BORDER']}; }}
            QPushButton#SecondaryButton:disabled {{ background: {t['BORDER']}; color: {t['MUTED']}; border-color: {t['BORDER']}; }}

            QPushButton#PresetButton {{ background: {t['PANEL_ELEVATED']}; color: {t['TEXT_SECONDARY']}; border: 1px solid {t['BORDER']}; border-radius: 6px; padding: 4px 6px; font-size: 11px; font-weight: 500; min-width: 36px; }}
            QPushButton#PresetButton:hover {{ background: {t['BORDER_LIGHT']}; color: {t['TEXT']}; border-color: {t['ACCENT']}; }}
            QPushButton#PresetButton:pressed {{ background: {t['BORDER']}; }}

            /* Checkbox */
            QCheckBox#ToggleCheck {{ color: {t['TEXT']}; font-size: 12px; font-weight: 500; spacing: 8px; }}
            QCheckBox#ToggleCheck::indicator {{ width: 18px; height: 18px; border: 2px solid {t['BORDER']}; border-radius: 4px; background: {t['BG']}; }}
            QCheckBox#ToggleCheck::indicator:hover {{ border-color: {t['ACCENT']}; }}
            QCheckBox#ToggleCheck::indicator:checked {{ background: {t['ACCENT']}; border-color: {t['ACCENT']}; image: url(data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMiIgaGVpZ2h0PSI5IiB2aWV3Qm94PSIwIDAgMTIgOSI+PHBhdGggZmlsbD0iIzEwMTIxOCIgZD0iTTEwLjI5IDAuNzFsLTguNSA4LjUgLTIuOS0yLjkgNS42LTUuNiA4LjUtOC41IDEuNDEgMS40MS03LjA5IDcuMDkiLz48L3N2Zz4=); }}

            /* Status bar */
            QStatusBar#StatusBar {{ background: {t['PANEL']}; color: {t['MUTED']}; border-top: 1px solid {t['BORDER']}; padding: 0 10px; font-size: 11px; }}
            QLabel#StatusText {{ color: {t['MUTED']}; }}

            /* Scrollbars */
            QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
            QScrollBar::handle:vertical {{ background: {t['BORDER_LIGHT']}; border-radius: 4px; min-height: 30px; }}
            QScrollBar::handle:vertical:hover {{ background: {t['ACCENT']}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}

            QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 0; }}
            QScrollBar::handle:horizontal {{ background: {t['BORDER_LIGHT']}; border-radius: 4px; min-width: 30px; }}
            QScrollBar::handle:horizontal:hover {{ background: {t['ACCENT']}; }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ height: 0; }}
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: none; }}

            /* Splitter */
            QSplitter::handle {{ background: {t['BORDER']}; }}
            QSplitter::handle:hover {{ background: {t['ACCENT']}; }}

            /* Tooltips */
            QToolTip {{ background: {t['PANEL_ELEVATED']}; color: {t['TEXT']}; border: 1px solid {t['BORDER']}; border-radius: 6px; padding: 6px 10px; font-size: 12px; }}
        """)

    # ---------- Data / refresh ----------

    def refresh(self) -> None:
        self.wallpapers = load_wallpapers()
        self.by_id = {w.wid: w for w in self.wallpapers}
        self.selection = read_selection()
        self.fps_map = read_fps_map()
        self.audio_map = read_audio_map()
        self._populate()
        self._reconcile_preview_audio()
        self._update_status()
        self._check_service()

    def _check_service(self) -> None:
        if self._service_proc is not None:
            return
        process = QProcess(self)
        process.setProgram("systemctl")
        process.setArguments(["--user", "is-active", SERVICE])
        process.finished.connect(
            lambda code, _status, proc=process: self._service_finished(proc, code)
        )
        process.errorOccurred.connect(lambda *_args, proc=process: self._service_failed(proc))
        self._service_proc = process
        process.start()

    def _service_finished(self, process: QProcess, code: int) -> None:
        if self._service_proc is not process:
            return
        output = bytes(process.readAllStandardOutput()).decode(errors="replace").strip()
        self._service_active = code == 0 and output == "active"
        self._service_proc = None
        process.deleteLater()
        self._update_status()

    def _service_failed(self, process: QProcess) -> None:
        if self._service_proc is not process:
            return
        self._service_active = False
        self._service_proc = None
        process.deleteLater()
        self._update_status()

    def _stop_service(self) -> None:
        process = self._service_proc
        if process is None:
            return
        if process.state() != QProcess.ProcessState.NotRunning:
            process.kill()
            process.waitForFinished(2000)
        process.deleteLater()
        self._service_proc = None

    def _reconcile_preview_audio(self) -> None:
        if (
            self._preview is not None
            and self._preview_wid is not None
            and self.current is not None
            and self.current.wid == self._preview_wid
        ):
            muted, volume = self.audio_map.get(self._preview_wid, (False, DEFAULT_VOLUME_UI))
            self._apply_preview_audio(muted, volume)

    def _populate(self) -> None:
        selected = self.current.wid if self.current else None
        text = self.search.text().strip().lower()
        wanted = self.type_filter.currentText().lower()
        items = [
            w
            for w in self.wallpapers
            if (not text or text in w.title.lower() or text in w.wid)
            and (wanted == "all types" or w.kind == wanted)
        ]

        sort = self.sort_box.currentText()
        if sort == "Newest first":
            items.sort(key=lambda w: w.mtime, reverse=True)
        elif sort == "Type":
            items.sort(key=lambda w: (w.kind, w.title.lower()))
        else:
            items.sort(key=lambda w: w.title.lower())

        self.list.blockSignals(True)
        self.list.clear()
        for w in items:
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, w.wid)
            item.setSizeHint(QSize(THUMB_W + 16, THUMB_H + 72))

            # Create custom widget for the item
            card = _WallpaperCard(w, w.wid == self.selection)
            self.list.addItem(item)
            self.list.setItemWidget(item, card)
        self.list.blockSignals(False)

        self.count_label.setText(f"{len(items)} of {len(self.wallpapers)}")

        # Restore the previous selection, else the active wallpaper, else the first card.
        target = selected or self.selection
        for row in range(self.list.count()):
            if self.list.item(row).data(Qt.ItemDataRole.UserRole) == target:
                self.list.setCurrentRow(row)
                break
        else:
            if self.list.count():
                self.list.setCurrentRow(0)
            else:
                self.current = None
                self._show_detail(None)

    def _update_status(self) -> None:
        state = "running" if self._service_active else "stopped"
        current = self.by_id.get(self.selection) if self.selection else None
        self.current_label.setText(
            f"Service: {state}   |   Current: {current.title if current else (self.selection or 'none')}"
        )

    def _on_theme_change(self, name: str) -> None:
        global CURRENT_THEME
        if name in THEMES:
            CURRENT_THEME = name
            save_theme(name)
            self._apply_style()

    # ---------- Selection / detail ----------

    def _on_select(self, item: QListWidgetItem | None, _previous=None) -> None:
        # Update active dot on all cards
        for row in range(self.list.count()):
            list_item = self.list.item(row)
            card = self.list.itemWidget(list_item)
            if card and hasattr(card, 'set_active'):
                card.set_active(list_item is item)

        if item is None:
            self.current = None
            self._show_detail(None)
            return
        wid = item.data(Qt.ItemDataRole.UserRole)
        self.current = self.by_id.get(wid)
        self._show_detail(self.current)

    def _on_double_click(self, item: QListWidgetItem) -> None:
        wid = item.data(Qt.ItemDataRole.UserRole)
        if wid in self.by_id:
            self._set_wallpaper(self.by_id[wid])

    def _show_detail(self, w: Wallpaper | None) -> None:
        if self._movie is not None:
            self._movie.stop()
            self._movie = None
        self.preview_label.clear()
        self.preview_label.setText("Select a wallpaper")

        if w is None:
            self.detail_title.setText("")
            self.detail_meta.setText("")
            self.detail_hint.setText("")
            self.audio_card.setVisible(False)
            self._set_detail_enabled(False)
            return

        self._set_detail_enabled(True)
        self._set_preview(w)
        self.detail_title.setText(w.title)
        kind = w.kind.capitalize() if w.kind != "unknown" else "unknown"
        self.detail_meta.setText(f"ID {w.wid}   ·   {kind}")

        muted, volume = self.audio_map.get(w.wid, (False, DEFAULT_VOLUME_UI))
        self.audio_mute.setChecked(muted)
        self.volume_spin.setValue(volume)
        self.audio_card.setVisible(w.has_audio)
        if w.has_audio:
            state = "muted" if muted else f"volume {volume}"
            self.detail_hint.setText(f"This wallpaper has sound. Current setting: {state}.")
        else:
            self.detail_hint.setText("No bundled sound found in this wallpaper.")

        override = self.fps_map.get(w.wid)
        number = _parse_int(override) if override else None
        self.fps_spin.setValue(fps_for(w.wid, self.fps_map))
        self.fps_apply.setText("Apply")
        self.fps_reset.setEnabled(number is not None and 1 <= number <= 240)
        self.set_button.setText("Current wallpaper" if w.wid == self.selection else "Set as wallpaper")
        self.set_button.setEnabled(w.wid != self.selection)

    def _set_preview(self, w: Wallpaper) -> None:
        if w.preview is None:
            self.preview_label.setText("No preview image")
            return
        if w.preview.suffix.lower() == ".gif":
            movie = QMovie(str(w.preview))
            movie.setCacheMode(QMovie.CacheMode.CacheNone)
            if movie.isValid() and movie.jumpToFrame(0):
                frame = movie.currentImage()
                if not frame.isNull():
                    size = frame.size().scaled(
                        DETAIL_W, DETAIL_H, Qt.AspectRatioMode.KeepAspectRatio
                    )
                    movie.setScaledSize(size)
            self._movie = movie
            self.preview_label.setMovie(movie)
            movie.start()
        else:
            pixmap = QPixmap(str(w.preview))
            if pixmap.isNull():
                self.preview_label.setText("No preview image")
            else:
                self.preview_label.setPixmap(
                    pixmap.scaled(
                        DETAIL_W,
                        DETAIL_H,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )

    def _set_detail_enabled(self, enabled: bool) -> None:
        enabled = enabled and not self._cli_busy
        for widget in (
            self.fps_spin,
            self.fps_apply,
            self.fps_reset,
            self.audio_mute,
            self.volume_spin,
            self.audio_apply,
            self.set_button,
            self.preview_button,
            self.folder_button,
            self.copy_button,
        ):
            widget.setEnabled(enabled)

    # ---------- Actions ----------

    def _set_selected(self) -> None:
        if self.current:
            self._set_wallpaper(self.current)

    def _set_wallpaper(self, w: Wallpaper) -> None:
        self._set_status(f"Setting {w.title}…")
        self._run_cli(["set", w.wid], self.refresh)

    def _apply_fps(self) -> None:
        if not self.current:
            return
        fps = self.fps_spin.value()
        self._set_status(f"Applying {fps} fps to {self.current.title}…")
        self._run_cli(["fps", self.current.wid, str(fps)], self.refresh)

    def _reset_fps(self) -> None:
        if not self.current:
            return
        self._run_cli(["fps", self.current.wid, "default"], self.refresh)

    def _apply_audio(self) -> None:
        if not self.current:
            return
        muted = self.audio_mute.isChecked()
        volume = self.volume_spin.value()
        mute_arg = "on" if muted else "off"
        args = ["audio", self.current.wid, "set", mute_arg, str(volume)]
        self._set_status(f"Applying audio to {self.current.title}…")
        self._apply_preview_audio(muted, volume)
        self._run_cli(args, self.refresh)

    def _apply_preview_audio(self, muted: bool, volume_ui: int) -> None:
        """Hotswap the preview, but only when it belongs to the selected wallpaper."""
        if (
            self._preview is None
            or self._preview_control is None
            or self._preview_wid is None
            or self.current is None
            or self.current.wid != self._preview_wid
        ):
            return
        # Convert UI 0-100 to engine 0-128
        volume_eng = round(volume_ui * 128 / 100)
        if not self._write_control(f"volume={0 if muted else volume_eng}\n"):
            return
        self._audio_retry_left = PREVIEW_READY_ATTEMPTS
        self._audio_retry_generation = self._preview_generation
        self._signal_preview_when_ready()

    def _signal_preview_when_ready(self) -> None:
        if self._audio_retry_generation != self._preview_generation:
            return
        process = self._preview
        if process is None or self._preview_wid is None:
            return
        pid = process.processId()
        if pid <= 0 or not engine_ready(pid):
            if self._audio_retry_left > 0:
                self._audio_retry_left -= 1
                self._audio_retry.start(PREVIEW_READY_MS)
            else:
                self._set_status("Preview engine did not become ready")
            return
        try:
            os.kill(pid, signal.SIGUSR1)
        except OSError as exc:
            self._set_status(f"Preview audio signal failed: {exc.strerror or exc}")

    def _write_control(self, text: str) -> bool:
        if self._preview_control is None:
            return False
        try:
            self._preview_control.write_text(text, encoding="utf-8")
        except OSError as exc:
            self._set_status(f"Preview control unavailable: {exc.strerror or exc}")
            return False
        return True

    def _clear_preview_files(self) -> None:
        if self._preview_control is not None:
            try:
                self._preview_control.unlink(missing_ok=True)
            except OSError as exc:
                self._set_status(f"Preview control cleanup failed: {exc.strerror or exc}")
        try:
            PREVIEW_PID_FILE.unlink(missing_ok=True)
        except OSError as exc:
            self._set_status(f"Preview PID cleanup failed: {exc.strerror or exc}")
        self._preview_control = None

    def _write_preview_pid(self, process: QProcess, generation: int) -> None:
        if generation != self._preview_generation or self._preview is not process:
            return
        pid = process.processId()
        if pid <= 0:
            return
        try:
            PREVIEW_PID_FILE.write_text(f"{pid}\n", encoding="ascii")
        except OSError as exc:
            self._set_status(f"Preview PID file unavailable: {exc.strerror or exc}")

    def _live_preview(self) -> None:
        if not self.current:
            return
        self._stop_preview()
        try:
            PREVIEW_CONTROL.write_text("", encoding="utf-8")
        except OSError as exc:
            self._set_status(f"Preview control unavailable: {exc.strerror or exc}")
            return
        self._preview_control = PREVIEW_CONTROL
        generation = self._preview_generation
        wid = self.current.wid
        title = self.current.title
        screen = self.screen().availableGeometry()
        width, height = 960, 540
        x = screen.x() + (screen.width() - width) // 2
        y = screen.y() + (screen.height() - height) // 2
        muted, volume_ui = self.audio_map.get(wid, (False, DEFAULT_VOLUME_UI))
        # Convert UI 0-100 to engine 0-128 for the --volume argument
        volume_eng = round(volume_ui * 128 / 100)
        audio_args = ["--silent"] if muted or volume_eng == 0 else ["--volume", str(volume_eng)]
        process = QProcess(self)
        process.setWorkingDirectory(str(ENGINE_DIR))
        process.setProgram(str(ENGINE_WRAPPER))
        process.setArguments(
            [
                "--window-normal",
                "--window",
                f"{x}x{y}x{width}x{height}",
                "--bg",
                wid,
                "--fps",
                "30",
                "--scaling",
                "fit",
                "--control-file",
                str(PREVIEW_CONTROL),
                *audio_args,
            ]
        )
        process.finished.connect(
            lambda _code, _status, gen=generation: self._preview_finished(gen)
        )
        process.errorOccurred.connect(lambda _err: self._set_status("Live preview failed to start"))
        process.started.connect(lambda: self._write_preview_pid(process, generation))
        self._preview = process
        self._preview_wid = wid
        process.start()
        self.preview_button.setText("Stop preview")
        self._set_status(f"Live preview: {title} (separate window)")

    def _preview_finished(self, generation: int) -> None:
        if generation != self._preview_generation:
            return
        process = self._preview
        self._preview = None
        self._preview_wid = None
        self._audio_retry.stop()
        self._clear_preview_files()
        self.preview_button.setText("Live preview")
        if process is not None:
            process.deleteLater()

    def _stop_preview(self) -> None:
        self._preview_generation += 1
        process = self._preview
        self._preview = None
        self._preview_wid = None
        self._audio_retry.stop()
        if process is not None:
            for signal_object in (process.finished, process.errorOccurred):
                try:
                    signal_object.disconnect()
                except TypeError:
                    pass
            if process.state() != QProcess.ProcessState.NotRunning:
                process.kill()
                process.waitForFinished(2000)
            process.deleteLater()
        self._clear_preview_files()
        self.preview_button.setText("Live preview")

    def _open_folder(self) -> None:
        if self.current:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.current.path)))

    def _copy_id(self) -> None:
        if self.current:
            QApplication.clipboard().setText(self.current.wid)
            self._set_status(f"Copied ID {self.current.wid}")

    def _set_cli_busy(self, busy: bool) -> None:
        self._cli_busy = busy
        self.refresh_button.setEnabled(not busy)
        for button in (self.fps_apply, self.fps_reset, self.audio_apply, self.set_button):
            button.setEnabled(not busy and self.current is not None)

    def _run_cli(self, args: list[str], done=None) -> None:
        if self._cli_busy:
            self._set_status("A live-wallpaper action is already running")
            return
        if not CLI.is_file():
            self._set_status(f"CLI not found: {CLI}")
            return
        process = QProcess(self)
        process.setProgram(str(CLI))
        process.setArguments(args)
        process.finished.connect(
            lambda code, status, proc=process: self._cli_finished(proc, code, status, done)
        )
        process.errorOccurred.connect(lambda *_args, proc=process: self._cli_failed(proc))
        self._cli_process = process
        self._set_cli_busy(True)
        process.start()

    def _cli_finished(self, process: QProcess, code: int, status, done) -> None:
        if self._cli_process is not process:
            return
        self._cli_process = None
        self._set_cli_busy(False)
        output = bytes(process.readAllStandardOutput()).decode(errors="replace").strip()
        errors = bytes(process.readAllStandardError()).decode(errors="replace").strip()
        process.deleteLater()
        failed = status != QProcess.ExitStatus.NormalExit or code != 0
        message = (
            errors or f"live-wallpaper failed (exit {code})"
            if failed
            else output or f"Done (exit {code})"
        )
        self._set_status(message.splitlines()[-1])
        if not failed and done:
            done()

    def _cli_failed(self, process: QProcess) -> None:
        if self._cli_process is not process:
            return
        self._cli_process = None
        self._set_cli_busy(False)
        process.deleteLater()
        self._set_status("Could not run live-wallpaper")

    def _set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt name)
        self._stop_preview()
        process = self._cli_process
        if process is not None:
            if process.state() != QProcess.ProcessState.NotRunning:
                process.kill()
                process.waitForFinished(2000)
            process.deleteLater()
            self._cli_process = None
        self._stop_service()
        if self._movie is not None:
            self._movie.stop()
        super().closeEvent(event)


def run_check() -> int:
    """Offscreen smoke test used by the README verification command."""
    app = QApplication(sys.argv)  # noqa: F841 (needed before QPixmap)
    wallpapers = load_wallpapers()
    window = MainWindow()
    window._stop_service()
    print(f"WORKSHOP={WORKSHOP_DIR}")
    print(f"WALLPAPERS={len(wallpapers)}")
    print(f"WITH_AUDIO={sum(1 for w in wallpapers if w.has_audio)}")
    print(f"SELECTED={read_selection() or 'none'}")
    for w in wallpapers[:3]:
        print(f"  {w.wid}  {w.kind:6}  {w.title}")
    return 0 if wallpapers else 1


def acquire_single_instance_lock():
    """Hold an flock for the process lifetime so a second launch exits quietly."""
    import fcntl

    lock_path = RUNTIME_DIR / f"live-wallpaper-dashboard-{os.getuid()}.lock"
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    handle = os.fdopen(fd, "r+")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        return None
    return handle


def main() -> int:
    if "--check" in sys.argv:
        return run_check()
    cleanup_orphan_preview()
    lock = acquire_single_instance_lock()
    if lock is None:
        return 0
    app = QApplication(sys.argv)
    app.setApplicationName("Live Wallpaper Dashboard")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
