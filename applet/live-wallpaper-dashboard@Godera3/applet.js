/*
 * Live Wallpaper Dashboard panel applet.
 *
 * Left click opens the dashboard, or raises it if it is already running.
 * Right click opens the actions menu: current wallpaper, live preview,
 * service start/stop and a quick-switch list.
 */

const Applet = imports.ui.applet;
const PopupMenu = imports.ui.popupMenu;
const Util = imports.misc.util;
const GLib = imports.gi.GLib;
const Gio = imports.gi.Gio;
const St = imports.gi.St;
const ByteArray = imports.byteArray;

const HOME = GLib.get_home_dir();
const CONFIG = HOME + "/.config/linux-wallpaperengine";
const SELECTION = CONFIG + "/selected-wallpaper";
const FPS_FILE = CONFIG + "/wallpaper-fps";
const WORKSHOP = HOME + "/.steam/steam/steamapps/workshop/content/431960";
const LAUNCHER = HOME + "/.local/bin/live-wallpaper-dashboard";
const CLI = HOME + "/.local/bin/live-wallpaper";
const ENGINE = HOME + "/.local/share/linux-wallpaperengine-cinnamon-portable/linux-wallpaperengine";
const SERVICE = "linux-wallpaperengine.service";
const WINDOW_TITLE = "Live Wallpaper Dashboard";
const POLL_SECONDS = 4;
const DEFAULT_FPS = 30;

function decodeBytes(bytes) {
    if (!bytes) return "";
    try {
        return new TextDecoder().decode(bytes);
    } catch (e) {
        return ByteArray.toString(bytes);
    }
}

function readText(path) {
    try {
        let [ok, data] = GLib.file_get_contents(path);
        if (!ok) return null;
        return decodeBytes(data);
    } catch (e) {
        return null;
    }
}

function runSync(command) {
    try {
        let [ok, out] = GLib.spawn_command_line_sync(command);
        if (!ok) return "";
        return decodeBytes(out).trim();
    } catch (e) {
        return "";
    }
}

// argv form keeps user-controlled ids out of any shell parser.
function runArgv(argv) {
    try {
        let [ok, out] = GLib.spawn_sync(null, argv, null, GLib.SpawnFlags.SEARCH_PATH, null);
        if (!ok) return "";
        return decodeBytes(out).trim();
    } catch (e) {
        return "";
    }
}

function runStatus(argv) {
    try {
        let [, , , status] = GLib.spawn_sync(null, argv, null, GLib.SpawnFlags.SEARCH_PATH, null);
        return status;
    } catch (e) {
        return -1;
    }
}

function mtimeOf(path) {
    try {
        let info = Gio.File.new_for_path(path).query_info("standard::mtime", Gio.FileQueryInfoFlags.NONE, null);
        return info.get_attribute_uint64("standard::mtime");
    } catch (e) {
        return -1;
    }
}

function fileExists(path) {
    return GLib.file_test(path, GLib.FileTest.EXISTS);
}

function currentWallpaperId() {
    let raw = readText(SELECTION);
    return raw ? raw.trim() : null;
}

function readProject(id) {
    let raw = readText(projectPathFor(id));
    if (!raw) return null;
    try {
        return JSON.parse(raw);
    } catch (e) {
        return null;
    }
}

function projectPathFor(id) {
    // Custom wallpapers are stored as absolute paths by the CLI.
    return id.charAt(0) === "/"
        ? id + "/project.json"
        : WORKSHOP + "/" + id + "/project.json";
}

function previewFor(id, data) {
    let base = id.charAt(0) === "/" ? id : WORKSHOP + "/" + id;
    let declared = data && data.preview;
    if (declared && fileExists(base + "/" + declared)) {
        return base + "/" + declared;
    }
    for (let name of ["preview.jpg", "preview.png", "preview.gif", "preview.webp"]) {
        let candidate = base + "/" + name;
        if (fileExists(candidate)) return candidate;
    }
    return null;
}

function listWallpapers() {
    let result = [];
    try {
        let dir = Gio.File.new_for_path(WORKSHOP);
        let enumerator = dir.enumerate_children(
            "standard::name,standard::type",
            Gio.FileQueryInfoFlags.NONE,
            null
        );
        let info;
        while ((info = enumerator.next_file(null)) !== null) {
            if (info.get_file_type() !== Gio.FileType.DIRECTORY) continue;
            let id = info.get_name();
            let data = readProject(id);
            if (!data) continue;
            result.push({
                id: id,
                title: data.title || id,
                preview: previewFor(id, data),
            });
        }
        enumerator.close(null);
    } catch (e) {
        global.logError("Live Wallpaper Dashboard: " + e);
    }
    result.sort((a, b) => a.title.localeCompare(b.title));
    return result;
}

function truncate(text, limit) {
    return text.length > limit ? text.slice(0, limit - 1) + "…" : text;
}

class HeaderItem extends PopupMenu.PopupBaseMenuItem {
    constructor() {
        super({ reactive: false });

        this.box = new St.BoxLayout({ style: "padding: 4px 2px;" });
        this.icon = new St.Icon({ icon_size: 64 });
        this.text = new St.BoxLayout({ vertical: true, style: "padding-left: 10px;" });
        this.titleLabel = new St.Label({ style: "font-weight: bold;" });
        this.metaLabel = new St.Label({ style: "font-size: 0.9em; opacity: 0.85;" });
        this.statusLabel = new St.Label({ style: "font-size: 0.85em;" });

        this.text.add_child(this.titleLabel);
        this.text.add_child(this.metaLabel);
        this.text.add_child(this.statusLabel);
        this.box.add_child(this.icon);
        this.box.add_child(this.text);
        this.addActor(this.box);
        this._iconKey = null;
    }

    update(previewPath, title, meta, status) {
        let key = previewPath || "default";
        if (this._iconKey !== key) {
            this.icon.gicon = previewPath
                ? Gio.icon_new_for_string(previewPath)
                : Gio.ThemedIcon.new("preferences-desktop-wallpaper");
            this._iconKey = key;
        }
        this.titleLabel.set_text(title);
        this.metaLabel.set_text(meta);
        this.statusLabel.set_text(status);
    }
}

class LiveWallpaperApplet extends Applet.TextIconApplet {
    constructor(metadata, orientation, panel_height, instance_id) {
        super(orientation, panel_height, instance_id);

        this.set_applet_icon_symbolic_name("preferences-desktop-wallpaper-symbolic");
        this.set_applet_label("");
        this._running = false;
        this._service = false;
        this._currentId = null;
        this._metaCache = {};
        this._fpsCache = null;
        this._timeouts = [];
        this._signals = [];
        this._pollCount = 0;
        this._serviceDirty = true;
        this._starting = false;
        // Keeps the dot on while a freshly launched process is still starting.
        this._holdRunningUntil = 0;

        this._header = new HeaderItem();
        this._applet_context_menu.addMenuItem(this._header);
        this._applet_context_menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        this._openItem = new PopupMenu.PopupMenuItem("Open Dashboard");
        this._connect(this._openItem, "activate", () => this._toggleDashboard());
        this._applet_context_menu.addMenuItem(this._openItem);

        this._previewItem = new PopupMenu.PopupMenuItem("Live preview current wallpaper");
        this._connect(this._previewItem, "activate", () => this._livePreview());
        this._applet_context_menu.addMenuItem(this._previewItem);

        this._serviceItem = new PopupMenu.PopupMenuItem("Stop wallpaper service");
        this._connect(this._serviceItem, "activate", () => this._toggleService());
        this._applet_context_menu.addMenuItem(this._serviceItem);

        this._switchItem = new PopupMenu.PopupSubMenuMenuItem("Switch wallpaper");
        this._applet_context_menu.addMenuItem(this._switchItem);

        this._applet_context_menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        this._refreshItem = new PopupMenu.PopupMenuItem("Refresh");
        this._connect(this._refreshItem, "activate", () => this._refreshState(true));
        this._applet_context_menu.addMenuItem(this._refreshItem);

        this._connect(this._applet_context_menu, "open-state-changed", (menu, open) => {
            if (open) this._onMenuOpen();
        });

        this._refreshState(true);
        this._timer = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, POLL_SECONDS, () => {
            this._refreshState();
            return true;
        });
    }

    _connect(object, signal, callback) {
        let id = object.connect(signal, callback);
        this._signals.push([object, id]);
        return id;
    }

    _after(delay, callback) {
        let id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, delay, () => {
            this._timeouts = this._timeouts.filter(t => t !== id);
            callback();
            return false;
        });
        this._timeouts.push(id);
        return id;
    }

    _dashboardRunning() {
        return runArgv(["pgrep", "-f", "[w]allpaper_dashboard\\.py"]) !== "";
    }

    _serviceActive() {
        return runStatus(["systemctl", "--user", "is-active", "--quiet", SERVICE]) === 0;
    }

    // Re-read only when the wallpaper or its project.json actually changes.
    _metadataFor(id) {
        if (!id) return null;
        let mtime = mtimeOf(projectPathFor(id));
        let cached = this._metaCache[id];
        if (cached && cached.mtime === mtime) return cached;
        if (mtime < 0 && !cached) return null;
        let data = readProject(id);
        let meta = {
            mtime: mtime,
            title: (data && data.title) || id,
            preview: data ? previewFor(id, data) : null,
        };
        this._metaCache[id] = meta;
        return meta;
    }

    _titleFor(id) {
        if (!id) return "No wallpaper selected";
        let meta = this._metadataFor(id);
        return meta ? meta.title : id;
    }

    _fpsFor(id) {
        if (!id) return DEFAULT_FPS;
        let mtime = mtimeOf(FPS_FILE);
        if (this._fpsCache && this._fpsCache.id === id && this._fpsCache.mtime === mtime) {
            return this._fpsCache.value;
        }
        let value = parseInt(runArgv([CLI, "fps", "get", id]), 10);
        if (!(value >= 1 && value <= 240)) value = DEFAULT_FPS;
        this._fpsCache = { id: id, mtime: mtime, value: value };
        return value;
    }

    _refreshState(force) {
        let running = this._dashboardRunning();
        if (!running && this._holdRunningUntil && Date.now() < this._holdRunningUntil) {
            running = true;
        }
        this._running = running;
        this._pollCount += 1;
        if (force || this._serviceDirty || this._pollCount % 3 === 1) {
            this._service = this._serviceActive();
            this._serviceDirty = false;
        }
        this._currentId = currentWallpaperId();
        this._applyPanelState();
    }

    _applyPanelState() {
        let meta = this._metadataFor(this._currentId);
        let title = this._titleFor(this._currentId);
        let fps = this._fpsFor(this._currentId);

        this._applet_icon.set_opacity(this._running ? 255 : 130);
        this.set_applet_label(this._running ? "●" : "");
        if (this._applet_label) {
            this._applet_label.set_style(this._running ? "color: #8ae234;" : "");
        }

        this.set_applet_tooltip(
            "Live Wallpaper Dashboard — " + (this._running ? "open" : "closed") + "\n" +
            "Current: " + title + (this._currentId ? " (" + this._currentId + ", " + fps + " fps)" : "") + "\n" +
            "Service: " + (this._service ? "running" : "stopped") + "\n" +
            "Click to open or raise."
        );

        this._openItem.setLabel(this._running ? "Raise Dashboard" : "Open Dashboard");
        this._serviceItem.setLabel(this._service ? "Stop wallpaper service" : "Start wallpaper service");

        this._header.update(
            meta ? meta.preview : null,
            title,
            this._currentId ? "ID " + this._currentId + " · " + fps + " fps" : "",
            "Service " + (this._service ? "running" : "stopped") + " · Dashboard " + (this._running ? "open" : "closed")
        );
    }

    _refreshSoon(force) {
        for (let delay of [250, 700, 1500, 2500]) {
            this._after(delay, () => this._refreshState(force));
        }
    }

    _onMenuOpen() {
        this._refreshState(true);
        this._rebuildSwitchMenu();
    }

    _rebuildSwitchMenu() {
        let submenu = this._switchItem.menu;
        submenu.removeAll();

        let wallpapers = listWallpapers();
        if (!wallpapers.length) {
            submenu.addMenuItem(new PopupMenu.PopupMenuItem("No wallpapers found", { reactive: false }));
            return;
        }

        for (let wallpaper of wallpapers) {
            let prefix = wallpaper.id === this._currentId ? "✓  " : "     ";
            let item = new PopupMenu.PopupMenuItem(
                prefix + truncate(wallpaper.title, 42) + "  ·  " + wallpaper.id
            );
            this._connect(item, "activate", () => {
                Util.spawn([CLI, "set", wallpaper.id]);
                this._currentId = wallpaper.id;
                this._after(1500, () => this._refreshState(true));
            });
            submenu.addMenuItem(item);
        }
    }

    _windowId() {
        // --onlyvisible skips the hidden helper window that shares the title.
        let found = runSync("xdotool search --onlyvisible --name '^" + WINDOW_TITLE + "$'");
        return found ? found.split("\n")[0].trim() : "";
    }

    _raiseWindow(windowId) {
        if (!/^[0-9]+$/.test(windowId)) return;
        // wmctrl ignores Muffin's timestamp check; xdotool does not. Bound the
        // wait so a stuck window cannot freeze the panel.
        runSync("timeout 2 xdotool windowactivate --sync " + windowId);
        if (runArgv(["xdotool", "getactivewindow"]) !== windowId) {
            runSync("xdotool windowraise --sync " + windowId);
        }
    }

    _toggleDashboard() {
        // Check the window at click time: the 4 s poll can still say "running"
        // for a moment after the app closes, and a stale flag made the first
        // click a no-op.
        if (this._starting) return;
        let windowId = this._windowId();
        if (windowId) {
            this._raiseWindow(windowId);
            this._running = true;
            this._applyPanelState();
            this._refreshSoon();
            return;
        }

        this._starting = true;
        this._holdRunningUntil = Date.now() + 5000;
        this._running = true;
        this._applyPanelState();

        // The launcher's flock makes a duplicate click exit quietly.
        Util.spawn([LAUNCHER]);
        this._after(1500, () => {
            this._starting = false;
            let id = this._windowId();
            if (id) this._raiseWindow(id);
        });
        this._refreshSoon();
    }

    _livePreview() {
        if (!this._currentId) return;
        // argv carries the selected path verbatim; no shell interprets it.
        Util.spawn([
            ENGINE,
            "--window-normal",
            "--window", "200x150x960x540",
            "--bg", this._currentId,
            "--fps", "30",
            "--scaling", "fit",
            "--silent",
        ]);
    }

    _toggleService() {
        let action = this._service ? "stop" : "start";
        Util.spawn([CLI, action]);
        this._serviceDirty = true;
        this._refreshSoon(true);
    }

    on_applet_clicked(event) {
        this._toggleDashboard();
    }

    on_applet_removed_from_panel() {
        if (this._timer) {
            GLib.source_remove(this._timer);
            this._timer = 0;
        }
        for (let id of this._timeouts) GLib.source_remove(id);
        this._timeouts = [];
        for (let [object, id] of this._signals) object.disconnect(id);
        this._signals = [];
    }
}

function main(metadata, orientation, panel_height, instance_id) {
    return new LiveWallpaperApplet(metadata, orientation, panel_height, instance_id);
}
