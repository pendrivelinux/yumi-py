#!/usr/bin/env python3
"""
This file is part of YUMI

It is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
GNU General Public License for more details. You should have received
a copy of the GNU General Public License along with it. If not, see
<https://www.gnu.org/licenses/>.
Copyright https://yumiusb.com (See YUMI-Copying.txt for more information,
Credits, and Licensing)

YUMI Py - Your Universal Multiboot Integrator: a Python/Tkinter app that
prepares a USB drive with Ventoy and adds ISOs, Windows-on-VHD and
PendriveLinux OS to it.

This file holds the user interface. Everything else - drive detection,
prepare / wipe / install jobs, imaging, test boot, settings - is in the
yumi_engine package (see yumi_engine/__init__.py); its names are re-exported
here. Changes by version: CHANGELOG.md.

Run: python3 yumi_gui.py
Requires: Python 3.9+ with tkinter; distros.json next to this file.
"""
from yumi_engine.errlog import ignored
from yumi_engine.errlog import recent as errlog_recent


# The engine (everything that isn't UI) lives in yumi_engine/ - see its
# __init__.py. Every name is re-exported here, so yumi_gui.<name> works as before.
from yumi_engine.core import *  # noqa: F401,F403
from yumi_engine.theme import *  # noqa: F401,F403
from yumi_engine.winraw import *  # noqa: F401,F403
from yumi_engine.drives import *  # noqa: F401,F403
from yumi_engine.imaging import *  # noqa: F401,F403
from yumi_engine.jobs import *  # noqa: F401,F403
from yumi_engine.testboot import *  # noqa: F401,F403

# ── Version / update check ───────────────────────────────────────────────────
# Bump APP_VERSION on each release. UPDATE_CHECK_URL should point to a plain
# text file containing just the latest version string (mirrors the
# yumiversion.txt pattern used by YUMI.nsi's own "Checker" function).
APP_VERSION         = "1.1.16"
UPDATE_CHECK_URL    = "https://yumiusb.com/downloads/yumipyversion.txt"
UPDATE_DOWNLOAD_URL = "https://yumiusb.com/yumi_py/#download-yumi"
# Quiet check at startup: says nothing unless a newer version is out, and asks
# only once per new version. The user can turn it off in the About tab
# (settings key "check_updates_at_startup"); the manual button always works.
AUTO_CHECK_FOR_UPDATES = True
# Where to get PendriveLinux OS - the .img.xz the OS Image tab installs.
PENDRIVELINUX_OS_URL = "https://pendrivelinux.com/os"


# ═════════════════════════════════════════════════════════════════════════
# SECTION 10: GUI — SHARED WIDGETS & HELPERS
# ═════════════════════════════════════════════════════════════════════════
# ── GUI helpers ────────────────────────────────────────────────────────────────

class DropPill(tk.Label):
    """A place to drop files that can also be clicked to browse. Two looks:
    a small pill (Create tab's search row) or, wrapping an existing frame's
    border, the Add Multiple browse zone. set_active() lights it while files
    are dragged over it (where the platform reports that - Linux); flash()
    briefly lights it after a drop so the drop is seen to have landed."""

    def __init__(self, parent, text, command=None):
        super().__init__(parent, text=text, bg=C["panel2"], fg=C["accent"],
                         font=UF(9, "bold"), padx=10, pady=3, cursor="hand2",
                         highlightthickness=1, highlightbackground=C["border"],
                         highlightcolor=C["accent"])
        self._flash_after = None
        if command:
            self.bind("<Button-1>", lambda e: command())
        self.bind("<Enter>", lambda e: self.configure(highlightbackground=C["accent"]))
        self.bind("<Leave>", lambda e: self.set_active(False))

    def set_active(self, on: bool):
        _drop_light(self, on)

    def flash(self, ms: int = 700):
        _drop_flash(self, ms)


def _drop_light(widget, on: bool):
    """Light / unlight a drop target's border (a DropPill or a highlight-bordered Frame)."""
    try:
        widget.configure(highlightbackground=C["accent"] if on else C["border"])
    except Exception:
        ignored()


def _drop_flash(widget, ms: int = 700):
    _drop_light(widget, True)
    prev = getattr(widget, "_yumi_flash_after", None)
    if prev:
        try:
            widget.after_cancel(prev)
        except Exception:
            ignored()
    try:
        widget._yumi_flash_after = widget.after(ms, lambda: _drop_light(widget, False))
    except Exception:
        ignored()


def styled_button(parent, text, command=None, accent=False, danger=False,
                  success=False, small=False, **kw):
    bg  = C["success"] if success else (C["accent"] if accent else (C["danger"] if danger else C["panel2"]))
    fg  = C["bg"] if success or accent or danger else C["text"]
    pad = (6, 3) if small else (12, 6)
    btn = tk.Button(parent, highlightthickness=0, text=text, command=command,
                    bg=bg, fg=fg, activebackground=bg, activeforeground=fg,
                    relief="flat", cursor="hand2",
                    font=UF(9 if small else 10),
                    padx=pad[0], pady=pad[1], bd=0, **kw)
    return btn

def _pointer_inside(widget) -> bool:
    """True if the mouse pointer is over `widget` or any widget inside it."""
    try:
        w = widget.winfo_containing(widget.winfo_pointerx(), widget.winfo_pointery())
    except Exception:      # e.g. over a combobox popdown Tk doesn't know as a widget
        return False
    while w is not None:
        if w is widget:
            return True
        w = getattr(w, "master", None)
    return False

def _attach_wheel_scroll(canvas) -> None:
    """Mouse-wheel scrolling for a scrollable canvas list, with the pointer anywhere over
    it - rows included - not only over the scrollbar. Safe on lists that are rebuilt."""
    def _wheel(e):
        try:
            if not canvas.winfo_exists() or canvas.yview() == (0.0, 1.0):
                return
        except Exception:
            return
        if e.num == 4:
            canvas.yview_scroll(-1, "units")
        elif e.num == 5:
            canvas.yview_scroll(1, "units")
        elif e.delta:
            canvas.yview_scroll(int(-1 * (e.delta / 120)) or (-1 if e.delta > 0 else 1), "units")

    def _bind(_e=None):
        canvas.bind_all("<MouseWheel>", _wheel)
        canvas.bind_all("<Button-4>", _wheel)
        canvas.bind_all("<Button-5>", _wheel)

    def _unbind(_e=None):
        if canvas.winfo_exists() and _pointer_inside(canvas):
            return          # moved onto a row inside the list - keep scrolling
        canvas.unbind_all("<MouseWheel>")
        canvas.unbind_all("<Button-4>")
        canvas.unbind_all("<Button-5>")

    canvas.bind("<Enter>", _bind, add="+")
    canvas.bind("<Leave>", _unbind, add="+")
    # A rebuilt list gets no <Enter> until the mouse moves: take the wheel now if needed.
    canvas.after_idle(lambda: canvas.winfo_exists() and _pointer_inside(canvas) and _bind())


def divider(parent, **kw):
    return tk.Frame(parent, bg=C["border"], height=1, **kw)

class ToolTip:
    """A small delayed hover tooltip for any Tk widget - a borderless
    Toplevel with a single wrapped Label in it, positioned just under the
    widget. Works the same for buttons, checkboxes, comboboxes, or plain
    labels; nothing tied to a specific widget type.

    Usage is fire-and-forget - `ToolTip(widget, "explanation")` binds its
    own <Enter>/<Leave>/<ButtonPress> handlers and manages its own
    lifetime, so the caller doesn't need to keep a reference around (see
    the add_tooltip() convenience wrapper below, which is the form used
    throughout this file).
    """
    DELAY_MS = 500
    WRAP_PX = 280

    def __init__(self, widget, text: str):
        self.widget = widget
        self.text = text
        self._after_id = None
        self._tip = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event=None):
        self._cancel_pending()
        self._after_id = self.widget.after(self.DELAY_MS, self._show)

    def _cancel_pending(self):
        if self._after_id is not None:
            try:
                self.widget.after_cancel(self._after_id)
            except Exception:
                ignored()
            self._after_id = None

    def _show(self):
        self._after_id = None
        if self._tip is not None or not self.widget.winfo_exists():
            return
        x = self.widget.winfo_rootx() + 12
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        self._tip = tk.Toplevel(self.widget)
        self._tip.wm_overrideredirect(True)
        try:
            self._tip.wm_attributes("-topmost", True)
        except Exception:
            ignored()
        self._tip.wm_geometry(f"+{x}+{y}")
        border = tk.Frame(self._tip, bg=C["border"], bd=0)
        border.pack()
        tk.Label(border, text=self.text, bg=C["panel2"], fg=C["text"],
                font=UF(9), justify="left", wraplength=self.WRAP_PX,
                padx=8, pady=5).pack(padx=1, pady=1)

    def _hide(self, _event=None):
        self._cancel_pending()
        if self._tip is not None:
            try:
                self._tip.destroy()
            except Exception:
                ignored()
            self._tip = None


def add_tooltip(widget, text: str) -> ToolTip:
    """Attach a hover tooltip to any widget. See ToolTip for details."""
    return ToolTip(widget, text)


def _hex_to_rgb(h: str) -> Tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _blend_hex(a_hex: str, b_hex: str, t: float) -> str:
    """Linearly interpolates between two "#RRGGBB" colors at fraction t
    (0 -> a_hex, 1 -> b_hex), returning a "#RRGGBB" string.

    This is the pure-Tk fallback Spinner/IconSpinnerButton's _tick()
    fall back to when Pillow isn't installed (_PIL_AVAILABLE is False)
    and _make_breath_frames() can't pre-render actual image frames - the
    breathing dot is then drawn as a plain Tk canvas oval whose fill
    color has to be stepped by hand each tick instead. Was called from
    both of those fallback branches but never actually defined, which
    only ever surfaces on a machine without Pillow (a Pillow install
    skips this code path entirely via the pre-rendered _frames list),
    crashing _start_refresh_spinner() -> refresh_drives() before the
    drive scan itself ever runs - so no Pillow looked like "drives
    stopped being detected", when really the scan never started."""
    a = _hex_to_rgb(a_hex)
    b = _hex_to_rgb(b_hex)
    r, g, bl = (round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return f"#{r:02x}{g:02x}{bl:02x}"


_BREATH_FRAMES = 30  # frames per full grow-and-shrink breath cycle


def _make_breath_frames(size: int, accent_hex: str, bg_hex: str,
                         min_r_frac: float, max_r_frac: float,
                         supersample: int = 6):
    """Pre-renders one full "breath" cycle (dot growing+brightening then
    shrinking+dimming, sine-eased) as a list of ImageTk.PhotoImage
    frames, via Pillow: drawn at `supersample`x resolution, softened
    with a light Gaussian blur for a glow-y edge, then downsampled with
    LANCZOS. That downsample step is what actually anti-aliases the
    edge - Tk's own canvas shapes have no anti-aliasing at all, which
    is why the plain-Tk oval/arc versions of this widget looked jagged
    at small sizes. Returns [] if Pillow isn't available; callers fall
    back to a plain Tk-drawn circle in that case."""
    if not _PIL_AVAILABLE:
        return []
    ss = size * supersample
    bg_rgb = _hex_to_rgb(bg_hex)
    accent_rgb = _hex_to_rgb(accent_hex)
    blur_radius = supersample / 2.2
    cx = cy = ss / 2
    frames = []
    for i in range(_BREATH_FRAMES):
        t = (math.sin(2 * math.pi * i / _BREATH_FRAMES) + 1) / 2
        r = (min_r_frac + (max_r_frac - min_r_frac) * t) * ss
        color = tuple(round(bg_rgb[k] + (accent_rgb[k] - bg_rgb[k]) * t) for k in range(3))
        img = Image.new("RGB", (ss, ss), bg_rgb)
        ImageDraw.Draw(img).ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
        img = img.filter(ImageFilter.GaussianBlur(radius=blur_radius))
        img = img.resize((size, size), Image.LANCZOS)
        frames.append(ImageTk.PhotoImage(img))
    return frames


class Spinner(tk.Canvas):
    """A small, fixed-footprint "busy" indicator: a single dot that
    breathes - growing and brightening, then shrinking and fading back
    toward the background, on a smooth sine wave. An original soft
    glow-pulse look (not any particular brand's mark), rendered via
    Pillow (see _make_breath_frames) so the edge is genuinely
    anti-aliased rather than a raw, jagged Tk-canvas shape.

    Fixed canvas size regardless of idle/spinning state, so nothing
    beside it ever gets bumped. Fully blank while idle/stopped.

    Usage: create once, pack/place it wherever the old spinner text
    used to live (or right beside it), then call start()/stop() around
    the background work, same as the old _start_x_spinner()/
    _stop_x_spinner() pair.
    """

    TICK_MS = 35

    def __init__(self, parent, size: int = 18, color: str = None,
                 bg: str = None, **kw):
        self._size = size
        bg_color = bg or C["panel"]
        super().__init__(parent, width=size, height=size,
                          bg=bg_color, highlightthickness=0, **kw)
        self._color = color or C["accent"]
        self._bg_color = bg_color
        self._after_id = None
        self._frame_idx = 0
        self._frames: List = []
        # Pure-Tk fallback (used only if Pillow isn't available)
        self._min_r = size * 0.14
        self._max_r = size * 0.34
        self._dot_id = self.create_oval(
            size / 2 - self._min_r, size / 2 - self._min_r,
            size / 2 + self._min_r, size / 2 + self._min_r,
            fill=bg_color, outline="")
        self._image_id = None

    def start(self):
        """Idempotent - safe to call again while already spinning."""
        if self._after_id is not None:
            return
        if not self._frames:
            self._frames = _make_breath_frames(
                self._size, self._color, self._bg_color, 0.14, 0.34)
        self._frame_idx = 0
        self._tick()

    def _tick(self):
        if self._frames:
            if self._image_id is None:
                self._image_id = self.create_image(
                    self._size / 2, self._size / 2, image=self._frames[0])
            self.itemconfig(self._image_id, image=self._frames[self._frame_idx])
            self._frame_idx = (self._frame_idx + 1) % len(self._frames)
        else:
            t = (math.sin(2 * math.pi * self._frame_idx / _BREATH_FRAMES) + 1) / 2
            r = self._min_r + (self._max_r - self._min_r) * t
            cx = cy = self._size / 2
            self.coords(self._dot_id, cx - r, cy - r, cx + r, cy + r)
            self.itemconfig(self._dot_id, fill=_blend_hex(self._bg_color, self._color, t))
            self._frame_idx = (self._frame_idx + 1) % _BREATH_FRAMES
        self._after_id = self.after(self.TICK_MS, self._tick)

    def stop(self):
        if self._after_id is not None:
            self.after_cancel(self._after_id)
            self._after_id = None
        if self._image_id is not None:
            self.delete(self._image_id)
            self._image_id = None
        r = self._min_r
        cx = cy = self._size / 2
        self.coords(self._dot_id, cx - r, cy - r, cx + r, cy + r)
        self.itemconfig(self._dot_id, fill=self._bg_color)


class IconSpinnerButton(tk.Canvas):
    """A small icon button that morphs in place into a Spinner-style
    breathing dot while busy, instead of swapping its text for ASCII
    spin frames. Since idle icon and busy dot are just two draw states
    of the same fixed-size canvas, the button never resizes and nothing
    beside it (e.g. the drive combobox) ever gets bumped around.

    Drop-in visual replacement for `styled_button(parent, icon, cmd,
    small=True)` in the specific case of a small square icon-only
    button that also needs a busy/spinning state.
    """

    TICK_MS = 35

    def __init__(self, parent, icon: str, command, size: int = 26, **kw):
        super().__init__(parent, width=size, height=size,
                          bg=kw.pop("bg", C["panel"]), highlightthickness=0,
                          cursor="hand2", **kw)
        self._size = size
        self._icon = icon
        self._command = command
        self._spinning = False
        self._after_id = None
        self._frame_idx = 0
        self._frames: List = []
        self._bg_id = None
        self._image_id = None
        self._draw_idle()
        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", lambda _e: self._hover(True))
        self.bind("<Leave>", lambda _e: self._hover(False))

    def _round_rect(self, x1, y1, x2, y2, r, **kw):
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
               x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
               x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return self.create_polygon(pts, smooth=True, **kw)

    def _hover(self, entering: bool):
        if self._spinning or self._bg_id is None:
            return
        self.itemconfig(self._bg_id, fill=C["border"] if entering else C["panel2"])

    def _draw_idle(self):
        self.delete("all")
        self._image_id = None
        s = self._size
        self._bg_id = self._round_rect(1, 1, s - 1, s - 1, 6,
                                        fill=C["panel2"], outline="")
        self.create_text(s / 2, s / 2, text=self._icon, fill=C["text"],
                          font=UF(10))

    def _on_click(self, _event=None):
        if self._spinning:
            return
        if self._command:
            self._command()

    def start(self):
        """Idempotent - see Spinner.start()."""
        if self._spinning:
            return
        self._spinning = True
        self._frame_idx = 0
        self.configure(cursor="arrow")
        self.delete("all")
        s = self._size
        self._round_rect(1, 1, s - 1, s - 1, 6, fill=C["panel2"], outline="")
        self._frames = _make_breath_frames(s, C["accent"], C["panel2"], 0.11, 0.26)
        self._image_id = None
        self._tick()

    def _tick(self):
        s = self._size
        if self._frames:
            if self._image_id is None:
                self._image_id = self.create_image(s / 2, s / 2, image=self._frames[0])
            self.itemconfig(self._image_id, image=self._frames[self._frame_idx])
            self._frame_idx = (self._frame_idx + 1) % len(self._frames)
        else:
            t = (math.sin(2 * math.pi * self._frame_idx / _BREATH_FRAMES) + 1) / 2
            min_r, max_r = s * 0.11, s * 0.26
            r = min_r + (max_r - min_r) * t
            cx = cy = s / 2
            if self._image_id is None:
                self._image_id = self.create_oval(cx - r, cy - r, cx + r, cy + r,
                                                    fill=C["panel2"], outline="")
            self.coords(self._image_id, cx - r, cy - r, cx + r, cy + r)
            self.itemconfig(self._image_id, fill=_blend_hex(C["panel2"], C["accent"], t))
            self._frame_idx = (self._frame_idx + 1) % _BREATH_FRAMES
        self._after_id = self.after(self.TICK_MS, self._tick)

    def stop(self):
        self._spinning = False
        if self._after_id is not None:
            self.after_cancel(self._after_id)
            self._after_id = None
        self.configure(cursor="hand2")
        self._draw_idle()



# ═════════════════════════════════════════════════════════════════════════
# SECTION 11: GUI — MAIN APPLICATION (YumiApp)
# ═════════════════════════════════════════════════════════════════════════
# ── Main Application ───────────────────────────────────────────────────────────

class YumiApp(tk.Tk):
    def __init__(self):
        super().__init__(className="YUMI")
        _init_fonts()  # resolve UI/mono font families now that a Tk root exists
        _init_scale(self)  # resolve display scale now that a Tk root exists
        self.title(f"YUMI - Your Universal Multiboot Installer (v{APP_VERSION})")
        self.configure(bg=C["bg"])
        # Sidebar holds: drive section (~130px) + drive info (~110px) +
        # prepare button (~60px) + iso/persist/install sections (~160px) +
        # dividers/padding (~40px) = ~500px min height. Header sizes itself
        # to content now (~52-64px depending on scale).
        # Base sizes are for a normal-DPI display; scaled() adjusts them for
        # the detected display density AND the user's UI Scale preset (see
        # _detect_scale/USER_SCALE above).
        #
        # Never open (or let the user shrink below) something bigger than the
        # actual screen - a 125% UI Scale preset on a 1366x768 laptop would
        # otherwise request a taller window than the desktop itself. Floor at
        # a smaller hard minimum so the layout still has room to work with;
        # the sidebar is scrollable (see _build_sidebar) so content beyond
        # that floor is reachable even when squeezed.
        FLOOR_W, FLOOR_H = 760, 620
        desired_w, desired_h = scaled_window(900), scaled_window(800)
        screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
        max_w = max(FLOOR_W, screen_w - 40)   # leave a little breathing room
        max_h = max(FLOOR_H, screen_h - 80)   # leave room for taskbar/dock
        win_w = min(desired_w, max_w)
        win_h = min(desired_h, max_h)
        self.minsize(min(scaled_window(FLOOR_W), win_w), min(scaled_window(FLOOR_H), win_h))
        self.geometry(f"{win_w}x{win_h}")

        # State
        self.drives:          List[dict]  = []
        self.selected_drive:  Optional[dict] = None
        self.current_tab:     str = "create"
        self.selected_distro: Optional[dict] = None
        self.iso_path:        str         = ""
        self.search_var       = StringVar()
        self.cat_filter       = StringVar(value="all")
        self.persist_var      = BooleanVar(value=False)
        self.persist_mb_var   = IntVar(value=4096)
        self.persist_live_var = StringVar(value="8192")   # for live/Debian zip picker
        self.vhd_size_mb_var  = IntVar(value=30000)       # Windows-On-VHD size
        self.vtoy_nosb_var    = BooleanVar(value=False)   # False = Secure Boot support ON (default)
        # One setting for every task that overwrites a drive (Prepare, Write image).
        # Last-used drive options. They are edited in PrepareDriveDialog (shown by
        # Prepare / Update) and remembered between runs.
        _fs0 = str(_SETTINGS.get("prep_fs", "EXFAT")).upper()
        self.vtoy_fs_var      = StringVar(value=_fs0 if _fs0 in ("EXFAT", "NTFS", "FAT32") else "EXFAT")
        _r0 = str(_SETTINGS.get("prep_reserve_gb", "0"))
        self.vtoy_reserve_var = StringVar(
            value=_r0 if _r0 and re.fullmatch(r"\d{0,4}(\.\d{0,2})?", _r0) else "0")
        _rf0 = str(_SETTINGS.get("prep_reserve_fs", "NONE")).upper()
        self.vtoy_reserve_fs_var = StringVar(value=_rf0 if _rf0 in RESERVE_FS_CHOICES else "NONE")
        self._detail_dl_url   = ""
        self._detail_hp_url   = ""
        # Cheap - parsed from the bundled payload's dir/zip name, not
        # read from inside it - so fine to compute once up front. Used
        # by on_prepare_click()'s Update path to show what version is
        # about to be written, alongside installed_ventoy_version()'s
        # (comparatively expensive) read of what's on the drive now.
        self.packaged_ventoy_ver = packaged_ventoy_version()
        # Installed-Ventoy-on-selected-drive cache, so selecting a drive (or
        # any _update_drive_info refresh) doesn't re-mount its EFI partition
        # every time. {drive_key: (installed_or_None, expires_at)}. The
        # generation counter lets a prepare job invalidate reads still in
        # flight; the in-flight set stops duplicate concurrent reads.
        self._vtoy_ver_cache = {}
        self._vtoy_ver_inflight = set()
        self._vtoy_ver_gen = 0

        # Load icon (used for window icon and header logo)
        self._icon_image = None
        self._icon_thumb = None
        try:
            icon_path = BASE_DIR / "yumi_icon.png"
            if icon_path.exists():
                self._icon_image = PhotoImage(file=str(icon_path))
                self.iconphoto(True, self._icon_image)
                # Scale down for header: 64px / 2 = 32px fits the 36px slot
                # cleanly at normal DPI. scaled_subsample() shrinks the
                # divisor on high-DPI displays so this stays ~32 *physical*
                # pixels instead of shrinking further with the pixel density.
                sub = scaled_subsample(2)
                self._icon_thumb = self._icon_image.subsample(sub, sub)
            # On Windows, iconphoto() alone often fails to update the taskbar /
            # title-bar / Alt-Tab icon (a long-standing Tk-on-Windows quirk) -
            # it only reliably affects the small in-window icon. Always also
            # set iconbitmap from the .ico (which has proper multi-size 32-bit
            # frames) so the exe-equivalent icon shows everywhere, not just as
            # a fallback for when yumi_icon.png is missing.
            if IS_WINDOWS:
                ico_path = BASE_DIR / "yumi.ico"
                if ico_path.exists():
                    self.iconbitmap(default=str(ico_path))
        except Exception:
            ignored()

        # Pre-render emoji icons from NotoColorEmoji.ttf (Linux only, pure stdlib)
        self._emoji_imgs: dict = self._load_emoji_imgs()

        self._build_ui()
        try:
            self.after(100, self.refresh_drives)
        except Exception:
            ignored()
        # Quiet new-version check a few seconds after startup (turned off by
        # AUTO_CHECK_FOR_UPDATES or the About tab's checkbox).
        if AUTO_CHECK_FOR_UPDATES and _SETTINGS.get("check_updates_at_startup", True):
            self.after(3000, lambda: self.check_for_updates(manual=False))

        self._job_queue: Optional[queue.Queue] = None
        self._job_cancel_event: Optional[threading.Event] = None
        self._poll_job()

        # Live drive insert/removal detection - see _poll_drive_changes.
        # Runs independently of the manual refresh button and of toggling
        # "Show all drives" (which already triggers its own refresh_drives()
        # directly via the checkbox's command).
        self._drive_poll_fp: Optional[tuple] = None
        self._drive_poll_pending_fp: Optional[tuple] = None
        self._drive_poll_scanning: bool = False
        self.after(3000, self._poll_drive_changes)

        # Drag and drop of ISO files (see yumi_dragdrop.py), once the window exists
        # on screen. Without it the Browse buttons work as before.
        self._dnd_backend = ""
        self.after(400, self._enable_drag_and_drop)

        # Bumped on every refresh_drives() call and stamped onto that call's
        # background scan; _apply_drive_scan() drops any result whose stamp
        # doesn't match the latest, so a slow scan can never clobber the UI
        # with stale data after a newer scan has already landed.
        self._drive_scan_token: int = 0

        # Drive-scan results are handed from the background worker thread to
        # the main thread through this queue rather than by calling
        # self.after() directly from that thread. Calling Tk methods from a
        # non-main thread depends on the underlying Tcl build being
        # thread-safe about it - some Tcl/Tk builds handle it fine, but it's
        # not guaranteed, and a build where it silently no-ops (rather than
        # raising) is exactly the kind of bug that's invisible until you
        # trace it. Routing through a plain queue.Queue, drained only by a
        # poller that the main thread itself scheduled, sidesteps that
        # entirely regardless of the Tcl build's threading behavior.
        self._drive_scan_queue: "queue.Queue" = queue.Queue()
        self._poll_drive_scan_queue()

        # Set from a job's "done" message (see _poll_job) when the job
        # reports the device it actually ended up acting on - notably
        # run_prepare, where Ventoy's fresh-install repartitioning can get
        # the drive reassigned to a different letter mid-job (e.g. H: →
        # F:). Consumed once by _refresh_drives_and_status so the drive
        # that was just prepared stays selected instead of the refresh
        # falling back to whatever now happens to be first in the list.
        self._last_job_device: Optional[str] = None
        # Set by _apply_drive_scan on every scan - True if match_device (or
        # "nothing to match") was satisfied, False if a specific target
        # device was requested but not found in that scan's results yet.
        self._last_match_found: bool = True
        # True while _refresh_drives_and_status/_refresh_drives_poll is
        # working through its post-job reselect retries (see there for why
        # _poll_drive_changes must stay out of the way during this window).
        self._post_job_settling: bool = False

        # self.refresh_btn (an IconSpinnerButton) spins in place while a
        # background scan (refresh_drives()) is in flight - covers a
        # manual click AND a poller-triggered refresh, since both go
        # through refresh_drives(). See _start_refresh_spinner()'s
        # docstring. The widget owns its own animation state now, so
        # there's nothing to track here.

        # Toast notifications (see _show_toast) for drives appearing/
        # disappearing - fired from _apply_drive_poll_fp, which already has
        # the confirmed-identity-change fingerprint. None until the poller's
        # first confirmed reading, specifically so app startup (where every
        # already-plugged-in drive is "new" from an empty baseline) doesn't
        # fire a connected toast for each one.
        self._active_toasts: List[tk.Toplevel] = []

    # ── UI Construction ────────────────────────────────────────────────────────

    def _load_emoji_imgs(self) -> dict:
        """
        Extract emoji PNGs directly from NotoColorEmoji.ttf (pure stdlib, no Pillow).
        Returns a dict mapping emoji char -> tk.PhotoImage, or {} if unavailable.
        Only runs on Linux; on Windows emoji render natively in tkinter labels.
        """
        if not IS_LINUX:
            return {}

        import struct
        from pathlib import Path as _Path

        FONT_PATHS = [
            "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
            "/usr/share/fonts/noto/NotoColorEmoji.ttf",
            "/usr/share/fonts/NotoColorEmoji.ttf",
        ]
        font_path = next((_Path(p) for p in FONT_PATHS if _Path(p).exists()), None)
        if font_path is None:
            return {}

        try:
            data = font_path.read_bytes()

            # Parse table directory
            num_tables = struct.unpack_from('>H', data, 4)[0]
            tables: Dict[str, Tuple[int, int]] = {}
            for i in range(num_tables):
                tag, _, offset, length = struct.unpack_from('>4sIII', data, 12 + i * 16)
                tables[tag.decode('ascii', errors='replace')] = (offset, length)

            if 'CBDT' not in tables or 'CBLC' not in tables or 'cmap' not in tables:
                return {}

            cbdt_off = tables['CBDT'][0]
            cblc_off = tables['CBLC'][0]
            cmap_off = tables['cmap'][0]

            # Build list of cmap subtables
            num_sub = struct.unpack_from('>H', data, cmap_off + 2)[0]
            subtables = []
            for i in range(num_sub):
                pid, eid, off = struct.unpack_from('>HHI', data, cmap_off + 4 + i * 8)
                subtables.append((pid, eid, cmap_off + off))

            def glyph_id(cp: int) -> Optional[int]:
                for _, _, off in subtables:
                    if struct.unpack_from('>H', data, off)[0] == 12:
                        n_groups = struct.unpack_from('>I', data, off + 12)[0]
                        for g in range(n_groups):
                            s, e, sg = struct.unpack_from('>III', data, off + 16 + g * 12)
                            if s <= cp <= e:
                                return sg + (cp - s)
                return None

            # Parse CBLC first bitmap size table
            size_off = cblc_off + 8
            index_tables_off = struct.unpack_from('>I', data, size_off)[0]
            num_index_tables = struct.unpack_from('>I', data, size_off + 8)[0]

            def extract_png(gid: int) -> Optional[bytes]:
                for t in range(num_index_tables):
                    entry_off = size_off + index_tables_off + t * 8
                    first_g, last_g, add_off = struct.unpack_from('>HHI', data, entry_off)
                    if not (first_g <= gid <= last_g):
                        continue
                    sub_off = entry_off + add_off
                    _, _, img_data_off = struct.unpack_from('>HHI', data, sub_off)
                    idx = gid - first_g
                    off_a = struct.unpack_from('>I', data, sub_off + 8 + idx * 4)[0]
                    off_b = struct.unpack_from('>I', data, sub_off + 8 + (idx + 1) * 4)[0]
                    chunk = data[cbdt_off + img_data_off + off_a:
                                 cbdt_off + img_data_off + off_b]
                    png_pos = chunk.find(b'\x89PNG')
                    if png_pos >= 0:
                        return chunk[png_pos:]
                return None

            # Glyphs are 136x128px - subsample(6) → ~22x21px, fits inline
            # icons at normal DPI. scaled_subsample() shrinks the divisor on
            # high-DPI displays so these stay the same physical size instead
            # of shrinking further with the pixel density.
            SUBSAMPLE = scaled_subsample(6)
            result: dict = {}
            emojis = ('🐧', '🐾', '🕵️', '🛡️', '🔧', '💀', '🪟', '🛠️', '💾', '📦', '🔍', '📂')
            for emoji in emojis:
                cp = ord(emoji[0])  # first codepoint handles ZWJ sequences gracefully
                gid = glyph_id(cp)
                if gid is None:
                    continue
                png_bytes = extract_png(gid)
                if png_bytes is None:
                    continue
                try:
                    img = PhotoImage(data=png_bytes)
                    img = img.subsample(SUBSAMPLE, SUBSAMPLE)
                    result[emoji] = img
                except Exception:
                    continue

            return result

        except Exception:
            return {}

    def _build_ui(self):
        # No fixed height on purpose: the header sizes itself to its content,
        # so the nav buttons aren't clipped when UI Scale makes fonts bigger.
        header = tk.Frame(self, bg=C["panel"])
        header.pack(fill="x")

        logo_frame = tk.Frame(header, bg=C["panel"], cursor="hand2")
        # anchor="s" + zero bottom pad so the logo row (and the icon inside
        # it, which is normally the tallest child) sits flush against the
        # header's bottom edge - right on top of the divider line below -
        # instead of floating centered with dead space under it. A little
        # top pad is kept for breathing room above the icon.
        logo_frame.pack(side="left", padx=12, pady=(3, 0), anchor="s")
        go_home = lambda e=None: _open_url("https://yumiusb.com/yumi_py/")
        if self._icon_thumb:
            logo_icon = tk.Label(logo_frame, image=self._icon_thumb, bg=C["panel"], cursor="hand2")
        else:
            disk_img = self._emoji_imgs.get("💾") if IS_LINUX else None
            if disk_img:
                logo_icon = tk.Label(logo_frame, image=disk_img, bg=C["panel"], cursor="hand2")
                logo_icon.image = disk_img
            else:
                logo_icon = tk.Label(logo_frame, text="💾" if IS_WINDOWS else "■",
                                     bg=C["panel"], font=_uf(18), cursor="hand2")
        logo_icon.pack(side="left", padx=(0, 4))
        title_lbl = tk.Label(logo_frame, text="YUMI", bg=C["panel"], fg=C["yumi"],
                              font=UF(20, "bold"), cursor="hand2")
        title_lbl.pack(side="left")
        version_lbl = tk.Label(logo_frame, text=f" v{APP_VERSION}",
                                bg=C["panel"], fg=C["muted"], font=UF(9), cursor="hand2")
        version_lbl.pack(side="left")
        for w in (logo_frame, logo_icon, title_lbl, version_lbl):
            w.bind("<Button-1>", go_home)
        # Tooltip only on the "YUMI" text itself - each widget above had its
        # own independent tooltip binding, and since the tooltip position is
        # computed from whichever widget triggered it (its own rootx/rooty/
        # height), the popup would jump around depending on which sliver of
        # the logo block the cursor happened to be over. One binding, one
        # fixed anchor point.
        add_tooltip(title_lbl, "Visit the YUMI project page")

        # Wrapped in a Canvas so the tab strip can scroll horizontally
        # instead of just getting clipped by the window edge when there
        # isn't room for every tab (narrow window, long labels, or Advanced
        # mode adding the Backup/Restore tab). A horizontal scrollbar only
        # appears when the tabs actually don't fit; otherwise this looks
        # exactly like a plain right-aligned row of buttons.
        nav_outer = tk.Frame(header, bg=C["panel"])
        nav_outer.pack(side="right", fill="y", padx=(6, 12))
        nav_canvas = tk.Canvas(nav_outer, bg=C["panel"], highlightthickness=0)
        nav_canvas.pack(side="top", fill="both", expand=True)
        nav_hbar = tk.Scrollbar(nav_outer, orient="horizontal", command=nav_canvas.xview)
        nav_canvas.configure(xscrollcommand=nav_hbar.set)

        nav = tk.Frame(nav_canvas, bg=C["panel"])
        nav_canvas.create_window((0, 0), window=nav, anchor="nw")

        self.tab_btns: Dict[str, tk.Button] = {}
        for tab, lbl in [("create", "Create"), ("addqueue", "Add Multiple"),
                          ("autodl", "Auto Download"),
                          ("installed", "Installed"),
                          ("osimage", "OS Image"),
                          ("backup", "Drive Tools"),
                          ("lanshare", "LAN Share"),
                          ("about", "About")]:
            btn = tk.Button(nav, highlightthickness=0, text=lbl, bg=C["panel"], fg=C["muted"],
                            activebackground=C["panel2"], activeforeground=C["text"],
                            relief="flat", bd=0, cursor="hand2",
                            font=UF(9), padx=6, pady=6,
                            command=lambda t=tab: self.switch_tab(t))
            # Which buttons are shown is decided by _refresh_tab_strip(): Create,
            # Drive Tools and About are always there (Drive Tools is meant to be
            # findable - hiding it behind an "Advanced" checkbox made it hard to
            # find, and every destructive action in it has its own confirmation);
            # the tabs that need a prepared drive appear once one is selected.
            self.tab_btns[tab] = btn
        self._refresh_tab_strip()

        # A bare Canvas has no opinion of its own about how wide it should
        # be - left unconstrained it either defaults to Tk's stock ~200px or
        # just hugs its content, neither of which reflects how much room the
        # header actually has. So instead of reading nav_canvas's own width,
        # this computes the real available space (header width minus the
        # logo block and paddings) on every header resize, and only that
        # figure decides whether the scrollbar/scrolling is needed.
        def _update_nav_scroll(_e=None):
            nav_canvas.configure(scrollregion=nav_canvas.bbox("all"))
            content_w = nav.winfo_reqwidth()
            content_h = nav.winfo_reqheight()
            header.update_idletasks()
            avail_w = max(
                40,
                header.winfo_width() - logo_frame.winfo_reqwidth()
                - scaled(18) * 2,  # nav_outer's own left/right padx
            )
            fits = content_w <= avail_w
            width = content_w if fits else avail_w
            nav_canvas.configure(width=width, height=content_h)
            if fits:
                nav_hbar.pack_forget()
                nav_canvas.xview_moveto(0)
            else:
                nav_hbar.pack(side="bottom", fill="x")
        nav.bind("<Configure>", _update_nav_scroll)
        header.bind("<Configure>", _update_nav_scroll)
        # Prime it once now - the first <Configure> won't have fired yet,
        # and without this the tabs briefly render at the canvas's default
        # size before the first resize event corrects it.
        self.update_idletasks()
        _update_nav_scroll()

        # Shift+wheel (and a plain wheel, since this strip has no vertical
        # content to compete with) scrolls the tabs horizontally - mirrors
        # the wheel handling used for the scrollable sidebar, just on the
        # x axis. Only bound while the pointer is over the nav strip.
        def _nav_wheel(e):
            if getattr(e, "num", None) == 4:
                nav_canvas.xview_scroll(-1, "units")
            elif getattr(e, "num", None) == 5:
                nav_canvas.xview_scroll(1, "units")
            else:
                nav_canvas.xview_scroll(int(-1 * (e.delta / 120)), "units")
        def _nav_bind_wheel(_e=None):
            nav_canvas.bind_all("<MouseWheel>", _nav_wheel)
            nav_canvas.bind_all("<Shift-MouseWheel>", _nav_wheel)
            nav_canvas.bind_all("<Button-4>", _nav_wheel)
            nav_canvas.bind_all("<Button-5>", _nav_wheel)
        def _nav_unbind_wheel(_e=None):
            nav_canvas.unbind_all("<MouseWheel>")
            nav_canvas.unbind_all("<Shift-MouseWheel>")
            nav_canvas.unbind_all("<Button-4>")
            nav_canvas.unbind_all("<Button-5>")
        nav_canvas.bind("<Enter>", _nav_bind_wheel)
        nav_canvas.bind("<Leave>", _nav_unbind_wheel)

        divider(self).pack(fill="x")

        body = tk.Frame(self, bg=C["bg"])
        body.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(body, bg=C["panel"], width=scaled(270))
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        self._build_scrollable_sidebar()

        divider(body).pack(side="left", fill="y")

        self.main_area = tk.Frame(body, bg=C["bg"])
        self.main_area.pack(side="left", fill="both", expand=True)

        # Packed bottom-first (side="bottom") so it claims the bottom strip
        # of main_area permanently - the tab panels below (packed via
        # switch_tab with the default side="top") always end up filling
        # whatever's left above it, regardless of switch order.
        self._build_progress_panel(self.main_area)

        self.panels: Dict[str, tk.Frame] = {}
        for tab in ("create", "addqueue", "autodl", "installed", "osimage", "backup", "lanshare", "about"):
            f = tk.Frame(self.main_area, bg=C["bg"])
            self.panels[tab] = f

        self._build_create_panel()
        self._build_addqueue_panel()
        self._build_autodl_panel()
        self._build_installed_panel()
        self._build_osimage_panel()
        self._build_backup_panel()
        self._build_lanshare_panel()
        self.after(500, self._queue_indicator_tick)   # Create-tab strip + tab-button count badges
        self._build_about_panel()
        self.switch_tab("create")

    def _build_progress_panel(self, parent):
        """Always-visible progress strip - was previously pinned to the
        bottom of the (narrow, 300px) sidebar; moved to the bottom of the
        main content area instead so it doesn't eat into the sidebar's
        vertical budget, and so its log has real width to work with instead
        of wrapping every line."""
        divider(parent).pack(fill="x", side="bottom")
        self.progress_sec = tk.Frame(parent, bg=C["bg"])
        self.progress_sec.pack(fill="x", padx=20, pady=(6, 10), side="bottom")

        title_row = tk.Frame(self.progress_sec, bg=C["bg"])
        title_row.pack(fill="x", padx=2, pady=(4, 2))
        self._prog_title_lbl = tk.Label(title_row, text="Progress",
                                        bg=C["bg"], fg=C["muted"],
                                        font=UF(9, "bold"))
        self._prog_title_lbl.pack(side="left")
        # Lives on the title row (not its own line) so that when it's empty
        # (idle state) it doesn't leave a blank gap above the bar - it just
        # disappears, and the title row stays a single fixed-height line.
        self._prog_pct_lbl = tk.Label(title_row, text="",
                                      bg=C["bg"], fg=C["muted"],
                                      font=UF(9))
        self._prog_pct_lbl.pack(side="left", padx=(8, 0))
        # Only shown while a cancelable job (currently: Backup/Restore/Clone)
        # is running - see _start_job's cancelable param. Jobs that shell out
        # to external tools (diskpart, Ventoy2Disk.exe, DISM, dd) aren't
        # cancelable yet - killing those mid-script risks leaving a drive in
        # a half-partitioned/half-formatted state that's worse than either
        # finishing or never having started.
        self._prog_copy_btn = styled_button(
            title_row, "Copy log", self._on_copy_diagnostics, small=True)
        self._prog_copy_btn.pack(side="right")
        # Elapsed time + plain-words phase while a job runs (see _tick_job_timer).
        self._prog_timer_lbl = tk.Label(title_row, text="", bg=C["bg"], fg=C["muted"], font=UF(9))
        add_tooltip(self._prog_copy_btn,
                    "Copy this log plus your version, system and drive details to the clipboard, "
                    "ready to paste into a bug report.")
        self._prog_cancel_btn = styled_button(
            title_row, "Cancel", self._on_cancel_job_click, danger=True, small=True)
        add_tooltip(self._prog_cancel_btn,
                    "Stop this operation now. The drive is left however far "
                    "the copy got to - for Restore/Clone that means it "
                    "likely needs to be run again (or Wipe & Format) before "
                    "it's usable.")
        # Outcome card with next steps, shown when a job ends (see _show_finish_card).
        self._finish_card = tk.Frame(self.progress_sec, bg=C["panel2"], highlightthickness=1,
                                     highlightbackground=C["border"])
        pbar_frame = tk.Frame(self.progress_sec, bg=C["border"], height=5)
        pbar_frame.pack(fill="x", pady=(2, 4))
        self._prog_bar_frame = pbar_frame
        self._prog_bar = tk.Frame(pbar_frame, bg=C["accent"], height=5)
        self._prog_bar.place(x=0, y=0, relheight=1, relwidth=0)
        # height=5 (was 3) - gives a taller log so more of the recent
        # output is visible without scrolling, at the cost of a bit more
        # permanent vertical footprint at the bottom of every tab.
        self._prog_log = tk.Text(self.progress_sec, bg=C["panel"], fg=C["text"],
                                 relief="flat", bd=0, font=MF(8),
                                 height=5, state="disabled",
                                 wrap="word")
        self._prog_log.pack(fill="x", pady=(0, 4))
        self._prog_log.tag_configure("error",   foreground=C["danger"])
        self._prog_log.tag_configure("success", foreground=C["success"])
        self._prog_log.tag_configure("warn",    foreground=C["warn"])
        self._prog_log.tag_configure("log",     foreground=C["text"])

    def _build_scrollable_sidebar(self):
        """Wraps the sidebar content (built by _build_sidebar) in a
        Canvas + Scrollbar so nothing becomes unreachable - e.g. the
        "Add to USB Drive" button at the bottom - when the sidebar's
        natural content height exceeds the window (small screen, high
        UI Scale preset, or just a lot of sections expanded at once)."""
        canvas = tk.Canvas(self.sidebar, bg=C["panel"], highlightthickness=0)
        vbar = tk.Scrollbar(self.sidebar, command=canvas.yview)
        # vbar is packed/unpacked on demand below - not packed here - so it
        # only takes up space when the sidebar's content actually overflows
        # the window (small screen, high UI Scale, or lots of sections
        # expanded at once). When everything fits, this looks exactly like
        # a plain unscrollable sidebar.
        canvas.pack(side="left", fill="both", expand=True)
        canvas.configure(yscrollcommand=vbar.set)

        self.sidebar_inner = tk.Frame(canvas, bg=C["panel"])
        inner_window = canvas.create_window((0, 0), window=self.sidebar_inner, anchor="nw")

        def _update_sidebar_scroll(_e=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            bbox = canvas.bbox("all")
            content_h = (bbox[3] - bbox[1]) if bbox else 0
            avail_h = canvas.winfo_height()
            if content_h > avail_h:
                vbar.pack(side="right", fill="y")
            else:
                vbar.pack_forget()
                canvas.yview_moveto(0)
        self.sidebar_inner.bind("<Configure>", _update_sidebar_scroll)

        def _on_canvas_configure(e):
            # Keep the inner frame's width matched to the canvas viewport so
            # fill="x" children (combobox, buttons) stretch correctly instead
            # of sizing to their own contents.
            canvas.itemconfig(inner_window, width=e.width)
            _update_sidebar_scroll()
        canvas.bind("<Configure>", _on_canvas_configure)

        # Mouse wheel only while the pointer is actually over the sidebar,
        # via bind_all/unbind_all on Enter/Leave - a plain per-widget bind
        # doesn't reliably fire for wheel events over child widgets.
        def _wheel(e):
            if e.num == 4:
                canvas.yview_scroll(-1, "units")
            elif e.num == 5:
                canvas.yview_scroll(1, "units")
            else:
                canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        def _bind_wheel(_e=None):
            canvas.bind_all("<MouseWheel>", _wheel)
            canvas.bind_all("<Button-4>", _wheel)
            canvas.bind_all("<Button-5>", _wheel)
        def _unbind_wheel(_e=None):
            # Tk also sends <Leave> when the pointer moves from the canvas onto one of its
            # own child widgets (the rows); keep the wheel working while it's still inside.
            if _pointer_inside(canvas):
                return
            canvas.unbind_all("<MouseWheel>")
            canvas.unbind_all("<Button-4>")
            canvas.unbind_all("<Button-5>")
        canvas.bind("<Enter>", _bind_wheel)
        canvas.bind("<Leave>", _unbind_wheel)

        self._build_sidebar()
        # Prime it once now that all sidebar content exists - the
        # <Configure> events fired during _build_sidebar() reflect
        # intermediate, partially-built heights, not the final one.
        self.update_idletasks()
        _update_sidebar_scroll()

    def _build_sidebar(self):
        sb = self.sidebar_inner

        sec = tk.Frame(sb, bg=C["panel"])
        sec.pack(fill="x", padx=10, pady=(12, 6))
        hdr = tk.Frame(sec, bg=C["panel"])
        hdr.pack(fill="x")
        tk.Label(hdr, text="USB / Target Drive", bg=C["panel"], fg=C["muted"],
                 font=UF(9)).pack(side="left")
        # Status chip: Prepared / Not set up / Protected / Working... (see _refresh_status_chip)
        self._status_chip = tk.Label(hdr, text="", bg=C["panel"], fg=C["muted"],
                                     font=UF(8, "bold"), padx=6, pady=0)
        self._status_chip_tip = add_tooltip(self._status_chip, "")

        row = tk.Frame(sec, bg=C["panel"])
        row.pack(fill="x", pady=(4, 0))
        # A dedicated style (rather than the shared "TCombobox" every other
        # dropdown in the app uses) so widening this one's popdown doesn't
        # touch any other combobox - it inherits colors/fonts from
        # "TCombobox" automatically and only adds -postoffset on top.
        self.drive_combo = ttk.Combobox(row, state="readonly", font=UF(9),
                                         style="Drive.TCombobox")
        self.drive_combo.pack(side="left", fill="x", expand=True)
        self.drive_combo.bind("<<ComboboxSelected>>", self.on_drive_change)
        # The popdown list defaults to matching the Combobox's own width,
        # which is deliberately narrow to fit the sidebar - so long drive
        # labels ("SanDisk Extreme Pro 128GB (F:)") get cut off in the
        # dropdown. See _size_drive_combo_popdown, called whenever the
        # drive list is (re)populated, for how that's fixed; the
        # Combobox's own on-screen width is never touched.
        # IconSpinnerButton: its busy dot has a fixed size, so the combobox
        # next to it doesn't move while a scan runs.
        refresh_btn = IconSpinnerButton(row, "↺", self.refresh_drives, size=26)
        refresh_btn.pack(side="left", padx=(4, 0))
        add_tooltip(refresh_btn, "Rescan for connected drives")
        self.refresh_btn = refresh_btn

        # Drive list always shows every disk (removable and fixed/internal).
        # Safety comes from the per-action confirmation dialogs
        # (_confirm_exact_drive_windows and friends), which call out a
        # non-USB interface loudly before any wipe/write proceeds.

        divider(sb).pack(fill="x", pady=8)

        info = tk.Frame(sb, bg=C["panel"])
        info.pack(fill="x", padx=14)
        for attr in ("Label", "Filesystem", "Size", "Status"):
            row2 = tk.Frame(info, bg=C["panel"])
            row2.pack(fill="x", pady=0)
            tk.Label(row2, text=attr, bg=C["panel"], fg=C["muted"],
                     font=UF(9), width=9, anchor="w").pack(side="left")
            var = StringVar(value="-")
            tk.Label(row2, textvariable=var, bg=C["panel"], fg=C["text"],
                     font=UF(9), anchor="w").pack(side="left", fill="x", expand=True)
            setattr(self, f"drive_{attr.lower()}_var", var)

        bar_frame = tk.Frame(sb, bg=C["panel"])
        bar_frame.pack(fill="x", padx=14, pady=(4, 0))
        bar_bg = tk.Frame(bar_frame, bg=C["border"], height=4)
        bar_bg.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.drive_bar = tk.Frame(bar_bg, bg=C["accent"], height=4)
        self.drive_bar.place(x=0, y=0, relheight=1, relwidth=0)
        self.drive_pct_var = StringVar(value="0%")
        tk.Label(bar_frame, textvariable=self.drive_pct_var, bg=C["panel"],
                 fg=C["muted"], font=UF(9)).pack(side="left")

        divider(sb).pack(fill="x", pady=(10, 6))

        prep = tk.Frame(sb, bg=C["panel"])
        prep.pack(fill="x", padx=14, pady=(0, 6))
        self.prep_frame = prep

        prep_row = tk.Frame(prep, bg=C["panel"])
        prep_row.pack(fill="x")
        # Looks like a button (filled, bordered, padded) so it reads as an action, not a label.
        self.prep_chk = tk.Button(prep_row, text="Prepare Drive\u2026",
                                      bg=C["panel2"], fg=C["text"],
                                      activebackground=C["border"], activeforeground=C["text"],
                                      relief="flat", bd=0, highlightthickness=1,
                                      highlightbackground=C["border"], cursor="hand2",
                                      font=UF(9, "bold"), padx=8, pady=4,
                                      command=self.on_prepare_click)
        self.prep_chk.pack(side="left", fill="x", expand=True)   # full width: nothing to push aside

        # Fixed-size spinner, shown while the installed Ventoy version is
        # checked. It has its own slot so nothing beside it moves.
        self.prep_chk_spinner = Spinner(prep_row, size=14, bg=C["panel"])
        self.prep_chk_spinner.pack(side="left", padx=(6, 0))

        # Shown INSTEAD of prep_chk when the drive's Ventoy is already
        # current (or while its version is being read) - see
        # _apply_vtoy_version_ui(). Not packed until needed.
        self.prep_ver_lbl = tk.Label(prep_row, text="", bg=C["panel"], fg=C["text"],
                                     font=UF(9, "bold"), anchor="w", justify="left",
                                     wraplength=220)

        add_tooltip(self.prep_chk,
                    "Install the YUMI bootloader on this drive so distros can be added. "
                    "For a drive that isn't set up yet, the whole disk is erased first - "
                    "every volume or partition on it (you'll be asked to confirm); a drive "
                    "that's already a YUMI drive is just updated.")
        self.prep_hint = tk.Label(prep, text="", bg=C["panel"], fg=C["muted"],
                                  font=UF(9), wraplength=220, justify="left")
        self.prep_hint.pack(anchor="w", pady=(6, 0))
        # "Retry" link shown only when the installed Ventoy version couldn't
        # be read (see _apply_vtoy_version_ui). Not packed until needed.
        self.prep_retry_lbl = tk.Label(prep, text="Retry reading version", bg=C["panel"],
                                       fg=C["accent"], font=UF(9, "underline"),
                                       cursor="hand2")
        self.prep_retry_lbl.bind("<Button-1>", lambda _e: self._retry_vtoy_version())
        # Shown when the drive's bootloader is already current: lets people reinstall it
        # (repair) or change the Secure Boot setting without an "Update" that isn't needed.
        self.prep_reinstall_lbl = tk.Label(prep, text="Reinstall / change Secure Boot\u2026",
                                           bg=C["panel"], fg=C["accent"],
                                           font=UF(9, "underline"), cursor="hand2")
        self.prep_reinstall_lbl.bind("<Button-1>", lambda _e: self.on_prepare_click())
        add_tooltip(self.prep_reinstall_lbl,
                    "Rewrites the bootloader on this drive (your ISOs are not touched) - "
                    "for repairs, or to switch Secure Boot support on or off.")

        divider(sb).pack(fill="x", pady=(6, 0))

        # ── (1) Browse for ISO - hidden until distro selected ────────────────
        self.iso_sec = tk.Frame(sb, bg=C["panel"])
        # not packed yet - shown in on_distro_select
        self.iso_label = tk.Label(self.iso_sec, text="No file selected", bg=C["panel"],
                                  fg=C["muted"], font=UF(9),
                                  wraplength=220, justify="left")
        self.iso_label.pack(anchor="w", pady=(0, 4))
        self.browse_btn = styled_button(self.iso_sec, "Browse for ISO…", self.browse_iso, accent=True)
        self.browse_btn.pack(fill="x")
        # Only shown when the selected distro has a working entry in
        # iso_sources.json - see on_distro_select / iso_resolver.has_download
        self.download_iso_btn = styled_button(self.iso_sec, "⬇ Download ISO…",
                                               self.on_download_iso_click, accent=False)
        add_tooltip(self.download_iso_btn,
                    "Adds this distro to the download queue and starts it. You can keep picking "
                    "more distros while it downloads - progress shows below, and the Auto Download "
                    "and Add Multiple tabs show the whole queue.")
        # not packed yet

        # ── (2) Create Persistence - hidden until distro selected + supports it
        self.persist_sec = tk.Frame(sb, bg=C["panel"])
        # not packed yet
        self.persist_chk = tk.Checkbutton(self.persist_sec, text="Create persistence",
                                          variable=self.persist_var,
                                          bg=C["panel"], fg=C["text"],
                                          activebackground=C["panel"],
                                          activeforeground=C["text"],
                                          selectcolor=C["panel"], font=UF(9),
                                          bd=0, highlightthickness=0,
                                          command=self._update_persist_row)
        self.persist_chk.pack(anchor="w")
        add_tooltip(self.persist_chk,
                    "Set aside space on the drive to save files and "
                    "settings between boots, instead of resetting every "
                    "time like a normal live USB.")
        self.persist_row = tk.Frame(self.persist_sec, bg=C["panel"])
        self.persist_row.pack(fill="x", pady=(4, 0))

        # ── Continuous slider (casper / writable / vtoycow) ───────────────────
        self.persist_slider_frame = tk.Frame(self.persist_row, bg=C["panel"])
        self.persist_slider_frame.pack(fill="x")
        self.persist_size_lbl = tk.Label(self.persist_slider_frame, text="Size: 4096 MB (4 GB)",
                                         bg=C["panel"], fg=C["muted"], font=UF(9))
        self.persist_size_lbl.pack(anchor="w")
        self.persist_slider = tk.Scale(
            self.persist_slider_frame,
            variable=self.persist_mb_var,
            from_=512, to=32768,
            resolution=512,
            orient="horizontal",
            bg=C["panel"], fg=C["text"],
            troughcolor=C["panel2"],
            activebackground=C["accent2"],
            highlightcolor=C["accent2"],
            highlightbackground=C["border"],
            highlightthickness=0,
            showvalue=False,
            command=self._on_persist_slider,
        )
        self.persist_slider.pack(fill="x", pady=(2, 0))

        # ── Fixed size picker (live/Debian zip method) ────────────────────────
        self.persist_live_frame = tk.Frame(self.persist_row, bg=C["panel"])
        tk.Label(self.persist_live_frame, text="Persistence size:",
                 bg=C["panel"], fg=C["muted"], font=UF(9)).pack(anchor="w")
        for label, val in (("8 GB", "8192"), ("16 GB", "16384"), ("32 GB", "32768")):
            tk.Radiobutton(
                self.persist_live_frame, text=label,
                variable=self.persist_live_var, value=val,
                bg=C["panel"], fg=C["text"], activebackground=C["panel"],
                selectcolor=C["panel"], font=UF(9),
                bd=0, highlightthickness=0,
                command=self._update_persist_row,
            ).pack(anchor="w", padx=(8, 0))
        # persist_live_frame packed/unpacked in _update_persist_row

        # ── VHD size (shown only for Windows-On-VHD distros) ─────────────────
        self.vhd_sec = tk.Frame(sb, bg=C["panel"])
        # not packed yet - shown/hidden in on_distro_select
        tk.Label(self.vhd_sec, text="VHD size (MB):",
                 bg=C["panel"], fg=C["muted"], font=UF(9)).pack(anchor="w")
        vhd_row = tk.Frame(self.vhd_sec, bg=C["panel"])
        vhd_row.pack(fill="x", pady=(2, 0))
        self.vhd_size_lbl = tk.Label(vhd_row, text="30000 MB (~30 GB)",
                                     bg=C["panel"], fg=C["muted"],
                                     font=UF(9))
        self.vhd_size_lbl.pack(anchor="w")
        self.vhd_slider = tk.Scale(
            self.vhd_sec,
            variable=self.vhd_size_mb_var,
            from_=10000, to=128000,
            resolution=1000,
            orient="horizontal",
            bg=C["panel"], fg=C["text"],
            troughcolor=C["panel2"],
            activebackground=C["accent2"],
            highlightcolor=C["accent2"],
            highlightbackground=C["border"],
            highlightthickness=0,
            showvalue=False,
            command=self._on_vhd_slider,
        )
        self.vhd_slider.pack(fill="x", pady=(2, 0))

        # (Filesystem / reserved space / Secure Boot are chosen in
        # PrepareDriveDialog, opened by Prepare Drive and Update, right where the
        # drive is confirmed.)

        # ── (3) Add to USB Drive - hidden until ISO is selected ───────────────
        self.install_sec = tk.Frame(sb, bg=C["panel"])
        # not packed yet
        self.install_btn = styled_button(self.install_sec, "⚡  Add to USB Drive",
                                         self.do_install, success=True)
        self.install_btn.pack(fill="x")

    def _build_create_panel(self):
        f = self.panels["create"]

        # Queue status strip (downloads + copies in progress); packed on demand by
        # _queue_indicator_tick() so it only takes space while there's something to report.
        self._create_strip = tk.Frame(f, bg=C["panel"], highlightthickness=1,
                                      highlightbackground=C["border"])
        self._create_strip_lbl = tk.Label(self._create_strip, text="", bg=C["panel"], fg=C["text"],
                                          font=UF(9), anchor="w", justify="left", wraplength=520)
        self._create_strip_lbl.pack(side="left", fill="x", expand=True, padx=10, pady=6)
        self._create_strip_btn = styled_button(
            self._create_strip, "View queue", lambda: self.switch_tab(self._queue_strip_target),
            small=True)
        self._create_strip_btn.pack(side="right", padx=8, pady=4)
        self._queue_strip_target = "autodl"

        # Short note shown for a few seconds once a drive has just been prepared, saying
        # which tabs appeared. (A drive that isn't set up gets the start card instead.)
        self._prep_note = tk.Frame(f, bg=C["panel2"], highlightthickness=1,
                                   highlightbackground=C["border"])
        self._prep_note_lbl = tk.Label(self._prep_note, text="", bg=C["panel2"], fg=C["muted"],
                                       font=UF(9), anchor="w", justify="left", wraplength=480)
        self._prep_note_lbl.pack(side="left", fill="x", expand=True, padx=10, pady=6)
        def _rewrap(_e=None):
            self._prep_note_lbl.configure(wraplength=max(200, self._prep_note.winfo_width() - 40))
        self._prep_note.bind("<Configure>", _rewrap, add="+")
        self._prep_note_rewrap = _rewrap
        # disk id -> detect_drive_systems() result from the last background look
        self._sys_findings: Dict[str, List[dict]] = {}
        self._prep_note_seen_unprepared: Set[str] = set()
        self._prep_note_after = None

        # The queue strip and the "drive is ready" note pack themselves just above this
        # (an always-packed, zero-height marker, so it works whichever view is showing).
        self._create_strip_anchor = tk.Frame(f, bg=C["bg"], height=0)
        self._create_strip_anchor.pack(fill="x")

        # Until the selected drive is a YUMI drive, the Create tab shows only the
        # "get started" card (_build_start_card); the distro picker below lives in
        # self._create_body and is shown once the drive is prepared. A drive that
        # isn't set up has nothing to add distros to, so showing the list - even
        # greyed out - would only suggest there's something to do there.
        # See _apply_create_view().
        body = tk.Frame(f, bg=C["bg"])
        self._create_body = body
        self._build_start_card(f)

        # Shown until the first drive scan finishes, so the start card doesn't flash
        # up for a moment on a PC where a YUMI drive is about to be selected.
        self._create_loading = tk.Label(f, text="Looking for USB drives\u2026", bg=C["bg"],
                                        fg=C["muted"], font=UF(10))

        # What to do here, in one line that follows along: pick a distro or drop
        # files -> then browse for / download its ISO on the left. The drop pill
        # sits at the right of this row once drag and drop works (see
        # _enable_drag_and_drop). Text is set by _refresh_create_hint().
        guide = tk.Frame(body, bg=C["bg"])
        guide.pack(fill="x", padx=16, pady=(12, 0))
        self._create_guide = guide
        tk.Label(guide, text="Add a distro", bg=C["bg"], fg=C["text"],
                 font=UF(11, "bold"), anchor="w").pack(anchor="w")
        guide_row = tk.Frame(guide, bg=C["bg"])
        guide_row.pack(fill="x")
        self._create_hint = tk.Label(guide_row, text="", bg=C["bg"], fg=C["muted"],
                                     font=UF(9), anchor="w", justify="left")
        self._create_hint.pack(side="left", fill="x", expand=True)
        guide_row.bind("<Configure>", lambda e: self._create_hint.configure(
            wraplength=max(200, e.width - (self._create_drop_pill.winfo_reqwidth() + 16
                                           if self._create_drop_pill.winfo_manager() else 0))),
            add="+")

        bar = tk.Frame(body, bg=C["panel"])
        bar.pack(fill="x", padx=16, pady=(8, 0))
        # Search icon - draw a simple magnifier on a Canvas rather than
        # relying on emoji rendering which varies by font/platform
        icon_size = 20
        icon_canvas = tk.Canvas(bar, width=icon_size, height=icon_size,
                                bg=C["panel"], highlightthickness=0)
        icon_canvas.pack(side="left", padx=(0, 6))
        # Circle
        m = 3
        icon_canvas.create_oval(m, m, icon_size - 7, icon_size - 7,
                                outline=C["muted"], width=2)
        # Handle
        icon_canvas.create_line(icon_size - 8, icon_size - 8,
                                icon_size - 2, icon_size - 2,
                                fill=C["muted"], width=2)
        search_entry = tk.Entry(bar, textvariable=self.search_var,
                                bg=C["entry_bg"], fg=C["text"],
                                insertbackground=C["text"], relief="flat",
                                font=UF(10), bd=4)
        search_entry.pack(side="left", fill="x", expand=True)
        # Drag and drop target on the Create tab: packed by _enable_drag_and_drop()
        # only once drag and drop actually works on this system.
        self._create_drop_pill = DropPill(guide_row, "\u2193  Drop ISO files here",
                                          command=self._pick_and_add_files)
        self._create_drop_anchor = self._create_hint
        add_tooltip(self._create_drop_pill,
                    "Drop .iso, .img, .vhd or .vhdx files here (or click to pick them). "
                    "Each file's distro is detected from its name and the files are added "
                    "to the selected drive one after another.")
        search_entry.insert(0, "Search distros…")
        search_entry.bind("<FocusIn>", lambda e: search_entry.delete(0, END)
                          if search_entry.get() == "Search distros…" else None)
        search_entry.bind("<FocusOut>", lambda e: search_entry.insert(0, "Search distros…")
                          if not search_entry.get().strip() else None)
        self.search_var.trace_add("write", lambda *a: self.render_distro_list())

        # Same fix as the top nav strip: wrapped in a Canvas so the category
        # buttons scroll horizontally instead of getting clipped when they
        # don't all fit (narrow window, or a lot of categories). Looks like
        # a plain row of buttons until it doesn't fit, then a scrollbar
        # appears underneath.
        cat_outer = tk.Frame(body, bg=C["bg"])
        cat_outer.pack(fill="x", padx=0, pady=(10, 0))
        cat_canvas = tk.Canvas(cat_outer, bg=C["bg"], highlightthickness=0)
        cat_canvas.pack(side="top", fill="x")
        cat_hbar = tk.Scrollbar(cat_outer, orient="horizontal", command=cat_canvas.xview)
        cat_canvas.configure(xscrollcommand=cat_hbar.set)

        cat_bar = tk.Frame(cat_canvas, bg=C["bg"])
        cat_canvas.create_window((0, 0), window=cat_bar, anchor="nw")

        self._cat_btns: Dict[str, tk.Button] = {}
        all_btn = tk.Button(cat_bar, highlightthickness=0, text="All",
                            bg=C["accent"], fg=C["bg"],
                            activebackground=C["accent2"], activeforeground=C["bg"],
                            relief="flat", bd=0, cursor="hand2",
                            font=UF(9), padx=0, pady=6,
                            command=lambda: self.set_cat("all"))
        all_btn.pack(side="left", padx=(0, 1))
        self._cat_btns["all"] = all_btn

        for cat_id, cat_info in CATEGORIES.items():
            if IS_LINUX and cat_id == "Windows-On-VHD":
                continue  # VHD installs require Windows - hide on Linux
            icon  = CAT_ICONS.get(cat_id, "•")
            lbl   = cat_info.get("label", cat_id)
            btn   = tk.Button(cat_bar, highlightthickness=0, text=f"{icon} {lbl}",
                              bg=C["panel2"], fg=C["muted"],
                              activebackground=C["border"], activeforeground=C["text"],
                              relief="flat", bd=0, cursor="hand2",
                              font=UF(9), padx=5, pady=6,
                              command=lambda c=cat_id: self.set_cat(c))
            btn.pack(side="left", padx=(2, 0))
            self._cat_btns[cat_id] = btn

        # No sibling widget shares this row (unlike the nav strip, which
        # shares its row with the logo block), so in principle the canvas's
        # own fill="x"-allocated width is the real available space. But
        # cat_canvas.winfo_width() is only trustworthy once it's actually
        # been mapped on screen - read too early (e.g. during initial panel
        # construction, before the window is shown) it reports Tk's
        # unmapped-widget default of 1px, which makes the tabs look like
        # they don't fit and shows the scrollbar even when there's plenty
        # of room. Falling back to the enclosing panel's width (f), which
        # gets its real size from the window geometry sooner, avoids that
        # false positive - mirrors why the nav strip's check (based on
        # header's width) doesn't have this problem.
        def _update_cat_scroll(_e=None):
            cat_canvas.configure(scrollregion=cat_canvas.bbox("all"))
            content_w = cat_bar.winfo_reqwidth()
            content_h = cat_bar.winfo_reqheight()
            f.update_idletasks()
            canvas_w = cat_canvas.winfo_width()
            avail_w = max(40, canvas_w if canvas_w > 1 else f.winfo_width())
            cat_canvas.configure(height=content_h)
            if content_w <= avail_w:
                cat_hbar.pack_forget()
                cat_canvas.xview_moveto(0)
            else:
                cat_hbar.pack(side="bottom", fill="x")
        cat_bar.bind("<Configure>", _update_cat_scroll)
        cat_outer.bind("<Configure>", _update_cat_scroll)
        self.update_idletasks()
        _update_cat_scroll()
        # The very first call above can still land before the window has
        # actually been mapped (so even the f.winfo_width() fallback isn't
        # reliable yet) - queue one more check for right after the current
        # event loop turn, once real geometry is in place, so a stale
        # scrollbar doesn't linger until the user happens to resize.
        self.after(0, _update_cat_scroll)

        def _cat_wheel(e):
            if getattr(e, "num", None) == 4:
                cat_canvas.xview_scroll(-1, "units")
            elif getattr(e, "num", None) == 5:
                cat_canvas.xview_scroll(1, "units")
            else:
                cat_canvas.xview_scroll(int(-1 * (e.delta / 120)), "units")
        def _cat_bind_wheel(_e=None):
            cat_canvas.bind_all("<MouseWheel>", _cat_wheel)
            cat_canvas.bind_all("<Shift-MouseWheel>", _cat_wheel)
            cat_canvas.bind_all("<Button-4>", _cat_wheel)
            cat_canvas.bind_all("<Button-5>", _cat_wheel)
        def _cat_unbind_wheel(_e=None):
            cat_canvas.unbind_all("<MouseWheel>")
            cat_canvas.unbind_all("<Shift-MouseWheel>")
            cat_canvas.unbind_all("<Button-4>")
            cat_canvas.unbind_all("<Button-5>")
        cat_canvas.bind("<Enter>", _cat_bind_wheel)
        cat_canvas.bind("<Leave>", _cat_unbind_wheel)

        divider(body).pack(fill="x", pady=(8, 0))

        list_frame = tk.Frame(body, bg=C["bg"])
        list_frame.pack(fill="both", expand=True, padx=16, pady=8)
        scrollbar = tk.Scrollbar(list_frame, bg=C["panel"])
        scrollbar.pack(side="right", fill="y")
        self.distro_listbox = tk.Listbox(list_frame,
                                         bg=C["bg"], fg=C["text"],
                                         selectbackground=C["panel2"],
                                         selectforeground=C["accent"],
                                         activestyle="none",
                                         relief="flat", bd=0,
                                         font=UF(10),
                                         yscrollcommand=scrollbar.set)
        self.distro_listbox.pack(fill="both", expand=True)
        scrollbar.config(command=self.distro_listbox.yview)
        self.distro_listbox.bind("<<ListboxSelect>>", self.on_distro_select)
        self.distro_listbox.bind("<Double-Button-1>", self.on_distro_open_url)
        self._distro_items: List[dict] = []
        self.render_distro_list()

        detail = tk.Frame(body, bg=C["panel"])
        detail.pack(fill="x", padx=16, pady=(0, 8))

        # ── Name row: colour swatch + icon + name ─────────────────────────────
        name_row = tk.Frame(detail, bg=C["panel"])
        name_row.pack(fill="x", padx=10, pady=(8, 0))
        # Category colour swatch (3px wide bar)
        self.detail_swatch = tk.Frame(name_row, bg=C["muted"], width=3)
        self.detail_swatch.pack(side="left", fill="y", padx=(0, 8))
        # Category icon
        self.detail_cat_icon = tk.Label(name_row, text="", bg=C["panel"], fg=C["muted"],
                                        font=UF(14))
        self.detail_cat_icon.pack(side="left", padx=(0, 6))
        # Distro name
        self.detail_name = tk.Label(name_row, text="Select a distro above",
                                    bg=C["panel"], fg=C["text"],
                                    font=UF(11, "bold"))
        self.detail_name.pack(side="left", anchor="w")

        # ── Meta row: category pill + pattern ────────────────────────────────
        meta_row = tk.Frame(detail, bg=C["panel"])
        meta_row.pack(fill="x", padx=10, pady=(3, 0))
        self.detail_cat = tk.Label(meta_row, text="", bg=C["panel"], fg=C["muted"],
                                   font=UF(9))
        self.detail_cat.pack(side="left")
        self.detail_pattern = tk.Label(meta_row, text="", bg=C["panel"], fg=C["muted"],
                                       font=UF(9))
        self.detail_pattern.pack(side="left", padx=(10, 0))

        # ── Links row: Homepage · Download ────────────────────────────────────
        links_row = tk.Frame(detail, bg=C["panel"])
        links_row.pack(fill="x", padx=10, pady=(4, 0))
        self._detail_dl_url: str = ""
        self._detail_hp_url: str = ""
        self.detail_hp = tk.Button(
            links_row, text="", bg=C["panel"], fg=C["muted"],
            activebackground=C["panel"], activeforeground=C["text"],
            relief="flat", bd=0, highlightthickness=0, cursor="hand2",
            font=UF(9),
            command=self.on_open_homepage,
        )
        self.detail_hp.pack(side="left")
        # Separator dot - only shown when both links present
        self.detail_link_sep = tk.Label(links_row, text="", bg=C["panel"], fg=C["muted"],
                                        font=UF(9))
        self.detail_link_sep.pack(side="left")
        self.detail_dl = tk.Button(
            links_row, text="", bg=C["panel"], fg=C["accent"],
            activebackground=C["panel"], activeforeground=C["accent2"],
            relief="flat", bd=0, highlightthickness=0, cursor="hand2",
            font=UF(9),
            command=self.on_open_download,
        )
        self.detail_dl.pack(side="left")

        # ── Description - empty for now, shown when populated ─────────────────
        self.detail_desc = tk.Label(detail, text="", bg=C["panel"], fg=C["muted"],
                                    font=UF(9), wraplength=520,
                                    justify="left", anchor="w")
        self.detail_desc.pack(fill="x", padx=10, pady=(4, 8))

        # "Looking for USB drives..." until the first scan lands; _update_drive_info()
        # then shows the distro picker for a YUMI drive or the start card otherwise.
        self._apply_create_view(None)
        self._refresh_create_hint()

    # ── Create tab: "get started" card for a drive that isn't set up ──────
    _START_STEPS = (
        ("Choose a drive", "Pick your USB drive from the USB / Target Drive list on the left."),
        ("Prepare it", "Click Prepare Drive\u2026 on the left. It installs the YUMI boot "
                       "menu - you'll choose the options and confirm first."),
        ("Add distros", "Pick one from the list and browse for or download its ISO, drag and "
                        "drop ISO files, or add several at once in Add Multiple."),
    )

    def _build_start_card(self, parent):
        """The card shown on the Create tab in place of the distro picker until the
        selected drive is a YUMI drive: what this is, what happens next (three numbered
        steps, the current one highlighted), the erase notice and the one button to
        press. _refresh_start_card() fills in the words for the selected drive."""
        P = C["panel"]
        card = tk.Frame(parent, bg=P, highlightthickness=1, highlightbackground=C["border"])
        self._start_card = card
        inner = tk.Frame(card, bg=P)
        inner.pack(fill="x", padx=22, pady=(16, 18))
        tk.Label(inner, text="GET STARTED", bg=P, fg=C["accent"], font=UF(8, "bold"),
                 anchor="w").pack(anchor="w")
        self._start_title = tk.Label(inner, text="", bg=P, fg=C["text"], font=UF(14, "bold"),
                                     anchor="w", justify="left")
        self._start_title.pack(anchor="w", pady=(2, 0))
        self._start_body = tk.Label(inner, text="", bg=P, fg=C["muted"], font=UF(10),
                                    anchor="w", justify="left")
        self._start_body.pack(anchor="w", fill="x", pady=(4, 12))

        steps = tk.Frame(inner, bg=P)
        steps.pack(fill="x", pady=(0, 12))
        self._start_step_widgets = []
        for n, (title, desc) in enumerate(self._START_STEPS, start=1):
            row = tk.Frame(steps, bg=P)
            row.pack(fill="x", pady=3)
            num = tk.Label(row, text=str(n), width=2, bg=C["panel2"], fg=C["muted"],
                           font=UF(10, "bold"), pady=1)
            num.pack(side="left", anchor="n", padx=(0, 10))
            txt = tk.Frame(row, bg=P)
            txt.pack(side="left", fill="x", expand=True)
            t = tk.Label(txt, text=title, bg=P, fg=C["text"], font=UF(10, "bold"), anchor="w")
            t.pack(anchor="w")
            dsc = tk.Label(txt, text=desc, bg=P, fg=C["muted"], font=UF(9), anchor="w",
                           justify="left")
            dsc.pack(anchor="w", fill="x")
            self._start_step_widgets.append((num, t, dsc))

        # The erase notice lives in an always-packed slot, so showing or hiding it
        # never depends on what else is packed (packing "before" a widget that isn't
        # packed raises a TclError).
        notice_slot = tk.Frame(inner, bg=P)
        notice_slot.pack(fill="x")
        # Erase notice: an amber edge + text, shown only when the drive can be prepared.
        self._start_notice = tk.Frame(notice_slot, bg=P)
        tk.Frame(self._start_notice, bg=C["warn"], width=3).pack(side="left", fill="y")
        self._start_notice_lbl = tk.Label(self._start_notice, text="", bg=P, fg=C["text"],
                                          font=UF(9), anchor="w", justify="left")
        self._start_notice_lbl.pack(side="left", fill="x", expand=True, padx=(10, 0), pady=2)

        def _rewrap(_e=None):
            w = max(260, card.winfo_width() - 70)
            self._start_title.configure(wraplength=w)
            self._start_body.configure(wraplength=w)
            self._start_notice_lbl.configure(wraplength=w - 16)
            for _n, _t, dsc in self._start_step_widgets:
                dsc.configure(wraplength=w - 40)
        card.bind("<Configure>", _rewrap, add="+")

    def _refresh_start_card(self, d: Optional[dict]):
        if not hasattr(self, "_start_card"):
            return
        disk = drive_disk_id(d)
        w = _start_card_words(d, getattr(self, "_sys_findings", {}).get(disk),
                              getattr(self, "_disk_roots", {}).get(disk))
        self._start_title.configure(text=w["title"])
        self._start_body.configure(text=w["body"])
        # Steps: done ones get a check, the current one is highlighted.
        for n, (num, t, dsc) in enumerate(self._start_step_widgets, start=1):
            if n < w["step"]:
                num.configure(text="\u2713", bg=C["success"], fg=C["bg"])
                t.configure(fg=C["muted"])
            elif n == w["step"]:
                num.configure(text=str(n), bg=C["accent"], fg=C["bg"])
                t.configure(fg=C["text"])
            else:
                num.configure(text=str(n), bg=C["panel2"], fg=C["muted"])
                t.configure(fg=C["text"])
        if w["notice"]:
            self._start_notice_lbl.configure(text=w["notice"])
            if not self._start_notice.winfo_manager():
                self._start_notice.pack(fill="x", pady=(2, 0))
        else:
            self._start_notice.pack_forget()
        # The one Prepare button is the sidebar's (Prepare Drive...); step 2 points at it.

    def _apply_create_view(self, d: Optional[dict]):
        """Distro picker for a YUMI drive; the start card for anything else."""
        if not hasattr(self, "_create_body"):
            return
        if not getattr(self, "_drives_scanned", False):
            # First drive scan still running: a quiet line, not the start card.
            self._start_card.pack_forget()
            self._create_body.pack_forget()
            if not self._create_loading.winfo_manager():
                self._create_loading.pack(anchor="w", padx=20, pady=(18, 0))
            return
        self._create_loading.pack_forget()
        prepared = bool(d and "error" not in d and d.get("prepared"))
        if prepared:
            if self._start_card.winfo_manager():
                self._start_card.pack_forget()
            if not self._create_body.winfo_manager():
                self._create_body.pack(fill="both", expand=True)
            return
        if self._create_body.winfo_manager():
            self._create_body.pack_forget()
            self._reset_distro_pick()
        self._refresh_start_card(d)
        if not self._start_card.winfo_manager():
            self._start_card.pack(fill="x", padx=16, pady=(14, 0))

    def _refresh_create_hint(self):
        """The one-line guidance above the distro list on a YUMI drive. Before a
        distro is picked it says how to start (pick from the list, or drop ISO files
        when drag and drop works); after, it points at the next step on the left."""
        lbl = getattr(self, "_create_hint", None)
        if lbl is None:
            return
        d = getattr(self, "selected_distro", None)
        dnd = bool(getattr(self, "_dnd_backend", ""))
        if d:
            name = d.get("name", "this distro")
            src = ISO_SOURCES.get(name)
            can_dl = iso_resolver is not None and iso_resolver.has_download(src)
            if d.get("cat") == "Windows-On-VHD":
                text = f"Next: browse for the {name} ISO on the left and choose the VHD size."
            elif can_dl:
                text = (f"Next: browse for the {name} ISO on the left, or let YUMI download "
                        "it for you.")
            elif d.get("dl"):
                text = (f"Next: browse for the {name} ISO on the left. Use the Download link "
                        "below if you don't have it yet.")
            else:
                text = f"Next: browse for the {name} ISO on the left."
        elif dnd:
            text = ("Pick one from the list below, then add its ISO on the left - or drag and "
                    "drop ISO files onto this window.")
        else:
            text = "Pick one from the list below, then add its ISO on the left."
        lbl.configure(text=text)

    def _reset_distro_pick(self):
        """Forget the distro picked on the Create tab and hide its sidebar controls
        (Browse / Download ISO, persistence, VHD size) - they need a YUMI drive."""
        self.selected_distro = None
        try:
            self.distro_listbox.selection_clear(0, END)
        except Exception:
            ignored()
        for sec in ("iso_sec", "persist_sec", "vhd_sec"):
            w = getattr(self, sec, None)
            if w is not None:
                w.pack_forget()
        try:
            self.detail_swatch.configure(bg=C["muted"])
            self.detail_cat_icon.configure(text="")
            self.detail_name.configure(text="Select a distro above")
            for lbl in (self.detail_cat, self.detail_pattern, self.detail_desc,
                        self.detail_hp, self.detail_link_sep, self.detail_dl):
                lbl.configure(text="")
        except Exception:
            ignored()
        self._refresh_create_hint()

    def _build_installed_panel(self):
        f = self.panels["installed"]
        hdr = tk.Frame(f, bg=C["bg"])
        hdr.pack(fill="x", padx=10, pady=(12, 0))
        tk.Label(hdr, text="Installed on drive", bg=C["bg"], fg=C["text"],
                 font=UF(12, "bold")).pack(side="left")
        styled_button(hdr, "↺ Refresh", self.refresh_installed, small=True).pack(side="right")
        # One line under the header: Search at the left, Sort by at the right.
        # It takes its height from the list, so the window doesn't grow.
        tools = tk.Frame(f, bg=C["bg"])
        tools.pack(fill="x", padx=10, pady=(8, 0))
        # Search: narrows the list to entries whose name or folder holds every
        # word typed. Esc or the ✕ clears it. Kept for the session, not saved.
        tk.Label(tools, text="Search", bg=C["bg"], fg=C["muted"],
                 font=UF(9)).pack(side="left", padx=(0, 4))
        self.installed_search_var = StringVar()
        ent = tk.Entry(tools, textvariable=self.installed_search_var, width=20,
                       bg=C["entry_bg"], fg=C["text"], relief="flat",
                       highlightthickness=1, highlightbackground=C["border"],
                       highlightcolor=C["accent"], font=UF(9), insertbackground=C["text"])
        ent.pack(side="left", ipady=2)
        self.installed_search_entry = ent
        self._search_clear = tk.Label(tools, text="\u2715", bg=C["bg"], fg=C["muted"],
                                      font=UF(9), cursor="hand2", padx=3)
        self._search_clear.bind("<Button-1>", lambda e: self.installed_search_var.set(""))
        ent.bind("<Escape>", lambda e: self.installed_search_var.set(""))
        self._search_count = tk.Label(tools, text="", bg=C["bg"], fg=C["muted"], font=UF(9))
        self._search_count.pack(side="left", padx=(6, 0))
        self._search_after = None
        self.installed_search_var.trace_add("write", lambda *a: self._on_installed_search())
        add_tooltip(ent, "Type part of a name or folder to show only matching items.")
        # Sort: remembered between runs (installed_sort).
        self._sort_labels = dict(INSTALLED_SORTS)
        saved = _SETTINGS.get("installed_sort", "name")
        self._installed_sort = saved if saved in self._sort_labels else "name"
        self.installed_sort_var = StringVar(value=self._sort_labels[self._installed_sort])
        sort_combo = ttk.Combobox(tools, textvariable=self.installed_sort_var, state="readonly",
                                  values=list(self._sort_labels.values()),
                                  width=max(len(v) for v in self._sort_labels.values()))
        sort_combo.pack(side="right")
        sort_combo.bind("<<ComboboxSelected>>", self._on_installed_sort)
        tk.Label(tools, text="Sort by", bg=C["bg"], fg=C["muted"],
                 font=UF(9)).pack(side="right", padx=(0, 4))
        divider(f).pack(fill="x", pady=(8, 0))
        self.installed_frame = tk.Frame(f, bg=C["bg"])
        self.installed_frame.pack(fill="both", expand=True, padx=16, pady=8)
        tk.Label(self.installed_frame, text="Select a drive to see installed ISOs.",
                 bg=C["bg"], fg=C["muted"], font=UF(10)).pack(pady=30)

    def _build_osimage_panel(self):
        """OS Image tab: everything about a PendriveLinux OS image living on
        the Ventoy drive - installing it into the partition after Ventoy's,
        and choosing whether its menu or the YUMI menu opens first at boot."""
        f = self.panels["osimage"]

        hdr = tk.Frame(f, bg=C["bg"])
        hdr.pack(fill="x", padx=10, pady=(12, 0))
        tk.Label(hdr, text="OS Image", bg=C["bg"], fg=C["text"],
                 font=UF(12, "bold")).pack(side="left")
        divider(f).pack(fill="x", pady=(8, 0))

        # Scrollable body (same on-demand scrollbar pattern as the Backup
        # tab) so nothing gets clipped on small screens / high UI Scale.
        scroll_outer = tk.Frame(f, bg=C["bg"])
        scroll_outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(scroll_outer, bg=C["bg"], highlightthickness=0)
        vbar = tk.Scrollbar(scroll_outer, command=canvas.yview)
        canvas.pack(side="left", fill="both", expand=True)
        canvas.configure(yscrollcommand=vbar.set)
        inner = tk.Frame(canvas, bg=C["bg"])
        inner_window = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _update_scroll(_e=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            bbox = canvas.bbox("all")
            content_h = (bbox[3] - bbox[1]) if bbox else 0
            if content_h > canvas.winfo_height():
                vbar.pack(side="right", fill="y")
            else:
                vbar.pack_forget()
                canvas.yview_moveto(0)
        inner.bind("<Configure>", _update_scroll)

        def _on_canvas_configure(e):
            canvas.itemconfig(inner_window, width=e.width)
            _update_scroll()
        canvas.bind("<Configure>", _on_canvas_configure)

        def _wheel(e):
            if e.num == 4:
                canvas.yview_scroll(-1, "units")
            elif e.num == 5:
                canvas.yview_scroll(1, "units")
            else:
                canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        def _bind_wheel(_e=None):
            canvas.bind_all("<MouseWheel>", _wheel)
            canvas.bind_all("<Button-4>", _wheel)
            canvas.bind_all("<Button-5>", _wheel)
        def _unbind_wheel(_e=None):
            # Tk also sends <Leave> when the pointer moves from the canvas onto one of its
            # own child widgets (the rows); keep the wheel working while it's still inside.
            if _pointer_inside(canvas):
                return
            canvas.unbind_all("<MouseWheel>")
            canvas.unbind_all("<Button-4>")
            canvas.unbind_all("<Button-5>")
        canvas.bind("<Enter>", _bind_wheel)
        canvas.bind("<Leave>", _unbind_wheel)

        tk.Label(inner,
                 text="Uses the drive selected in the sidebar. The drive must be prepared with YUMI first, "
                      "with 'Reserve space (GB)' set to what the OS needs (the image's size plus about 20%).",
                 bg=C["bg"], fg=C["muted"], font=UF(9), wraplength=520, justify="left",
                 anchor="w").pack(fill="x", padx=16, pady=(6, 2))

        outer = tk.Frame(inner, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=16, pady=(4, 8))

        # -- What is installed on the selected drive right now --
        inst_box = tk.Frame(outer, bg=C["panel"], highlightthickness=1, highlightbackground=C["border"])
        inst_box.pack(fill="x", pady=(0, 8))
        tk.Label(inst_box, text="Installed on the selected drive", bg=C["panel"], fg=C["text"],
                 font=UF(10, "bold")).pack(anchor="w", padx=12, pady=(6, 1))
        self._osimg_installed_lbl = tk.Label(inst_box, text="", bg=C["panel"], fg=C["text"], font=UF(9),
                                             wraplength=520, justify="left", anchor="w")
        self._osimg_installed_lbl.pack(anchor="w", padx=12, fill="x")
        self._osimg_installed_note = tk.Label(inst_box, text="", bg=C["panel"], fg=C["muted"], font=UF(9),
                                              wraplength=520, justify="left", anchor="w")
        self._osimg_installed_note.pack(anchor="w", padx=12, pady=(0, 6), fill="x")
        self._osimg_check_id = 0

        # -- Install OS image: native system after Ventoy's partitions --
        osimg_box = tk.Frame(outer, bg=C["panel"], highlightthickness=1, highlightbackground=C["border"])
        osimg_box.pack(fill="x", pady=(0, 8))
        tk.Label(osimg_box, text="Install OS image (PendriveLinux) \u2192 YUMI drive", bg=C["panel"],
                 fg=C["text"], font=UF(10, "bold")).pack(anchor="w", padx=12, pady=(6, 1))
        osimg_text = ("Copies the system out of a PendriveLinux .img (or .img.zst/.xz/.gz) into a partition "
                      "after YUMI's partitions - in the space left by 'Reserve space (GB)' - and adds it to the YUMI "
                      "menu (press F6). YUMI keeps the boot code; your ISOs and files are not touched, "
                      "only that last partition is created or replaced. Adds an APPND file that protects "
                      "the drive from being erased.")
        if IS_WINDOWS:
            osimg_text += ("\n\nOn Windows the OS partition is copied byte for byte (needs Administrator), so the "
                           "image must include the plx-ventoy-firstboot unit (see OS-side/README.txt): Windows "
                           "can't edit files inside the system, so the system adapts itself at boot.")
        tk.Label(osimg_box, text=osimg_text,
                 bg=C["panel"], fg=C["muted"], font=UF(9), wraplength=520, justify="left",
                 anchor="w").pack(anchor="w", padx=12, fill="x")
        osimg_btn_row = tk.Frame(osimg_box, bg=C["panel"])
        osimg_btn_row.pack(anchor="w", fill="x", padx=12, pady=(6, 6))
        self._lockable(styled_button(osimg_btn_row, "Install OS Image to Selected Drive\u2026",
                                     self.on_install_os_image_click, accent=True)).pack(side="left")
        tk.Label(osimg_btn_row, text="Don't have the image?", bg=C["panel"], fg=C["muted"],
                 font=UF(9)).pack(side="left", padx=(12, 0))
        get_os = tk.Button(osimg_btn_row, text="Download PendriveLinux OS", highlightthickness=0,
                           command=lambda: _open_url(PENDRIVELINUX_OS_URL), bg=C["panel"],
                           fg=C["accent"], activebackground=C["panel"],
                           activeforeground=C["accent2"], relief="flat", bd=0,
                           cursor="hand2", font=UF(9, "underline"))
        get_os.pack(side="left", padx=(4, 0))
        add_tooltip(get_os, "Opens pendrivelinux.com/os. Download pendrivelinux-os.img.xz and "
                            "pick it here as it is - no need to unpack it.")

        # -- Which menu opens first at boot (works on Windows and Linux) --
        boot_box = tk.Frame(outer, bg=C["panel"], highlightthickness=1, highlightbackground=C["border"])
        boot_box.pack(fill="x", pady=(0, 8))
        tk.Label(boot_box, text="At boot, open first: YUMI menu or OS menu", bg=C["panel"], fg=C["text"],
                 font=UF(10, "bold")).pack(anchor="w", padx=12, pady=(6, 1))
        tk.Label(boot_box,
                 text="For a drive with an installed OS (see above). 'OS menu first' opens the OS entries at "
                      "boot and starts the first one after the countdown - press Esc during the countdown "
                      "for the YUMI menu (any key, or Esc when this build has no boot stub). 'YUMI menu first' is the "
                      "normal behavior: the OS is listed in the YUMI menu and in the F6 menu. Uses the "
                      "menu's own settings in ventoy.json.",
                 bg=C["panel"], fg=C["muted"], font=UF(9), wraplength=520, justify="left",
                 anchor="w").pack(anchor="w", padx=12, fill="x")
        self._boot_first_var = tk.StringVar(value="yumi")
        self._boot_timeout_var = tk.StringVar(value="5")
        row = tk.Frame(boot_box, bg=C["panel"])
        row.pack(fill="x", padx=12, pady=(4, 0))
        for label_, val in (("YUMI menu first", "yumi"), ("OS menu first, with a countdown of", "os")):
            tk.Radiobutton(row, text=label_, variable=self._boot_first_var, value=val, bg=C["panel"],
                           fg=C["text"], activebackground=C["panel"], selectcolor=C["panel"],
                           font=UF(9), bd=0, highlightthickness=0).pack(side="left", padx=(0, 4))
            if val == "os":
                tk.Spinbox(row, from_=2, to=60, width=3, textvariable=self._boot_timeout_var, font=UF(9),
                           bg=C["panel2"], fg=C["text"], buttonbackground=C["panel2"],
                           insertbackground=C["text"], relief="flat").pack(side="left", padx=(2, 4))
                tk.Label(row, text="seconds", bg=C["panel"], fg=C["muted"], font=UF(9)).pack(side="left")
        self._boot_first_status = tk.Label(boot_box, text="", bg=C["panel"], fg=C["muted"], font=UF(9),
                                           wraplength=520, justify="left", anchor="w")
        self._boot_first_status.pack(anchor="w", padx=12, pady=(4, 0), fill="x")
        brow = tk.Frame(boot_box, bg=C["panel"])
        brow.pack(anchor="w", padx=12, pady=(4, 6))
        self._lockable(styled_button(brow, "Apply to Selected Drive", self.on_boot_first_apply, accent=True)).pack(side="left")
        styled_button(brow, "Read from Drive", self._boot_toggle_refresh).pack(side="left", padx=(8, 0))

    def _build_backup_panel(self):
        f = self.panels["backup"]

        hdr = tk.Frame(f, bg=C["bg"])
        hdr.pack(fill="x", padx=10, pady=(12, 0))
        tk.Label(hdr, text="Drive Tools", bg=C["bg"], fg=C["text"],
                 font=UF(12, "bold")).pack(side="left")
        divider(f).pack(fill="x", pady=(8, 0))

        # ── Scrollable body ────────────────────────────────────────────────────
        # Canvas + Scrollbar, same on-demand pattern as the sidebar (see
        # _build_scrollable_sidebar) - the scrollbar only appears if the four
        # boxes below actually overflow the window (small screen, high UI
        # Scale preset, etc). Padding throughout this panel is kept tight so
        # that at the default window size everything fits without it.
        scroll_outer = tk.Frame(f, bg=C["bg"])
        scroll_outer.pack(fill="both", expand=True)

        canvas = tk.Canvas(scroll_outer, bg=C["bg"], highlightthickness=0)
        vbar = tk.Scrollbar(scroll_outer, command=canvas.yview)
        canvas.pack(side="left", fill="both", expand=True)
        canvas.configure(yscrollcommand=vbar.set)

        inner = tk.Frame(canvas, bg=C["bg"])
        inner_window = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _update_backup_scroll(_e=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            bbox = canvas.bbox("all")
            content_h = (bbox[3] - bbox[1]) if bbox else 0
            avail_h = canvas.winfo_height()
            if content_h > avail_h:
                vbar.pack(side="right", fill="y")
            else:
                vbar.pack_forget()
                canvas.yview_moveto(0)
        inner.bind("<Configure>", _update_backup_scroll)

        def _on_canvas_configure(e):
            # Keep the inner frame's width matched to the canvas viewport so
            # fill="x" children (the note label, boxes) stretch correctly
            # instead of sizing to their own contents.
            canvas.itemconfig(inner_window, width=e.width)
            _update_backup_scroll()
        canvas.bind("<Configure>", _on_canvas_configure)

        # Mouse wheel only while the pointer is actually over this panel, via
        # bind_all/unbind_all on Enter/Leave - a plain per-widget bind doesn't
        # reliably fire for wheel events over child widgets.
        def _wheel(e):
            if e.num == 4:
                canvas.yview_scroll(-1, "units")
            elif e.num == 5:
                canvas.yview_scroll(1, "units")
            else:
                canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        def _bind_wheel(_e=None):
            canvas.bind_all("<MouseWheel>", _wheel)
            canvas.bind_all("<Button-4>", _wheel)
            canvas.bind_all("<Button-5>", _wheel)
        def _unbind_wheel(_e=None):
            # Tk also sends <Leave> when the pointer moves from the canvas onto one of its
            # own child widgets (the rows); keep the wheel working while it's still inside.
            if _pointer_inside(canvas):
                return
            canvas.unbind_all("<MouseWheel>")
            canvas.unbind_all("<Button-4>")
            canvas.unbind_all("<Button-5>")
        canvas.bind("<Enter>", _bind_wheel)
        canvas.bind("<Leave>", _unbind_wheel)

        # Each task has its own options.
        self.verify_backup_var = BooleanVar(value=False)
        self.verify_write_var  = BooleanVar(value=True)    # verifying a flash is worth the time
        self.verify_clone_var  = BooleanVar(value=False)
        self.new_disk_id_var   = BooleanVar(value=False)
        self._dt_backup_size_var = tk.StringVar(value="")

        # ── Target drive banner ────────────────────────────────────────────────
        # Every task below acts on the drive chosen in the sidebar. Showing
        # it here, right where the buttons are, means nobody has to remember
        # what's selected over there before pressing a destructive button.
        banner = tk.Frame(inner, bg=C["panel"], highlightthickness=1,
                          highlightbackground=C["border"])
        banner.pack(fill="x", padx=16, pady=(10, 4))
        tk.Label(banner, text="TARGET DRIVE", bg=C["panel"], fg=C["muted"],
                 font=UF(8, "bold")).pack(anchor="w", padx=12, pady=(8, 0))
        self._dt_drive_lbl = tk.Label(banner, text="No drive selected", bg=C["panel"],
                                      fg=C["text"], font=UF(11, "bold"), anchor="w",
                                      justify="left", wraplength=520)
        self._dt_drive_lbl.pack(anchor="w", fill="x", padx=12)
        self._dt_drive_sub = tk.Label(banner, text="Choose a drive from the list on the left.",
                                      bg=C["panel"], fg=C["muted"], font=UF(9), anchor="w",
                                      justify="left", wraplength=520)
        self._dt_drive_sub.pack(anchor="w", fill="x", padx=12, pady=(0, 8))

        outer = tk.Frame(inner, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=16, pady=(4, 8))

        def make_card(title, tag_text, tag_color, desc):
            box = tk.Frame(outer, bg=C["panel"], highlightthickness=1,
                           highlightbackground=C["border"])
            box.pack(fill="x", pady=(0, 8))
            head = tk.Frame(box, bg=C["panel"])
            head.pack(fill="x", padx=12, pady=(8, 1))
            tk.Label(head, text=title, bg=C["panel"], fg=C["text"],
                     font=UF(10, "bold")).pack(side="left")
            tk.Label(head, text=tag_text, bg=C["panel"], fg=tag_color,
                     font=UF(8, "bold")).pack(side="right")
            if desc:
                tk.Label(box, text=desc, bg=C["panel"], fg=C["muted"], font=UF(9),
                         wraplength=520, justify="left", anchor="w").pack(
                    anchor="w", fill="x", padx=12)
            return box

        def make_check(parent, text, var):
            tk.Checkbutton(parent, text=text, variable=var, bg=C["panel"], fg=C["text"],
                           activebackground=C["panel"], activeforeground=C["text"],
                           selectcolor=C["panel"], font=UF(9), bd=0, highlightthickness=0,
                           anchor="w", justify="left", wraplength=500).pack(
                anchor="w", padx=12, pady=(4, 0))

        # ── 1. Save a copy ─────────────────────────────────────────────────────
        save_box = make_card(
            "Save a copy of this drive", "SAFE - ONLY READS THE DRIVE", C["success"],
            "Saves the whole drive - partitions, boot setup and files - to one image "
            "file you can restore later.")
        tk.Label(save_box, textvariable=self._dt_backup_size_var, bg=C["panel"],
                 fg=C["muted"], font=UF(9), anchor="w", justify="left").pack(
            anchor="w", padx=12)
        make_check(save_box, "Check the saved file afterwards (takes about twice as long)",
                   self.verify_backup_var)
        self._lockable(styled_button(save_box, "Save Copy…", self.on_backup_click,
                      accent=True)).pack(anchor="w", padx=12, pady=(8, 8))

        # ── 2. Write an image ──────────────────────────────────────────────────
        write_box = make_card(
            "Write an image to this drive", "ERASES THE WHOLE DISK", C["danger"],
            "Puts an .iso or .img file (or a .xz/.gz/.zst-compressed one) onto the drive exactly as it is. Use it for a "
            "standalone bootable drive, or to restore a copy saved above.")
        hint_row = tk.Frame(write_box, bg=C["panel"])
        hint_row.pack(anchor="w", fill="x", padx=12, pady=(4, 0))
        tk.Label(hint_row, text="Want to keep your YUMI drive and add an ISO alongside "
                                "the others instead?", bg=C["panel"], fg=C["muted"],
                 font=UF(9), wraplength=400, justify="left", anchor="w").pack(side="left")
        go_create = tk.Button(hint_row, highlightthickness=0, text="Go to Create",
                              command=lambda: self.switch_tab("create"), bg=C["panel"],
                              fg=C["accent"], activebackground=C["panel"],
                              activeforeground=C["accent"], relief="flat", bd=0,
                              cursor="hand2", font=UF(9, "underline"))
        go_create.pack(side="left", padx=(6, 0))
        make_check(write_box, "Check the drive afterwards (recommended)", self.verify_write_var)
        if IS_WINDOWS:
            make_check(write_box,
                       "Give the drive a new disk ID afterwards (only when restoring a copy "
                       "while the original drive is still plugged in)", self.new_disk_id_var)
        self._lockable(styled_button(write_box, "Choose Image…", self.on_write_image_click)).pack(
            anchor="w", padx=12, pady=(8, 8))

        # ── 3. Clone ───────────────────────────────────────────────────────────
        clone_box = make_card(
            "Copy this drive to another drive", "ERASES THE OTHER DISK", C["danger"],
            "Copies this drive straight onto a second drive, with no file in between.")
        make_check(clone_box, "Check the copy afterwards (takes about twice as long)",
                   self.verify_clone_var)
        self._lockable(styled_button(clone_box, "Choose Other Drive…", self.on_clone_click)).pack(
            anchor="w", padx=12, pady=(8, 8))

        # ── Wipe & Format ──────────────────────────────────────────────────────
        # Lives here (not next to Prepare Drive in the sidebar) because it is rarely needed
        # and destructive - it shouldn't sit one slip away from the main action.
        wipe_box = make_card(
            "Wipe and reformat this drive", "ERASES THE WHOLE DISK", C["danger"],
            "Erases the whole disk - " + ERASE_ALSO.replace("including ", "") + " too - and formats it "
            "from scratch as one plain drive "
            "(no YUMI). Use it when a drive is corrupted or won't prepare, or you want a "
            "clean start. Not needed for normal use - Prepare Drive already sets up a "
            "drive for YUMI.")
        self.wipe_btn = styled_button(wipe_box, "Wipe & Format", self.on_wipe_click, danger=True)
        self.wipe_btn.pack(anchor="w", padx=12, pady=(8, 8))
        self._wipe_btn_tip = add_tooltip(self.wipe_btn, "")
        self._refresh_wipe_btn_state()

        self._update_drive_tools_banner(self.selected_drive)

    def _update_drive_tools_banner(self, d: Optional[dict]):
        """Keep the Drive Tools target banner (and the backup-size hint) in
        step with the drive selected in the sidebar. Uses only fields already
        on the drive dict - no disk I/O, so it's safe to call on every
        selection change."""
        if not hasattr(self, "_dt_drive_lbl"):
            return
        if not d:
            self._dt_drive_lbl.configure(text="No drive selected", fg=C["warn"])
            self._dt_drive_sub.configure(text="Choose a drive from the list on the left.")
            self._dt_backup_size_var.set("")
            return
        try:
            name = self._format_drive_label(d)
        except Exception:
            name = d.get("label") or d.get("device") or "Selected drive"
        total = d.get("total_gb", 0) or 0
        if d.get("prepared"):
            kind = "YUMI multiboot drive"
        elif d.get("has_yumi"):
            kind = "YUMI drive (needs prepare)"
        elif d.get("unformatted"):
            kind = "no readable filesystem"
        else:
            kind = "no YUMI setup"
        size_txt = f"{total:.1f} GB" if total else "size unknown"
        self._dt_drive_lbl.configure(text=name, fg=C["text"])
        self._dt_drive_sub.configure(
            text=f"{size_txt}  ·  {kind}  ·  change it from the list on the left")
        self._dt_backup_size_var.set(
            f"The file will be about {total:.1f} GB - the same size as the drive, "
            "not just the data on it." if total else "")

    # ── Installed-system detection (see detect_drive_systems) ──────────────────

    def _kick_system_scan(self, d: Optional[dict]):
        """Look at what the selected drive holds in the background, so the Create-tab
        card can say "appears to have Windows installed" before Prepare is clicked."""
        disk = drive_disk_id(d)
        if not disk or (d or {}).get("prepared"):
            return
        # Once per drive as it looks now - not on every background drive poll.
        sig = (disk, d.get("total_gb"), d.get("label"), d.get("fs"), d.get("unformatted"))
        seen = self.__dict__.setdefault("_sys_scanned", set())
        if sig in seen:
            return
        seen.add(sig)

        def worker():
            # Mounted letters / folders of every partition on the disk: read here, not
            # on the UI thread (per-letter disk queries on Windows, lsblk on Linux).
            roots = drive_mounted_roots(d)
            found = detect_drive_systems(disk, roots, main_start=drive_main_part_start(d))
            def apply():
                self._sys_findings[disk] = found
                self.__dict__.setdefault("_disk_roots", {})[disk] = roots
                if drive_disk_id(self.selected_drive) == disk:
                    try:
                        self._update_prep_note(self.selected_drive)
                    except Exception:
                        ignored()
            try:
                self.after(0, apply)
            except Exception:
                ignored()
        threading.Thread(target=worker, daemon=True).start()

    def _systems_now(self, d: Optional[dict], timeout: float = 8.0) -> List[dict]:
        """Fresh look at drive d right before it's erased (the drive may have changed
        since it was selected). Keeps the window responsive while it reads; falls back
        to the last background result if the read takes too long."""
        disk = drive_disk_id(d)
        if not disk:
            return []
        roots = drive_mounted_roots(d)
        box: Dict[str, List[dict]] = {}
        done = threading.Event()

        def worker():
            box["r"] = detect_drive_systems(disk, roots, main_start=drive_main_part_start(d))
            done.set()
        threading.Thread(target=worker, daemon=True).start()
        try:
            self.configure(cursor="watch")
        except Exception:
            ignored()
        end = time.time() + timeout
        while not done.is_set() and time.time() < end:
            try:
                self.update_idletasks()     # repaint only - no clicks while we read
            except Exception:
                break
            time.sleep(0.02)
        try:
            self.configure(cursor="")
        except Exception:
            ignored()
        if "r" in box:
            self._sys_findings[disk] = box["r"]
            return box["r"]
        return self._sys_findings.get(disk, [])

    def _confirm_systems_typed(self, d: Optional[dict], findings: List[dict], action: str) -> bool:
        """Extra step before an erase: the user types ERASE when the disk holds an
        installed Windows, Linux or macOS or encrypted partitions (strong findings,
        see detect_drive_systems), or when it isn't a removable USB drive (most
        likely a computer's internal or backup disk). True to go ahead."""
        systems = [f for f in findings if f.get("system")]
        strong = [f for f in systems if f.get("strong", True)]
        not_removable = not (d or {}).get("removable", True)
        if not strong and not not_removable:
            return True
        dlg = Toplevel(self)
        dlg.title("Are you sure?")
        dlg.configure(bg=C["bg"])
        dlg.resizable(False, False)
        dlg.grab_set()
        try:
            dlg.transient(self)
        except Exception:
            ignored()
        name = (d or {}).get("label") or (d or {}).get("device") or "this drive"
        parts = []
        if systems:
            parts.append("\n".join(systems_warning_lines(systems)))
        if not_removable:
            parts.append(f"{name} doesn't look like a removable USB drive. It may be a "
                         "computer's internal or backup drive.")
        parts.append(f"Everything on {drive_erase_scope(d)} will be erased. "
                     f"Type ERASE to {action}.")
        msg = "\n\n".join(parts)
        tk.Label(dlg, text=msg, bg=C["bg"], fg=C["text"], font=UF(10), justify="left",
                 wraplength=scaled(460)).pack(padx=20, pady=(16, 8), anchor="w")
        v = StringVar()
        ent = Entry(dlg, textvariable=v, bg=C["entry_bg"], fg=C["text"],
                    insertbackground=C["text"], font=UF(11), width=12, relief="flat", bd=4)
        ent.pack(padx=20, pady=(0, 10), anchor="w")
        ent.focus_set()
        res = {"ok": False}
        row = tk.Frame(dlg, bg=C["bg"])
        row.pack(pady=(0, 16))

        def go(_e=None):
            if v.get().strip().upper() == "ERASE":
                res["ok"] = True
                dlg.destroy()
            else:
                ent.configure(highlightthickness=1, highlightbackground=C["danger"])
        tk.Button(row, highlightthickness=0, text="Cancel", command=dlg.destroy, bg=C["panel2"],
                  fg=C["muted"], relief="flat", font=UF(10), padx=12, pady=4).pack(side="left", padx=6)
        go_btn = tk.Button(row, highlightthickness=0, text="Erase", command=go, bg=C["danger"],
                           fg="white", relief="flat", font=UF(10, "bold"), padx=12, pady=4,
                           state="disabled")
        go_btn.pack(side="left", padx=6)
        v.trace_add("write", lambda *_a: go_btn.configure(
            state="normal" if v.get().strip().upper() == "ERASE" else "disabled"))
        dlg.bind("<Return>", go)
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        self.wait_window(dlg)
        return res["ok"]

    def _choice_dialog(self, title: str, message: str, choices) -> Optional[int]:
        """Modal dialog with explicit, task-named buttons (a stock yes/no box
        can't say 'Add ISO instead'). `choices` is a list of (label, style)
        with style 'accent', 'danger' or None; the first is focused. Returns
        the index clicked, or None if the dialog was closed/Escaped."""
        dlg = Toplevel(self)
        dlg.title(title)
        dlg.configure(bg=C["bg"])
        dlg.resizable(False, False)
        try:
            dlg.transient(self)
        except Exception:
            ignored()
        dlg.grab_set()
        tk.Label(dlg, text=message, bg=C["bg"], fg=C["text"], font=UF(10),
                 justify="left", wraplength=scaled(460)).pack(padx=20, pady=(16, 12))
        result = {"i": None}

        def pick(i):
            result["i"] = i
            dlg.destroy()

        row = tk.Frame(dlg, bg=C["bg"])
        row.pack(pady=(0, 16))
        for i, (text, style) in enumerate(choices):
            b = styled_button(row, text, lambda i=i: pick(i),
                              accent=(style == "accent"), danger=(style == "danger"))
            b.pack(side="left", padx=6)
            if i == 0:
                b.focus_set()
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg.update_idletasks()
        try:
            rx = self.winfo_rootx() + self.winfo_width() // 2 - dlg.winfo_width() // 2
            ry = self.winfo_rooty() + self.winfo_height() // 2 - dlg.winfo_height() // 2
            dlg.geometry(f"+{rx}+{ry}")
        except Exception:
            ignored()
        self.wait_window(dlg)
        return result["i"]

    def _selected_drive_device_and_size(self):
        """Returns (device_id, total_bytes, display_label) for the drive
        selected in the sidebar, using the whole-physical-disk byte size
        (not the data partition size list_drives() normally shows), or
        (None, 0, "") if nothing usable is selected."""
        d = self.selected_drive
        if not d:
            return None, 0, ""
        label = d.get("label") or d.get("device") or d.get("path") or "the drive"
        if IS_WINDOWS:
            disk_num = d.get("disk_num", "")
            if not disk_num:
                return None, 0, label
            total = _windows_disk_total_bytes(disk_num)
            return str(disk_num), total, label
        device = d.get("device", "")
        if not device:
            return None, 0, label
        total = _linux_disk_total_bytes(device)
        return device, total, label

    def on_backup_click(self):
        if self._refuse_if_busy(True):
            return
        device, total_bytes, label = self._selected_drive_device_and_size()
        if not device:
            messagebox.showwarning(
                "No drive",
                "Please select a drive first" if not self.selected_drive else
                "Couldn't determine the physical disk for the selected drive.",
            )
            return

        _safe = re.sub(r"[^A-Za-z0-9._-]+", "_", str(label)).strip("_") or "drive"
        dest = filedialog.asksaveasfilename(
            title="Save a copy of this drive as",
            defaultextension=".img",
            initialfile=f"yumi-backup-{_safe}-{time.strftime('%Y-%m-%d')}.img",
            filetypes=[("Disk image", "*.img"), ("All files", "*.*")],
        )
        if not dest:
            return

        if total_bytes > 0:
            free = shutil.disk_usage(os.path.dirname(dest) or ".").free
            if free < total_bytes:
                if not messagebox.askyesno(
                    "Low disk space",
                    f"The destination has {free / (1024**3):.1f} GB free, but "
                    f"{label} is {total_bytes / (1024**3):.1f} GB. The backup "
                    f"will likely fail partway through.\n\nContinue anyway?",
                ):
                    return

        size_txt = f"{total_bytes / (1024**3):.1f} GB" if total_bytes else "unknown size"
        if not messagebox.askyesno(
            "Back up drive",
            f"Back up {label} ({size_txt}) to:\n{dest}\n\n"
            "This reads the entire drive and can take a while. Continue?",
        ):
            return

        self._start_job(run_backup_drive, {
            "device": device, "imgPath": dest, "totalBytes": total_bytes,
            "verify": self.verify_backup_var.get(),
        }, title="Backing up drive…", cancelable=IS_WINDOWS)

    def _osimg_status_refresh(self, verify: bool = True):
        """Fill the 'Installed on the selected drive' box. The text comes from the drive's APPND
        marker; with verify=True the partition after Ventoy's is also checked (in a thread - on
        Windows that means a PowerShell call) and the result shown underneath."""
        if not hasattr(self, "_osimg_installed_lbl"):
            return
        self._osimg_check_id += 1
        my_id = self._osimg_check_id
        d = self.selected_drive or {}
        path = d.get("path")
        if not path or not os.path.isdir(path):
            self._osimg_installed_lbl.configure(text="Select a YUMI drive (mounted) to see what is installed.")
            self._osimg_installed_note.configure(text="")
            return
        info = get_installed_osimage(path)
        if not info:
            self._osimg_installed_lbl.configure(text="No OS image is installed on this drive.")
            self._osimg_installed_note.configure(text="")
            return
        lines = [info["title"]]
        if info["image"]:
            lines.append(f"Image: {info['image']}")
        if info["installed"]:
            lines.append(f"Installed: {info['installed']}")
        if not info["has_menu"]:
            lines.append("The YUMI boot menu entry for it is missing - install again to restore it.")
        self._osimg_installed_lbl.configure(text="\n".join(lines))
        self._osimg_installed_note.configure(text="Checking the drive\u2026" if verify else "", fg=C["muted"])
        if not verify:
            return

        def work():
            try:
                if IS_WINDOWS:
                    found = (_osimg_inspect_drive_windows(int(d["disk_num"]))
                             if str(d.get("disk_num") or "").isdigit() else None)
                else:
                    found = _osimg_inspect_drive(d.get("device") or "") if (d.get("device") or "").startswith("/dev/") else None
            except Exception:
                found = None

            def apply():
                if my_id != self._osimg_check_id:      # drive changed / newer check started
                    return
                if not found or not found.get("vtoyefi"):
                    self._osimg_installed_note.configure(text="Couldn't verify the OS partition.", fg=C["muted"])
                    return
                parts = found["after"]
                if not parts:
                    self._osimg_installed_note.configure(
                        text="No partition was found after YUMI's partitions - the OS may have been removed, or the "
                             "drive prepared again. Install again to restore it.", fg=C["warn"])
                    return
                part = next((p for p in parts if p["label"] == OSIMG_DEFAULT_LABEL), parts[0])
                self._osimg_installed_note.configure(
                    text=f"OS partition present after YUMI's partitions ({part['size'] / 1e9:.1f} GB).", fg=C["success"])
            self.after(0, apply)

        threading.Thread(target=work, daemon=True).start()

    def _boot_toggle_refresh(self):
        """Show (and select in the radio buttons) what the selected drive is set to."""
        if not hasattr(self, "_boot_first_status"):
            return
        d = self.selected_drive or {}
        path = d.get("path")
        if not path or not os.path.isdir(path):
            self._boot_first_status.configure(text="Select a YUMI drive (mounted) to see its setting.")
            return
        info = get_boot_first(path)
        if info["error"]:
            self._boot_first_status.configure(text=info["error"])
            return
        if info["mode"] == "custom":
            text = "This drive's ventoy.json sets its own default image; that is left alone."
        elif info["mode"] == "os":
            self._boot_first_var.set("os")
            text = f"Currently: the OS menu opens first ({info['timeout'] or '?'}-second countdown)."
            if info["timeout"]:
                self._boot_timeout_var.set(str(info["timeout"]))
        else:
            self._boot_first_var.set("yumi")
            text = "Currently: the YUMI menu opens first."
        if not info["has_os"]:
            text += " No OS entries were found on this drive yet."
        self._boot_first_status.configure(text=text)

    def on_boot_first_apply(self):
        if self._refuse_if_busy(False):
            return
        d = self.selected_drive
        if not d or not d.get("path"):
            messagebox.showwarning("No drive", "Select a YUMI drive (with its main partition mounted) first.")
            return
        mode = self._boot_first_var.get()
        if _has_os_entries(d["path"]) and _osimg_stub_needs_download(d["path"]):
            # The boot stub has to be downloaded first: do it as a background job.
            self._start_job(run_set_boot_first,
                            {"data_path": d["path"], "mode": mode, "timeout": self._boot_timeout_var.get(),
                             "volumeId": d.get("vol_id")},
                            title="Setting the boot order…", on_done=self._boot_toggle_refresh)
            return
        why = check_volume(d.get("vol_id"), d["path"])
        if why:
            messagebox.showwarning("Boot menu order", why)
            return
        ok, msg = set_boot_first(d["path"], mode, self._boot_timeout_var.get())
        (messagebox.showinfo if ok else messagebox.showwarning)("Boot menu order", msg)
        self._boot_toggle_refresh()

    def on_install_os_image_click(self):
        if self._refuse_if_busy(True):
            return
        if IS_WINDOWS:
            self._on_install_os_image_click_windows()
            return
        d = self.selected_drive
        if not d:
            messagebox.showwarning("No drive", "Please select a drive first.")
            return
        if d.get("protected") == "running":
            messagebox.showwarning("Drive in use",
                                   "This is the drive the system is running from - it can't be repartitioned.")
            return
        device = d.get("device") or ""
        if not (d.get("has_ventoy") and device.startswith("/dev/")):
            messagebox.showwarning(
                "Prepare the drive first",
                "The selected drive isn't a YUMI drive yet. Prepare it with YUMI first, with "
                "'Reserve space (GB)' set to what the OS needs (the image's size plus about 20%).")
            return
        if not d.get("path"):
            messagebox.showwarning("Drive not mounted",
                                   "The drive's main partition isn't mounted. Open it in your file manager, "
                                   "then try again.")
            return
        info = _osimg_inspect_drive(device)
        if not info["vtoyefi"]:
            messagebox.showwarning("Not a YUMI drive", "No YUMI boot partition (VTOYEFI) found on that drive.")
            return
        replace_part = ""
        if len(info["after"]) > 1 and not any(p["label"] == OSIMG_DEFAULT_LABEL for p in info["after"]):
            messagebox.showwarning("Which partition?",
                                   "There is more than one partition after YUMI's partitions and none is labeled "
                                   f"{OSIMG_DEFAULT_LABEL}, so it isn't clear which one to use. Remove the extra "
                                   "partitions first.")
            return
        path = filedialog.askopenfilename(
            title="Select the PendriveLinux OS image",
            filetypes=[("Disk images", "*.img *.img.zst *.img.xz *.img.gz *.zst *.xz *.gz"),
                       ("All files", "*.*")])
        if not path:
            return
        summary = self._osimg_precheck(path, None)
        if summary is None:
            return
        if info["after"]:
            tgt = next((p for p in info["after"] if p["label"] == OSIMG_DEFAULT_LABEL), info["after"][0])
            what = (f"The partition {tgt['node']} ({tgt['fstype'] or 'unformatted'}, "
                    f"{tgt['size'] / 1e9:.1f} GB, label '{tgt['label'] or '-'}') after YUMI's partitions will be "
                    "ERASED and replaced with the OS.")
            replace_part = tgt["node"]
        else:
            what = "A new partition will be created in the free space after YUMI's partitions."
        if not messagebox.askyesno(
                "Install OS image",
                f"Install {Path(path).name} on {d.get('label') or device}?\n\n{what}\n{summary}\n\n"
                "Your ISOs and files on the drive's main partition are not touched, and YUMI keeps "
                "the boot code. When it's done, boot the drive, press F6 in the YUMI menu and choose "
                "the new entry.\n\nContinue?"):
            return
        self._start_job(run_osimage_install, {
            "device": device, "data_path": d["path"], "image": path,
            "label": OSIMG_DEFAULT_LABEL, "replace_part": replace_part,
            "fingerprint": self._fp_for_device(device, d),
        }, title="Installing OS image…",
                         on_done=lambda: (self._refresh_drives_and_status(),
                                          self.after(1500, self._osimg_status_refresh)))

    def _on_install_os_image_click_windows(self):
        """Windows flow for 'Install OS Image to Selected Drive' (raw partition copy, no WSL)."""
        d = self.selected_drive
        if not d:
            messagebox.showwarning("No drive", "Please select a drive first.")
            return
        if d.get("protected") == "running":
            messagebox.showwarning("Drive in use",
                                   "This is the drive the system is running from - it can't be repartitioned.")
            return
        disk_num = d.get("disk_num")
        if not (d.get("has_ventoy") and disk_num):
            messagebox.showwarning(
                "Prepare the drive first",
                "The selected drive isn't a YUMI drive yet. Prepare it with YUMI first, with "
                "'Reserve space (GB)' set to what the OS needs (the image's size plus about 20%).")
            return
        if not d.get("path"):
            messagebox.showwarning("Drive not available", "The drive's main partition isn't available in Windows.")
            return
        if not _is_admin():
            messagebox.showwarning("Administrator needed",
                                   "Installing the OS image writes to the disk directly. Close YUMI Py and "
                                   "start it as Administrator.")
            return
        info = _osimg_inspect_drive_windows(int(disk_num))
        if not info["vtoyefi"]:
            messagebox.showwarning("Not a YUMI drive", "No YUMI boot partition (VTOYEFI) found on that drive.")
            return
        replace_part = ""
        if len(info["after"]) > 1:
            messagebox.showwarning("Which partition?",
                                   "There is more than one partition after YUMI's partitions, so it isn't clear which one "
                                   "to use. Remove the extra partitions first (Disk Management).")
            return
        path = filedialog.askopenfilename(
            title="Select the PendriveLinux OS image",
            filetypes=[("Disk images", "*.img *.img.zst *.img.xz *.img.gz *.zst *.xz *.gz"),
                       ("All files", "*.*")])
        if not path:
            return
        summary = self._osimg_precheck(path, info["free_bytes"])
        if summary is None:
            return
        if info["after"]:
            tgt = info["after"][0]
            what = (f"The partition after YUMI's partitions ({tgt['fstype'] or 'unrecognized'}, "
                    f"{tgt['size'] / 1e9:.1f} GB, label '{tgt['label'] or '-'}') will be ERASED and "
                    "replaced with the OS.")
            warn = "The partition after YUMI's partitions will be ERASED and replaced. THIS CANNOT BE UNDONE."
            replace_part = tgt["node"]
        else:
            what = "A new partition will be created in the free space after YUMI's partitions."
            warn = ("A new partition is created after YUMI's partitions. Your ISOs and files on the main partition "
                    "are not touched.")
        if not messagebox.askyesno(
                "Install OS image",
                f"Install {Path(path).name} on {d.get('label') or d.get('device')}?\n\n{what}\n{summary}\n\n"
                "Your ISOs and files on the drive's main partition are not touched, and YUMI keeps the "
                "boot code. When it's done, boot the drive, press F6 in the YUMI menu and choose the "
                "new entry.\n\nContinue?"):
            return
        confirmed, serial = self._confirm_exact_drive_windows(
            int(disk_num), 0, f"install {Path(path).name} after YUMI's partitions on this drive",
            data_loss_warning=warn, silent_if_usb=True)
        if not confirmed:
            return
        self._start_job(run_osimage_install, {
            "disk_num": disk_num, "data_path": d["path"], "image": path,
            "label": OSIMG_DEFAULT_LABEL, "replace_part": replace_part, "expected_serial": serial,
            "fingerprint": self._fp_for_disk(disk_num),
        }, title="Installing OS image…",
                         on_done=lambda: (self._refresh_drives_and_status(),
                                          self.after(1500, self._osimg_status_refresh)))

    def _on_copy_diagnostics(self):
        """Copy the version/system/drive summary plus the current log to the clipboard."""
        try:
            log_text = self._prog_log.get("1.0", END)
        except Exception:
            log_text = ""
        text = collect_diagnostics(self.selected_drive, log_text)
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update()
        except Exception:
            ignored()
        messagebox.showinfo("Copied",
                            "Diagnostics copied to the clipboard - paste them into your bug report or email.\n\n"
                            "They include versions, your system, the selected drive's details and the recent "
                            "log. Disk serial numbers are not included.")

    def _osimg_precheck(self, path: str, free_bytes: Optional[int]) -> Optional[str]:
        """Look inside the chosen OS image before touching the drive. Returns a one-line summary
        for the confirm dialog, or None after telling the user why it can't go ahead.
        free_bytes: space available after Ventoy's partitions, when known (Windows)."""
        self.configure(cursor="watch")
        self.update_idletasks()
        try:
            probe = _osimg_probe_image(path, OSIMG_DEFAULT_LABEL, self.update_idletasks)
        except Exception as exc:
            messagebox.showwarning("Can't read the image",
                                   f"Couldn't read {Path(path).name}:\n{exc}\n\n"
                                   + (friendly_hint(str(exc)) or "Check that the file isn't damaged or still downloading."))
            return None
        finally:
            self.configure(cursor="")
        if not probe["found"]:
            messagebox.showwarning("Not a PendriveLinux OS image",
                                   f"No partition labeled {OSIMG_DEFAULT_LABEL} was found inside "
                                   f"{Path(path).name}, so this doesn't look like a PendriveLinux OS image.")
            return None
        size = probe["root_size"]
        if free_bytes is not None:
            if size > free_bytes:
                messagebox.showerror("Not enough room",
                                     f"The OS needs {size / 1e9:.1f} GB but only {free_bytes / 1e9:.1f} GB is "
                                     "free after YUMI's partitions.\n\nPrepare the drive again with a larger "
                                     "'Reserve space (GB)' - this erases the whole disk.")
                return None
            return f"The OS needs {size / 1e9:.1f} GB; {free_bytes / 1e9:.1f} GB is available on the drive."
        return f"The OS partition in this image is {size / 1e9:.1f} GB."

    def _check_image_fits(self, img_bytes: int, drive_bytes: int, label: str) -> bool:
        """Block an image that clearly won't fit; just ask about one that is
        only slightly over. WMI/sysfs's reported size and the bytes actually
        readable off the same drive can differ a little (CHS rounding,
        reserved sectors), e.g. when restoring a copy onto the drive it came
        from, so zero tolerance would wrongly block the most obvious case."""
        SIZE_SLOP_BYTES = 32 * 1024 * 1024  # 32 MB
        if drive_bytes and img_bytes > drive_bytes + SIZE_SLOP_BYTES:
            messagebox.showerror(
                "Image too large",
                f"This image is {img_bytes / (1024**3):.2f} GB, but {label} is "
                f"only {drive_bytes / (1024**3):.2f} GB. It won't fit - choose "
                "a larger drive or a smaller image.",
            )
            return False
        if drive_bytes and img_bytes > drive_bytes:
            return bool(messagebox.askyesno(
                "Slightly different reported size",
                f"The image ({img_bytes / (1024**3):.2f} GB) is very slightly "
                f"larger than {label}'s reported size "
                f"({drive_bytes / (1024**3):.2f} GB) - this is normal and "
                "usually just rounding between how different tools report a "
                "drive's size, especially if this image came from this same "
                "drive. Continue?",
            ))
        return True

    def on_write_image_click(self):
        """One entry point for 'put an image on this drive' - flashing an .iso
        or .img, or restoring a copy saved with 'Save a copy'. Both are the
        same byte-for-byte whole-drive write (run_flash_image)."""
        if self._refuse_if_busy(True):
            return
        if self._refuse_if_protected(True, "writing an image onto it"):
            return
        device, drive_bytes, label = self._selected_drive_device_and_size()
        if not device:
            messagebox.showwarning(
                "No drive",
                "Please select a drive first" if not self.selected_drive else
                "Couldn't determine the physical disk for the selected drive.",
            )
            return

        src = filedialog.askopenfilename(
            title="Choose an image to write to the drive",
            filetypes=[("Disk images", "*.iso *.img *.xz *.gz *.zst"), ("ISO image", "*.iso"),
                       ("Disk image", "*.img"),
                       ("Compressed image", "*.xz *.gz *.zst *.zstd"),
                       ("All files", "*.*")],
        )
        if not src:
            return
        try:
            img_bytes = os.path.getsize(src)
        except OSError as exc:
            messagebox.showerror("Write image", f"Couldn't read {src}:\n{exc}")
            return
        compressed = src.lower().endswith(_FLASH_COMPRESSED_EXTS)
        # A compressed file's size says nothing about the unpacked image; the real
        # size check happens while it is unpacked, before the drive is touched.
        if not compressed and not self._check_image_fits(img_bytes, drive_bytes, label):
            return

        name = os.path.basename(src)
        is_iso = (os.path.splitext(src)[0] if compressed else src).lower().endswith(".iso")
        d = self.selected_drive or {}
        findings = self._systems_now(d)
        sys_txt = "\n".join(systems_warning_lines(findings))
        if any(f.get("system") for f in findings):
            sys_txt += "\n" + systems_erase_sentence(findings)
        sys_txt = (sys_txt + "\n\n") if sys_txt else ""
        is_yumi_drive = bool(d.get("prepared") or d.get("has_yumi"))
        erases = disk_erase_words(d, drive_mounted_roots(d)) + (
            " - its YUMI menu and every ISO already added too" if is_yumi_drive else "")

        already_confirmed = False
        if is_iso and is_yumi_drive:
            # The one mistake worth interrupting for: an ISO written to a YUMI
            # drive wipes the whole multiboot setup, where "Add ISO" would
            # have kept it.
            choice = self._choice_dialog(
                "Add this ISO instead?",
                sys_txt + f"{label} is a YUMI multiboot drive.\n\n"
                f"Writing {name} to it would erase {erases}.\n\n"
                "To keep the drive and add this ISO alongside the others, "
                "use Create instead.",
                [("Add ISO Instead", "accent"), ("Erase Drive and Write", "danger"),
                 ("Cancel", None)])
            if choice == 0:
                self.switch_tab("create")
                return
            if choice != 1:
                return
            already_confirmed = True

        if not already_confirmed:
            extra = ""
            if compressed:
                extra = ("\n\nThe image will be unpacked to a temporary file first, "
                         "so this needs free space on this computer equal to the "
                         "unpacked image.")
            if is_iso and drive_bytes and drive_bytes > img_bytes + (1024 ** 3):
                extra += ("\n\nThe rest of the drive will be left empty after writing - "
                          "that's normal for a single ISO.")
            confirm = self._choice_dialog(
                "Erase this drive and write the image?",
                sys_txt + f"Write {name} ({img_bytes / (1024**3):.2f} GB"
                f"{', compressed' if compressed else ''}) to:\n\n    {label}\n\n"
                f"This permanently erases {erases}. It can't be undone.{extra}",
                [("Cancel", None), ("Erase Drive and Write", "danger")])
            if confirm != 1:
                return
        if not self._confirm_systems_typed(d, findings, f"erase it and write {name}"):
            return

        expected_serial = ""
        if IS_WINDOWS and str(device).isdigit():
            confirmed, expected_serial = self._confirm_exact_drive_windows(
                int(device), drive_bytes / (1024**3) if drive_bytes else 0,
                f"write {name} onto this drive", silent_if_usb=True)
            if not confirmed:
                return

        self._start_job(run_flash_image, {
            "device": device, "imgPath": src, "totalBytes": img_bytes,
            "driveBytes": drive_bytes,
            "letters": (self.selected_drive or {}).get("letters", []),
            "removable": (self.selected_drive or {}).get("removable", True),
            "verify": self.verify_write_var.get(),
            "imageName": name,
            "freshSignature": bool(IS_WINDOWS and self.new_disk_id_var.get()),
            "expectedSerial": expected_serial,
            "fingerprint": self._fp_for_device(device),
        }, title="Writing image to drive…", on_done=self._refresh_drives_and_status,
           cancelable=IS_WINDOWS)

    def _pick_destination_drive(self, exclude: dict) -> Optional[dict]:
        """Modal picker for a second physical drive (the clone destination),
        listing every drive list_drives() can see except the one already
        selected as the clone source. Returns the chosen drive dict, or None
        if cancelled or nothing else is available."""
        exclude_key = (exclude.get("disk_num") if IS_WINDOWS else exclude.get("device")) or ""
        candidates = []
        for d in list_drives(all_drives=True):
            if d.get("error"):
                continue
            key = (d.get("disk_num") if IS_WINDOWS else d.get("device")) or ""
            if key and key == exclude_key:
                continue
            candidates.append(d)

        if not candidates:
            messagebox.showwarning(
                "Clone drive",
                "No other drives found to clone to. Connect a second drive and try again.",
            )
            return None

        dlg = Toplevel(self)
        dlg.title("Choose destination drive")
        dlg.configure(bg=C["bg"])
        dlg.resizable(False, False)
        dlg.grab_set()

        tk.Label(dlg, text="Copy onto which drive?\nEverything on the drive you pick will be "
                           "erased - the whole disk,\n" + ERASE_ALSO + ".",
                 bg=C["bg"], fg=C["text"], font=UF(10), justify="left").pack(padx=20, pady=(16, 8))

        list_frame = tk.Frame(dlg, bg=C["bg"])
        list_frame.pack(padx=20, pady=(0, 8), fill="both")
        lb = Listbox(list_frame, bg=C["entry_bg"], fg=C["text"],
                     selectbackground=C["accent"], font=UF(10),
                     width=60, height=min(8, len(candidates)),
                     relief="flat", bd=4, exportselection=False)
        lb.pack(side="left", fill="both", expand=True)
        sb = Scrollbar(list_frame, command=lb.yview)
        sb.pack(side="right", fill="y")
        lb.configure(yscrollcommand=sb.set)

        blocked = [_clone_dest_blocked_reason(d) for d in candidates]
        for i, d in enumerate(candidates):
            lb.insert("end", self._format_drive_label(d)
                      + ("   [protected - can't be overwritten]" if blocked[i] else ""))
            if blocked[i]:
                lb.itemconfig(i, fg=C["muted"])
        first_ok = next((i for i, b in enumerate(blocked) if not b), 0)
        lb.selection_set(first_ok)
        lb.see(first_ok)

        result = {"drive": None}

        def _ok(event=None):
            sel = lb.curselection()
            if not sel:
                return
            if blocked[sel[0]]:
                messagebox.showwarning("Protected drive", blocked[sel[0]], parent=dlg)
                return              # keep the picker open
            result["drive"] = candidates[sel[0]]
            dlg.destroy()

        def _cancel(event=None):
            dlg.destroy()

        btn_row = tk.Frame(dlg, bg=C["bg"])
        btn_row.pack(pady=(0, 16))
        tk.Button(btn_row, highlightthickness=0, text="Cancel", command=_cancel,
                  bg=C["panel2"], fg=C["muted"], relief="flat",
                  font=UF(10), padx=12, pady=4).pack(side="left", padx=6)
        tk.Button(btn_row, highlightthickness=0, text="Select", command=_ok,
                  bg=C["danger"], fg=C["bg"], relief="flat",
                  font=UF(10, "bold"), padx=12, pady=4).pack(side="left", padx=6)

        dlg.bind("<Return>", _ok)
        dlg.bind("<Escape>", _cancel)
        dlg.wait_window()
        return result["drive"]

    def on_clone_click(self):
        if self._refuse_if_busy(True):
            return
        src_device, src_bytes, src_label = self._selected_drive_device_and_size()
        if not src_device:
            messagebox.showwarning(
                "No drive",
                "Please select a source drive first" if not self.selected_drive else
                "Couldn't determine the physical disk for the selected drive.",
            )
            return

        dest_drive = self._pick_destination_drive(self.selected_drive)
        if not dest_drive:
            return

        if IS_WINDOWS:
            dst_device = dest_drive.get("disk_num", "")
            dst_bytes  = _windows_disk_total_bytes(dst_device) if dst_device else 0
        else:
            dst_device = dest_drive.get("device", "")
            dst_bytes  = _linux_disk_total_bytes(dst_device) if dst_device else 0
        dst_label = dest_drive.get("label") or dst_device or "the destination drive"

        if not dst_device:
            messagebox.showerror("Clone drive",
                                  "Couldn't determine the physical disk for that drive.")
            return

        if src_bytes and dst_bytes and dst_bytes < src_bytes:
            if not messagebox.askyesno(
                "Destination is smaller",
                f"{dst_label} ({dst_bytes / (1024**3):.1f} GB) is smaller than "
                f"{src_label} ({src_bytes / (1024**3):.1f} GB). The clone will be "
                "truncated at the end of the destination drive and may not boot "
                "or mount correctly.\n\nContinue anyway?",
                icon="warning",
            ):
                return

        size_txt = f"{src_bytes / (1024**3):.1f} GB" if src_bytes else "unknown size"
        findings = self._systems_now(dest_drive)
        sys_txt = "\n".join(systems_warning_lines(findings)).replace("This drive", dst_label, 1)
        if any(f.get("system") for f in findings):
            sys_txt += "\n" + systems_erase_sentence(findings)
        if not messagebox.askyesno(
            "Clone drive - this erases the destination",
            (sys_txt + "\n\n" if sys_txt else "") +
            f"Clone {src_label} ({size_txt})\nonto {dst_label}?\n\n"
            f"This permanently erases {disk_erase_words(dest_drive, drive_mounted_roots(dest_drive))}, "
            "and replaces it with the source drive's contents. This cannot be undone."
            "\n\nContinue?",
            icon="warning",
        ):
            return
        if not self._confirm_systems_typed(dest_drive, findings, f"copy {src_label} onto it"):
            return

        expected_serial = ""
        if IS_WINDOWS and str(dst_device).isdigit():
            confirmed, expected_serial = self._confirm_exact_drive_windows(
                int(dst_device), dst_bytes / (1024**3) if dst_bytes else 0,
                f"clone {src_label} onto this drive",
                data_loss_warning=(f"EVERYTHING ON DISK {dst_device} WILL BE PERMANENTLY "
                                   "ERASED, INCLUDING ANY OTHER VOLUMES OR PARTITIONS ON IT, "
                                   "AND OVERWRITTEN WITH THE SOURCE DRIVE'S CONTENTS. THIS "
                                   "CANNOT BE UNDONE."),
                silent_if_usb=True)
            if not confirmed:
                return

        self._start_job(run_clone_drive, {
            "srcDevice": src_device, "dstDevice": dst_device,
            "srcBytes": src_bytes, "dstBytes": dst_bytes,
            "dstLetters": dest_drive.get("letters", []),
            "dstRemovable": dest_drive.get("removable", True),
            "verify": self.verify_clone_var.get(),
            "expectedSerial": expected_serial,
            "dstFingerprint": self._fp_for_device(dst_device, dest_drive),
            "dstBlocked": _clone_dest_blocked_reason(dest_drive),
        }, title="Cloning drive…", on_done=self._refresh_drives_and_status,
           cancelable=IS_WINDOWS)

    def _build_lanshare_panel(self):
        f = self.panels["lanshare"]
        self._lan_server = None          # yumi_lan_share.LanShareServer instance, once started
        self._lan_catalog_rows = []      # (frame, entry_dict) pairs, rebuilt on refresh

        hdr = tk.Frame(f, bg=C["bg"])
        hdr.pack(fill="x", padx=10, pady=(12, 0))
        tk.Label(hdr, text="LAN Share", bg=C["bg"], fg=C["text"],
                 font=UF(12, "bold")).pack(side="left")
        self._lanshare_status_lbl = tk.Label(hdr, text="Not running", bg=C["bg"],
                                              fg=C["muted"], font=UF(9))
        self._lanshare_status_lbl.pack(side="right")
        divider(f).pack(fill="x", pady=(8, 0))

        # ── Scrollable body ─────────────────────────────────────────────────
        # Same Canvas+Scrollbar pattern as _build_backup_panel - only appears
        # if content overflows the window.
        scroll_outer = tk.Frame(f, bg=C["bg"])
        scroll_outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(scroll_outer, bg=C["bg"], highlightthickness=0)
        vbar = tk.Scrollbar(scroll_outer, command=canvas.yview)
        canvas.pack(side="left", fill="both", expand=True)
        canvas.configure(yscrollcommand=vbar.set)
        inner = tk.Frame(canvas, bg=C["bg"])
        inner_window = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _update_scroll(_e=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            bbox = canvas.bbox("all")
            content_h = (bbox[3] - bbox[1]) if bbox else 0
            if content_h > canvas.winfo_height():
                vbar.pack(side="right", fill="y")
            else:
                vbar.pack_forget()
                canvas.yview_moveto(0)
        inner.bind("<Configure>", _update_scroll)

        def _on_canvas_configure(e):
            canvas.itemconfig(inner_window, width=e.width)
            _update_scroll()
        canvas.bind("<Configure>", _on_canvas_configure)

        def _wheel(e):
            if e.num == 4: canvas.yview_scroll(-1, "units")
            elif e.num == 5: canvas.yview_scroll(1, "units")
            else: canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        canvas.bind("<Enter>", lambda _e: (canvas.bind_all("<MouseWheel>", _wheel),
                                            canvas.bind_all("<Button-4>", _wheel),
                                            canvas.bind_all("<Button-5>", _wheel)))
        canvas.bind("<Leave>", lambda _e: (canvas.unbind_all("<MouseWheel>"),
                                            canvas.unbind_all("<Button-4>"),
                                            canvas.unbind_all("<Button-5>")))

        note = (
            "Boots ISOs already on the selected drive inside a headless QEMU VM "
            "that other devices on your local network can view and control from "
            "a plain browser tab - no VNC client or software install needed on "
            "the other device. Scan the QR code below to open it on a phone. "
            "Uses the drive selected in the sidebar."
        )
        tk.Label(inner, text=note, bg=C["bg"], fg=C["muted"], font=UF(9),
                 wraplength=520, justify="left", anchor="w").pack(
            fill="x", padx=16, pady=(6, 8))

        # ── Start/stop box ───────────────────────────────────────────────────
        ctrl_box = tk.Frame(inner, bg=C["panel"], highlightthickness=1,
                             highlightbackground=C["border"])
        ctrl_box.pack(fill="x", padx=16, pady=(0, 8))
        tk.Label(ctrl_box, text="Server", bg=C["panel"], fg=C["text"],
                 font=UF(10, "bold")).pack(anchor="w", padx=12, pady=(6, 1))

        row = tk.Frame(ctrl_box, bg=C["panel"])
        row.pack(fill="x", padx=12, pady=(0, 6))
        self._lanshare_start_btn = styled_button(
            row, "Start LAN Share", self._on_lanshare_start_click, accent=True)
        self._lanshare_start_btn.pack(side="left")
        self._lanshare_stop_btn = styled_button(
            row, "Stop", self._on_lanshare_stop_click, danger=True, small=True)
        add_tooltip(self._lanshare_stop_btn,
                    "Stops the launcher page and closes any VMs currently "
                    "running for other devices on the network.")
        # hidden until a server is actually running - see _lanshare_go_live/_on_lanshare_stop_click

        url_row = tk.Frame(ctrl_box, bg=C["panel"])
        url_row.pack(fill="x", padx=12, pady=(0, 8))
        tk.Label(url_row, text="URL:", bg=C["panel"], fg=C["muted"],
                 font=UF(9)).pack(side="left")
        self._lanshare_url_lbl = tk.Label(
            url_row, text="—", bg=C["panel"], fg=C["accent"], font=MF(9),
            cursor="hand2")
        self._lanshare_url_lbl.pack(side="left", padx=(6, 0))
        self._lanshare_url_lbl.bind(
            "<Button-1>",
            lambda _e: getattr(self, "_lanshare_base_url", None)
            and _open_url(self._lanshare_base_url))
        add_tooltip(self._lanshare_url_lbl,
                    "Click to open, or visit this on another device on the "
                    "same network (phone, laptop, etc.) to see and launch "
                    "ISOs from this drive.")

        # ── Phone access: QR code for the same-network address ───────────────
        # Drawn with plain Tk (no Pillow) like the rest of this app's small
        # graphics.
        acc_box = tk.Frame(inner, bg=C["panel"], highlightthickness=1,
                            highlightbackground=C["border"])
        acc_box.pack(fill="x", padx=16, pady=(0, 8))
        tk.Label(acc_box, text="Phone access", bg=C["panel"], fg=C["text"],
                 font=UF(10, "bold")).pack(anchor="w", padx=12, pady=(6, 1))
        acc_body = tk.Frame(acc_box, bg=C["panel"])
        acc_body.pack(fill="x", padx=12, pady=(6, 10))
        self._lanshare_qr_canvas = tk.Canvas(
            acc_body, width=self._LANSHARE_QR_PX, height=self._LANSHARE_QR_PX,
            bg="#ffffff", highlightthickness=1, highlightbackground=C["border"])
        self._lanshare_qr_canvas.pack(side="left", anchor="n")
        acc_right = tk.Frame(acc_body, bg=C["panel"])
        acc_right.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self._lanshare_access_msg = tk.Label(
            acc_right, text="", bg=C["panel"], fg=C["muted"], font=UF(9),
            wraplength=300, justify="left", anchor="w")
        self._lanshare_access_msg.pack(fill="x")
        self._lanshare_access_link = tk.Label(
            acc_right, text="", bg=C["panel"], fg=C["accent"], font=MF(8),
            wraplength=300, justify="left", anchor="w", cursor="hand2")
        self._lanshare_access_link.pack(fill="x", pady=(6, 0))
        self._lanshare_access_link.bind(
            "<Button-1>", lambda _e: self._lanshare_current_link()
            and _open_url(self._lanshare_current_link()))

        # ── Catalog ──────────────────────────────────────────────────────────
        cat_hdr = tk.Frame(inner, bg=C["bg"])
        cat_hdr.pack(fill="x", padx=16, pady=(4, 2))
        tk.Label(cat_hdr, text="Available on this drive", bg=C["bg"],
                  fg=C["text"], font=UF(10, "bold")).pack(side="left")
        styled_button(cat_hdr, "↺ Refresh", self._refresh_lanshare_catalog,
                      small=True).pack(side="right")

        self._lanshare_list_frame = tk.Frame(inner, bg=C["bg"])
        self._lanshare_list_frame.pack(fill="both", expand=True, padx=16, pady=(2, 12))
        tk.Label(self._lanshare_list_frame,
                 text="Start LAN Share to see what's on the selected drive.",
                 bg=C["bg"], fg=C["muted"], font=UF(9)).pack(pady=20)

        self._lanshare_set_running(False)

    # ── State toggling ─────────────────────────────────────────────────────────

    _LANSHARE_QR_PX = 200
    _lan_mod = None     # yumi_lan_share module, set once LAN Share goes live

    def _lanshare_set_running(self, running: bool):
        self.after(0, self._lanshare_refresh_access)
        if running:
            self._lanshare_start_btn.pack_forget()
            self._lanshare_stop_btn.pack(side="left")
            self._lanshare_status_lbl.configure(text="Running", fg=C["success"])
        else:
            self._lanshare_stop_btn.pack_forget()
            self._lanshare_start_btn.pack(side="left")
            self._lanshare_status_lbl.configure(text="Not running", fg=C["muted"])
            self._lanshare_url_lbl.configure(text="—")

    # ── Handlers ─────────────────────────────────────────────────────────────

    def _on_lanshare_start_click(self):
        d = self.selected_drive
        if not d:
            messagebox.showwarning("No drive selected", "Select a drive first.")
            return
        drive_path = Path(d.get("path") or d.get("device", ""))

        if not load_settings().get("lan_share_enabled"):
            if not messagebox.askyesno(
                "Enable LAN Share",
                "This starts a local web server so other devices on your "
                "network can boot ISOs from this drive in their browser. "
                "If an ISO already has a persistence file or an installed "
                "VM disk, LAN Share reuses it automatically.\n\n"
                "It downloads noVNC (a small open-source browser VNC client) "
                "on first use, and only listens on your local network.\n\n"
                "Note: don't Test Boot or Install to VM the same ISO locally "
                "while it's also running over LAN Share - both would write "
                "to the same persistence/VM disk file at once and could "
                "corrupt it.\n\n"
                "Enable it now?"):
                return
            save_settings(lan_share_enabled=True)

        # QEMU check reuses the exact same flow Test Boot/Install to VM use.
        self._ensure_qemu_then(drive_path, lambda: self._lanshare_ensure_novnc(drive_path))

    def _lanshare_ensure_novnc(self, drive_path: Path):
        # Both build scripts deliberately --exclude-module=numpy (it's not a
        # real dependency - websockify's websocket.py only imports it inside
        # a bare try/except to speed up an optional HyBi code path; without
        # it websockify just falls back to a pure-Python implementation).
        # That fallback is harmless, but websockify still fires a UserWarning
        # on import when numpy's absent, and since this app never installs
        # numpy on purpose, that warning is permanent noise rather than a
        # signal of anything actually wrong - suppress it here, right before
        # the only place yumi_lan_share (and transitively websockify) gets
        # imported, rather than blanket-suppressing warnings app-wide.
        import warnings
        warnings.filterwarnings(
            "ignore", category=UserWarning,
            message=r".*numpy.*HyBi protocol will be slower.*",
        )
        import yumi_lan_share as lan
        base_dir = _portable_data_dir()
        if lan.novnc_present(base_dir):
            self._lanshare_go_live(lan, base_dir, drive_path)
            return

        # _start_job() calls fn(body, q) with a real queue.Queue and invokes
        # on_done() with NO arguments once a "done" message comes through (see
        # _poll_job) - so success/failure here is read back by re-checking
        # novnc_present() rather than via an rc argument that doesn't exist.
        job = lan.make_fetch_novnc_job(base_dir, download_to_file, DownloadError, DownloadCancelled)

        def _after_download():
            if lan.novnc_present(base_dir):
                self._lanshare_go_live(lan, base_dir, drive_path)
            # else: the job already logged why it failed in the progress panel

        self._start_job(
            job, {}, title="Setting up LAN Share (downloading noVNC)…",
            cancelable=True, on_done=_after_download,
        )

    def _lanshare_go_live(self, lan, base_dir: Path, drive_path: Path):
        _lan_vol = self._vol_id_for_path(drive_path)
        self._lan_server = lan.LanShareServer(
            drive=drive_path,
            drive_guard=lambda: check_volume(_lan_vol, drive_path),
            base_dir=base_dir,
            find_qemu_binary=_find_qemu_binary,
            cpu_ram_autodetect=_cpu_ram_autodetect,
            whpx_available=_whpx_available,
            kvm_usable=_kvm_usable,
            scan_installed_details=scan_installed_details,
            yumi_root=yumi_root,
            vm_disk_installed=_vm_disk_installed,
            extract_casper_kernel=_extract_casper_kernel,
            qemu_supports_io_uring=_qemu_supports_io_uring,
            is_linux=IS_LINUX,
            qemu_install_hint=_qemu_install_hint,
            popen=_popen,
            log=self._lanshare_log,
        )
        self._lan_mod = lan
        port = self._lan_server.start_http()
        url = f"http://{lan._lan_ip()}:{port}/"
        self._lanshare_base_url = url
        self._lanshare_url_lbl.configure(text=url)
        self._lanshare_set_running(True)
        self._refresh_lanshare_catalog()

    def _on_lanshare_stop_click(self):
        if self._lan_server:
            self._lan_server.stop()
            self._lan_server = None
        self._lanshare_set_running(False)
        for child in self._lanshare_list_frame.winfo_children():
            child.destroy()
        tk.Label(self._lanshare_list_frame,
                 text="Start LAN Share to see what's on the selected drive.",
                 bg=C["bg"], fg=C["muted"], font=UF(9)).pack(pady=20)

    # ── Phone access (QR) ──────────────────────────────────────────────────────

    def _lanshare_current_link(self) -> str:
        srv = self._lan_server
        return srv.lan_link() if srv else ""

    def _lanshare_draw_qr(self, text: str):
        cv = self._lanshare_qr_canvas
        px = self._LANSHARE_QR_PX
        cv.delete("all")
        matrix = self._lan_mod.qr_matrix(text) if (text and self._lan_mod) else None
        if not matrix:
            cv.create_text(px // 2, px // 2, fill="#888888", font=UF(9), justify="center",
                           text="—" if not text else "QR unavailable\n(use the link)")
            return
        n, quiet = len(matrix), 4
        cell = max(1, px // (n + 2 * quiet))
        off = (px - cell * n) // 2          # QR stays black-on-white in both themes so it scans
        for r, row in enumerate(matrix):
            for c, dark in enumerate(row):
                if dark:
                    x, y = off + c * cell, off + r * cell
                    cv.create_rectangle(x, y, x + cell, y + cell, fill="#000000", width=0)

    def _lanshare_refresh_access(self):
        if not hasattr(self, "_lanshare_access_msg"):
            return
        link = self._lanshare_current_link()
        if not self._lan_server:
            msg = "Start LAN Share to get a code to scan."
        else:
            msg = ("On the same Wi-Fi/network as this computer: scan to open the "
                   "launcher on a phone or tablet. If it can't connect, allow YUMI Py "
                   "through the firewall for private networks.")
        self._lanshare_access_msg.configure(text=msg)
        self._lanshare_access_link.configure(text=link)
        self._lanshare_draw_qr(link)

    def _lanshare_log(self, msg: str):
        # Route into the same always-visible progress log the rest of the app
        # uses, so LAN Share activity shows up in the familiar place.
        self.after(0, lambda: self._prog_append(msg, "log", None))

    def _refresh_lanshare_catalog(self):
        for child in self._lanshare_list_frame.winfo_children():
            child.destroy()

        if not self._lan_server:
            tk.Label(self._lanshare_list_frame,
                     text="Start LAN Share to see what's on the selected drive.",
                     bg=C["bg"], fg=C["muted"], font=UF(9)).pack(pady=20)
            return

        items = self._lan_server.catalog()
        if not items:
            tk.Label(self._lanshare_list_frame, text="Nothing installed on this drive yet.",
                     bg=C["bg"], fg=C["muted"], font=UF(9)).pack(pady=20)
            return

        for entry in items:
            row = tk.Frame(self._lanshare_list_frame, bg=C["panel"],
                            highlightthickness=1, highlightbackground=C["border"])
            row.pack(fill="x", pady=(0, 6))
            label = tk.Frame(row, bg=C["panel"])
            label.pack(side="left", fill="x", expand=True, padx=12, pady=8)
            tk.Label(label, text=entry["filename"], bg=C["panel"], fg=C["text"],
                     font=UF(9, "bold"), anchor="w").pack(fill="x")
            sub_row = tk.Frame(label, bg=C["panel"])
            sub_row.pack(fill="x")
            tk.Label(sub_row, text=entry["category"], bg=C["panel"], fg=C["muted"],
                     font=UF(8), anchor="w").pack(side="left")
            # Which boot mode Launch will actually use - see
            # LanShareServer.launch()'s three modes (vm_disk takes priority
            # over persist, which takes priority over a plain live boot).
            if entry["vm_disk"]:
                badge_text, badge_fg = "  ·  Installed VM (boots existing OS)", C["success"]
            elif entry["persist"]:
                badge_text, badge_fg = "  ·  Persistence enabled", C["accent"]
            else:
                badge_text, badge_fg = "", C["muted"]
            if badge_text:
                tk.Label(sub_row, text=badge_text, bg=C["panel"], fg=badge_fg,
                         font=UF(8)).pack(side="left")
            styled_button(row, "Launch on LAN",
                          lambda e=entry: self._on_lanshare_launch_click(e),
                          small=True).pack(side="right", padx=12)

    def _on_lanshare_launch_click(self, entry: dict):
        # Opens the launcher page itself, deep-linked to auto-launch this
        # entry - the page's own JS (see LAUNCHER_HTML in yumi_lan_share.py)
        # reads ?launch=<key> and calls /api/launch + shows the VNC viewer
        # on load. Keeps a single launch path (the page) instead of this
        # button triggering its own separate local launch()+messagebox.
        base_url = getattr(self, "_lanshare_base_url", None)
        if not base_url:
            messagebox.showerror("Not running", "Start LAN Share first.")
            return
        from urllib.parse import quote
        _open_url(f"{base_url}?launch={quote(entry['key'], safe='')}")

    def _build_about_panel(self):
        f = self.panels["about"]

        # ── Scrollable body ────────────────────────────────────────────────────
        # Canvas + Scrollbar, same on-demand pattern as the sidebar (see
        # _build_scrollable_sidebar) and the backup panel - the scrollbar only
        # appears if this panel's content actually overflows the window
        # (small screen, high UI Scale preset, etc).
        scroll_outer = tk.Frame(f, bg=C["bg"])
        scroll_outer.pack(fill="both", expand=True)

        canvas = tk.Canvas(scroll_outer, bg=C["bg"], highlightthickness=0)
        vbar = tk.Scrollbar(scroll_outer, command=canvas.yview)
        canvas.pack(side="left", fill="both", expand=True)
        canvas.configure(yscrollcommand=vbar.set)

        inner = tk.Frame(canvas, bg=C["bg"])
        inner_window = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _update_about_scroll(_e=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            bbox = canvas.bbox("all")
            content_h = (bbox[3] - bbox[1]) if bbox else 0
            avail_h = canvas.winfo_height()
            if content_h > avail_h:
                vbar.pack(side="right", fill="y")
            else:
                vbar.pack_forget()
                canvas.yview_moveto(0)
        inner.bind("<Configure>", _update_about_scroll)

        def _on_canvas_configure(e):
            # Keep the inner frame's width matched to the canvas viewport so
            # fill="x" children (the text labels) wrap/stretch correctly
            # instead of sizing to their own contents.
            canvas.itemconfig(inner_window, width=e.width)
            _update_about_scroll()
        canvas.bind("<Configure>", _on_canvas_configure)

        # Mouse wheel only while the pointer is actually over this panel, via
        # bind_all/unbind_all on Enter/Leave - a plain per-widget bind doesn't
        # reliably fire for wheel events over child widgets.
        def _wheel(e):
            if e.num == 4:
                canvas.yview_scroll(-1, "units")
            elif e.num == 5:
                canvas.yview_scroll(1, "units")
            else:
                canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        def _bind_wheel(_e=None):
            canvas.bind_all("<MouseWheel>", _wheel)
            canvas.bind_all("<Button-4>", _wheel)
            canvas.bind_all("<Button-5>", _wheel)
        def _unbind_wheel(_e=None):
            # Tk also sends <Leave> when the pointer moves from the canvas onto one of its
            # own child widgets (the rows); keep the wheel working while it's still inside.
            if _pointer_inside(canvas):
                return
            canvas.unbind_all("<MouseWheel>")
            canvas.unbind_all("<Button-4>")
            canvas.unbind_all("<Button-5>")
        canvas.bind("<Enter>", _bind_wheel)
        canvas.bind("<Leave>", _unbind_wheel)

        outer = tk.Frame(inner, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=40, pady=30)

        def lbl(text, bold=False, muted=False, size=10, pady=(0, 0)):
            tk.Label(outer, text=text, bg=C["bg"],
                     fg=C["muted"] if muted else C["text"],
                     font=UF(size, "bold" if bold else "normal"),
                     justify="left", anchor="w",
                     wraplength=520).pack(fill="x", pady=pady)

        lbl("YUMI - Your Universal Multiboot Installer", bold=True, size=13, pady=(0, 6))

        lbl("YUMI is a tool for creating multiboot USB drives. It provides popular "
            "Linux distribution info, including homepages and download links. "
            "The tool allows for persistent file creation for saving changes and "
            "restoring them on subsequent boots where applicable. ISOs are organised "
            "into categories on the drive.", muted=True, pady=(0, 10))

        lbl("This standalone Python GUI is a port of YUMI exFAT. "
            "Usage is simple:", muted=True, pady=(0, 4))

        for step in (
            "1.  Select a USB drive from the sidebar",
            "2.  Choose a distro from the list",
            "3.  Browse to the ISO on your computer\n      (optionally set a persistence file size)",
            '4.  Click "Add to USB Drive"',
        ):
            tk.Label(outer, text=step, bg=C["bg"], fg=C["text"],
                     font=UF(10), justify="left", anchor="w",
                     wraplength=520).pack(fill="x", pady=(0, 1))

        # Admin / root instructions - platform specific
        tk.Frame(outer, bg=C["border"], height=1).pack(fill="x", pady=(12, 10))

        lbl("Running as Administrator / root is required for:", bold=False, muted=True)

        if IS_WINDOWS:
            admin_steps = (
                "• Preparing (installing/updating) the YUMI bootloader on the drive",
                "• Installing distros and creating persistence files",
            )
            how = ("Right-click yumi_py.exe → Run as administrator, "
                   "or the app will prompt for UAC elevation automatically.")
        else:
            admin_steps = (
                "• Preparing (installing/updating) the YUMI bootloader on the drive",
                "• Mounting drives and creating persistence files",
            )
            how = (
                "The app will attempt to elevate automatically using sudo or pkexec.\n\n"
                "If prompted, enter your password in the terminal.\n\n"
                "To avoid repeated prompts, launch directly as root:\n"
                "    sudo ./yumi_py"
            )

        for step in admin_steps:
            tk.Label(outer, text=step, bg=C["bg"], fg=C["muted"],
                     font=UF(9), justify="left", anchor="w",
                     wraplength=520).pack(fill="x")

        tk.Label(outer, text=how, bg=C["bg"], fg=C["text"],
                 font=UF(9, "italic"), justify="left", anchor="w",
                 wraplength=520).pack(fill="x", pady=(4, 0))

        # Clickable source link
        tk.Frame(outer, bg=C["border"], height=1).pack(fill="x", pady=(12, 8))
        link_row = tk.Frame(outer, bg=C["bg"])
        link_row.pack(fill="x")
        tk.Label(link_row, text="Source: ", bg=C["bg"], fg=C["muted"],
                 font=UF(9)).pack(side="left")
        link = tk.Button(
            link_row, text="yumiusb.com/yumi_py/",
            bg=C["bg"], fg=C["accent"],
            activebackground=C["bg"], activeforeground=C["accent2"],
            relief="flat", bd=0, highlightthickness=0, cursor="hand2",
            font=UF(9, "underline"),
            command=lambda: _open_url("https://yumiusb.com/yumi_py/"),
        )
        link.pack(side="left")

        # Support / donate
        support_row = tk.Frame(outer, bg=C["bg"])
        support_row.pack(fill="x", pady=(4, 0))
        tk.Label(support_row, text="Enjoying YUMI? ", bg=C["bg"], fg=C["muted"],
                 font=UF(9)).pack(side="left")
        support_link = tk.Button(
            support_row, text="Support us",
            bg=C["bg"], fg=C["accent"],
            activebackground=C["bg"], activeforeground=C["accent2"],
            relief="flat", bd=0, highlightthickness=0, cursor="hand2",
            font=UF(9, "underline"),
            command=lambda: _open_url("https://yumiusb.com/donate/"),
        )
        support_link.pack(side="left")

        # Version / update check
        tk.Frame(outer, bg=C["border"], height=1).pack(fill="x", pady=(12, 8))
        ver_row = tk.Frame(outer, bg=C["bg"])
        ver_row.pack(fill="x")
        tk.Label(ver_row, text=f"Version {APP_VERSION}", bg=C["bg"], fg=C["muted"],
                 font=UF(9)).pack(side="left")
        self._update_check_btn = styled_button(
            ver_row, "Check for Updates",
            command=lambda: self.check_for_updates(manual=True),
            small=True,
        )
        self._update_check_btn.pack(side="left", padx=(10, 0))
        diag_btn = styled_button(ver_row, "Copy diagnostics", self._on_copy_diagnostics, small=True)
        diag_btn.pack(side="left", padx=(8, 0))
        add_tooltip(diag_btn, "Copy version, system and selected-drive details (and the last log) to the "
                              "clipboard for a bug report.")
        self._check_updates_var = BooleanVar(value=bool(_SETTINGS.get("check_updates_at_startup", True)))
        self._check_updates_var.trace_add(
            "write", lambda *_a: save_settings(check_updates_at_startup=bool(self._check_updates_var.get())))
        tk.Checkbutton(outer, text="Check for a new version when YUMI starts",
                       variable=self._check_updates_var, bg=C["bg"], fg=C["text"],
                       activebackground=C["bg"], activeforeground=C["text"],
                       selectcolor=C["panel"], font=UF(9), bd=0, highlightthickness=0,
                       anchor="w").pack(anchor="w", pady=(6, 0))

        # Theme
        tk.Frame(outer, bg=C["border"], height=1).pack(fill="x", pady=(12, 8))
        theme_row = tk.Frame(outer, bg=C["bg"])
        theme_row.pack(fill="x")
        tk.Label(theme_row, text="Theme:", bg=C["bg"], fg=C["muted"],
                 font=UF(9)).pack(side="left")
        other = "Light" if THEME == "dark" else "Dark"
        tk.Button(
            theme_row, text=f"Switch to {other}",
            bg=C["panel2"], fg=C["text"],
            activebackground=C["panel2"], activeforeground=C["accent"],
            relief="flat", bd=0, highlightthickness=0, cursor="hand2",
            font=UF(9), padx=8, pady=3,
            command=self._toggle_theme,
        ).pack(side="left", padx=(10, 0))
        tk.Label(theme_row, text="(restarts YUMI to apply)", bg=C["bg"], fg=C["muted"],
                 font=UF(9, "italic")).pack(side="left", padx=(8, 0))

        # Ventoy Boot Menu theme (what boots on the USB drive itself - not
        # the app's own dark/light UI theme above)
        tk.Frame(outer, bg=C["border"], height=1).pack(fill="x", pady=(12, 8))
        vtheme_row = tk.Frame(outer, bg=C["bg"])
        vtheme_row.pack(fill="x")
        tk.Label(vtheme_row, text="YUMI Boot Menu:", bg=C["bg"], fg=C["muted"],
                 font=UF(9)).pack(side="left")
        custom = get_custom_theme()
        status = "Custom theme saved" if custom else "Using default YUMI theme"
        self._vtheme_status_lbl = tk.Label(
            vtheme_row, text=status, bg=C["bg"], fg=C["text"], font=UF(9, "italic"),
        )
        self._vtheme_status_lbl.pack(side="left", padx=(10, 0))
        tk.Button(
            vtheme_row, text="Customize...",
            bg=C["panel2"], fg=C["text"],
            activebackground=C["panel2"], activeforeground=C["accent"],
            relief="flat", bd=0, highlightthickness=0, cursor="hand2",
            font=UF(9), padx=8, pady=3,
            command=self._open_custom_theme_dialog,
        ).pack(side="left", padx=(10, 0))
        tk.Label(vtheme_row, text="(applies to every drive you prepare from now on)",
                 bg=C["bg"], fg=C["muted"], font=UF(9, "italic")).pack(side="left", padx=(8, 0))

        # Licenses: the GPL text and the third-party notices (segno, websockify, ...)
        tk.Frame(outer, bg=C["border"], height=1).pack(fill="x", pady=(12, 8))
        lic_row = tk.Frame(outer, bg=C["bg"])
        lic_row.pack(fill="x")
        tk.Label(lic_row, text="Licenses:", bg=C["bg"], fg=C["muted"],
                 font=UF(9)).pack(side="left")
        for _label, _fname in (("YUMI license", "YUMI-Copying.txt"),
                               ("Third-party notices", "THIRD_PARTY_NOTICES.txt")):
            if (BASE_DIR / _fname).exists():
                tk.Button(
                    lic_row, text=_label, bg=C["panel2"], fg=C["text"],
                    activebackground=C["panel2"], activeforeground=C["accent"],
                    relief="flat", bd=0, highlightthickness=0, cursor="hand2",
                    font=UF(9), padx=8, pady=3,
                    command=lambda n=_fname: self._show_text_file(BASE_DIR / n, n),
                ).pack(side="left", padx=(10, 0))

    def _show_text_file(self, path, title):
        """Read-only viewer for a bundled text file (rendered in-app rather than
        handed to an external opener - same reasoning as the first-run
        disclaimer's license viewer: under sudo/pkexec the bundled file can
        be unreadable to an unprivileged opener)."""
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            messagebox.showerror(title, f"Could not read {title}:\n{e}")
            return
        win = tk.Toplevel(self)
        win.title(title)
        win.configure(bg=C["bg"])
        win.geometry(f"{scaled_window(680)}x{scaled_window(500)}")
        frame = tk.Frame(win, bg=C["bg"])
        frame.pack(fill="both", expand=True, padx=10, pady=10)
        sb = tk.Scrollbar(frame)
        sb.pack(side="right", fill="y")
        txt = tk.Text(frame, wrap="word", bg=C["panel2"], fg=C["text"], font=UF(9),
                      yscrollcommand=sb.set, relief="flat", bd=0, padx=10, pady=10)
        txt.insert("1.0", text)
        txt.configure(state="disabled")
        txt.pack(side="left", fill="both", expand=True)
        sb.configure(command=txt.yview)
        tk.Button(win, highlightthickness=0, text="Close", bg=C["panel2"], fg=C["text"],
                  activebackground=C["border"], activeforeground=C["text"], relief="flat",
                  bd=0, font=UF(10), padx=18, pady=6, command=win.destroy).pack(pady=(0, 10))
        win.transient(self)

    def _open_custom_theme_dialog(self):
        CustomThemeDialog(self, on_saved=self._refresh_vtheme_status)

    def _refresh_vtheme_status(self):
        custom = get_custom_theme()
        self._vtheme_status_lbl.configure(
            text="Custom theme saved" if custom else "Using default YUMI theme"
        )

    def _toggle_theme(self):
        new_theme = "light" if THEME == "dark" else "dark"
        if not messagebox.askyesno(
            "Switch theme",
            f"Switch to the {new_theme} theme?\n\n"
            "YUMI needs to restart to apply it - any unsaved progress in the "
            "current session will be lost.",
        ):
            return
        save_settings(theme=new_theme)
        _relaunch_app()

    # ── Theme switching ────────────────────────────────────────────────────────

    # ── Tab switching ──────────────────────────────────────────────────────────

    # Tab strip: what is offered depends on the selected drive.
    #   Always:               Create, Drive Tools, About
    #   Prepared drive only:  Add Multiple, Auto Download, Installed, LAN Share, and OS Image
    #                         (which also needs enough reserved space - _osimg_tab_refresh)
    # Until a drive is prepared there is nothing for those tabs to act on, and showing
    # them only led to a "Drive not prepared" message after the person had set things up.
    # Create stays the way in: Install there offers to prepare the drive and carry on.
    _TAB_ORDER = ("create", "addqueue", "autodl", "installed", "osimage", "backup", "lanshare", "about")
    _TABS_ALWAYS = frozenset({"create", "backup", "about"})

    def _tabs_wanted(self) -> Set[str]:
        d = self.selected_drive
        prepared = bool(d and "error" not in d and d.get("prepared"))
        want = set(self._TABS_ALWAYS)
        if prepared:
            want |= {"addqueue", "autodl", "installed", "lanshare"}
            if getattr(self, "_osimg_tab_ok", False):
                want.add("osimage")
        else:
            # Never take away a tab that holds work in progress for THIS drive: queued/running
            # downloads and copies tagged with the selected drive (work belonging to other
            # drives must not keep these tabs open here), or a LAN Share server's Stop button.
            _cur_key = self._autodl_drive_key(d)
            def _busy(queue_, states):
                return any(isinstance(it, dict) and it.get("state") in states
                           and it.get("drive_key") == _cur_key for it in (queue_ or []))
            if (_busy(getattr(self, "_autodl_queue", None), ("downloading", "queued_dl"))
                    or _busy(getattr(self, "_drop_queue", None), ("running", "queued"))):
                want |= {"addqueue", "autodl"}
            if getattr(self, "_lan_server", None):
                want.add("lanshare")
        return want

    def _refresh_tab_strip(self):
        """Lay out the nav buttons for the current drive. Cheap and idempotent: does nothing
        unless the set of visible tabs changed. If the open tab just went away (the drive
        became unprepared), fall back to Create."""
        if not getattr(self, "tab_btns", None):
            return
        want = self._tabs_wanted()
        if want == getattr(self, "_visible_tabs", None):
            return
        self._visible_tabs = want
        for t in self._TAB_ORDER:
            self.tab_btns[t].pack_forget()
        for t in self._TAB_ORDER:               # fixed order, so tabs reappear in their usual place
            if t in want:
                self.tab_btns[t].pack(side="left")
        if getattr(self, "panels", None) and self.current_tab not in want:
            self.switch_tab("create")

    def _apply_osimage_tab_visibility(self, visible: bool):
        """Record whether the selected drive can take an OS image (enough reserved space) and
        update the strip; the tab still needs a prepared drive to be shown."""
        self._osimg_tab_ok = bool(visible)
        self._refresh_tab_strip()

    def _osimg_tab_refresh(self, d: Optional[dict]):
        """Decide whether the OS Image tab is offered for the selected drive: only a YUMI drive
        prepared with at least OSIMG_MIN_RESERVED_BYTES (6 GB) of reserved space. The check reads
        the drive's partition layout, so it runs in a worker thread; the tab keeps its current
        state until the answer arrives (no flicker), and a stale answer for a drive that is no
        longer selected is dropped."""
        if not hasattr(self, "tab_btns"):
            return
        self._osimg_tab_token = getattr(self, "_osimg_tab_token", 0) + 1
        token = self._osimg_tab_token
        if not d or "error" in d:
            self._apply_osimage_tab_visibility(False)
            return
        if IS_WINDOWS and not d.get("has_ventoy"):
            self._apply_osimage_tab_visibility(False)       # not a YUMI drive - nothing to inspect
            return

        def worker():
            reserved = _osimg_reserved_bytes(d)

            def apply():
                if token != self._osimg_tab_token:
                    return
                self._apply_osimage_tab_visibility(reserved >= OSIMG_MIN_RESERVED_BYTES)
            try:
                self.after(0, apply)
            except Exception:
                ignored()
        threading.Thread(target=worker, daemon=True).start()

    def switch_tab(self, tab: str):
        if getattr(self, "_visible_tabs", None) is not None and tab not in self._visible_tabs:
            self._refresh_tab_strip()                   # the drive may have just changed
            if tab not in self._visible_tabs:
                tab = "create"                          # never show a panel whose tab is hidden
        self.current_tab = tab
        for t, btn in self.tab_btns.items():
            btn.configure(bg=C["panel2"] if t == tab else C["panel"],
                          fg=C["accent"] if t == tab else C["muted"])
        for t, panel in self.panels.items():
            if t == tab:
                panel.pack(fill="both", expand=True)
            else:
                panel.pack_forget()
        if tab == "installed":
            self.refresh_installed()
        elif tab == "osimage":
            try:
                self._boot_toggle_refresh()
                self._osimg_status_refresh()
            except Exception:
                ignored()

    # ── Drive handling ─────────────────────────────────────────────────────────

    @staticmethod
    def _format_drive_label(d: dict) -> str:
        """
        Build a combobox label that identifies the physical disk the way
        classic YUMI's installer did: drive letter(s) + "(Disk N)" on
        Windows, /dev/sdX (+ partition) on Linux. Falls back gracefully
        if disk_num / device info wasn't resolvable.
        """
        name = (d.get("label") or "?").strip()
        fs   = d.get("fs", "?") or "?"
        size = d.get("total_gb", 0) or 0

        if d.get("unformatted"):
            if IS_WINDOWS:
                disk_num = d.get("disk_num", d.get("phys_drive", "?"))
                if d.get("linux_filesystem"):
                    return f"Disk {disk_num}  (Linux filesystem, {size:.1f}GB)"
                return f"Disk {disk_num}  (No readable filesystem, {size:.1f}GB)"
            ident = d.get("partition") or d.get("device") or "?"
            return f"{ident}  (No readable filesystem, {size:.1f}GB)"

        if IS_WINDOWS:
            letters = d.get("letters") or [(d.get("device") or d.get("path", "")).rstrip("\\")]
            letter_str = " ".join(l for l in letters if l) or "?"
            disk_num = d.get("disk_num", "")
            ident = f"{letter_str} (Disk {disk_num})" if disk_num else letter_str
        else:
            dev  = d.get("device", "")            # e.g. /dev/sdb
            part = d.get("partition", "")          # e.g. /dev/sdb1
            ident = part or dev or "?"

        label = f"{ident}  {name}  ({fs}, {size:.1f}GB)"
        if not d.get("prepared") and not d.get("protected"):
            label += "  - not a YUMI drive"
        if d.get("protected") == "running":
            label += "  [running from - protected]"
        elif d.get("protected"):
            label += "  [protected]"
        return label

    @staticmethod
    def _drive_fingerprint(drives: List[dict]) -> tuple:
        """Cheap identity snapshot of the currently visible drive set - just
        enough to notice a drive was plugged in or removed, without redoing
        all the label/status formatting work refresh_drives() does. Compared
        between polls; a change triggers a real refresh_drives() call."""
        keys = []
        for d in drives:
            if d.get("error"):
                continue
            if IS_WINDOWS:
                keys.append(d.get("disk_num") or d.get("device") or d.get("path", ""))
            else:
                keys.append(d.get("device") or d.get("path", ""))
        return tuple(sorted(keys))

    def _start_refresh_spinner(self):
        """Animates the sidebar's ↺ refresh button while a background
        drive scan (refresh_drives()) is in flight - covers both a
        manual click and a poller-triggered refresh (_apply_drive_poll_fp
        below), since both go through refresh_drives(). Disables the
        button for the duration too, since clicking it again mid-scan
        would just bump _drive_scan_token and abandon the in-flight
        result anyway.

        refresh_btn is an IconSpinnerButton: its busy state is a
        fixed-size, anti-aliased breathing dot drawn in place of the
        icon (see _make_breath_frames), so - unlike the old ASCII
        "|/-\\" text-swap approach - the button never changes size and
        the combobox next to it never gets bumped.

        start()/stop() on the widget are already idempotent, matching
        the no-op-if-already-spinning behavior this used to hand-roll
        here (a poller-triggered refresh can land while a manual click's
        scan is still in flight, before the first result has come back)."""
        self.refresh_btn.start()

    def _stop_refresh_spinner(self):
        self.refresh_btn.stop()

    def _show_toast(self, message: str, kind: str = "info"):
        """Small, non-modal, auto-dismissing notification banner in the
        bottom-right corner of the main window - used by
        _apply_drive_poll_fp() below when a drive connect/disconnect is
        confirmed. overrideredirect + no grab_set: it never takes focus
        or blocks interaction with the main window, unlike messagebox.
        Click anywhere on it to dismiss early. Stacks upward if more than
        one is showing at once (e.g. several drives changed at once)."""
        color = {"success": C["success"], "warn": C["warn"]}.get(kind, C["accent"])

        toast = tk.Toplevel(self)
        toast.overrideredirect(True)
        try:
            toast.attributes("-topmost", True)
        except tk.TclError:
            pass
        toast.configure(bg=color)

        lbl = tk.Label(toast, text=message, bg=color, fg="#ffffff",
                        font=UF(9, "bold"), padx=14, pady=10,
                        wraplength=scaled(280), justify="left")
        lbl.pack()

        toast.update_idletasks()
        w, h = toast.winfo_reqwidth(), toast.winfo_reqheight()
        margin = scaled(16)
        stack_offset = sum(t.winfo_reqheight() + scaled(8) for t in self._active_toasts)
        x = self.winfo_x() + self.winfo_width() - w - margin
        y = self.winfo_y() + self.winfo_height() - h - margin - stack_offset
        toast.geometry(f"{w}x{h}+{x}+{y}")

        self._active_toasts.append(toast)

        def dismiss(_event=None):
            if toast in self._active_toasts:
                self._active_toasts.remove(toast)
            try:
                toast.destroy()
            except tk.TclError:
                pass

        toast.after(3500, dismiss)
        lbl.bind("<Button-1>", dismiss)
        toast.bind("<Button-1>", dismiss)

    def _poll_drive_changes(self):
        """Background poll for drives being plugged in or unplugged, so the
        sidebar list updates on its own instead of requiring the manual ↺
        button. Skipped while a job is running - a backup/restore/clone may
        be holding exclusive locks or an offline disk mid-operation, and
        there's no value in refreshing the list while that's in progress
        anyway (see _refresh_drives_and_status, which already does a
        deliberate refresh once the job finishes).

        Also skipped while _refresh_drives_and_status/_refresh_drives_poll
        is running its post-job settle retries (self._post_job_settling).
        That sequence passes match_device so it can reselect a drive that
        got reassigned a new letter (e.g. after Ventoy's fresh install) -
        without this guard, this independent timer fires on its own
        ~1.5s cadence (the same cadence _refresh_drives_poll uses for its
        retries) and can kick off its own untargeted refresh_drives() call
        in between. Both calls share self._drive_scan_token, and only the
        most-recently-*started* scan's result is ever applied - so an
        untargeted scan started after the targeted one wins the race
        regardless of which one is actually correct, discards the correct
        match, and falls back to reselecting whatever now happens to be
        first in the list.

        Skips starting a new scan if the previous one hasn't returned yet
        (see _drive_poll_scanning) - even the lightweight identity scan
        this uses (poll_drive_identities - see its docstring for why it's
        much cheaper than a full list_drives() call) still means a
        subprocess on Linux (lsblk), so without this guard a short
        interval could let scans pile up under load. The timer itself
        still fires on schedule either way; only the actual scan is
        skipped when one's already running.
        """
        if (self._job_queue is None and not self._drive_poll_scanning
                and not self._post_job_settling and not getattr(self, "_ejecting", False)):
            self._drive_poll_scanning = True

            def worker():
                try:
                    fp = poll_drive_identities(all_drives=True)
                except Exception:
                    fp = None
                self.after(0, self._apply_drive_poll_fp, fp)

            threading.Thread(target=worker, daemon=True).start()
        self.after(1500, self._poll_drive_changes)

    def _apply_drive_poll_fp(self, fp: Optional[tuple]):
        """Runs on the main thread with the result of a background
        _poll_drive_changes() scan. fp is None if that scan raised."""
        self._drive_poll_scanning = False
        if fp is None:
            return
        if self._drive_poll_fp is None:
            self._drive_poll_fp = fp  # first run - just establish baseline
        elif fp != self._drive_poll_fp and fp == self._drive_poll_pending_fp:
            # Same new state seen twice - confirmed, not just USB
            # enumeration settling mid-plug. fp is already just a tuple
            # of drive letters (Windows) or disk names (Linux) - see
            # poll_drive_identities()'s docstring - so a plain set diff
            # against the previous confirmed reading is enough to know
            # exactly what appeared/disappeared, with no need to wait
            # for the full refresh_drives() scan below to get labels.
            old, new = set(self._drive_poll_fp), set(fp)
            for ident in sorted(new - old):
                self._show_toast(f"USB drive connected: {_format_drive_fp_id(ident)}",
                                  kind="success")
            for ident in sorted(old - new):
                self._show_toast(f"USB drive removed: {_format_drive_fp_id(ident)}",
                                  kind="warn")
            self._drive_poll_fp = fp
            self.refresh_drives()
        self._drive_poll_pending_fp = fp

    def refresh_drives(self, on_done: Optional[Callable[[], None]] = None,
                       match_device: Optional[str] = None):
        """Rescan for connected drives without blocking the UI thread.

        list_drives() shells out to PowerShell/WMI on Windows (or lsblk on
        Linux), which can take anywhere from a few hundred ms to several
        seconds. Running that directly on the Tk mainloop thread would
        freeze the whole window - including unrelated controls like the
        "Show all drives" checkbox - for the entire duration. Instead the
        scan runs in a background thread and its result is applied on the
        main thread via self.after(), the same handoff pattern _poll_job()
        already uses for job output.

        If on_done is given, it's called on the main thread once the scan
        has been applied to the UI - use this instead of assuming
        refresh_drives() itself has finished by the time it returns, since
        it now returns immediately.

        match_device, if given, overrides the usual "reselect whatever was
        previously selected" behavior - use this when a job (e.g. Prepare
        Drive) reports it ended up acting on a different device than what
        was selected (Ventoy can reassign the drive letter on a fresh
        install), so the refresh reselects the drive that was actually
        prepared instead of falling back to the first one in the list.
        """
        self._start_refresh_spinner()
        self._drive_scan_token += 1
        token = self._drive_scan_token

        def worker(token=token):
            try:
                drives = list_drives(all_drives=True)
            except Exception as e:
                drives = [{"error": f"Drive scan failed - {type(e).__name__}: {e}"}]
            self._drive_scan_queue.put((token, drives, on_done, match_device))

        threading.Thread(target=worker, daemon=True).start()

    def _poll_drive_scan_queue(self):
        """Runs on the main thread every 100ms - drains _drive_scan_queue
        (filled by refresh_drives()'s background worker) and applies each
        result via _apply_drive_scan. See the comment above the queue's
        creation in __init__ for why results are handed off through a
        queue instead of the worker calling self.after() directly."""
        try:
            while True:
                token, drives, on_done, match_device = self._drive_scan_queue.get_nowait()
                self._apply_drive_scan(token, drives, on_done, match_device)
        except queue.Empty:
            pass
        self.after(100, self._poll_drive_scan_queue)

    def _apply_drive_scan(self, token: int, drives: List[dict],
                           on_done: Optional[Callable[[], None]] = None,
                           match_device: Optional[str] = None):
        """Runs on the main thread - applies a background list_drives()
        result to the UI. Ignored if a newer scan was started meanwhile
        (token mismatch) so a slow scan can never overwrite a more recent
        one that happened to finish first."""
        # Stopped unconditionally, before the token check below - this
        # runs for every scan result the queue delivers, including a
        # stale/superseded one, so the spinner can never get stuck running
        # past whenever the NEXT result (of any kind) arrives. See
        # _start_refresh_spinner()'s docstring.
        self._stop_refresh_spinner()
        if token != self._drive_scan_token:
            return
        self._drives_scanned = True      # the Create tab stops saying "Looking for USB drives"

        # Remember which device was selected so we can restore it after
        # refresh - unless the caller told us to look for a specific device
        # instead (match_device), which takes priority.
        prev_device = match_device or ""
        if not prev_device and self.selected_drive:
            prev_device = (self.selected_drive.get("device") or
                           self.selected_drive.get("partition") or
                           self.selected_drive.get("path", ""))

        self.drives = drives
        valid  = [d for d in self.drives if "error" not in d]
        labels = [self._format_drive_label(d) for d in valid]
        self.drive_combo["values"] = labels
        # Widen the popdown listbox to fit the longest label right now,
        # rather than trying to catch it right before the dropdown opens -
        # see _size_drive_combo_popdown's docstring for why.
        self._size_drive_combo_popdown()

        if not labels:
            scan_error = next((d.get("error") for d in self.drives if d.get("error")), None)
            self.drive_combo.set(scan_error or "No drives found")
            self.selected_drive = None
            self._update_drive_info(None)
            # A caller waiting on a specific target_device (e.g. Ventoy's
            # reassigned letter) needs to know we found nothing, not just
            # that the combo is empty - see match_found below.
            self._last_match_found = not match_device
            if on_done:
                on_done()
            return

        # Re-select the previously chosen drive by matching device path
        restore_idx  = 0
        match_found  = not match_device  # no explicit target => nothing to match
        if prev_device:
            for i, d in enumerate(valid):
                if (d.get("device") == prev_device or
                        d.get("partition") == prev_device or
                        d.get("path") == prev_device):
                    restore_idx = i
                    match_found = True
                    break
        elif not match_device:
            # Genuine first-launch case: nothing was previously selected
            # and no specific target is being waited for (that's the
            # match_device flow below, e.g. Ventoy reassigning a letter
            # mid-install - untouched here so its own fallback-to-0
            # retry signal keeps working). Three-tier default instead of
            # always landing on whatever enumerates first (often the
            # system's own boot drive):
            #   1. First drive already organized as YUMI.
            #   2. Failing that, first drive prepared under anything else
            #      (UUI-Python's own folder, or a bare Ventoy install with
            #      no organizing folder at all - org_root is None but
            #      prepared is still True, see drive_status()).
            #   3. Failing that, whatever's first on the list, prepared
            #      or not - the previous, only behavior.
            found = next((i for i, d in enumerate(valid)
                          if d.get("prepared") and d.get("org_root") == "YUMI"), None)
            if found is None:
                found = next((i for i, d in enumerate(valid) if d.get("prepared")), None)
            restore_idx = found if found is not None else 0

        # Tells the caller (_refresh_drives_poll) whether the target drive
        # was found or we fell back to index 0 because it hasn't appeared yet
        # (e.g. Ventoy moved it from H: to F:), so it keeps polling until it does.
        self._last_match_found = match_found

        self.drive_combo.current(restore_idx)
        self.on_drive_change()
        if on_done:
            on_done()

    def _refresh_drive_data(self, d: dict):
        """
        Mount the drive ONCE, gather both status fields and the installed-ISO
        list, then unmount. Storing the installed list on d["_installed"]
        means refresh_installed() can just render from it instead of doing
        its own separate mount - switching drives in quick succession used to
        chain multiple mount/unmount cycles on the same device, which on
        Linux (where mounting goes through udisksctl/automount) could race
        and momentarily show data left over from the previous drive.
        """
        root_path = d.get("path") or d.get("device", "")
        root = drive_root(root_path, readonly=True) if root_path else None
        if not root:
            d["_installed"] = None  # sentinel: drive not accessible
            return
        try:
            d.update(drive_status(root))
            used_gb, total_gb = _disk_usage(str(root))
            d["used_gb"]    = used_gb
            d["total_gb"]   = total_gb
            d["path"]       = str(root)
            d["_installed"] = scan_installed_details(root)
        finally:
            drive_root_cleanup(root)

    def _size_drive_combo_popdown(self, event=None):
        """Widen the drive Combobox's dropdown *list* to fit its longest
        entry, without touching the Combobox's own on-screen width (which
        stays fixed to fit the sidebar).

        ttk's internal ttk::combobox::PlacePopdown proc is what actually
        decides the popdown's on-screen size - and it sets the popdown
        toplevel's geometry to the combobox's own on-screen width via a
        literal `wm geometry` call, full stop. Configuring the internal
        listbox's -width (the previous approach here) does nothing useful:
        the toplevel is still clamped to the combobox's width regardless of
        what the listbox itself would prefer, so long drive labels stayed
        clipped no matter how wide the listbox was told to be.

        The one thing PlacePopdown *does* add on top of the combobox's own
        width is its -postoffset style option, so that's the lever this
        uses instead - widening just the popdown by however many pixels
        the longest entry needs beyond the combobox's own width, without
        changing the combobox's on-screen width at all.

        This relies on Tk 8.6.11+: earlier Tk had a core bug where
        PlacePopdown looked up -postoffset on the literal style name
        "TCombobox" rather than the combobox's own -style, which would
        have widened every combobox's popdown in the app instead of just
        this one (see the "Drive.TCombobox" dedicated-style comment where
        self.drive_combo is created). On Tk 8.6.11+, PlacePopdown looks up
        -postoffset on the combobox's actual style, so scoping it to
        "Drive.TCombobox" only affects this dropdown. On older Tk this
        quietly no-ops back to the combobox-matched default width.

        Called right after the drive list is (re)populated rather than
        bound to the click/keypress that opens the dropdown: opening a
        Combobox's popdown enters Tk's own internal (and not reliably
        pre-emptable) event handling for that click, so racing it with a
        same-event handler isn't dependable. Setting -postoffset ahead of
        time sidesteps that entirely - by the time anything actually opens
        the dropdown, PlacePopdown reads a -postoffset that's already
        correct.
        """
        combo = self.drive_combo
        values = combo.cget("values")
        if not values:
            return
        try:
            import tkinter.font as _tkfont
            font = _tkfont.Font(font=combo.cget("font"))
            longest_px = max(font.measure(v) for v in values)
            combo.update_idletasks()
            own_px = combo.winfo_width()
            if own_px <= 1:
                # Not realized/mapped yet - fall back to the configured
                # character width instead of a bogus 0/1px measurement.
                avg_char_px = font.measure("0") or 8
                own_px = int(combo.cget("width") or 0) * avg_char_px
            # +24px covers the popdown's internal padding and scrollbar so
            # the longest label doesn't still brush up against them.
            extra_px = max(0, (longest_px + 24) - own_px)
            style_name = combo.cget("style") or "TCombobox"
            combo.tk.call("ttk::style", "configure", style_name,
                          "-postoffset", f"0 0 {extra_px} 0")
        except tk.TclError:
            pass  # Popdown internals changed in this Tk build - fail quiet,
                  # worst case the dropdown just falls back to its default
                  # (combobox-matched) width like before this change.

    def on_drive_change(self, event=None):
        idx   = self.drive_combo.current()
        valid = [d for d in self.drives if "error" not in d]
        if 0 <= idx < len(valid):
            d = valid[idx]
            # Record the selection FIRST. _refresh_drive_data() below does
            # real I/O (mounting, stat-ing the device) and can fail in ways
            # not fully controlled (e.g. raw/unformatted disks raising
            # OS-level errors) - if that happens after self.selected_drive
            # is already set to d, at worst the drive's cached info is
            # stale; the app still knows the user selected d. Assigning it
            # only after a successful refresh would instead leave
            # self.selected_drive on the previous drive while the combobox
            # visually shows the new one - meaning Prepare Drive (and
            # anything else) could silently act on the wrong, stale-
            # selected drive.
            self.selected_drive = d
            # Re-read drive status from disk so the Prepare button is accurate
            # (after a fresh Ventoy install the ventoy folder may have just appeared)
            try:
                self._refresh_drive_data(d)
            except Exception:
                ignored()
        else:
            self.selected_drive = None
        self._update_drive_info(self.selected_drive)
        self._kick_system_scan(self.selected_drive)
        self.refresh_installed()
        # Auto Download queue rows are tagged with the drive they were
        # queued for; every drive change re-filters which rows are shown
        # (see _autodl_refresh_visibility) so switching drives never mixes
        # one drive's queue into another's - items for other drives just
        # keep running/waiting untouched underneath.
        self._autodl_refresh_visibility()
        self._drop_refresh_visibility()
        # Rescan for resumable .part files whenever a person actually picks
        # something from the dropdown (event is a real <<ComboboxSelected>>
        # Event object in that case) - always safe to re-run since each
        # .part file is only ever offered once (_autodl_seen_partials).
        #
        # refresh_drives() also calls this method on app startup and on
        # every periodic hotplug poll, with event=None. We still want the
        # very first time a given drive becomes selected - notably the
        # programmatic selection at startup - to trigger a scan (otherwise
        # a drive with a partial download sits there showing nothing in
        # Auto Download, and clicking Start reports "nothing queued", until
        # the person happens to reselect it via a real click). But we don't
        # want every silent background poll re-triggering a scan of a drive
        # that's already been checked, since that could surface a new row
        # while the person is looking at an unrelated tab. So: scan once
        # automatically per drive key (tracked in
        # _autodl_scanned_drive_keys), then only rescan that same drive
        # again on a deliberate reselect.
        current_key = self._autodl_drive_key(self.selected_drive)
        if event is not None:
            self._autodl_scan_for_resumable()
            if current_key:
                self._autodl_scanned_drive_keys.add(current_key)
        elif current_key and current_key not in self._autodl_scanned_drive_keys:
            self._autodl_scanned_drive_keys.add(current_key)
            self._autodl_scan_for_resumable()

    def _update_drive_info(self, d: Optional[dict]):
        try:
            self._refresh_status_chip(d)
            self._refresh_wipe_btn_state(d)
        except Exception:
            ignored()
        try:
            self._osimg_status_refresh(verify=False)       # cheap: just the APPND marker
        except Exception:
            ignored()
        try:
            self._update_drive_tools_banner(d)
        except Exception:
            ignored()
        try:
            self._update_prep_note(d)
        except Exception:
            ignored()
        try:
            self._osimg_tab_refresh(d)
        except Exception:
            ignored()
        try:
            self._refresh_tab_strip()
        except Exception:
            ignored()
        if d is None:
            for attr in ("label", "filesystem", "size", "status"):
                getattr(self, f"drive_{attr}_var").set("-")
            self.drive_bar.place(relwidth=0)
            self.drive_pct_var.set("0%")
            self._show_prep_widget("button")
            self.prep_chk.configure(text="Prepare Drive", fg=C["muted"])
            self.prep_hint.configure(text="")
            return

        self.drive_label_var.set(d.get("label", "-"))
        self.drive_filesystem_var.set(d.get("fs", "-"))
        total = d.get("total_gb", 0)
        used  = d.get("used_gb", 0)
        self.drive_size_var.set(f"{used:.1f} / {total:.1f} GB" if total else "-")

        if d.get("prepared"):
            # Ventoy is present - drive is usable. org_root reflects
            # whichever organizing folder was actually found (YUMI/,
            # UUI/ from Universal USB Installer, or none yet on a bare
            # Ventoy install, in which case YUMI/ will be created lazily
            # on first add).
            org = d.get("org_root")
            self.drive_status_var.set(f"Ready ({org})" if org and org != "YUMI" else "Ready")
        elif d.get("has_yumi"):
            self.drive_status_var.set(f"{d.get('org_root') or 'YUMI'} - needs prepare")
        elif d.get("unformatted"):
            if d.get("partition"):
                self.drive_status_var.set("No readable filesystem")
            else:
                self.drive_status_var.set("No readable filesystem - not partitioned")
        else:
            self.drive_status_var.set("Not prepared")

        pct = (used / total) if total else 0
        self.drive_bar.place(relwidth=min(pct, 1.0))
        self.drive_pct_var.set(f"{int(pct*100)}%")

        if d.get("prepared"):
            self.prep_chk.configure(text="Update", fg=C["text"])
            # Decides whether the Update button or just the installed
            # version is shown (reads the version on a worker thread).
            self._refresh_vtoy_version_ui(d)
            # (prep_hint is set by _apply_vtoy_version_ui above.)
        else:
            self._show_prep_widget("button")
            self.prep_chk.configure(text="Prepare Drive\u2026", fg=C["text"])
            self.prep_hint.configure(
                text=f"Only needed if you want to use this drive with YUMI. It erases "
                     f"everything on {drive_erase_scope(d)}. You'll choose the options and "
                     "confirm first.\n\n"
                     "Add Multiple, Auto Download, Installed, OS Image and LAN Share appear once it is prepared.")


    # ── Distro list ────────────────────────────────────────────────────────────

    def set_cat(self, cat_id: str):
        self.cat_filter.set(cat_id)
        for cid, btn in self._cat_btns.items():
            if cid == cat_id:
                btn.configure(bg=C["accent"], fg=C["bg"])
            else:
                btn.configure(bg=C["panel2"], fg=C["muted"])
        self.render_distro_list()

    def render_distro_list(self):
        query = self.search_var.get().lower().strip()
        if query == "search distros…":
            query = ""
        cat = self.cat_filter.get()
        self._distro_items = []
        for d in DISTROS:
            if cat != "all" and d.get("cat") != cat:
                continue
            if query and query not in d.get("name", "").lower():
                continue
            self._distro_items.append(d)
        self.distro_listbox.delete(0, END)
        for d in self._distro_items:
            icon         = CAT_ICONS.get(d.get("cat", ""), "•")
            # 💾 renders natively on Windows; on Linux use ⊙ (U+2299) which
            # is in every font and visually suggests a disk/persistence slot
            persist_flag = (" 💾" if IS_WINDOWS else " ⊙") if (d.get("persist") and d["persist"] != "NULL") else ""
            self.distro_listbox.insert(END, f"  {icon}  {d['name']}{persist_flag}")

    def on_distro_select(self, event=None):
        sel = self.distro_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx >= len(self._distro_items):
            return
        d = self._distro_items[idx]
        self.selected_distro = d
        # Clear progress panel on new selection
        self._clear_progress()
        cat_label    = CATEGORIES.get(d.get("cat", ""), {}).get("label", d.get("cat", ""))
        cat_id   = d.get("cat", "")
        cat_color = CAT_COLORS.get(cat_id, C["muted"])
        cat_icon  = CAT_ICONS.get(cat_id, "•")
        self.detail_swatch.configure(bg=cat_color)
        self.detail_cat_icon.configure(text=cat_icon, fg=cat_color)
        self.detail_name.configure(text=d["name"])
        self.detail_cat.configure(text=cat_label)
        self.detail_pattern.configure(text=d.get("pattern", ""))
        # Homepage link
        self._detail_hp_url = d.get("hp", "")
        self.detail_hp.configure(text="↗ Homepage" if self._detail_hp_url else "")
        # Separator dot
        both = bool(self._detail_hp_url) and bool(d.get("dl", ""))
        self.detail_link_sep.configure(text="  ·  " if both else "")
        # Download link
        self._detail_dl_url = d.get("dl", "")
        self.detail_dl.configure(text="↓ Download" if self._detail_dl_url else "")
        # Description
        self.detail_desc.configure(text=d.get("description", ""))
        # Show Browse section (1)
        self.iso_sec.pack(fill="x", padx=14, pady=(8, 0))
        self._refresh_create_hint()

        # Show Download ISO button only if we have a working resolver entry
        self._current_source_entry = ISO_SOURCES.get(d["name"])
        if iso_resolver is not None and iso_resolver.has_download(self._current_source_entry):
            self.download_iso_btn.pack(fill="x", pady=(6, 0))
        else:
            self.download_iso_btn.pack_forget()

        # Show/hide Persistence section (2) - always start unchecked
        persist_type = d.get("persist", "NULL")
        is_vhd_cat   = d.get("cat", "") == "Windows-On-VHD"
        # VHD distros use their own size slider - suppress persistence section
        supports_persist = bool(persist_type and persist_type != "NULL") and not is_vhd_cat
        self._persist_type = persist_type  # "live", "casper", "vtoycow", "NULL"
        if supports_persist:
            self.persist_sec.pack(fill="x", padx=14, pady=(4, 0))
        else:
            self.persist_sec.pack_forget()
        self.persist_var.set(False)
        self._update_persist_row()

        # Show/hide VHD size section
        if is_vhd_cat:
            self.vhd_sec.pack(fill="x", padx=14, pady=(4, 0))
            self._on_vhd_slider()
        else:
            self.vhd_sec.pack_forget()

        # Hide Add button until an ISO is selected
        self.install_sec.pack_forget()

    def on_open_homepage(self, event=None):
        url = self._detail_hp_url
        if url:
            _open_url(url)

    def on_open_download(self, event=None):
        url = self._detail_dl_url
        if url:
            _open_url(url)

    def on_distro_open_url(self, event=None):
        url = self._detail_dl_url or self._detail_hp_url
        if url:
            _open_url(url)

    # ── ISO browse ─────────────────────────────────────────────────────────────

    def _ci_glob(self, pattern: str) -> str:
        """Expands each letter in a glob pattern into a [lL] bracket
        class, e.g. "*.iso" -> "*.[iI][sS][oO]", so the file-picker's own
        filter matches a file regardless of case (ISOFILE.ISO, isofile.iso,
        IsoFile.Iso, ...).

        Windows-only no-op: NTFS/FAT filenames are already case-
        insensitive, so a plain "*.iso" filter already matches
        "FILE.ISO" there without any help - and worse, Windows' native
        file dialog doesn't support bracket-class globs at all, so
        passing one would make the filter match nothing instead of
        helping. Linux's Tk/GTK file chooser is the one that actually
        needs this - its filter is case-sensitive by default and does
        support bracket classes."""
        if IS_WINDOWS:
            return pattern
        return "".join(f"[{c.lower()}{c.upper()}]" if c.isalpha() else c for c in pattern)

    def browse_iso(self):
        # Build filetypes from selected distro's pattern if available
        if self.selected_distro and self.selected_distro.get("pattern"):
            raw = self.selected_distro["pattern"]
            patterns = " ".join(self._ci_glob(p.strip()) for p in raw.split(";") if p.strip())
            filetypes = [(f"{self.selected_distro['name']} files", patterns),
                         ("All files", "*.*")]
        else:
            patterns = " ".join(self._ci_glob(p) for p in ("*.iso", "*.img", "*.vhdx"))
            filetypes = [("ISO images", patterns), ("All files", "*.*")]
        path = filedialog.askopenfilename(
            title="Select ISO file",
            filetypes=filetypes,
        )
        if path:
            self.iso_path = path
            name = Path(path).name
            self.iso_label.configure(text=name, fg=C["text"])
            if not self.selected_distro:
                self._auto_match_distro(name)
            # Show Add to USB Drive button (3) now that an ISO is chosen
            self.install_sec.pack(fill="x", padx=14, pady=(8, 0))

    def on_download_iso_click(self):
        d = self.selected_drive
        if not d:
            messagebox.showwarning("No drive", "Select a USB drive first.")
            return
        distro = self.selected_distro
        if not distro:
            messagebox.showwarning("No distro", "Select a distro from the list.")
            return
        source_entry = getattr(self, "_current_source_entry", None) or ISO_SOURCES.get(distro["name"])
        if not iso_resolver or not iso_resolver.has_download(source_entry):
            messagebox.showwarning("No download available",
                                   f"No working download source is configured for "
                                   f"{distro['name']}. Use 'Browse for ISO…' instead.")
            return
        if not d.get("prepared"):
            messagebox.showwarning("Drive not prepared",
                                   "Prepare this drive with YUMI first (see the drive panel), "
                                   "then come back to download the ISO.")
            return

        category  = distro.get("cat", "Linux-ISOs")
        persistMb = (int(self.persist_live_var.get())
                     if getattr(self, "_persist_type", "casper") == "live"
                     else self.persist_mb_var.get()
                     ) if self.persist_var.get() else 0

        # Queue it on the shared download queue (the same one the Auto Download tab uses) instead
        # of running one blocking job, so more distros can be picked right away.
        key = self._autodl_drive_key(d)
        for it in self._autodl_queue:
            if (it.get("drive_key") == key and it["name"] == distro["name"]
                    and it["state"] in ("queued_dl", "downloading")):
                messagebox.showinfo("Already queued",
                                    f"{distro['name']} is already in the download queue for this drive.")
                return
        # Same check the Auto Download picker uses - catch it here, before a row is
        # queued and a mirror lookup is made, rather than failing in the worker.
        if distro["name"] in self._autodl_installed_distro_names():
            messagebox.showinfo("Already on the drive",
                                f"{distro['name']} is already installed on this drive.\n\n"
                                "Remove it first if you want to download it again.")
            return
        self._add_autodl_row(distro)
        item = self._autodl_queue[-1]
        if persistMb:
            item["persist_var"].set(True)
            item["persist_size_var"].set(str(persistMb))
        ahead = sum(1 for it in self._autodl_queue
                    if it is not item and it["state"] in ("queued_dl", "downloading"))
        self._autodl_log(item, "Added to the download queue" +
                         (f" ({ahead} ahead of it)." if ahead else " - starting."))
        self._autodl_kick()
        self._autodl_update_summary()
        # brief confirmation on the button itself; it stays usable so more can be queued
        try:
            self.download_iso_btn.configure(text="\u2713 Added to download queue")
            self.after(1800, lambda: self.download_iso_btn.configure(text="\u2b07 Download ISO\u2026"))
        except Exception:
            ignored()

    def _auto_match_distro(self, filename: str):
        # Same rules as the queue and drag and drop: catch-all "*.iso" patterns
        # don't count, so an ISO that isn't in the list leaves the selection alone
        # instead of jumping to "Windows 11 Installer ISO".
        d = match_distro_by_filename(filename)
        if d is None:
            return
        self.selected_distro = d
        for attempt in range(2):
            for i, item in enumerate(self._distro_items):
                if item is d:
                    self.distro_listbox.selection_clear(0, END)
                    self.distro_listbox.selection_set(i)
                    self.distro_listbox.see(i)
                    self.on_distro_select()
                    return
            if attempt == 0:
                self.set_cat("all")
                self.render_distro_list()

    # ── Add Multiple ISOs (queued) ──────────────────────────────────────────────
    # This tab intentionally has no OS-level drag-and-drop. Because YUMI
    # relaunches itself elevated at startup (see main()/_relaunch_as_admin()),
    # the window runs at a higher integrity level than Explorer, and Windows'
    # UIPI silently blocks drop messages from a normal-integrity Explorer
    # window onto an elevated one - real drag-and-drop simply doesn't arrive.
    # Rather than show a drop target that looks interactive but never fires,
    # this tab is browse-only: pick any number of files at once and they queue
    # up here, ready to be sent to the drive one at a time.
    def _build_addqueue_panel(self):
        f = self.panels["addqueue"]
        self._drop_queue: List[dict] = []
        self._drop_running = False          # an "Add All to Drive" run is in progress
        self._drop_drive_path = ""          # (unused: each item carries its own drive_path)

        hdr = tk.Frame(f, bg=C["bg"])
        hdr.pack(fill="x", padx=16, pady=(12, 0))
        tk.Label(hdr, text="Add Multiple ISO/IMG/VHD(x) Files", bg=C["bg"], fg=C["text"],
                 font=UF(12, "bold")).pack(side="left")
        styled_button(hdr, "Browse for files…", self._browse_multiple_isos,
                      small=True).pack(side="right")
        divider(f).pack(fill="x", pady=(8, 0))

        outer = tk.Frame(f, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=16, pady=8)

        # ── Browse zone ────────────────────────────────────────────────────────
        zone_note = ("Browse and select any/all ISO/IMG/VHD(x) files you'd like to add.\n"
                     "They'll appear below and run in a queue.")
        self.drop_zone = tk.Frame(outer, bg=C["panel"], highlightthickness=2,
                                  highlightbackground=C["border"], highlightcolor=C["accent"],
                                  cursor="hand2")
        self.drop_zone.pack(fill="x", pady=(0, 10))
        # Shows queued/active ISO downloads (from the Create or Auto Download tab); packed on demand.
        self._dl_strip = tk.Frame(outer, bg=C["panel"], highlightthickness=1,
                                  highlightbackground=C["border"])
        self._dl_strip_lbl = tk.Label(self._dl_strip, text="", bg=C["panel"], fg=C["text"],
                                      font=UF(9), anchor="w", justify="left", wraplength=400)
        self._dl_strip_lbl.pack(side="left", fill="x", expand=True, padx=10, pady=6)
        styled_button(self._dl_strip, "View queue", lambda: self.switch_tab("autodl"),
                      small=True).pack(side="right", padx=8, pady=4)
        # NOTE: the folder emoji (U+1F4C2) can't be passed as Label *text* on
        # Linux - stock Ubuntu/Debian system Tcl/Tk is built with
        # TCL_UTF_MAX=3 (BMP-only, up to U+FFFF) and raises
        # "character U+1f4c2 is above the range ... allowed by Tcl", which
        # crashes the whole app during UI construction. Render it as an
        # image instead (via the pre-extracted PNG glyph in
        # self._emoji_imgs) so it never goes through Tcl's string handling.
        folder_img = self._emoji_imgs.get("📂") if IS_LINUX else None
        if folder_img:
            self.drop_zone_lbl = tk.Label(
                self.drop_zone, image=folder_img, text=f"  {zone_note}",
                compound="left",
                bg=C["panel"], fg=C["muted"], font=UF(11), pady=28, justify="center",
            )
            self.drop_zone_lbl.image = folder_img  # keep a reference, avoid GC
            self._drop_zone_prefix = "  "
        else:
            # Windows keeps the emoji (its Tcl/Tk isn't BMP-limited); Linux
            # falls back to a plain BMP glyph if PNG extraction ever fails
            # (e.g. no color-emoji font installed to extract glyphs from).
            icon_char = "📂" if IS_WINDOWS else "⊞"
            self._drop_zone_prefix = f"{icon_char}  "
            self.drop_zone_lbl = tk.Label(
                self.drop_zone, text=f"{icon_char}  {zone_note}",
                bg=C["panel"], fg=C["muted"], font=UF(11), pady=28, justify="center",
            )
        self.drop_zone_lbl.pack(fill="x")
        for w in (self.drop_zone, self.drop_zone_lbl):
            w.bind("<Button-1>", lambda e: self._browse_multiple_isos())

        # ── Queue list ─────────────────────────────────────────────────────────
        list_area = tk.Frame(outer, bg=C["bg"])
        list_area.pack(fill="both", expand=True)

        self._drop_canvas = tk.Canvas(list_area, bg=C["bg"], highlightthickness=0)
        _attach_wheel_scroll(self._drop_canvas)
        drop_scroll = tk.Scrollbar(list_area, command=self._drop_canvas.yview)
        drop_scroll.pack(side="right", fill="y")
        self._drop_canvas.pack(side="left", fill="both", expand=True)
        self._drop_canvas.configure(yscrollcommand=drop_scroll.set)
        self.drop_rows_inner = tk.Frame(self._drop_canvas, bg=C["bg"])
        drop_window_id = self._drop_canvas.create_window(
            (0, 0), window=self.drop_rows_inner, anchor="nw")
        self.drop_rows_inner.bind(
            "<Configure>",
            lambda e: self._drop_canvas.configure(scrollregion=self._drop_canvas.bbox("all")),
        )
        # Canvas windows don't inherit the canvas's width on their own - the
        # inner frame otherwise just shrinks to fit its own content, leaving
        # rows sitting narrow with empty space beside them instead of
        # actually filling the container (see the matching fix in
        # uui_py.py's _build_addmulti_view). Re-stretch the window item to
        # match the canvas any time the canvas is resized.
        self._drop_canvas.bind(
            "<Configure>",
            lambda e: self._drop_canvas.itemconfig(drop_window_id, width=e.width))

        self.drop_empty_lbl = tk.Label(
            self.drop_rows_inner, text="No files queued yet.",
            bg=C["bg"], fg=C["muted"], font=UF(10),
        )
        self.drop_empty_lbl.pack(pady=20)

        # ── Bottom action bar ──────────────────────────────────────────────────
        bottom = tk.Frame(outer, bg=C["bg"])
        bottom.pack(fill="x", pady=(8, 0))
        self.drop_add_all_btn = styled_button(
            bottom, "Add All to Drive", self._process_drop_queue, accent=True,
        )
        self.drop_add_all_btn.pack(side="left")
        styled_button(bottom, "Clear Queue", self._clear_drop_queue,
                      small=True).pack(side="left", padx=(8, 0))

        # How many queued files are copied at once (remembered between launches).
        dconc = tk.Frame(bottom, bg=C["bg"])
        dconc.pack(side="right")
        dconc_lbl = tk.Label(dconc, text="Concurrent operations:", bg=C["bg"], fg=C["muted"],
                             font=UF(9))
        dconc_lbl.pack(side="left")
        self.drop_concurrency_var = tk.StringVar(
            value=self._saved_concurrency("drop_concurrency"))
        dconc_combo = ttk.Combobox(dconc, textvariable=self.drop_concurrency_var,
                                   values=["1", "2", "3", "4"], width=3, state="readonly")
        dconc_combo.pack(side="left", padx=(6, 0))
        dconc_combo.bind("<<ComboboxSelected>>", lambda e: self._on_drop_concurrency_changed())
        dconc_tip = ("How many queued files are copied to the drive at the same time. "
                     "Every file is written to this one USB drive, so on a slower drive "
                     "a high number can make each copy slower - try 1 if the progress "
                     "bars crawl. Changing it while the queue is running takes effect "
                     "right away.")
        add_tooltip(dconc_lbl, dconc_tip)
        add_tooltip(dconc_combo, dconc_tip)

    @staticmethod
    def _saved_concurrency(key: str) -> str:
        """Remembered 'how many at once' choice ("1".."4"), default "2"."""
        try:
            n = int(load_settings().get(key, 2))
        except (TypeError, ValueError):
            n = 2
        return str(n if n in (1, 2, 3, 4) else 2)

    def _drop_max_conc(self) -> int:
        try:
            n = int(self.drop_concurrency_var.get())
        except (ValueError, AttributeError):
            return 2
        return n if n in (1, 2, 3, 4) else 2

    def _on_drop_concurrency_changed(self):
        save_settings(drop_concurrency=self._drop_max_conc())
        self._drop_pump()               # raised mid-run -> start more right away

    def _autodl_drive_key(self, d: Optional[dict]) -> str:
        """Stable identity for a drive dict, so queued items can remember
        which physical drive they belong to even after self.drives gets
        rebuilt wholesale on every refresh (same fields refresh_drives()
        already uses to re-match a drive across a refresh)."""
        if not d:
            return ""
        return d.get("device") or d.get("partition") or d.get("path") or ""

    def _vol_id_for_path(self, path) -> Optional[dict]:
        """Scan-time volume identity of the listed drive at `path` (the
        selected drive first), or None."""
        want = str(path or "").rstrip("\\/").lower()
        cands = [self.selected_drive] + list(getattr(self, "drives", None) or [])
        for d in cands:
            if not isinstance(d, dict):
                continue
            for k in ("path", "device", "partition"):
                if want and str(d.get(k) or "").rstrip("\\/").lower() == want:
                    return d.get("vol_id")
        return None

    @staticmethod
    def _bind_item_to_drive(item: dict, d: Optional[dict]) -> None:
        """Pin a queued Add Multiple / Auto Download item to the volume behind its
        drive right now, so it can't be written to a different stick that later
        appears at the same letter / mount point. See volume_identity()."""
        item["volume_id"] = (d or {}).get("vol_id")

    def _autodl_find_ready_drive(self, key: str) -> Optional[dict]:
        """Look up the current drive dict matching a queued item's
        drive_key - fresh, not from self.selected_drive - so a download
        started while viewing drive A never gets silently redirected onto
        whatever drive happens to be selected by the time a slot opens up.
        Returns None (and the caller just leaves the item queued) if that
        drive isn't currently present or hasn't been prepared."""
        if not key:
            return None
        for d in self.drives:
            if self._autodl_drive_key(d) == key and d.get("prepared"):
                return d
        return None

    def _autodl_refresh_visibility(self):
        """Show only the queue rows that belong to the currently selected
        drive. Rows for other drives are just unpacked, not destroyed -
        their downloads/installs (if active) keep running on their worker
        threads untouched, and they reappear exactly as they were the next
        time that drive is reselected."""
        if not hasattr(self, "_autodl_queue"):
            return
        current_key = self._autodl_drive_key(self.selected_drive)
        for item in self._autodl_queue:
            if item.get("drive_key") == current_key:
                item["row"].pack(fill="x", pady=2, padx=2)
            else:
                item["row"].pack_forget()
        self._update_autodl_empty_hint()


    # Downloads run concurrently (network-bound, so parallelism helps) up to
    # "Concurrent downloads". Add Multiple copies use the same idea with their
    # own "Concurrent operations" setting (default 2; 1 = strictly one at a
    # time, which is the better choice on a slow drive - concurrent writes to
    # one USB drive do contend with each other).

    def _build_autodl_panel(self):
        f = self.panels["autodl"]
        self._autodl_queue: List[dict] = []
        self._autodl_active: Dict[int, tuple] = {}     # id(item) -> (thread, job_q)
        self._autodl_by_id: Dict[int, dict] = {}
        self._autodl_running = False
        self._autodl_pending_log: List[tuple] = []     # (text, type) waiting for the progress panel
        self._autodl_panel_busy = False                # the download summary currently owns the progress panel
        # .part files already offered for resume this session (added to the
        # queue, or seen and left alone because they didn't match a known
        # distro) - keeps _autodl_scan_for_resumable from re-adding
        # something the person deliberately removed just because they
        # reselected the same drive again.
        self._autodl_seen_partials: Set[str] = set()
        # Drive keys that have already had their initial .part scan done
        # this session - lets on_drive_change() auto-scan a drive the very
        # first time it becomes selected (including the programmatic
        # selection at app startup) without re-scanning on every later
        # silent poll of that same drive. See on_drive_change().
        self._autodl_scanned_drive_keys: Set[str] = set()

        hdr = tk.Frame(f, bg=C["bg"])
        hdr.pack(fill="x", padx=16, pady=(12, 0))
        tk.Label(hdr, text="Auto Download & Install", bg=C["bg"], fg=C["text"],
                 font=UF(12, "bold")).pack(side="left")
        styled_button(hdr, "Add Distros…", self._open_autodl_picker,
                      small=True).pack(side="right")
        divider(f).pack(fill="x", pady=(8, 0))

        outer = tk.Frame(f, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=16, pady=8)

        n_available = sum(1 for e in ISO_SOURCES.values()
                          if iso_resolver and iso_resolver.has_download(e))
        tk.Label(outer, text=(
            f"Pick distros with a working automatic source ({n_available} available). "
            "Each ISO streams straight onto the selected drive."
            "No local copy is kept. Partial downloads resume automatically if interrupted."
        ), bg=C["bg"], fg=C["muted"], font=UF(9), wraplength=520,
                justify="left").pack(fill="x", pady=(0, 8))

        list_area = tk.Frame(outer, bg=C["bg"])
        list_area.pack(fill="both", expand=True)
        self._autodl_canvas = tk.Canvas(list_area, bg=C["bg"], highlightthickness=0)
        _attach_wheel_scroll(self._autodl_canvas)
        scroll = tk.Scrollbar(list_area, command=self._autodl_canvas.yview)
        scroll.pack(side="right", fill="y")
        self._autodl_canvas.pack(side="left", fill="both", expand=True)
        self._autodl_canvas.configure(yscrollcommand=scroll.set)
        self.autodl_rows_inner = tk.Frame(self._autodl_canvas, bg=C["bg"])
        autodl_window_id = self._autodl_canvas.create_window(
            (0, 0), window=self.autodl_rows_inner, anchor="nw")
        self.autodl_rows_inner.bind(
            "<Configure>",
            lambda e: self._autodl_canvas.configure(scrollregion=self._autodl_canvas.bbox("all")),
        )
        # Canvas windows don't inherit the canvas's width on their own - see
        # the matching fix on the addqueue panel's drop canvas above. Without
        # this, autodl_rows_inner just shrinks to fit its own content, so
        # rows sit narrower than the panel instead of stretching to fill it -
        # which forces the name/status labels to wrap and grow each row
        # taller than it needs to be.
        self._autodl_canvas.bind(
            "<Configure>",
            lambda e: self._autodl_canvas.itemconfig(autodl_window_id, width=e.width))
        self.autodl_empty_lbl = tk.Label(
            self.autodl_rows_inner, text="No distros queued yet. Click 'Add Distros…' to pick some.",
            bg=C["bg"], fg=C["muted"], font=UF(10),
        )
        self.autodl_empty_lbl.pack(pady=20)

        bottom = tk.Frame(outer, bg=C["bg"])
        bottom.pack(fill="x", pady=(8, 0))
        self.autodl_start_btn = styled_button(bottom, "Start", self._autodl_start, accent=True)
        self.autodl_start_btn.pack(side="left")
        add_tooltip(self.autodl_start_btn,
                    "Begin downloading every distro queued for the selected "
                    "drive. Also resumes anything that failed or was "
                    "cancelled earlier. Other drives' queues are untouched.")
        autodl_clear_btn = styled_button(bottom, "Clear Queue", self._autodl_clear, small=True)
        autodl_clear_btn.pack(side="left", padx=(8, 0))
        add_tooltip(autodl_clear_btn,
                    "Remove everything queued for the selected drive only, "
                    "including cancelling any of its downloads in progress. "
                    "Other drives' queues keep running. Partially-downloaded "
                    "files are left on the drive and will resume if you add "
                    "the same distro again.")

        conc = tk.Frame(bottom, bg=C["bg"])
        conc.pack(side="right")
        conc_lbl = tk.Label(conc, text="Concurrent downloads:", bg=C["bg"], fg=C["muted"],
                font=UF(9))
        conc_lbl.pack(side="left")
        self.autodl_concurrency_var = tk.StringVar(
            value=self._saved_concurrency("autodl_concurrency"))
        conc_combo = ttk.Combobox(conc, textvariable=self.autodl_concurrency_var,
                    values=["1", "2", "3", "4"], width=3,
                    state="readonly")
        conc_combo.pack(side="left", padx=(6, 0))
        conc_combo.bind("<<ComboboxSelected>>", lambda e: save_settings(
            autodl_concurrency=int(self.autodl_concurrency_var.get())))
        conc_tip = ("How many ISOs to download at the same time. Higher is "
                    "faster on a good connection, but since every download "
                    "writes straight to this one USB drive, too many at "
                    "once can actually slow things down on slower drives - "
                    "try 1 if downloads seem to crawl.")
        add_tooltip(conc_lbl, conc_tip)
        add_tooltip(conc_combo, conc_tip)

    def _autodl_installed_distro_names(self) -> Set[str]:
        """Names of distros that already have an ISO on the selected drive
        (from Installed.txt plus a live scan of the YUMI folder), so the
        picker doesn't offer to re-download something that's already there.
        Matches each installed filename back to a distro via the same
        pattern-glob logic used elsewhere (match_distro_by_filename), since
        the resolved download filename can vary by version/mirror."""
        d = self.selected_drive
        if not d:
            return set()
        drive = drive_root(d.get("path", d.get("device", "")))
        if not drive:
            return set()
        names: Set[str] = set()
        for entry in scan_installed(drive):
            iso_name = entry.replace("/", "\\").rsplit("\\", 1)[-1]
            match = match_distro_by_filename(iso_name)
            if match:
                names.add(match["name"])
        return names

    def _autodl_scan_for_resumable(self):
        """Look for .part files left on the selected drive from a previous
        session - the app (or the whole machine) got closed mid-download -
        and re-add the matching distros to the queue so they resume instead
        of just sitting there as dead weight until someone remembers to
        re-add them by hand from the picker. download_to_file already
        resumes from wherever a .part file leaves off; this just makes sure
        that actually gets triggered again automatically.

        Runs once per drive selection, and each .part file is only ever
        offered once per app session (tracked in _autodl_seen_partials) -
        otherwise reselecting the same drive later would keep re-adding
        something the person deliberately removed from the queue.
        """
        d = self.selected_drive
        if not d:
            return
        drive = drive_root(d.get("path", d.get("device", "")))
        if not drive:
            return
        root = yumi_root(drive)
        if not root.is_dir():
            return

        current_key = self._autodl_drive_key(d)
        already_queued = {it["name"] for it in self._autodl_queue
                          if it.get("drive_key") == current_key}
        try:
            part_files = sorted(root.rglob("*.part"))
        except OSError:
            return

        for part_path in part_files:
            key = str(part_path)
            if key in self._autodl_seen_partials:
                continue
            self._autodl_seen_partials.add(key)

            iso_name = part_path.name[:-len(".part")]
            match = match_distro_by_filename(iso_name)
            if not match or match["name"] in already_queued:
                continue
            source_entry = ISO_SOURCES.get(match["name"])
            if not (iso_resolver and iso_resolver.has_download(source_entry)):
                continue  # no (or no longer any) automatic source configured for this one

            try:
                have_mb = part_path.stat().st_size // (1024 * 1024)
            except OSError:
                have_mb = 0
            note = (f"Resuming from a previous session ({have_mb} MB already downloaded)"
                    if have_mb else "Resuming from a previous session")
            self._add_autodl_row(match, resume_note=note)
            already_queued.add(match["name"])

    def _open_autodl_picker(self):
        win = tk.Toplevel(self)
        win.title("Add Distros")
        win.configure(bg=C["bg"])
        win.geometry(f"{scaled_window(420)}x{scaled_window(560)}")
        win.transient(self)

        search_var = tk.StringVar()
        search = tk.Entry(win, textvariable=search_var, bg=C["panel"], fg=C["text"],
                          insertbackground=C["text"], relief="flat")
        search.pack(fill="x", padx=10, pady=10, ipady=4)
        search.focus_set()

        list_frame = tk.Frame(win, bg=C["bg"])
        list_frame.pack(fill="both", expand=True, padx=(10, 0))
        canvas = tk.Canvas(list_frame, bg=C["bg"], highlightthickness=0)
        _attach_wheel_scroll(canvas)
        vs = tk.Scrollbar(list_frame, command=canvas.yview)
        vs.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        canvas.configure(yscrollcommand=vs.set)
        inner = tk.Frame(canvas, bg=C["bg"])
        canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        current_key = self._autodl_drive_key(self.selected_drive)
        already_queued = {it["name"] for it in self._autodl_queue
                          if it.get("drive_key") == current_key}
        already_installed = self._autodl_installed_distro_names()
        downloadable = [d for d in DISTROS
                        if iso_resolver and iso_resolver.has_download(ISO_SOURCES.get(d["name"]))
                        and d["name"] not in already_queued
                        and d["name"] not in already_installed]
        check_vars: Dict[str, tk.BooleanVar] = {}
        row_widgets: List[tk.Widget] = []

        def rebuild(filter_text: str = ""):
            for w in row_widgets:
                w.destroy()
            row_widgets.clear()
            ft = filter_text.lower().strip()
            for d in downloadable:
                if ft and ft not in d["name"].lower():
                    continue
                var = check_vars.setdefault(d["name"], tk.BooleanVar(value=False))
                row = tk.Checkbutton(inner, text=d["name"], variable=var,
                                     bg=C["bg"], fg=C["text"], activebackground=C["bg"],
                                     activeforeground=C["text"],
                                     selectcolor=C["panel"], font=UF(9), bd=0,
                                     highlightthickness=0, anchor="w")
                row.pack(fill="x", padx=4, pady=1)
                row_widgets.append(row)

        rebuild()
        search_var.trace_add("write", lambda *_: rebuild(search_var.get()))

        def add_selected():
            chosen = [d for d in downloadable if check_vars.get(d["name"], tk.BooleanVar()).get()]
            for d in chosen:
                self._add_autodl_row(d)
                self._autodl_log(self._autodl_queue[-1], "Queued - press Start to begin downloading.")
            win.destroy()
            self._autodl_update_summary()

        pick_bottom = tk.Frame(win, bg=C["bg"])
        pick_bottom.pack(fill="x", padx=10, pady=10)
        styled_button(pick_bottom, "Add Selected", add_selected, accent=True).pack(side="left")
        styled_button(pick_bottom, "Cancel", win.destroy, small=True).pack(side="left", padx=(8, 0))

    def _add_autodl_row(self, distro: dict, resume_note: Optional[str] = None):
        category     = distro.get("cat", "Linux-ISOs")
        persist_type = distro.get("persist", "NULL")
        is_vhd       = category == "Windows-On-VHD"
        supports_persist = bool(persist_type and persist_type != "NULL") and not is_vhd

        item = {
            "name": distro["name"], "distro": distro, "category": category,
            "persist_type": persist_type,
            "persist_var": tk.BooleanVar(value=False),
            "persist_size_var": tk.StringVar(
                value="16384" if persist_type == "live" else "4096"),
            "source_entry": ISO_SOURCES.get(distro["name"]),
            "state": "queued_dl",
            # Which physical drive this item belongs to - captured now so
            # it stays put even if a different drive gets selected later
            # (see _autodl_refresh_visibility and _autodl_find_ready_drive).
            "drive_key": self._autodl_drive_key(self.selected_drive),
            "volume_id": (self.selected_drive or {}).get("vol_id"),
        }

        row = tk.Frame(self.autodl_rows_inner, bg=C["panel"], pady=6,
                       highlightthickness=1, highlightbackground=C["border"])
        row.pack(fill="x", pady=2, padx=2)
        top = tk.Frame(row, bg=C["panel"])
        top.pack(fill="x", padx=8)
        icon = CAT_ICONS.get(category, "•")
        tk.Label(top, text=f"{icon}  {distro['name']}", bg=C["panel"], fg=C["text"],
                 font=UF(9, "bold"), anchor="w").pack(side="left", fill="x", expand=True)
        remove_btn = styled_button(top, "✕", command=lambda: self._remove_autodl_row(item),
                                   small=True, danger=True)
        remove_btn.pack(side="right")
        item["remove_btn"] = remove_btn
        add_tooltip(remove_btn, "Remove this distro from the queue")
        # Only shown once this item lands in "error" state - retries just
        # this one distro without touching anything else in the queue.
        retry_btn = styled_button(top, "↻", command=lambda: self._retry_autodl_row(item),
                                  small=True)
        item["retry_btn"] = retry_btn
        add_tooltip(retry_btn, "Retry just this download")

        cat_label = CATEGORIES.get(category, {}).get("label", category)
        cat_row = tk.Frame(row, bg=C["panel"])
        cat_row.pack(fill="x", padx=8)
        tk.Label(cat_row, text=cat_label, bg=C["panel"], fg=C["muted"],
                font=UF(9), anchor="w").pack(side="left", fill="x", expand=True)

        if supports_persist:
            # Packed into the same row as the category label (right-aligned)
            # rather than its own line below, mirroring the addqueue panel's
            # _add_drop_row - trims a line of height off every row that
            # supports persistence.
            opts = tk.Frame(cat_row, bg=C["panel"])
            opts.pack(side="right")
            persist_chk = tk.Checkbutton(opts, text="Persistence", variable=item["persist_var"],
                          bg=C["panel"], fg=C["text"], activebackground=C["panel"],
                          activeforeground=C["text"],
                          selectcolor=C["panel"], font=UF(9), bd=0,
                          highlightthickness=0)
            persist_chk.pack(side="left")
            add_tooltip(persist_chk,
                        "Set aside space on the drive to save files and "
                        "settings between boots, instead of resetting every "
                        "time like a normal live USB.")
            size_opts = (("8192", "8 GB"), ("16384", "16 GB"), ("32768", "32 GB")) \
                if persist_type == "live" \
                else (("1024", "1 GB"), ("2048", "2 GB"), ("4096", "4 GB"),
                      ("8192", "8 GB"), ("16384", "16 GB"), ("32768", "32 GB"))
            size_menu = ttk.Combobox(opts, textvariable=item["persist_size_var"],
                                     values=[v for v, _ in size_opts],
                                     width=7, state="readonly")
            size_menu.pack(side="left", padx=(6, 0))
            tk.Label(opts, text="MB", bg=C["panel"], fg=C["muted"],
                    font=UF(9)).pack(side="left", padx=(3, 0))

        bar_bg = tk.Frame(row, bg=C["panel2"], height=4)
        bar_bg.pack(fill="x", padx=8, pady=(5, 0))
        bar_bg.pack_propagate(False)
        bar_fg = tk.Frame(bar_bg, bg=C["accent"], height=4)
        bar_fg.place(x=0, y=0, relheight=1, relwidth=0)
        status_lbl = tk.Label(row, text=(resume_note or "Queued for download"),
                              bg=C["panel"], fg=C["muted"], font=UF(9))
        status_lbl.pack(anchor="w", padx=8, pady=(2, 0))

        item.update({"row": row, "bar_fg": bar_fg, "status_lbl": status_lbl})
        self._autodl_queue.append(item)
        self._update_autodl_empty_hint()

    def _autodl_partials_for(self, items) -> List[Tuple[dict, Path]]:
        """(item, .part path) pairs for partial downloads on each item's drive.

        Uses the same filename -> distro matching as _autodl_scan_for_resumable,
        so "has a partial" here means exactly "this would be re-queued next
        launch". Only files that match one of the given items are returned -
        never a blanket *.part sweep. A drive that isn't currently present
        just yields nothing (there's nothing to find or delete)."""
        found: List[Tuple[dict, Path]] = []
        roots: Dict[str, Optional[Path]] = {}
        for item in items:
            key = item.get("drive_key")
            if key not in roots:
                d = self._autodl_find_ready_drive(key)
                drive = drive_root(d.get("path", d.get("device", ""))) if d else None
                roots[key] = yumi_root(drive) if drive else None
            root = roots[key]
            if not root or not root.is_dir():
                continue
            if check_volume(item.get("volume_id"), root.parent if root.name in ORG_ROOT_NAMES
                            else root):
                continue    # a different stick is at that letter now - not its partials
            try:
                candidates = list(root.rglob("*.part"))
            except OSError:
                continue
            for part_path in candidates:
                match = match_distro_by_filename(part_path.name[:-len(".part")])
                if match and match["name"] == item["name"]:
                    found.append((item, part_path))
        return found

    @staticmethod
    def _fmt_partial_size(paths) -> str:
        total = 0
        for p in paths:
            try:
                total += p.stat().st_size
            except OSError:
                ignored()
        if total >= 1024 ** 3:
            return f"{total / 1024 ** 3:.1f} GB"
        return f"{max(1, total // (1024 * 1024))} MB"

    def _autodl_delete_partials(self, partials: List[Path], threads=(), tries: int = 0):
        """Delete .part files, first waiting (without blocking the UI) for any
        cancelled download workers to finish - on Windows a file still open
        by the worker can't be deleted."""
        if tries < 50 and any(t.is_alive() for t in threads):
            self.after(200, lambda: self._autodl_delete_partials(partials, threads, tries + 1))
            return
        deleted, failed = 0, []
        for p in partials:
            try:
                p.unlink()
                deleted += 1
            except FileNotFoundError:
                pass
            except OSError as e:
                failed.append((p, e))
        if deleted:
            self._autodl_log(None, f"Deleted {deleted} partial download file(s).", "success")
        for p, e in failed:
            self._autodl_log(None, f"Couldn't delete {p.name} ({e}). Close anything using it "
                                   "and delete it by hand, or it will be offered for resume "
                                   "next time YUMI starts.", "warn")
        self._autodl_update_summary()

    def _remove_autodl_row(self, item: dict):
        if item["state"] not in ("queued_dl", "done", "error"):
            return  # don't yank something actively downloading/installing
        partials = [p for _, p in self._autodl_partials_for([item])] \
            if item["state"] != "done" else []
        delete_partials = False
        if partials:
            ans = messagebox.askyesnocancel(
                "Remove from queue",
                f"{item['name']} has a partial download on the drive "
                f"({self._fmt_partial_size(partials)}).\n\n"
                "Yes - delete the partial file too.\n"
                "No - keep it. It will be offered for resume again the next "
                "time YUMI starts.\n"
                "Cancel - leave it in the queue.")
            if ans is None:
                return
            delete_partials = bool(ans)
        item["row"].destroy()
        self._autodl_queue.remove(item)
        self._update_autodl_empty_hint()
        self._autodl_log(item, "Removed from the queue.", "warn")
        if delete_partials:
            self._autodl_delete_partials(partials)
        self._autodl_update_summary()

    def _retry_autodl_row(self, item: dict):
        """Requeue just this one item after a failure - doesn't touch
        anything else in the queue, unlike Start (which requeues every
        pending/errored item). The partial file from the failed attempt,
        if any, is left in place so download_to_file resumes it rather
        than starting over."""
        if item["state"] != "error":
            return
        item["state"] = "queued_dl"
        item["last_error"] = ""
        if self._autodl_drive_key(self.selected_drive) == item.get("drive_key"):
            self._bind_item_to_drive(item, self.selected_drive)
        item["status_lbl"].configure(text="Queued for download", fg=C["muted"])
        item["bar_fg"].configure(bg=C["accent"])
        item["bar_fg"].place(relwidth=0)
        item["retry_btn"].pack_forget()
        self._autodl_log(item, "Retrying.")
        self._autodl_update_summary()
        if self._autodl_running:
            return  # the pump will pick this item up on its own next cycle
        d = self.selected_drive
        if not d:
            messagebox.showwarning("No drive", "Select a USB drive first.")
            return
        if not d.get("prepared"):
            messagebox.showwarning("Drive not prepared",
                                   "Prepare this drive with YUMI first (see the drive panel).")
            return
        self._autodl_running = True
        self._autodl_pump()

    def _update_autodl_empty_hint(self):
        current_key = self._autodl_drive_key(self.selected_drive)
        visible = [it for it in self._autodl_queue if it.get("drive_key") == current_key]
        if visible:
            self.autodl_empty_lbl.pack_forget()
        elif self._autodl_queue:
            # Other drives have items queued/running - just none for this one.
            self.autodl_empty_lbl.configure(
                text="Nothing queued for this drive. Click 'Add Distros…' to pick some.")
            self.autodl_empty_lbl.pack(pady=20)
        else:
            self.autodl_empty_lbl.configure(
                text="No distros queued yet. Click 'Add Distros…' to pick some.")
            self.autodl_empty_lbl.pack(pady=20)

    def _autodl_clear(self):
        # Only touch items belonging to the drive currently selected -
        # cancelling and clearing every drive's queue just because one was
        # in view would undo work on drives the person isn't even looking
        # at right now. Each worker checks its own cancel_event between
        # chunks (see download_to_file) and leaves its .part file in place
        # when it notices, so this is safe even for an active download.
        current_key = self._autodl_drive_key(self.selected_drive)
        to_clear = [it for it in self._autodl_queue
                    if it.get("drive_key") == current_key and it["state"] != "done"]
        partials = [p for _, p in self._autodl_partials_for(to_clear)]
        delete_partials = False
        if partials:
            ans = messagebox.askyesnocancel(
                "Clear Queue",
                f"{len(partials)} of the queued downloads "
                f"{'has' if len(partials) == 1 else 'have'} partial files on the drive "
                f"({self._fmt_partial_size(partials)} total).\n\n"
                "Yes - clear the queue and delete the partial files.\n"
                "No - clear the queue but keep the partial files. They will be "
                "offered for resume again the next time YUMI starts.\n"
                "Cancel - leave the queue as it is.")
            if ans is None:
                return
            delete_partials = bool(ans)
        # Worker threads of cancelled downloads, so deletion can wait for
        # them to release their .part file.
        threads = [self._autodl_active[id(it)][0] for it in to_clear
                   if id(it) in self._autodl_active]
        remaining = []
        cleared = 0
        for item in list(self._autodl_queue):
            if item.get("drive_key") != current_key:
                remaining.append(item)
                continue
            ev = item.get("cancel_event")
            if ev is not None:
                ev.set()
            self._autodl_active.pop(id(item), None)
            self._autodl_by_id.pop(id(item), None)
            item["row"].destroy()
            cleared += 1
        self._autodl_queue[:] = remaining
        self._update_autodl_empty_hint()
        if cleared:
            if delete_partials:
                self._autodl_log(None, f"Cleared {cleared} download(s) from the queue.", "warn")
                self._autodl_delete_partials(partials, threads)
            elif partials:
                self._autodl_log(None, f"Cleared {cleared} download(s) from the queue. Partial files "
                                       "were kept and will be offered for resume again next time "
                                       "YUMI starts.", "warn")
            else:
                self._autodl_log(None, f"Cleared {cleared} download(s) from the queue.", "warn")
        self._autodl_update_summary()

    def _autodl_start(self):
        d = self.selected_drive
        if not d:
            messagebox.showwarning("No drive", "Select a USB drive first.")
            return
        if not d.get("prepared"):
            messagebox.showwarning("Drive not prepared",
                                   "Prepare this drive with YUMI first (see the drive panel).")
            return
        current_key = self._autodl_drive_key(d)
        pending = [it for it in self._autodl_queue
                   if it.get("drive_key") == current_key
                   and it["state"] in ("queued_dl", "error")]
        if not pending:
            messagebox.showinfo("Auto Download",
                                 "Nothing to queue (all is progressing or already finished).")
            return
        self._autodl_log(None, f"Starting: {len(pending)} download(s) in the queue "
                               f"({self.autodl_concurrency_var.get()} at a time).")
        for it in pending:
            it["state"] = "queued_dl"
            self._bind_item_to_drive(it, d)
            it["status_lbl"].configure(text="Queued for download", fg=C["muted"])
            it["bar_fg"].configure(bg=C["accent"])
            it["bar_fg"].place(relwidth=0)
            if it.get("retry_btn"):
                it["retry_btn"].pack_forget()

        # The pump loop is shared across every drive's queue (it just skips
        # items whose drive isn't currently ready - see
        # _autodl_find_ready_drive), so if it's already ticking for another
        # drive's downloads there's no need to kick off a second one.
        if not self._autodl_running:
            self._autodl_running = True
            self._autodl_pump()

    def _autodl_kick(self):
        """Make sure the shared download pump is running (no dialogs; see _autodl_start)."""
        if not self._autodl_running:
            self._autodl_running = True
            self._hints_shown = set()
            self._autodl_pump()

    def _autodl_panel_free(self) -> bool:
        """The bottom progress panel is ours unless a one-off job (install, prepare, ...) is running
        or has only just finished (so its result isn't wiped before it can be read)."""
        return (self._job_queue is None
                and time.time() - getattr(self, "_job_finished_at", 0) > 8)

    def _autodl_log(self, item: Optional[dict], text: str, typ: str = "log"):
        """Queue a line for the progress log; it's written as soon as the panel is free.
        item=None for a line about the queue as a whole."""
        if text:
            prefix = f"[{item['name']}] " if item else ""
            # tagged with the item's drive so another drive's lines wait for that drive
            # to be selected (None = about the queue as a whole, shown anywhere)
            self._autodl_pending_log.append(
                (prefix + text, typ, item.get("drive_key") if item else None))

    def _autodl_update_summary(self):
        """Refresh the progress panel + Add Multiple strip. Never raises: this runs inside the
        download pump's timer loop, and an exception here would stop the pump rescheduling itself."""
        try:
            self._autodl_update_summary_impl()
        except Exception:
            import traceback
            traceback.print_exc()

    def _autodl_update_summary_impl(self):
        # Progress panel + strip reflect the selected drive only (see _autodl_drive_key)
        cur_key = self._autodl_drive_key(self.selected_drive)
        items = [it for it in self._autodl_queue if it.get("drive_key") == cur_key]
        my_log = [e for e in self._autodl_pending_log if e[2] in (None, cur_key)]
        active = [it for it in items if it["state"] == "downloading"]
        queued = [it for it in items if it["state"] == "queued_dl"]
        done = [it for it in items if it["state"] == "done"]
        failed = [it for it in items if it["state"] == "error"]
        self._update_downloads_strip(active, queued, done, failed)
        if not self._autodl_panel_free():
            return
        finished_all = len(done) + len(failed)
        if not getattr(self, "_autodl_panel_busy", False) and (active or queued or my_log):
            self._clear_progress()                 # take over the panel from whatever was last shown
            self._autodl_panel_busy = True
            # A fresh take-over = a fresh run: only downloads finished from here on
            # count toward the bar, and it starts from empty again.
            self._autodl_prog_base = finished_all
            self._autodl_prog_hw = 0
            self._autodl_prog_shown = None
        if not getattr(self, "_autodl_panel_busy", False):
            return
        for text, typ, _k in my_log:
            self._prog_append(text, typ, None)
        self._autodl_pending_log[:] = [e for e in self._autodl_pending_log if e not in my_log]
        if active or queued:
            title = f"Downloads: {len(active)} active, {len(queued)} queued"
            if self._autodl_max_conc() > 1:
                # Several downloads report at once, so the bar shows progress of the whole
                # batch: finished downloads count as 100%, active ones as their current %,
                # queued ones as 0, out of everything in this run. It never moves backwards
                # within a run - a single download's own progress can restart, and files
                # added mid-run grow the total.
                # Each row still shows its own bar and detail.
                base = min(getattr(self, "_autodl_prog_base", 0), finished_all)
                finished = finished_all - base
                total = finished + len(active) + len(queued)
                part = sum(max(0, min(100, it.get("pct") or 0)) for it in active)
                overall = int((finished * 100 + part) / total) if total else 0
                overall = self._autodl_prog_hw = max(getattr(self, "_autodl_prog_hw", 0),
                                                     min(100, overall))
                text = f"{overall}%  {finished} of {total} done"
            else:
                # One at a time: that download's own progress and detail, as before.
                pcts = [it.get("pct") for it in active if it.get("pct") is not None]
                overall = int(sum(pcts) / len(pcts)) if pcts else 0
                lead = active[0]["status_lbl"].cget("text") if active else "Waiting to start\u2026"
                text = (f"{overall}%  " if pcts else "") + (lead if len(lead) <= 70 else lead[:67] + "\u2026")
            self._autodl_show_progress(title, C["text"], overall / 100, C["accent"], text)
        elif not (done or failed):
            # queue emptied (cleared/removed) - leave the log lines, drop the bar and counts
            self._autodl_show_progress("Downloads: queue empty", C["muted"], 0.0, C["accent"], "")
            self._autodl_panel_busy = False
        else:
            ok = not failed
            self._autodl_show_progress(
                f"Downloads finished: {len(done)} done" + (f", {len(failed)} failed" if failed else ""),
                C["success"] if ok else C["danger"], 1.0,
                C["success"] if ok else C["danger"], "")
            self._autodl_panel_busy = False

    def _autodl_max_conc(self) -> int:
        try:
            n = int(self.autodl_concurrency_var.get())
        except (ValueError, AttributeError):
            return 2
        return n if n in (1, 2, 3, 4) else 2

    def _autodl_show_progress(self, title: str, title_fg: str, rel: float, bar_color: str, text: str):
        """Writes the download summary into the progress panel, touching only what changed.
        The pump calls this every 200 ms; rewriting identical values still makes Tk redraw
        the widgets, which shows up as flicker."""
        shown = getattr(self, "_autodl_prog_shown", None) or {}
        new = {"title": (title, title_fg), "bar": (round(rel, 3), bar_color), "text": text}
        if shown.get("title") != new["title"]:
            self._prog_title_lbl.configure(text=title, fg=title_fg)
        if shown.get("bar") != new["bar"]:
            self._prog_bar.configure(bg=bar_color)
            self._prog_bar.place(relwidth=rel)
        if shown.get("text") != new["text"]:
            self._prog_pct_lbl.configure(text=text)
        self._autodl_prog_shown = new

    def _queue_indicator_tick(self):
        """Every 500 ms: refresh the Create-tab queue strip and the count badges on the
        'Add Multiple' / 'Auto Download' tab buttons, so it's obvious from any tab that
        several files are downloading or being copied. Never raises, always reschedules."""
        try:
            # Auto Download items belong to one drive each (drive_key); only count the
            # ones for the drive currently selected, so the tab badge / Create strip
            # don't show another drive's queue as if it were this one's.
            _cur_key = self._autodl_drive_key(self.selected_drive)
            dl = [it for it in getattr(self, "_autodl_queue", [])
                  if it.get("drive_key") == _cur_key]
            dl_active = [it for it in dl if it.get("state") == "downloading"]
            dl_queued = [it for it in dl if it.get("state") == "queued_dl"]
            dl_failed = [it for it in dl if it.get("state") == "error"]
            dl_done = [it for it in dl if it.get("state") == "done"]
            cp = [it for it in getattr(self, "_drop_queue", [])
                  if it.get("drive_key") == _cur_key]
            cp_running = [it for it in cp if it.get("state") == "running"]
            cp_queued = [it for it in cp if it.get("state") == "queued"]
            cp_failed = [it for it in cp if it.get("state") == "error"]
            cp_done = [it for it in cp if it.get("state") == "done"]

            self._refresh_tab_strip()       # queue/LAN work started or finished: keep its tab reachable

            # tab badges (only touch the button when the text really changes)
            for tab, base, n in (("autodl", "Auto Download", len(dl_active) + len(dl_queued)),
                                 ("addqueue", "Add Multiple", len(cp_running) + len(cp_queued))):
                btn = self.tab_btns.get(tab)
                if btn is not None:
                    want = f"{base} ({n})" if n else base
                    if btn.cget("text") != want:
                        btn.configure(text=want)

            # Create-tab strip
            def _part(label, a, q, d, fl, active_word):
                bits = [f"{n} {w}" for n, w in ((len(a), active_word), (len(q), "queued"),
                                                (len(d), "done"), (len(fl), "failed")) if n]
                return f"{label}: " + ", ".join(bits) if bits else ""
            segs = [x for x in (
                _part("\u2b07 Downloads", dl_active, dl_queued, dl_done, dl_failed, "downloading"),
                _part("Copying to drive", cp_running, cp_queued, cp_done, cp_failed, "running")) if x]
            strip = getattr(self, "_create_strip", None)
            if strip is not None:
                if not segs:
                    if strip.winfo_manager():
                        strip.pack_forget()
                else:
                    names = [it["name"] for it in dl_active + cp_running + dl_queued + cp_queued][:2]
                    more = len(dl_active) + len(cp_running) + len(dl_queued) + len(cp_queued) - len(names)
                    text = "   |   ".join(segs)
                    if names:
                        text += "  -  " + ", ".join(names) + (f" +{more} more" if more > 0 else "")
                    if self._create_strip_lbl.cget("text") != text:
                        self._create_strip_lbl.configure(text=text)
                    # "View queue" goes to whichever queue has live work
                    self._queue_strip_target = ("addqueue"
                                                if (cp_running or cp_queued) and not (dl_active or dl_queued)
                                                else "autodl")
                    if not strip.winfo_manager():
                        strip.pack(fill="x", padx=16, pady=(10, 0), before=self._create_strip_anchor)
        except Exception:
            ignored()
        finally:
            self.after(500, self._queue_indicator_tick)

    def _update_downloads_strip(self, active, queued, done, failed):
        """The 'Downloads' strip on the Add Multiple tab (hidden while the queue is empty)."""
        strip = getattr(self, "_dl_strip", None)
        if strip is None:
            return
        _cur_key = self._autodl_drive_key(self.selected_drive)
        _mine = lambda lst: [it for it in lst if it.get("drive_key") == _cur_key]
        active, queued, done, failed = _mine(active), _mine(queued), _mine(done), _mine(failed)
        total = len(active) + len(queued) + len(done) + len(failed)
        if not total:
            strip.pack_forget()
            return
        parts = []
        for n, word in ((len(active), "downloading"), (len(queued), "queued"),
                        (len(done), "done"), (len(failed), "failed")):
            if n:
                parts.append(f"{n} {word}")
        names = [it["name"] for it in active + queued][:3]
        text = "\u2b07 Downloads: " + ", ".join(parts)
        if names:
            text += "  -  " + ", ".join(names) + ("\u2026" if len(active) + len(queued) > 3 else "")
        if self._dl_strip_lbl.cget("text") != text:
            self._dl_strip_lbl.configure(text=text)
        if not strip.winfo_manager():          # not packed yet (winfo_ismapped is false on hidden tabs)
            strip.pack(fill="x", pady=(0, 10), before=self.drop_zone)

    def _autodl_download_worker(self, item: dict, job_q: "queue.Queue"):
        """Runs on a worker thread - must not touch Tk. Streams the ISO
        straight into the drive's category folder (no local cache) and
        finalizes the install entry in one pass, via the exact same
        run_download_iso used by the single-distro 'Download' button, so
        batch downloads can't drift from that flow."""
        body = {
            "drive":      item["drive_path"],
            "category":   item["category"],
            "distroName": item["name"],
            "persistMb":  int(item["persist_size_var"].get())
                          if item["persist_var"].get() else 0,
            "sourceEntry": item["source_entry"],
            "cancel_event": item.get("cancel_event"),
            "volumeId":   item.get("volume_id"),
        }
        try:
            run_download_iso(body, job_q)
        except Exception as e:
            job_q.put({"type": "error", "text": f"Unexpected error: {e}"})
            job_q.put({"type": "done", "rc": 1})
        finally:
            item["iso_name"] = body.get("isoName", item.get("iso_name", ""))

    def _autodl_pump(self):
        if not self._autodl_running:
            return

        # 1. Drain messages from every currently-active download.
        for item_id, (thread, job_q) in list(self._autodl_active.items()):
            item = self._autodl_by_id.get(item_id)
            try:
                while True:
                    msg = job_q.get_nowait()
                    t = msg.get("type")
                    if t == "sudo_prompt":
                        # an elevation prompt from a worker (Linux, drive mounted unwritable)
                        msg["result"][0] = _ask_sudo_password()
                        msg["event"].set()
                        continue
                    if t == "progress":
                        pct = msg.get("pct")
                        if pct is not None:
                            item["bar_fg"].place(relwidth=max(0, min(100, pct)) / 100)
                            item["pct"] = pct
                        item["status_lbl"].configure(text=msg.get("label", "Downloading..."), fg=C["muted"])
                    elif t == "log":
                        item["status_lbl"].configure(text=msg.get("text", ""), fg=C["muted"])
                        self._autodl_log(item, msg.get("text", ""), "log")
                    elif t in ("success", "warn"):
                        self._autodl_log(item, msg.get("text", ""), t)
                    elif t == "error":
                        item["last_error"] = msg.get("text", "")
                        self._autodl_log(item, msg.get("text", ""), "error")
                    elif t == "done":
                        rc = msg.get("rc", 1)
                        del self._autodl_active[item_id]
                        item["cancel_event"] = None
                        self._autodl_log(item, {0: "Finished.", 2: "Cancelled - will resume if retried."}.get(
                            rc, "Failed."), {0: "success", 2: "warn"}.get(rc, "error"))
                        if rc == 0:
                            self.after(300, self._refresh_installed_after_change)
                            item["state"] = "done"
                            item["bar_fg"].configure(bg=C["success"])
                            item["bar_fg"].place(relwidth=1.0)
                            item["status_lbl"].configure(text="Done", fg=C["success"])
                            if item.get("retry_btn"):
                                item["retry_btn"].pack_forget()
                        elif rc == 2:
                            # Cancelled (currently only via Clear Queue, which
                            # destroys the row right after this anyway) - the
                            # .part file was left in place, so this is
                            # resumable, not a failure. Requeue rather than
                            # mark as an error needing a manual retry click.
                            item["state"] = "queued_dl"
                            item["bar_fg"].configure(bg=C["accent"])
                            item["status_lbl"].configure(text="Cancelled - will resume", fg=C["muted"])
                            if item.get("retry_btn"):
                                item["retry_btn"].pack_forget()
                        else:
                            item["state"] = "error"
                            item["status_lbl"].configure(
                                text=item.get("last_error", "Download failed"), fg=C["danger"])
                            item["bar_fg"].configure(bg=C["danger"])
                            if item.get("retry_btn"):
                                item["retry_btn"].pack(side="right", padx=(0, 4), before=item["remove_btn"])
                        break
            except queue.Empty:
                pass

        # 2. Fill any free download slots. Each slot streams its ISO onto
        # whichever drive that item was actually queued for - resolved
        # fresh here via drive_key, not from self.selected_drive, so
        # switching drives in the dropdown never redirects an already-
        # queued item onto the wrong drive, and items queued for different
        # drives can proceed independently of what's currently selected.
        # An item whose drive isn't currently present/prepared is just
        # skipped for now (left queued) rather than starting on the wrong
        # drive or erroring out.
        try:
            max_conc = int(self.autodl_concurrency_var.get())
        except ValueError:
            max_conc = 2
        while len(self._autodl_active) < max_conc and not self._exclusive_job_running():
            nxt = None
            target_drive = None
            for it in self._autodl_queue:
                if it["state"] != "queued_dl":
                    continue
                target_drive = self._autodl_find_ready_drive(it.get("drive_key"))
                if target_drive:
                    nxt = it
                    break
            if not nxt:
                break
            nxt["drive_path"] = target_drive.get("path", target_drive.get("device", ""))
            nxt["state"] = "downloading"
            nxt["cancel_event"] = threading.Event()
            nxt["status_lbl"].configure(text="Starting download…", fg=C["muted"])
            job_q: queue.Queue = queue.Queue()
            t = threading.Thread(target=self._autodl_download_worker, args=(nxt, job_q), daemon=True)
            self._autodl_active[id(nxt)] = (t, job_q)
            self._autodl_by_id[id(nxt)] = nxt
            t.start()

        self._autodl_update_summary()
        still_going = bool(self._autodl_active) or any(
            it["state"] == "queued_dl" for it in self._autodl_queue)
        if still_going:
            self.after(200, self._autodl_pump)
        else:
            self._autodl_running = False
            self._refresh_drives_and_status()

    # ── Drag and drop of ISO files onto the Create tab / Add Multiple ─────
    def _enable_drag_and_drop(self, attempt: int = 1):
        if dragdrop is None:
            return
        self._dnd_backend = dragdrop.install(self, self._on_files_dropped,
                                             on_hover=self._on_drag_hover)
        if not self._dnd_backend:
            # On Windows the frame window may not exist yet this early - try again.
            if IS_WINDOWS and attempt < 5:
                self.after(600, lambda: self._enable_drag_and_drop(attempt + 1))
            return
        try:
            self._create_drop_pill.pack(side="right", padx=(8, 0), anchor="n",
                                        before=self._create_drop_anchor)
            self._refresh_create_hint()
            self.drop_zone_lbl.configure(
                text=getattr(self, "_drop_zone_prefix", "") +
                "Drop ISO/IMG/VHD(x) files here, or click to browse.\n"
                "They'll appear below and run in a queue.")
        except Exception:
            ignored()

    def _drop_targets(self) -> list:
        return [w for w in (getattr(self, "_create_drop_pill", None),
                            getattr(self, "drop_zone", None)) if w is not None]

    def _drop_target_at(self, x, y):
        for w in self._drop_targets():
            try:
                if not w.winfo_ismapped():
                    continue
                wx, wy = w.winfo_rootx(), w.winfo_rooty()
                if wx <= x < wx + w.winfo_width() and wy <= y < wy + w.winfo_height():
                    return w
            except Exception:
                continue
        return None

    def _tab_drop_target(self):
        """The target that stands for "this tab" when a drop lands anywhere on it."""
        tab = getattr(self, "current_tab", "")
        if tab == "create":
            return getattr(self, "_create_drop_pill", None)
        if tab == "addqueue":
            return getattr(self, "drop_zone", None)
        return None

    def _on_drag_hover(self, x=None, y=None):
        """Files are being dragged over the window (Linux reports this; Windows'
        drop message for an elevated window has no hover): light up the target
        that would take them - the one under the pointer, else this tab's."""
        target = None
        if x is not None:
            target = self._drop_target_at(x, y) or self._tab_drop_target()
        # The file manager reports the pointer many times a second while dragging:
        # repaint only when the lit target changes.
        if target is getattr(self, "_dnd_lit", None) and x is not None:
            return
        self._dnd_lit = target
        for w in self._drop_targets():
            _drop_light(w, w is target)

    def _pick_and_add_files(self):
        """Clicking the Create tab's drop pill: pick files, then the same as dropping them."""
        paths = filedialog.askopenfilenames(
            title="Select ISO/IMG/VHD(x) files",
            filetypes=[("Bootable images", "*.iso *.img *.vhd *.vhdx"), ("All files", "*.*")])
        if paths:
            self._on_files_dropped(list(paths) if not isinstance(paths, str) else [paths])

    def _on_files_dropped(self, paths, x_root=None, y_root=None):
        """Files dropped on the window (or picked with the Create tab's drop pill).

        Add Multiple tab: queued; "Add All to Drive" starts them, as with Browse.
        Create tab: queued and started right away on the selected (YUMI) drive -
        but only when every file was recognised. If any wasn't, nothing starts:
        Add Multiple opens so the rows can be checked (an unrecognised file goes
        in Linux-ISOs). Either way the message says what each file was detected as."""
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
        except Exception:
            ignored()
        self._on_drag_hover()          # clear any hover highlight
        tab = getattr(self, "current_tab", "")
        files, other = dragdrop.split_dropped(paths) if dragdrop else (list(paths), [])
        if tab not in ("create", "addqueue"):
            self._show_toast("Drop ISO files on the Create tab or the Add Multiple tab.")
            return
        if not files:
            messagebox.showinfo(
                "YUMI",
                "Only .iso, .img, .vhd and .vhdx files can be added. Folders and other "
                "files are skipped.")
            return
        d = self.selected_drive
        if not d or "error" in d:
            messagebox.showwarning("YUMI", "Please select a USB drive first.")
            return
        if not d.get("prepared"):
            messagebox.showinfo(
                "YUMI",
                "This drive isn't set up for YUMI, so files can't be added to it yet. "
                "Prepare it first, or choose a different drive.")
            return
        target = (self._drop_target_at(x_root, y_root) if x_root is not None else None) \
            or self._tab_drop_target()
        if target is not None:
            _drop_flash(target)
        new_items: list = []
        try:
            added = self._queue_files(files, collect=new_items)
        except Exception as exc:
            messagebox.showerror("YUMI", f"Could not queue the dropped files: {exc}")
            return
        if not added:
            return
        skipped = f" {len(other)} other item(s) skipped." if other else ""
        unknown = [it for it in new_items if not it.get("distro")]
        known = [it for it in new_items if it.get("distro")]

        def detected(items, limit=3):
            parts = [f"{it['distro']['name']} \u2192 "
                     f"{CATEGORIES.get(it['category'], {}).get('label', it['category'])}"
                     for it in items[:limit]]
            more = f", +{len(items) - limit} more" if len(items) > limit else ""
            return ", ".join(parts) + more

        linux_lbl = CATEGORIES.get("Linux-ISOs", {}).get("label", "Linux-ISOs")
        not_recognised = (f" {len(unknown)} not recognised (will go in {linux_lbl})."
                          if unknown else "")
        if tab == "addqueue":
            self._show_toast(
                (f"Queued: {detected(known)}." if known else f"Queued {added} file(s).")
                + not_recognised + skipped)
            return
        if unknown:
            self.switch_tab("addqueue")
            self._show_toast(
                f"{len(unknown)} file(s) weren't recognised and will go in {linux_lbl}. "
                f"Check the list, then press Add All to Drive. Nothing has started yet."
                f"{skipped}", kind="warn")
            return
        # Every file recognised: start just these, on this drive, one queue run.
        for it in new_items:
            it["go"] = True
            self._bind_item_to_drive(it, d)
        self._drop_running = True
        waiting = self._exclusive_job_running()
        self._drop_pump()
        if waiting:
            self._show_toast(f"Queued: {detected(known)}. They start when the current "
                             f"job finishes.{skipped}")
        else:
            self._show_toast(f"Adding {detected(known)}.{skipped} Open Add Multiple to "
                             "see or stop them.")

    def _browse_multiple_isos(self):
        paths = filedialog.askopenfilenames(
            title="Select ISO/IMG/VHD(x) files",
            filetypes=[("Bootable images", "*.iso *.img *.vhd *.vhdx"), ("All files", "*.*")],
        )
        if paths:
            self._queue_files(paths)

    def _drop_already_on_drive(self, path: Path) -> bool:
        """True if this exact filename is already in its category folder on the
        selected drive. Just a convenience pre-check - run_install() still guards
        the destination when the job actually starts."""
        d = self.selected_drive
        if not d:
            return False
        try:
            drive = drive_root(d.get("path", d.get("device", "")))
            if not drive:
                return False
            distro = match_distro_by_filename(path.name)
            category = distro.get("cat", "Linux-ISOs") if distro else "Linux-ISOs"
            return (yumi_root(drive) / category / path.name).exists()
        except Exception:
            return False

    def _queue_files(self, paths, collect: Optional[list] = None) -> int:
        """Queue files on Add Multiple for the selected drive. Returns how many
        rows were added; the new row items are appended to `collect` if given."""
        valid_ext = {".iso", ".img", ".vhd", ".vhdx"}
        added, skipped = 0, 0
        on_drive: List[str] = []
        for raw in paths:
            path = Path(raw)
            if not path.is_file() or path.suffix.lower() not in valid_ext:
                skipped += 1
                continue
            _k = self._autodl_drive_key(self.selected_drive)
            if any(item["path"] == str(path) and item.get("drive_key") == _k
                   for item in self._drop_queue):
                continue
            if self._drop_already_on_drive(path):
                on_drive.append(path.name)
                continue
            item = self._add_drop_row(path)
            if collect is not None:
                collect.append(item)
            added += 1
        if added and self.drop_empty_lbl.winfo_manager():
            self.drop_empty_lbl.pack_forget()
        if added and self._drop_running:
            # files added while this drive's run is going join that run
            _k = self._autodl_drive_key(self.selected_drive)
            if self._drop_drive_active(_k):
                for it in self._drop_queue:
                    if it.get("drive_key") == _k and it["state"] == "queued":
                        it["go"] = True
                        self._bind_item_to_drive(it, self.selected_drive)
            self._drop_pump()
        if skipped or on_drive:
            lines = []
            if skipped:
                lines.append(f"{skipped} selected item(s) weren't .iso/.img/.vhd/.vhdx files and were skipped.")
            if on_drive:
                shown = "\n".join(f"  \u2022 {n}" for n in on_drive[:10])
                more = f"\n  ...and {len(on_drive) - 10} more" if len(on_drive) > 10 else ""
                lines.append(f"Already on the drive (remove first to re-add):\n{shown}{more}")
            messagebox.showwarning("Some files skipped", "\n\n".join(lines))
        return added

    def _add_drop_row(self, path: Path):
        distro       = match_distro_by_filename(path.name)
        category     = distro.get("cat", "Linux-ISOs") if distro else "Linux-ISOs"
        persist_type = distro.get("persist", "NULL") if distro else "NULL"
        is_vhd       = category == "Windows-On-VHD"
        supports_persist = bool(persist_type and persist_type != "NULL") and not is_vhd

        item = {
            "path": str(path), "name": path.name, "distro": distro,
            "category": category, "persist_type": persist_type,
            "persist_var": tk.BooleanVar(value=False),
            "persist_size_var": tk.StringVar(
                value="16384" if persist_type == "live" else "4096"),
            "state": "queued",
            # Each Add Multiple file belongs to the drive that was selected when it was added
            "drive_key": self._autodl_drive_key(self.selected_drive),
            "drive_path": (self.selected_drive or {}).get("path", (self.selected_drive or {}).get("device", "")),
            "volume_id": (self.selected_drive or {}).get("vol_id"),
            "go": False,                      # set by "Add All to Drive" for that drive
        }

        row = tk.Frame(self.drop_rows_inner, bg=C["panel"], pady=6,
                       highlightthickness=1, highlightbackground=C["border"])
        row.pack(fill="x", pady=2, padx=2)

        top = tk.Frame(row, bg=C["panel"])
        top.pack(fill="x", padx=8)
        icon = CAT_ICONS.get(category, "•")
        tk.Label(top, text=f"{icon}  {path.name}", bg=C["panel"], fg=C["text"],
                 font=UF(9, "bold"), anchor="w").pack(side="left", fill="x", expand=True)
        remove_btn = styled_button(top, "✕", command=lambda: self._remove_drop_row(item),
                                   small=True, danger=True)
        remove_btn.pack(side="right")
        item["remove_btn"] = remove_btn

        cat_row = tk.Frame(row, bg=C["panel"])
        cat_row.pack(fill="x", padx=8)
        cat_label = CATEGORIES.get(category, {}).get("label", category)
        match_txt = distro["name"] if distro else "Not recognized - will use Linux-ISOs"
        tk.Label(cat_row, text=f"{cat_label}  ·  {match_txt}", bg=C["panel"], fg=C["muted"],
                 font=UF(9), anchor="w").pack(side="left", fill="x", expand=True)

        if supports_persist:
            # Packed into the same row as the category/match text (right-
            # aligned) rather than its own line below - now that rows
            # stretch to the container's full width there's room for both
            # side by side, so this trims a line of height off every row
            # that supports persistence (mirrors uui_py.py's _add_multi_row).
            opts = tk.Frame(cat_row, bg=C["panel"])
            opts.pack(side="right")
            persist_chk2 = tk.Checkbutton(opts, text="Persistence", variable=item["persist_var"],
                          bg=C["panel"], fg=C["text"], activebackground=C["panel"],
                          activeforeground=C["text"],
                          selectcolor=C["panel"], font=UF(9), bd=0,
                          highlightthickness=0)
            persist_chk2.pack(side="left")
            add_tooltip(persist_chk2,
                        "Set aside space on the drive to save files and "
                        "settings between boots, instead of resetting every "
                        "time like a normal live USB.")
            size_opts = (("8192", "8 GB"), ("16384", "16 GB"), ("32768", "32 GB")) \
                if persist_type == "live" \
                else (("1024", "1 GB"), ("2048", "2 GB"), ("4096", "4 GB"),
                      ("8192", "8 GB"), ("16384", "16 GB"), ("32768", "32 GB"))
            size_menu = ttk.Combobox(opts, textvariable=item["persist_size_var"],
                                     values=[v for v, _ in size_opts],
                                     width=7, state="readonly")
            size_menu.pack(side="left", padx=(6, 0))
            tk.Label(opts, text="MB", bg=C["panel"], fg=C["muted"],
                    font=UF(9)).pack(side="left", padx=(3, 0))

        bar_bg = tk.Frame(row, bg=C["panel2"], height=4)
        bar_bg.pack(fill="x", padx=8, pady=(5, 0))
        bar_bg.pack_propagate(False)
        bar_fg = tk.Frame(bar_bg, bg=C["accent"], height=4)
        bar_fg.place(x=0, y=0, relheight=1, relwidth=0)
        status_lbl = tk.Label(row, text="Queued", bg=C["panel"], fg=C["muted"], font=UF(9))
        status_lbl.pack(anchor="w", padx=8, pady=(2, 0))

        item.update({"row": row, "bar_fg": bar_fg, "status_lbl": status_lbl})
        self._drop_queue.append(item)
        return item

    def _update_prep_note(self, d: Optional[dict]):
        """Create tab for drive d: the distro picker or the start card (see
        _apply_create_view), plus a short note once a drive that wasn't a YUMI drive
        earlier this session has just been prepared."""
        try:
            self._apply_create_view(d)
        except Exception:
            ignored()
        note = getattr(self, "_prep_note", None)
        if note is None:
            return
        key = self._autodl_drive_key(d)
        after_id = getattr(self, "_prep_note_after", None)
        if after_id is not None:
            try:
                self.after_cancel(after_id)
            except Exception:
                ignored()
            self._prep_note_after = None
        if not d or "error" in d or not key:
            note.pack_forget()
            return
        if not d.get("prepared"):
            note.pack_forget()
            if not d.get("protected"):
                self._prep_note_seen_unprepared.add(key)
            return
        if key in self._prep_note_seen_unprepared:
            # It was not a YUMI drive earlier this session and now is: say what appeared.
            self._prep_note_seen_unprepared.discard(key)
            self._prep_note_lbl.configure(
                text="\u2713  Drive is ready. Add distros below. Add Multiple, Auto Download, "
                     "Installed and LAN Share are now available too.")
            self.after_idle(self._prep_note_rewrap)
            if not note.winfo_manager():
                note.pack(fill="x", padx=16, pady=(10, 0), before=self._create_strip_anchor)
            self._prep_note_after = self.after(9000, note.pack_forget)
        else:
            note.pack_forget()

    def _drop_drive_active(self, key: str) -> bool:
        """True while a run is going for this drive (a started item is queued/running)."""
        return any(it.get("drive_key") == key and it.get("go")
                   and it["state"] in ("queued", "running") for it in self._drop_queue)

    def _drop_refresh_visibility(self):
        """Show only the Add Multiple rows that belong to the selected drive (rows for
        other drives are just unpacked; their copies keep running)."""
        if not hasattr(self, "_drop_queue") or not hasattr(self, "drop_add_all_btn"):
            return
        key = self._autodl_drive_key(self.selected_drive)
        for it in self._drop_queue:
            if it.get("drive_key") == key:
                it["row"].pack(fill="x", pady=2, padx=2)
            else:
                it["row"].pack_forget()
        mine = [it for it in self._drop_queue if it.get("drive_key") == key]
        if mine and self.drop_empty_lbl.winfo_manager():
            self.drop_empty_lbl.pack_forget()
        self._update_drop_empty_hint()
        self.drop_add_all_btn.configure(
            state="disabled" if self._drop_drive_active(key) else "normal")

    def _remove_drop_row(self, item: dict):
        if item.get("state") == "running":
            return  # don't yank a row out from under an in-progress copy
        item["row"].destroy()
        self._drop_queue.remove(item)
        self._update_drop_empty_hint()

    def _clear_drop_queue(self):
        key = self._autodl_drive_key(self.selected_drive)
        mine = [it for it in self._drop_queue if it.get("drive_key") == key]
        if any(item.get("state") == "running" for item in mine):
            messagebox.showwarning("Busy", "Wait for the current copies to finish first.")
            return
        for item in mine:
            item["row"].destroy()
            self._drop_queue.remove(item)
        self._update_drop_empty_hint()

    def _update_drop_empty_hint(self):
        key = self._autodl_drive_key(self.selected_drive)
        if (not any(it.get("drive_key") == key for it in self._drop_queue)
                and not self.drop_empty_lbl.winfo_manager()):
            self.drop_empty_lbl.pack(pady=20)

    def _process_drop_queue(self):
        d = self.selected_drive
        if not d:
            messagebox.showwarning("No drive", "Please select a drive first.")
            return
        if self._exclusive_job_running():
            self._refuse_if_busy(False)
            return
        key = self._autodl_drive_key(d)
        pending = [it for it in self._drop_queue
                   if it["state"] == "queued" and it.get("drive_key") == key]
        if not pending:
            messagebox.showinfo("Add Multiple", "Nothing queued to add.")
            return
        self.drop_add_all_btn.configure(state="disabled")
        # Each file goes to the drive it was queued for, even if another drive is
        # selected while it runs (and files queued mid-run join the run).
        for it in pending:
            it["go"] = True
            self._bind_item_to_drive(it, d)
        self._drop_running = True
        self._drop_pump()

    def _drop_pump(self):
        """Keeps up to 'Concurrent operations' copies running at once: starts
        queued files until the limit is reached and ends the run when nothing
        is running and nothing more can start. Safe to call repeatedly (a copy
        ended, files were queued mid-run, or the setting changed).

        Why this is safe to run in parallel: each copy has its own worker
        thread and progress queue, the shared Installed.txt / ventoy.json /
        persistence updates take _ENTRY_LOCK, and drive remounts are
        serialized per drive. One file never starts while another with the
        same category+name is running - they would write the same destination
        file; the later one then fails with "already on the drive" as it
        always has when run alone."""
        if not self._drop_running:
            return
        running = [it for it in self._drop_queue if it["state"] == "running"]
        if self._exclusive_job_running():
            # A whole-drive job (Prepare, Wipe, restore, ...) is running: start nothing new.
            # _poll_job calls this again when that job ends.
            self._drop_refresh_visibility()
            return
        limit = self._drop_max_conc()
        while len(running) < limit:
            busy = {(it["category"], it["name"]) for it in running}
            nxt = next((it for it in self._drop_queue
                        if it["state"] == "queued" and it.get("go")
                        and (it["category"], it["name"]) not in busy), None)
            if nxt is None:
                break
            self._start_drop_item(nxt)
            running.append(nxt)
        if not running:
            self._drop_running = False
            self._refresh_drives_and_status()
        self._drop_refresh_visibility()

    def _start_drop_item(self, item: dict):
        item["state"] = "running"
        item["remove_btn"].configure(state="disabled")
        item["status_lbl"].configure(text="Starting…", fg=C["muted"])

        distro = item["distro"]
        body = {
            "drive":      item.get("drive_path") or self._drop_drive_path,
            "isoName":    item["name"],
            "category":   item["category"],
            "distroName": distro["name"] if distro else Path(item["name"]).stem,
            "isoPath":    item["path"],
            "persistMb":  int(item["persist_size_var"].get())
                          if item["persist_var"].get() else 0,
            "volumeId":   item.get("volume_id"),
        }

        job_q: queue.Queue = queue.Queue()
        threading.Thread(target=lambda: self._run_install_job(body, job_q),
                         daemon=True).start()
        self._poll_drop_item(item, job_q)

    def _run_install_job(self, body: dict, job_q: "queue.Queue"):
        """Runs on a worker thread - must not touch Tk."""
        try:
            run_install(body, job_q)
        except Exception as exc:
            job_q.put({"type": "error", "text": f"Unexpected error: {exc}"})
            job_q.put({"type": "done", "rc": 1})

    def _poll_drop_item(self, item: dict, job_q: "queue.Queue"):
        try:
            while True:
                msg = job_q.get_nowait()
                t = msg.get("type")
                if t == "progress":
                    pct = max(0, min(100, msg.get("pct", 0)))
                    item["bar_fg"].place(relwidth=pct / 100)
                    item["status_lbl"].configure(text=msg.get("label", f"{pct}%"), fg=C["muted"])
                elif t == "error":
                    item["last_error"] = msg.get("text", "").strip()
                    item["status_lbl"].configure(text=msg.get("text", "Error"), fg=C["danger"])
                elif t == "done":
                    ok = msg.get("rc", 1) == 0
                    item["state"] = "done" if ok else "error"
                    item["bar_fg"].configure(bg=C["success"] if ok else C["danger"])
                    if ok:
                        item["bar_fg"].place(relwidth=1.0)
                    fail_text = item.get("last_error") or "Failed (no error message reported)"
                    item["status_lbl"].configure(
                        text="Done" if ok else fail_text,
                        fg=C["success"] if ok else C["danger"],
                    )
                    item["remove_btn"].configure(state="normal")
                    self.after(300, self._drop_pump)
                    return
        except queue.Empty:
            pass
        self.after(100, lambda: self._poll_drop_item(item, job_q))

    # ── Persistence toggle ─────────────────────────────────────────────────────

    def _on_vhd_slider(self, val=None):
        mb = self.vhd_size_mb_var.get()
        gb = mb / 1024
        self.vhd_size_lbl.configure(text=f"{mb} MB (~{gb:.0f} GB)")

    def _on_persist_slider(self, val=None):
        mb = self.persist_mb_var.get()
        gb = mb / 1024
        if gb >= 1:
            self.persist_size_lbl.configure(text=f"Size: {mb} MB ({gb:.1f} GB)")
        else:
            self.persist_size_lbl.configure(text=f"Size: {mb} MB")

    def _update_persist_row(self):
        enabled    = self.persist_var.get()
        state      = "normal" if enabled else "disabled"
        persist_type = getattr(self, "_persist_type", "casper")
        use_live   = (persist_type == "live")  # Debian-style: zip picker

        if use_live:
            # Show radio picker, hide continuous slider
            self.persist_slider_frame.pack_forget()
            if enabled:
                self.persist_live_frame.pack(fill="x")
            else:
                self.persist_live_frame.pack_forget()
        else:
            # Show continuous slider, hide radio picker
            self.persist_live_frame.pack_forget()
            self.persist_slider_frame.pack(fill="x")
            self.persist_slider.configure(state=state)
            self._on_persist_slider()

    # ── Prepare / Wipe ─────────────────────────────────────────────────────────

    def _confirm_exact_drive_windows(self, disk_num, cached_gb: float,
                                      action_desc: str,
                                      extra_lines: Optional[list] = None,
                                      data_loss_warning: Optional[str] = "disk",
                                      silent: bool = False,
                                      silent_if_usb: bool = False
                                      ) -> Tuple[bool, str]:
        """Live, last-moment identity check + confirmation dialog for a
        destructive Windows disk operation, shared by Prepare/Restore/Clone.

        Re-queries `disk_num` right now (not from whenever the drive list
        was last scanned) and shows the user what's actually there before
        anything destructive happens - model, size, interface, serial, and
        a loud warning if the interface doesn't look like USB (see below).
        Blocks (returns False) rather than proceeding if the disk can't be
        verified or its size has drifted well outside what was selected.

        extra_lines: optional caller-supplied context lines shown above the
        live identity (e.g. the drive's current volume label/letter, for
        Wipe/Prepare-update) - a second, human-recognizable anchor on top
        of the technical identity check ("yes, that's the stick I labeled
        MYUSB"), not itself part of the safety verification.

        data_loss_warning: explicit statement of what's about to happen to
        the drive's data, shown in the dialog itself rather than trusted to
        an earlier, separate confirmation the user may have already clicked
        through several steps ago (a label prompt, a destination picker, a
        size-mismatch warning, etc.) - this is the last checkpoint right
        before the write, so it restates it here regardless. Pass a
        different wording for operations where "erased" isn't quite right
        (e.g. Clone's destination is erased *and* overwritten with the
        source's contents), or None for operations that don't erase
        existing data (e.g. Prepare's Update mode, which only rewrites the
        small boot partition).

        silent: skip the interactive "is this correct?" dialog and treat a
        passed verification as automatic confirmation - for operations
        where nothing destructive happens and there's no real decision for
        the user to make (Prepare's Update mode). The disk-not-found and
        size-drift checks above still run and still block via an error
        dialog on failure; only the "please confirm" prompt is skipped.

        Returns (confirmed, serial) - serial is "" if the disk doesn't
        expose one over WMI (some USB bridge chips don't); callers should
        still proceed in that case, just without the strongest check.
        """
        identity = _windows_disk_identity_by_index(disk_num)
        if identity is None:
            messagebox.showerror(
                "Could not verify drive",
                f"Could not re-check Disk {disk_num} right now. Refusing "
                "to proceed for safety - refresh the drive list and try again.")
            return False, ""
        if cached_gb and identity["size_gb"] and abs(identity["size_gb"] - cached_gb) > max(0.5, cached_gb * 0.05):
            messagebox.showerror(
                "Drive numbering changed",
                f"Disk {disk_num} is now {identity['size_gb']:.1f} GB, but "
                f"the drive you selected was {cached_gb:.1f} GB. The disk "
                "numbering appears to have shifted - refresh the drive "
                "list and try again.")
            return False, ""
        # What the user is confirming, pinned: handed to the worker, which
        # re-verifies it right before anything is written (see _check_target).
        fp = _fingerprint_from_identity(identity, disk_num)
        # The system disk / the disk YUMI runs from is refused outright - for
        # every action, including a silent Update.
        prot = _target_protection_windows(disk_num, fp, erase=False)
        if prot in ("running", "unknown"):
            messagebox.showerror("Drive is protected",
                                 _PROTECTION_TEXT[prot] + "\n\nNothing was changed.")
            return False, ""

        def _accept() -> Tuple[bool, str]:
            self.__dict__.setdefault("_confirm_fps", {})[str(disk_num)] = fp
            return True, identity["serial"]

        if silent:
            return _accept()
        # The caller already showed its own confirmation. The live identity,
        # size-drift and protection checks above still ran; only repeat the
        # prompt when the disk is NOT positively on a USB bus (BusType from
        # MSFT_Disk, so a USB SSD in UASP mode - InterfaceType "SCSI" - counts
        # as USB), so an internal disk is never waved through on the strength
        # of the first dialog alone.
        if silent_if_usb and _identity_is_usb(identity):
            return _accept()
        bus = _identity_bus(identity)
        confirm_lines = list(extra_lines) if extra_lines else []
        confirm_lines += [
            f"Disk {disk_num}: {identity['model'] or '(unknown model)'}",
            "Size: " + f"{identity['size_gb']:.1f} GB"
            + (f"   Connection: {bus}" if bus else
               (f"   Interface: {identity['interface']}" if identity['interface'] else "")),
        ]
        if identity["serial"]:
            confirm_lines.append(f"Serial: {identity['serial']}")
        note = _identity_transport_note(identity)
        if note:
            confirm_lines.append("\n" + note)
        if data_loss_warning == "disk":         # the default: the whole disk is erased
            data_loss_warning = (f"EVERYTHING ON DISK {disk_num} WILL BE PERMANENTLY ERASED, "
                                 "INCLUDING ANY OTHER VOLUMES OR PARTITIONS ON IT. THIS CANNOT "
                                 "BE UNDONE.")
        if data_loss_warning:
            confirm_lines.append(f"\n\u26a0 {data_loss_warning}")
        ok = messagebox.askyesno(
            "Confirm drive",
            f"About to {action_desc}:\n\n"
            + "\n".join(confirm_lines) +
            "\n\nIs this the correct drive?\n\nReady to Proceed?",
            icon="warning",
        )
        if not ok:
            return False, identity["serial"]
        return _accept()

    def _confirm_exact_drive_windows_by_letter(self, letter: str, cached_disk_num,
                                                 action_desc: str,
                                                 extra_lines: Optional[list] = None,
                                                 data_loss_warning: Optional[str] = "disk",
                                                 silent: bool = False,
                                                 silent_if_usb: bool = False
                                                 ) -> Tuple[bool, int, str]:
        """Same as _confirm_exact_drive_windows, but starting from a drive
        letter (e.g. 'F:') instead of a disk number - resolves the letter
        to a physical disk index live first (never trusts a disk number
        captured at an earlier scan), then re-verifies and confirms that
        disk the same way. Returns (confirmed, disk_num, serial) - disk_num
        is None if the letter couldn't be resolved right now.

        cached_disk_num is the disk number captured whenever the drive
        list was last scanned (d.get("disk_num")), compared directly
        against the live-resolved one to catch the letter having been
        reassigned to a different physical disk since. This intentionally
        does NOT compare sizes the way _confirm_exact_drive_windows does
        for the raw-disk path: the drive letter's cached size is its
        filesystem/partition capacity, which is always smaller than
        Win32_DiskDrive's whole-disk size (it's missing Ventoy's ~32MB
        EFI partition, any reserved space, and filesystem overhead) - that
        comparison would flag a false mismatch on nearly every normal
        drive. A direct disk-number comparison sidesteps that entirely.

        silent: see _confirm_exact_drive_windows - used for Prepare's
        Update mode, where nothing destructive happens (only the small
        boot partition is rewritten; the data partition is untouched) and
        resolve_prepare_mode() has already independently re-verified this
        exact drive currently has an existing YUMI/Ventoy install on it
        before update mode is even chosen - so the disk-number check here
        still runs and still blocks on a mismatch, but there's no real
        decision left for the user to make.
        """
        disk_num, identity = _windows_disk_identity_by_letter(letter)
        if disk_num is None or identity is None:
            messagebox.showerror(
                "Could not verify drive",
                f"Could not re-check {letter} right now. Refusing to "
                "proceed for safety - refresh the drive list and try again.")
            return False, None, ""
        try:
            cached_num = int(cached_disk_num) if cached_disk_num not in (None, "") else None
        except (TypeError, ValueError):
            cached_num = None
        if cached_num is not None and cached_num != disk_num:
            messagebox.showerror(
                "Drive numbering changed",
                f"{letter} is now on Disk {disk_num}, but it was on Disk "
                f"{cached_num} when the drive list was last scanned. The "
                "disk numbering appears to have shifted - refresh the "
                "drive list and try again.")
            return False, None, ""
        confirmed, serial = self._confirm_exact_drive_windows(
            disk_num, 0, action_desc, extra_lines=extra_lines,
            data_loss_warning=data_loss_warning, silent=silent,
            silent_if_usb=silent_if_usb)
        if confirmed:
            fp = self.__dict__.get("_confirm_fps", {}).get(str(disk_num))
            if fp:
                self.__dict__.setdefault("_confirm_fps_by_letter", {})[_norm_letter(letter)] = fp
        return confirmed, disk_num, serial

    # ── Fingerprints of the drive the user confirmed (handed to the workers) ──
    def _fp_for_disk(self, disk_num) -> Optional[dict]:
        return self.__dict__.get("_confirm_fps", {}).get(str(disk_num))

    def _fp_for_letter(self, letter) -> Optional[dict]:
        return self.__dict__.get("_confirm_fps_by_letter", {}).get(_norm_letter(letter))

    def _fp_for_drive(self, d: Optional[dict]) -> Optional[dict]:
        """Fingerprint for a drive dict (Prepare/Wipe). Windows: the one captured
        by the confirm step; Linux: the one captured at scan time."""
        d = d or {}
        if not IS_WINDOWS:
            return d.get("fp")
        if d.get("unformatted") and d.get("phys_drive") not in (None, ""):
            return self._fp_for_disk(d.get("phys_drive"))
        return self._fp_for_letter(d.get("device", d.get("path", "")))

    def _fp_for_device(self, device, drive: Optional[dict] = None) -> Optional[dict]:
        """Fingerprint for a raw device (Windows disk number / Linux /dev path)."""
        if IS_WINDOWS:
            return self._fp_for_disk(device)
        d = drive or self.selected_drive or {}
        fp = d.get("fp")
        return fp if fp and str(d.get("device") or "") == str(device) else None

    def _refuse_if_protected(self, erase: bool, action: str) -> bool:
        """True (after telling the user why) if the selected drive is protected
        from `action`. erase=True: the action destroys the drive's contents
        (blocked for every protected drive). erase=False: it only rewrites the
        boot partition (blocked just while the system is running from it)."""
        d = self.selected_drive or {}
        why = d.get("protected")
        if not why or (not erase and why != "running"):
            return False
        if why == "running":
            messagebox.showwarning(
                "Drive in use",
                f"This is the drive the system is running from, so {action} is "
                "blocked - it would break the running system.\n\n"
                "You can still add and remove ISOs on it.")
        else:
            name = d.get("protected_by") or "YUMIDRV"
            what = ("an installed OS image (the APPND file)" if not d.get("lock_only")
                    else f"a {name} file")
            messagebox.showwarning(
                "Protected drive",
                f"This drive is locked against erasing: its main partition has {what}, "
                f"so {action} is blocked.\n\n"
                f"Delete the {name} file first if you really want to do this. Adding and "
                "removing ISOs and updating the bootloader still work.")
        return True

    def on_prepare_click(self, after_done=None):
        if self._refuse_if_busy(True):
            return
        d = self.selected_drive
        if not d:
            messagebox.showwarning("No drive", "Please select a drive first.")
            return
        mode = "update" if d.get("prepared") else "install"
        if mode == "install":
            if self._refuse_if_protected(True, "preparing (erasing) it"):
                return
        elif self._refuse_if_protected(False, "updating YUMI on it"):
            return
        if mode == "install":
            if not self._prepare_drive_dialog(d, "install", findings=self._systems_now(d)):
                return

        expected_serial = ""
        if IS_WINDOWS and d.get("unformatted"):
            action = "erase and prepare this drive"
            confirmed, expected_serial = self._confirm_exact_drive_windows(
                d.get("phys_drive"), d.get("total_gb", 0), action, silent_if_usb=True)
            if not confirmed:
                return
        elif IS_WINDOWS:
            device = d.get("device", d.get("path", ""))
            cur_label = d.get("label", "").strip()
            extra = [f"Currently: {device} \"{cur_label}\""] if cur_label else []
            if mode == "update":
                # Nothing destructive here - /U only rewrites the small boot
                # partition, the data partition is untouched - and
                # resolve_prepare_mode() re-verifies fresh at execution time
                # that this drive still actually has YUMI/Ventoy on it
                # before update mode is used at all. So just re-check the
                # disk number silently rather than asking the user to
                # confirm something there's no real decision to make about.
                confirmed, _disk_num, expected_serial = self._confirm_exact_drive_windows_by_letter(
                    device, d.get("disk_num", ""), "", data_loss_warning=None, silent=True)
            else:
                confirmed, _disk_num, expected_serial = self._confirm_exact_drive_windows_by_letter(
                    device, d.get("disk_num", ""), "erase and prepare this drive",
                    extra_lines=extra, silent_if_usb=True)
            if not confirmed:
                return

        if mode != "update":
            self._start_prepare_job(d, mode, expected_serial, on_done=after_done)
            return

        # Update mode: read the Ventoy version actually on the drive
        # before proceeding, so the user isn't updating blind - the
        # silent identity re-check above confirms it's still the same
        # physical disk, but says nothing about what version is already
        # on it. installed_ventoy_version() means a subprocess (a brief
        # self-managed mount on Linux, a PowerShell Get-Partition/
        # Get-Volume query on Windows) - can be a few hundred ms, so this
        # runs on a worker thread rather than blocking the Tk mainloop,
        # with prep_chk itself spinning to show something's happening
        # right where the user's attention already is.
        self._start_prep_chk_spinner()

        def worker():
            try:
                installed = installed_ventoy_version(d)
            except Exception:
                installed = None
            # The version comes from the small boot (EFI) partition; the data
            # partition is a separate read, and it is the one run_prepare uses
            # to decide update vs. erase. Check it here too (with retries, on
            # this worker thread) so an unreadable drive stops the update NOW.
            try:
                data_state = (probe_ventoy_bootloader(Path(d.get("path") or ""), attempts=4)
                              if d.get("path") else None)
            except Exception:
                data_state = None
            self.after(0, self._continue_update_after_version_check,
                       d, mode, expected_serial, installed, data_state)

        threading.Thread(target=worker, daemon=True).start()

    def _continue_update_after_version_check(self, d: dict, mode: str,
                                              expected_serial: str,
                                              installed: Optional[str],
                                              data_state: Optional[bool] = True):
        """Runs on the main thread once on_prepare_click()'s background
        installed_ventoy_version() read completes. Builds the version
        comparison line, shows the confirm dialog, and either proceeds
        to _start_prepare_job() or returns having started nothing."""
        self._stop_prep_chk_spinner()

        if not installed:
            # Backstop: never update a drive we can't confirm has Ventoy.
            messagebox.showerror(
                "YUMI",
                "Couldn't read a bootloader version from this drive, so it won't be updated.\n\n"
                "If this drive doesn't have Ventoy on it, use Prepare Drive (Wipe & Format) instead.")
            return

        if data_state is not True:
            messagebox.showerror(
                "YUMI",
                "YUMI can't read the existing YUMI/Ventoy files on this drive right now "
                "(it may be asleep or briefly unreadable), so the update was not started "
                "and nothing was changed.\n\nUnplug and replug the drive, wait a few "
                "seconds, then try again."
                if data_state is None else
                "The YUMI/Ventoy files that were on this drive aren't there anymore, so the "
                "update was not started and nothing was changed.\n\nUse Prepare Drive "
                "(Wipe & Format) if you want to set this drive up again.")
            return

        if not self._prepare_drive_dialog(d, "update", installed, self.packaged_ventoy_ver):
            return
        self._start_prepare_job(d, mode, expected_serial)

    def _prepare_drive_dialog(self, d: dict, mode: str, installed: Optional[str] = None,
                              packaged: Optional[str] = None,
                              findings: Optional[List[dict]] = None) -> bool:
        """Show PrepareDriveDialog for `d`. True when the user confirmed; the chosen
        options are then in the shared vtoy_* variables (and remembered)."""
        dev = d.get("device", d.get("path", "")) or ""
        if IS_WINDOWS and d.get("unformatted") and d.get("phys_drive") not in (None, ""):
            dev = f"Disk {d.get('phys_drive')}"
        total = d.get("total_gb", 0) or 0
        name = self._format_drive_label(d).split("  - not a YUMI")[0].strip() or dev
        # Secure Boot support always starts at its default (on) - the choice is per
        # run, never carried over from a previous drive or session.
        self.vtoy_nosb_var.set(False)
        vars_ = {"nosb": self.vtoy_nosb_var, "fs": self.vtoy_fs_var,
                 "reserve": self.vtoy_reserve_var, "reserve_fs": self.vtoy_reserve_fs_var}
        if mode == "install":
            bits = [dev, f"{total:.1f} GB" if total else ""]
            if not d.get("unformatted"):
                bits.append(f"{(d.get('used_gb', 0) or 0):.1f} GB used")
            dlg = PrepareDriveDialog(
                self, "install", name, "   \u00b7   ".join(b for b in bits if b), total, vars_,
                removable=bool(d.get("removable", True)), confirm_token="ERASE",
                unreadable=bool(d.get("unformatted")), findings=findings or [],
                erase_scope=drive_erase_scope(d, drive_mounted_roots(d)))
        else:
            cmp = _ventoy_cmp(installed, packaged)
            if packaged and cmp is not None and cmp < 0:
                vt = f"Installed: {installed}   \u2192   Bundled: {packaged}"
                action = "Update"
            elif packaged and cmp == 0:
                vt = f"Installed: {installed} (already current)"
                action = "Reinstall"
            elif packaged and cmp is not None and cmp > 0:
                vt = (f"Installed: {installed} is NEWER than the bundled {packaged}. "
                      "Continuing will replace it with the older bundled version.")
                action = "Replace"
            else:
                vt = f"Installed: {installed}" + (f"   Bundled: {packaged}" if packaged else "")
                action = "Update"
            org = d.get("org_root")
            note = (f"This drive's {org}/ theme and label are left as they are."
                    if org and org != "YUMI" else "The YUMI theme and config files are refreshed too.")
            dlg = PrepareDriveDialog(
                self, "update", name, "   \u00b7   ".join(b for b in (dev, f"{total:.1f} GB" if total else "") if b),
                total, vars_, version_text=vt, note_text=note, action_text=action)
        self.wait_window(dlg)
        if not dlg.result:
            return False
        try:
            if mode == "install":
                save_settings(prep_fs=self.vtoy_fs_var.get(),
                              prep_reserve_gb=self.vtoy_reserve_var.get(),
                              prep_reserve_fs=self.vtoy_reserve_fs_var.get())
        except Exception:
            ignored()
        return True

    def _reserve_mb_value(self) -> str:
        """The 'Reserve space (GB)' box converted to the whole MB (MiB) that
        the prepare job and Ventoy's own -r/R: flags take. Blank, zero or
        unparsable text means no reserved space ("0")."""
        raw = self.vtoy_reserve_var.get().strip()
        try:
            mb = int(round(float(raw) * 1024))
        except ValueError:
            return "0"
        return str(max(mb, 0))

    def _start_prepare_job(self, d: dict, mode: str, expected_serial: str, on_done=None):
        # The job rewrites the boot partition: drop every cached read and
        # orphan any read still in flight so nothing stale is shown after.
        self._vtoy_ver_gen += 1
        self._vtoy_ver_cache.clear()
        self._vtoy_ver_inflight.clear()
        body = {
            "device":     d.get("device", d.get("path", "")),
            "mode":       mode,
            "label":      "YUMI",
            "nosb":       self.vtoy_nosb_var.get(),
            "fs":         self.vtoy_fs_var.get(),
            "reserve_mb": self._reserve_mb_value(),
            "reserve_fs": self.vtoy_reserve_fs_var.get(),
            "expectedSerial": expected_serial,
            "fingerprint": self._fp_for_drive(d),
            # Organizing folder detected on the last scan ("YUMI", "UUI",
            # or None) - lets run_prepare recognize an update on a drive
            # that isn't ours (e.g. prepared by Universal USB Installer)
            # and leave its theme/label alone rather than overwriting them
            # with YUMI's own. Re-verified live against the disk on
            # Windows right before writing; used as-is on Linux since the
            # drive isn't mounted yet at that point in the flow.
            "org_root":   d.get("org_root"),
        }
        if d.get("unformatted"):
            body["phys_drive"]        = d.get("phys_drive")
        self._start_job(run_prepare, body,
           title=f"{'Updating' if mode=='update' else 'Preparing'} Drive…",
           on_done=on_done or self._refresh_drives_and_status)

    # ── Installed-Ventoy check on drive selection ──────────────────────────
    _VTOY_VER_TTL_OK   = 300   # seconds a successful read is trusted
    _VTOY_VER_TTL_FAIL = 20    # a failed read is retried sooner

    def _vtoy_ver_key(self, d: dict) -> tuple:
        return (self._autodl_drive_key(d), d.get("total_gb"))

    def _show_prep_widget(self, which: str, text: str = ""):
        """Swap what occupies the prep row: "button" (prep_chk),
        "label" (static version text) or "checking" (label + spinner)."""
        sp = self.prep_chk_spinner
        if self.prep_retry_lbl.winfo_manager():
            self.prep_retry_lbl.pack_forget()
        if self.prep_reinstall_lbl.winfo_manager():
            self.prep_reinstall_lbl.pack_forget()
        if which == "button":
            sp.stop()
            if self.prep_ver_lbl.winfo_manager():
                self.prep_ver_lbl.pack_forget()
            if not self.prep_chk.winfo_manager():
                self.prep_chk.pack(side="left", fill="x", expand=True, before=sp)
            return
        self.prep_ver_lbl.configure(text=text)
        if self.prep_chk.winfo_manager():
            self.prep_chk.pack_forget()
        if not self.prep_ver_lbl.winfo_manager():
            self.prep_ver_lbl.pack(side="left", fill="x", expand=True, before=sp)
        if which == "checking":
            sp.start()
        else:
            sp.stop()

    def _refresh_vtoy_version_ui(self, d: dict):
        """Called from _update_drive_info for a prepared drive. Uses the
        cached installed version if fresh, otherwise reads it on a worker
        thread (a mount on Linux / PowerShell on Windows - too slow for
        the Tk thread) and applies the result when it arrives."""
        key = self._vtoy_ver_key(d)
        ent = self._vtoy_ver_cache.get(key)
        if ent and time.time() < ent[1]:
            self._apply_vtoy_version_ui(d, ent[0])
            return
        if self._job_queue is not None:
            # Never touch the drive's boot partition mid-job; the job's
            # own completion refresh calls _update_drive_info again.
            self._show_prep_widget("label", "Bootloader version: checking after current task\u2026")
            self.prep_hint.configure(text="")
            return
        self._show_prep_widget("checking", "Checking bootloader version\u2026")
        self.prep_hint.configure(text="")
        if key in self._vtoy_ver_inflight:
            return
        self._vtoy_ver_inflight.add(key)
        gen = self._vtoy_ver_gen

        def worker():
            try:
                installed = installed_ventoy_version(d)
            except Exception:
                installed = None
            self.after(0, self._vtoy_ver_done, key, gen, installed)

        threading.Thread(target=worker, daemon=True).start()

    def _vtoy_ver_done(self, key: tuple, gen: int, installed: Optional[str]):
        self._vtoy_ver_inflight.discard(key)
        if gen != self._vtoy_ver_gen:
            return          # a prepare job started meanwhile - result may be stale
        ttl = self._VTOY_VER_TTL_OK if installed else self._VTOY_VER_TTL_FAIL
        self._vtoy_ver_cache[key] = (installed, time.time() + ttl)
        cur = self.selected_drive
        if cur and cur.get("prepared") and self._vtoy_ver_key(cur) == key:
            self._apply_vtoy_version_ui(cur, installed)

    def _apply_vtoy_version_ui(self, d: dict, installed: Optional[str]):
        """Update button only when the drive's Ventoy is OLDER than the
        bundled one; otherwise just show the installed version. If the
        installed version can't be read, there is NO button (fail closed):
        we can't confirm the drive has Ventoy, so a retry link is shown
        instead."""
        packaged = self.packaged_ventoy_ver
        cmp = _ventoy_cmp(installed, packaged)
        org = d.get("org_root")
        if org and org != "YUMI":
            how = f"Update bootloader only.\nThis drive's {org}/ theme and label\nare left as-is."
        else:
            how = "Update bootloader\nand YUMI theme on this drive."

        if installed and (not packaged or cmp is not None and cmp >= 0):
            if not packaged:
                txt = f"Bootloader {installed} installed"
            elif cmp == 0:
                txt = f"Bootloader {installed} installed \u2713 up to date"
            else:
                txt = f"Bootloader {installed} installed (newer than bundled {packaged})"
            self._show_prep_widget("label", txt)
            self.prep_hint.configure(text="")
            if packaged and cmp == 0:
                self.prep_reinstall_lbl.pack(anchor="w", pady=(2, 0))
            return

        if installed and cmp is not None and cmp < 0:
            self._show_prep_widget("button")
            self.prep_chk.configure(text="Update", fg=C["text"])
            self.prep_hint.configure(
                text=f"Bootloader {installed} on drive; {packaged} available\n{how}")
            return

        # Installed version unknown (or unparsable): never offer Update -
        # we can't confirm this drive actually has Ventoy on it.
        self._show_prep_widget("label", "Bootloader version unknown")
        self.prep_hint.configure(
            text="Couldn't read the bootloader on this drive,\nso Update is unavailable.")
        self.prep_retry_lbl.pack(anchor="w", pady=(2, 0))

    def _retry_vtoy_version(self):
        d = self.selected_drive
        if not d or not d.get("prepared"):
            return
        self._vtoy_ver_cache.pop(self._vtoy_ver_key(d), None)
        self._refresh_vtoy_version_ui(d)

    def _start_prep_chk_spinner(self):
        """Animates prep_chk_spinner (a fixed-size, anti-aliased
        breathing dot - see Spinner/_make_breath_frames - next to the
        button just clicked) while installed_ventoy_version() runs in
        the background - see on_prepare_click()'s update-mode branch.

        prep_chk's own label is set once to a static "Checking
        version…" here rather than being rewritten every animation tick
        with ASCII "|/-\\" frames - that per-tick text change was what
        used to bump the " | " divider and "Wipe & Format" button next
        to it; a single one-time label change plus a same-size dot
        spinner in its own reserved slot doesn't."""
        self._prep_chk_prev_text = self.prep_chk.cget("text")
        self.prep_chk.configure(text="Checking version…", state="disabled")
        self.prep_chk_spinner.start()

    def _stop_prep_chk_spinner(self):
        self.prep_chk_spinner.stop()
        self.prep_chk.configure(text=self._prep_chk_prev_text, state="normal")

    def _refresh_drives_and_status(self, post_callback=None):
        """Kick off polling - waits for udev to settle before refreshing."""
        # Grab (and clear) any device the just-finished job reported acting
        # on - e.g. run_prepare reporting a Ventoy-reassigned drive letter -
        # so the poll below reselects that drive rather than whatever was
        # selected before the job started. Cleared immediately so an
        # unrelated later refresh never reuses a stale target.
        target_device = self._last_job_device
        self._last_job_device = None
        # Held True for the duration of the retry sequence below - see
        # _poll_drive_changes for why the independent periodic poll timer
        # must stay out of the way until this settles.
        self._post_job_settling = True
        # Backstop: normally after_scan() below clears this once the retry
        # sequence finishes. But if this scan's token gets superseded by
        # some unrelated refresh_drives() call in the meantime (e.g. the
        # user hits the manual refresh button or toggles "Show all
        # drives"), _apply_drive_scan() drops it without ever calling
        # on_done - after_scan() would never run, leaving this stuck True
        # and the periodic poll permanently disabled. Force it clear well
        # after the retry sequence's own ~14s ceiling would have finished.
        self.after(20000, lambda: setattr(self, "_post_job_settling", False))
        self.after(1500, self._refresh_drives_poll, 0, post_callback, target_device)

    def _refresh_drives_poll(self, attempt: int, post_callback=None,
                             target_device: Optional[str] = None):
        """Poll list_drives until the partition appears mounted (max ~14 s).
        refresh_drives() now scans in the background, so the rest of this
        step runs as its on_done callback rather than right after calling
        it."""
        def after_scan():
            retrying = False
            try:
                d = self.selected_drive
                try:
                    mounted = d and bool(d.get("path") and Path(d["path"]).is_dir())
                except OSError:
                    mounted = False
                # If we were told to find a specific target_device (e.g.
                # Ventoy reassigned H: -> F:), don't stop just because
                # *some* drive ended up selected and mounted - that's often
                # index 0's unrelated drive, picked as a silent fallback
                # because F: hadn't shown up in list_drives() yet. Keep
                # polling until the target itself is actually found (or we
                # time out).
                target_missing = bool(target_device) and not self._last_match_found
                if (not mounted or target_missing) and attempt < 8:
                    retrying = True
                    self.after(1500, self._refresh_drives_poll, attempt + 1,
                               post_callback, target_device)
                    return
                # Mounted (or timed out) - do a final deep status re-read
                if d:
                    try:
                        self._refresh_drive_data(d)
                    except Exception:
                        ignored()
                    self._update_drive_info(d)
                self.refresh_installed()
                if post_callback:
                    post_callback()
            finally:
                # Retry sequence is done (or we're mid-retry and a further
                # after_scan call is already scheduled to re-check this) -
                # either way it's now safe to let the independent periodic
                # poll (_poll_drive_changes) resume. Wrapped in finally so
                # an unexpected exception anywhere above can't leave this
                # stuck True and permanently disable that poll.
                if not retrying:
                    self._post_job_settling = False

        self.refresh_drives(on_done=after_scan, match_device=target_device)

    def _drive_pending_work(self, d: Optional[dict]):
        """(auto-download items, Add Multiple items) for drive d that a wipe would orphan:
        anything queued or downloading, and copies not yet started. Finished items and copies
        already running are left alone."""
        key = self._autodl_drive_key(d)
        dl = [it for it in getattr(self, "_autodl_queue", [])
              if it.get("drive_key") == key and it.get("state") != "done"]
        cp = [it for it in getattr(self, "_drop_queue", [])
              if it.get("drive_key") == key and it.get("state") == "queued"]
        return dl, cp

    def _clear_pending_work_for_wipe(self, d: Optional[dict]) -> int:
        """Drop drive d's queued downloads/copies because its contents are being erased. Active
        downloads are cancelled (their partial files die with the wipe); other drives' queues
        are untouched."""
        dl, cp = self._drive_pending_work(d)
        for item in dl:
            ev = item.get("cancel_event")
            if ev is not None:
                ev.set()
            self._autodl_active.pop(id(item), None)
            self._autodl_by_id.pop(id(item), None)
            try:
                item["row"].destroy()
            except Exception:
                ignored()
            if item in self._autodl_queue:
                self._autodl_queue.remove(item)
        for item in cp:
            try:
                item["row"].destroy()
            except Exception:
                ignored()
            if item in self._drop_queue:
                self._drop_queue.remove(item)
        if dl or cp:
            self._update_autodl_empty_hint()
            self._update_drop_empty_hint()
            self._autodl_update_summary()
            self._refresh_tab_strip()
        return len(dl) + len(cp)

    def on_wipe_click(self):
        if self._refuse_if_busy(True):
            return
        d = self.selected_drive
        if not d:
            messagebox.showwarning("No drive", "Please select a drive first.")
            return
        if self._refuse_if_protected(True, "wiping & formatting it"):
            return
        if d.get("unformatted"):
            messagebox.showwarning(
                "Unformatted drive",
                "This disk has no partitions yet. Use Prepare Drive first "
                "to partition and format it.",
            )
            return

        label_dlg = Toplevel(self)
        label_dlg.title("Wipe & Format")
        label_dlg.configure(bg=C["bg"])
        label_dlg.resizable(False, False)
        label_dlg.grab_set()
        label_var = tk.StringVar(value="USB")

        tk.Label(label_dlg,
                 text="Wipe & format drive as exFAT\n\nVolume label (max 11 chars):",
                 bg=C["bg"], fg=C["text"], font=UF(10), justify="left").pack(padx=20, pady=(16, 6))
        lbl_entry = Entry(label_dlg, textvariable=label_var,
                          bg=C["entry_bg"], fg=C["text"], insertbackground=C["text"],
                          font=UF(11), width=16, relief="flat", bd=4)
        lbl_entry.pack(padx=20, pady=(0, 12))
        lbl_entry.focus_set()
        lbl_entry.icursor("end")

        result = {"go": False, "label": "USB"}

        def _validate_label(val):
            import re as _re
            return bool(val) and len(val) <= 11 and not _re.search(r'[\\/:*?"<>|]', val)

        btn_row = tk.Frame(label_dlg, bg=C["bg"])
        btn_row.pack(pady=(0, 16))

        def _go(event=None):
            lbl = label_var.get().strip() or "USB"
            if not _validate_label(lbl):
                messagebox.showwarning("Invalid label",
                                       "Label must be 1–11 characters and contain no \\ / : * ? \" < > |",
                                       parent=label_dlg)
                return
            result["label"] = lbl
            result["go"] = True
            label_dlg.destroy()

        def _cancel(event=None):
            label_dlg.destroy()

        tk.Button(btn_row, highlightthickness=0, text="Cancel", command=_cancel,
                  bg=C["panel2"], fg=C["muted"], relief="flat",
                  font=UF(10), padx=12, pady=4).pack(side="left", padx=6)
        tk.Button(btn_row, highlightthickness=0, text="Wipe & Format", command=_go,
                  bg=C["danger"], fg="white", relief="flat",
                  font=UF(10, "bold"), padx=12, pady=4).pack(side="left", padx=6)

        label_dlg.bind("<Return>", _go)
        label_dlg.bind("<Escape>", _cancel)
        label_dlg.update_idletasks()
        try:
            rx = self.winfo_rootx() + self.winfo_width()  // 2 - label_dlg.winfo_width()  // 2
            ry = self.winfo_rooty() + self.winfo_height() // 2 - label_dlg.winfo_height() // 2
            label_dlg.geometry(f"+{rx}+{ry}")
        except Exception:
            ignored()
        self.wait_window(label_dlg)

        if not result["go"]:
            return

        drive_name = d.get("label") or d.get("device") or d.get("path") or "the drive"
        device = d.get("device", d.get("path", ""))
        findings = self._systems_now(d)
        sys_lines = systems_warning_lines(findings)
        if any(f.get("system") for f in findings):
            sys_lines.append(systems_erase_sentence(findings))

        disk_num = d.get("disk_num", "")
        expected_serial = ""
        if IS_WINDOWS:
            cur_label = d.get("label", "").strip()
            extra = list(sys_lines)
            extra += [f"Currently: {device} \"{cur_label}\""] if cur_label else []
            _dl, _cp = self._drive_pending_work(d)
            if _dl or _cp:
                extra.append(f"{len(_dl) + len(_cp)} queued download/copy item(s) for this "
                             "drive will be cleared.")
            confirmed, disk_num, expected_serial = self._confirm_exact_drive_windows_by_letter(
                device, d.get("disk_num", ""),
                f"wipe and format this drive as exFAT with label \"{result['label']}\"",
                extra_lines=extra)
            ok = confirmed
        else:
            _dl, _cp = self._drive_pending_work(d)
            _n = len(_dl) + len(_cp)
            _q = (f"\n\n{_n} queued download/copy item(s) for this drive will be cleared."
                  if _n else "")
            ok = messagebox.askyesno(
                "Confirm wipe",
                ("\n".join(sys_lines) + "\n\n" if sys_lines else "") +
                f"This permanently erases {disk_erase_words(d, drive_mounted_roots(d))}.\n\n"
                f"The disk is then formatted as one exFAT drive with label "
                f"\"{result['label']}\"." + _q + "\n\n"
                "This cannot be undone. Are you sure?",
                icon="warning",
            )
        if not ok:
            return
        if not self._confirm_systems_typed(d, findings, "wipe and format it"):
            return
        _cleared = self._clear_pending_work_for_wipe(d)
        if _cleared:
            self._autodl_log(None, f"Cleared {_cleared} queued item(s) for the drive being wiped.", "warn")

        self._start_job(run_wipe, {
            "device":         device,
            "diskNum":        disk_num,
            "expectedSerial": expected_serial,
            "fingerprint":    self._fp_for_drive(d),
            "label":          result["label"],
            "fs":             "exFAT",
        }, title="Wiping & formatting drive…",
           # Same settle-and-re-read path Prepare uses: a bare rescan right after the format can
           # still see the old state (or a not-yet-mounted drive), leaving the tabs and status
           # showing "prepared" for a drive that has just been erased.
           on_done=self.refresh_drives)

    # ── Install ────────────────────────────────────────────────────────────────

    def do_install(self):
        if self._refuse_if_busy(False):
            return
        d = self.selected_drive
        if not d:
            messagebox.showwarning("No drive", "Select a USB drive first.")
            return
        if not d.get("prepared"):
            # Same flow as the Prepare Drive button (protected-drive checks, options +
            # confirmation dialog, live identity re-check), then carry on with the install.
            self.on_prepare_click(after_done=lambda: self._refresh_drives_and_status(
                post_callback=self.do_install))
            return
        if not self.iso_path:
            messagebox.showwarning("No ISO", "Browse for an ISO file first.")
            return
        if not self.selected_distro:
            messagebox.showwarning("No distro",
                                   "Select a distro from the list (or select 'Unlisted ISOs').")
            return

        distro   = self.selected_distro
        iso_name = Path(self.iso_path).name
        category = distro.get("cat", "Linux-ISOs")

        if category == "Windows-On-VHD":
            self._start_job(run_vhd_install, {
                "drive":      d.get("path") or d.get("device", ""),
                "volumeId":   d.get("vol_id"),
                "isoName":    iso_name,
                "isoPath":    self.iso_path,
                "distroName": distro.get("name", ""),
                "vhdSizeMb":  self.vhd_size_mb_var.get(),
            }, title=f"Installing {iso_name} to VHD…",
               on_done=self._refresh_installed_after_change)
        else:
            self._start_job(run_install, {
                "drive":      d.get("path") or d.get("device", ""),
                "volumeId":   d.get("vol_id"),
                "isoName":    iso_name,
                "category":   category,
                "distroName": distro.get("name", ""),
                "isoPath":    self.iso_path,
                "persistMb":  (int(self.persist_live_var.get())
                               if getattr(self, "_persist_type", "casper") == "live"
                               else self.persist_mb_var.get()
                               ) if self.persist_var.get() else 0,
            }, title=f"Installing {iso_name}…",
               on_done=self._refresh_installed_after_change)

    # ── Installed panel ────────────────────────────────────────────────────────

    def _refresh_installed_after_change(self):
        """Use after a job that modified the drive (install/remove) so the
        cached _installed list (and Ready/used-space status) reflects the
        change, rather than rendering the now-stale cache."""
        d = self.selected_drive
        if d:
            self._refresh_drive_data(d)
            self._update_drive_info(d)
        self.refresh_installed()

    def _on_installed_search(self):
        """Redraw shortly after typing stops (the rows are rebuilt each time)."""
        q = self.installed_search_var.get().strip()
        if q:
            if not self._search_clear.winfo_manager():
                self._search_clear.pack(side="left", before=self._search_count)
        else:
            self._search_clear.pack_forget()
        if self._search_after is not None:
            try:
                self.after_cancel(self._search_after)
            except Exception:
                ignored()
        self._search_after = self.after(150, self._search_redraw)

    def _search_redraw(self):
        self._search_after = None
        self.refresh_installed()

    def _set_search_count(self, shown: int, total: int):
        q = self.installed_search_var.get().strip() if hasattr(self, "installed_search_var") else ""
        if not hasattr(self, "_search_count"):
            return
        self._search_count.configure(
            text="" if not q or not total else (f"{shown} of {total}" if shown else "No matches"))

    def _on_installed_sort(self, event=None):
        label = self.installed_sort_var.get()
        mode = next((k for k, v in self._sort_labels.items() if v == label), "name")
        if mode == self._installed_sort:
            return
        self._installed_sort = mode
        _SETTINGS["installed_sort"] = mode
        save_settings(installed_sort=mode)
        self.refresh_installed()

    def refresh_installed(self):
        for widget in self.installed_frame.winfo_children():
            widget.destroy()
        self._set_search_count(0, 0)

        d = self.selected_drive
        if not d:
            tk.Label(self.installed_frame, text="Select a drive to see installed ISOs.",
                     bg=C["bg"], fg=C["muted"], font=UF(10)).pack(pady=30)
            return

        details = d.get("_installed")
        if details is None:
            tk.Label(self.installed_frame,
                     text="Drive not mounted or not accessible.",
                     bg=C["bg"], fg=C["muted"], font=UF(10)).pack(pady=30)
            return

        if not details:
            tk.Label(self.installed_frame, text="No ISOs installed on this drive.",
                     bg=C["bg"], fg=C["muted"], font=UF(10)).pack(pady=30)
            return

        query = self.installed_search_var.get() if hasattr(self, "installed_search_var") else ""
        shown = filter_installed(sort_installed(details, getattr(self, "_installed_sort", "name")),
                                 query)
        self._set_search_count(len(shown), len(details))
        if not shown:
            tk.Label(self.installed_frame, text="Nothing here matches your search.",
                     bg=C["bg"], fg=C["muted"], font=UF(10)).pack(pady=30)
            return

        canvas    = tk.Canvas(self.installed_frame, bg=C["bg"], highlightthickness=0)
        scrollbar = tk.Scrollbar(self.installed_frame, command=canvas.yview)
        # scrollbar is packed/unpacked on demand in _update_installed_scroll
        # below, not packed here - so a short install list with room to
        # spare doesn't grow a scrollbar it doesn't need.
        canvas.pack(side="left", fill="both", expand=True)
        canvas.configure(yscrollcommand=scrollbar.set)
        inner = tk.Frame(canvas, bg=C["bg"])
        inner_win = canvas.create_window((0, 0), window=inner, anchor="nw")

        def _update_installed_scroll(_e=None):
            canvas.configure(scrollregion=canvas.bbox("all"))
            bbox = canvas.bbox("all")
            content_h = (bbox[3] - bbox[1]) if bbox else 0
            avail_h = canvas.winfo_height()
            if content_h > avail_h:
                scrollbar.pack(side="right", fill="y")
            else:
                scrollbar.pack_forget()
                canvas.yview_moveto(0)
        inner.bind("<Configure>", _update_installed_scroll)
        # Keep the inner frame's width pinned to the canvas viewport instead
        # of letting it size to its widest child - otherwise a long filename
        # or a wide button row can push the frame wider than the window and
        # everything past the right edge is simply clipped with no way to
        # reach it (the scrollbar here is vertical-only). This also makes
        # the name_label wraplength below track live window resizes.
        name_labels: list[tk.Label] = []
        def _on_canvas_resize(e):
            canvas.itemconfigure(inner_win, width=e.width)
            wrap = max(80, e.width - scaled(24))
            for lbl in name_labels:
                lbl.configure(wraplength=wrap)
            _update_installed_scroll()
        canvas.bind("<Configure>", _on_canvas_resize)

        _attach_wheel_scroll(canvas)

        drive_path = Path(d.get("path") or d.get("device", ""))

        for item in shown:
            cat   = item["category"]
            fname = item["filename"]
            entry = item["installedLine"]
            icon  = CAT_ICONS.get(cat, "\u25cb")
            row   = tk.Frame(inner, bg=C["panel"], pady=6,
                             highlightthickness=1, highlightbackground=C["border"])
            row.pack(fill="x", pady=2)

            # ── Top line: icon + filename (+ persist marker), category ──────
            top = tk.Frame(row, bg=C["panel"])
            top.pack(fill="x", padx=8)

            label_text = f"  {icon}  {fname}"
            if item.get("persist"):
                # 💾 renders natively on Windows; on Linux use ⊙ (U+2299), which
                # is in every font and visually suggests a disk/persistence slot
                # (mirrors the same platform check in render_distro_list).
                label_text += "  💾" if IS_WINDOWS else "  ⊙"
            tk.Label(top, text=cat, bg=C["panel"], fg=C["muted"],
                     font=UF(9)).pack(side="right", padx=(8, 0))
            name_lbl = tk.Label(top, text=label_text, bg=C["panel"], fg=C["text"],
                                 font=UF(10), anchor="w", justify="left")
            name_lbl.pack(side="left", fill="x", expand=True)
            name_labels.append(name_lbl)

            # ── Bottom line: action buttons, right-aligned ───────────────────
            actions = tk.Frame(row, bg=C["panel"])
            actions.pack(fill="x", padx=8, pady=(6, 0))

            _rm = self._lockable(styled_button(actions, "✕ Remove",
                          command=lambda e=entry: self.do_remove(e),
                          danger=True, small=True))
            _rm.pack(side="right")
            if getattr(self, "_job_ui_locked", False):
                _rm.configure(state="disabled")

            vm_disk   = yumi_root(drive_path) / cat / f"{Path(fname).stem}.vm.qcow2"
            vm_label  = "💿 Boot HD Image" if _vm_disk_installed(vm_disk) else "🖥 Install to VM"
            styled_button(actions, vm_label,
                          command=lambda it=item: self.on_vm_boot_click(it),
                          small=True).pack(side="right", padx=(0, 6))
            styled_button(actions, "▶ Run in QEMU",
                          command=lambda it=item: self.on_run_qemu_click(it),
                          small=True).pack(side="right", padx=(0, 6))

        # Prime the wraplength/width immediately - <Configure> won't have
        # fired yet on first build, and canvas.winfo_width() is still the
        # 1x1 default until the window has been drawn at least once.
        self.installed_frame.update_idletasks()
        _on_canvas_resize(type("_E", (), {"width": canvas.winfo_width()})())
        _update_installed_scroll()

    def _vm_options_dialog(self, item: dict, default_cores: int, default_mem: int,
                           vm_exists: bool) -> Optional[dict]:
        """Same shape as _boot_options_dialog, for the persistent
        Install-to-VM flow: adds a disk-size field (only meaningful while
        creating a fresh .vm.qcow2) and, when one already exists for this
        ISO, a way to discard it and reinstall instead of always silently
        resuming it."""
        dlg = Toplevel(self)
        dlg.title(f"VM Options - {item['filename']}")
        dlg.configure(bg=C["bg"])
        dlg.resizable(False, False)
        dlg.grab_set()

        body = tk.Frame(dlg, bg=C["bg"])
        body.pack(padx=20, pady=16, fill="both")

        status_text = ("An existing VM disk was found for this ISO - it "
                       "will boot straight into the installed OS." if vm_exists else
                       "No completed VM install found for this ISO (or one "
                       "was started and left unfinished) - a fresh disk "
                       "will be created and the installer will boot from "
                       "the ISO.")
        tk.Label(body, text=status_text, bg=C["bg"], fg=C["muted"], font=UF(9),
                 wraplength=320, justify="left").pack(fill="x", pady=(0, 10))

        def row(label_text):
            r = tk.Frame(body, bg=C["bg"])
            r.pack(fill="x", pady=4)
            tk.Label(r, text=label_text, bg=C["bg"], fg=C["text"],
                     font=UF(10), width=16, anchor="w").pack(side="left")
            return r

        r0 = row("Disk size (GB):")
        size_var = StringVar(value="40")
        size_entry = Entry(r0, textvariable=size_var, width=6, bg=C["entry_bg"],
                           fg=C["text"], relief="flat")
        size_entry.pack(side="left")

        reset_var = BooleanVar(value=False)
        if vm_exists:
            size_entry.configure(state="disabled")

            def _on_reset_toggle():
                size_entry.configure(state="normal" if reset_var.get() else "disabled")

            r_reset = tk.Frame(body, bg=C["bg"])
            r_reset.pack(fill="x", pady=(0, 8))
            tk.Checkbutton(r_reset, text="Discard existing VM disk and reinstall from scratch",
                          variable=reset_var, command=_on_reset_toggle,
                          bg=C["bg"], fg=C["text"], selectcolor=C["panel2"],
                          font=UF(10)).pack(side="left")

        vga_var = StringVar(value="std")
        r1 = row("Video device:")
        ttk.Combobox(r1, textvariable=vga_var, state="readonly", width=14,
                     values=["std", "virtio-vga", "qxl"]).pack(side="left")

        accel_var = StringVar(value="auto")
        r2 = row("Acceleration:")
        ttk.Combobox(r2, textvariable=accel_var, state="readonly", width=14,
                     values=["auto", "force hardware", "force software"]).pack(side="left")

        cores_var = StringVar(value=str(default_cores))
        r3 = row("CPU cores:")
        Entry(r3, textvariable=cores_var, width=6, bg=C["entry_bg"],
              fg=C["text"], relief="flat").pack(side="left")

        mem_var = StringVar(value=str(default_mem))
        r4 = row("RAM (MB):")
        Entry(r4, textvariable=mem_var, width=8, bg=C["entry_bg"],
              fg=C["text"], relief="flat").pack(side="left")

        result = {"ok": False}

        def _launch(event=None):
            result["ok"] = True
            dlg.destroy()

        def _cancel(event=None):
            dlg.destroy()

        btn_row = tk.Frame(dlg, bg=C["bg"])
        btn_row.pack(pady=(4, 16))
        tk.Button(btn_row, highlightthickness=0, text="Cancel", command=_cancel,
                  bg=C["panel2"], fg=C["muted"], relief="flat",
                  font=UF(10), padx=12, pady=4).pack(side="left", padx=6)
        tk.Button(btn_row, highlightthickness=0, text="Launch", command=_launch,
                  bg=C["accent"], fg=C["bg"], relief="flat",
                  font=UF(10, "bold"), padx=12, pady=4).pack(side="left", padx=6)

        dlg.bind("<Return>", _launch)
        dlg.bind("<Escape>", _cancel)
        dlg.wait_window()

        if not result["ok"]:
            return None

        try:
            cores = max(1, int(cores_var.get()))
        except ValueError:
            cores = default_cores
        try:
            mem_mb = max(256, int(mem_var.get()))
        except ValueError:
            mem_mb = default_mem
        try:
            disk_size_gb = max(4, int(size_var.get()))
        except ValueError:
            disk_size_gb = 40

        return {
            "vga":          vga_var.get(),
            "accel_mode":   accel_var.get(),
            "cores":        cores,
            "mem_mb":       mem_mb,
            "disk_size_gb": disk_size_gb,
            "reset_disk":   reset_var.get(),
        }

    def _boot_options_dialog(self, item: dict, default_cores: int, default_mem: int) -> Optional[dict]:
        """Lets adjustable per-boot QEMU options be tuned instead of hardcoded -
        different ISOs have already needed different video devices/kernel
        params (see: Ubuntu 26.04 vs older releases), so exposing these
        avoids another round of code changes for the next distro quirk."""
        dlg = Toplevel(self)
        dlg.title(f"Boot Options - {item['filename']}")
        dlg.configure(bg=C["bg"])
        dlg.resizable(False, False)
        dlg.grab_set()

        body = tk.Frame(dlg, bg=C["bg"])
        body.pack(padx=20, pady=16, fill="both")

        def row(label_text):
            r = tk.Frame(body, bg=C["bg"])
            r.pack(fill="x", pady=4)
            tk.Label(r, text=label_text, bg=C["bg"], fg=C["text"],
                     font=UF(10), width=16, anchor="w").pack(side="left")
            return r

        vga_var = StringVar(value="std")
        r1 = row("Video device:")
        ttk.Combobox(r1, textvariable=vga_var, state="readonly", width=14,
                     values=["std", "virtio-vga", "qxl"]).pack(side="left")

        accel_var = StringVar(value="auto")
        r2 = row("Acceleration:")
        ttk.Combobox(r2, textvariable=accel_var, state="readonly", width=14,
                     values=["auto", "force hardware", "force software"]).pack(side="left")

        cores_var = StringVar(value=str(default_cores))
        r3 = row("CPU cores:")
        Entry(r3, textvariable=cores_var, width=6, bg=C["entry_bg"],
              fg=C["text"], relief="flat").pack(side="left")

        mem_var = StringVar(value=str(default_mem))
        r4 = row("RAM (MB):")
        Entry(r4, textvariable=mem_var, width=8, bg=C["entry_bg"],
              fg=C["text"], relief="flat").pack(side="left")

        append_var = StringVar(value="")
        r5 = row("Extra kernel params:")
        Entry(r5, textvariable=append_var, width=28, bg=C["entry_bg"],
              fg=C["text"], relief="flat").pack(side="left")
        add_tooltip(r5, "Appended to the boot command line, e.g. nomodeset")

        persist_var = BooleanVar(value=bool(item.get("persist")))
        if item.get("persist"):
            r6 = tk.Frame(body, bg=C["bg"])
            r6.pack(fill="x", pady=(8, 0))
            tk.Checkbutton(r6, text="Use persistence file", variable=persist_var,
                          bg=C["bg"], fg=C["text"], selectcolor=C["panel2"],
                          font=UF(10)).pack(side="left")

        result = {"ok": False}

        def _launch(event=None):
            result["ok"] = True
            dlg.destroy()

        def _cancel(event=None):
            dlg.destroy()

        btn_row = tk.Frame(dlg, bg=C["bg"])
        btn_row.pack(pady=(4, 16))
        tk.Button(btn_row, highlightthickness=0, text="Cancel", command=_cancel,
                  bg=C["panel2"], fg=C["muted"], relief="flat",
                  font=UF(10), padx=12, pady=4).pack(side="left", padx=6)
        tk.Button(btn_row, highlightthickness=0, text="Launch", command=_launch,
                  bg=C["accent"], fg=C["bg"], relief="flat",
                  font=UF(10, "bold"), padx=12, pady=4).pack(side="left", padx=6)

        dlg.bind("<Return>", _launch)
        dlg.bind("<Escape>", _cancel)
        dlg.wait_window()

        if not result["ok"]:
            return None

        try:
            cores = max(1, int(cores_var.get()))
        except ValueError:
            cores = default_cores
        try:
            mem_mb = max(256, int(mem_var.get()))
        except ValueError:
            mem_mb = default_mem

        return {
            "vga":         vga_var.get(),
            "accel_mode":  accel_var.get(),
            "cores":       cores,
            "mem_mb":      mem_mb,
            "extra_append": append_var.get().strip(),
            "use_persist": persist_var.get(),
        }

    def _ensure_qemu_then(self, drive_path: Path, on_ready):
        """Runs on_ready() once qemu-system-x86_64 is confirmed available
        for drive_path - either right away, or after successfully walking
        the user through the Windows download-and-install flow. Shared by
        Test Boot and Install to VM, which both need this exact check."""
        if _find_qemu_binary(drive_path):
            on_ready()
            return
        if IS_WINDOWS:
            if messagebox.askyesno(
                "QEMU not found",
                "No qemu-system-x86_64 was found on your PATH or on the "
                "selected drive.\n\n"
                f"Download QEMU (~150 MB) and install it to "
                f"{drive_path}\\PortableEMU\\qemu-windows now?",
            ):
                def _on_portableemu_done():
                    # Re-check rather than trust rc: the job already logged
                    # the specific failure reason if any, this just decides
                    # whether to auto-continue into the options dialog.
                    if _find_qemu_binary(drive_path):
                        on_ready()

                self._start_job(run_download_portableemu, {
                    "drive_path": str(drive_path),
                    "volumeId":   self._vol_id_for_path(drive_path),
                }, title="Downloading PortableEMU (QEMU)…",
                   on_done=_on_portableemu_done, cancelable=True)
            return
        messagebox.showwarning(
            "QEMU not found",
            "No qemu-system-x86_64 was found on your PATH or on the "
            "selected drive's PortableEMU folder.\n\n" + _qemu_install_hint(),
        )

    def on_run_qemu_click(self, item: dict):
        d = self.selected_drive
        if not d:
            return
        drive_path = Path(d.get("path") or d.get("device", ""))
        cat_dir    = yumi_root(drive_path) / item["category"]
        iso_path   = cat_dir / item["filename"]
        persist_file = (str(cat_dir / item["backendFile"])
                        if item.get("persist") else None)

        if not iso_path.is_file():
            messagebox.showwarning("ISO not found",
                                   f"Couldn't find {iso_path} - is the drive still connected?")
            return

        self._ensure_qemu_then(
            drive_path,
            lambda: self._launch_qemu_boot(item, iso_path, drive_path, persist_file))

    def on_vm_boot_click(self, item: dict):
        d = self.selected_drive
        if not d:
            return
        drive_path = Path(d.get("path") or d.get("device", ""))
        cat_dir    = yumi_root(drive_path) / item["category"]
        iso_path   = cat_dir / item["filename"]

        if not iso_path.is_file():
            messagebox.showwarning("ISO not found",
                                   f"Couldn't find {iso_path} - is the drive still connected?")
            return

        vm_disk = cat_dir / f"{iso_path.stem}.vm.qcow2"
        self._ensure_qemu_then(
            drive_path,
            lambda: self._launch_vm_boot(item, iso_path, drive_path, vm_disk))

    def _launch_vm_boot(self, item: dict, iso_path: Path, drive_path: Path, vm_disk: Path):
        default_cores, default_mem = _cpu_ram_autodetect()
        vm_exists = _vm_disk_installed(vm_disk)
        opts = self._vm_options_dialog(item, default_cores, default_mem, vm_exists)
        if opts is None:
            return

        self._start_job(run_vm_boot_qemu, {
            "iso_path":     str(iso_path),
            "drive_path":   str(drive_path),
            "volumeId":     self._vol_id_for_path(drive_path),
            "vm_disk":      str(vm_disk),
            "reset_disk":   opts["reset_disk"],
            "disk_size_gb": opts["disk_size_gb"],
            "vga":          opts["vga"],
            "accel_mode":   opts["accel_mode"],
            "cores":        opts["cores"],
            "mem_mb":       opts["mem_mb"],
        }, title=f"{'Installing' if (opts['reset_disk'] or not vm_exists) else 'Booting'} "
                 f"{item['filename']} in a VM…",
           on_done=self.refresh_installed, cancelable=True)

    def _launch_qemu_boot(self, item: dict, iso_path: Path, drive_path: Path,
                          persist_file: Optional[str]):
        default_cores, default_mem = _cpu_ram_autodetect()
        opts = self._boot_options_dialog(item, default_cores, default_mem)
        if opts is None:
            return

        self._start_job(run_test_boot_qemu, {
            "iso_path": str(iso_path),
            "drive_path": str(drive_path),
            "volumeId": self._vol_id_for_path(drive_path),
            "persist_file": persist_file if opts["use_persist"] else None,
            "vga": opts["vga"],
            "accel_mode": opts["accel_mode"],
            "cores": opts["cores"],
            "mem_mb": opts["mem_mb"],
            "extra_append": opts["extra_append"],
        }, title=f"Booting {item['filename']} in QEMU…", cancelable=True)

    def do_remove(self, entry: str):
        if self._refuse_if_busy(False):
            return
        d = self.selected_drive
        ok = messagebox.askyesno(
            "Confirm removal",
            f"Remove {Path(entry.replace(chr(92), '/')).name} from {drive_volume_name(d)}?\n\n"
            "Only this file (and its persistence file, if it has one) is deleted, and its "
            "entry goes from the boot menu. Your other ISOs and files stay as they are.")
        if not ok:
            return
        drive_path = d.get("path") or d.get("device", "")
        self._start_job(run_remove, {"drive": drive_path, "entry": entry,
                                     "volumeId": (d or {}).get("vol_id")},
                        title=f"Removing {entry}…", on_done=self._refresh_installed_after_change)

    # ── Job runner ─────────────────────────────────────────────────────────────

    # ── One job at a time ─────────────────────────────────────────────────────
    # Every one-off job (Prepare, Update, Wipe, OS Image, backup, restore, ...) shares one
    # progress panel, one message queue and one finish handler, so only one may run.

    def _queue_work_running(self) -> bool:
        """True while Add Multiple copies or Auto Download downloads are writing to a drive
        (or are queued to start as part of a run)."""
        for it in (getattr(self, "_drop_queue", None) or []):
            if isinstance(it, dict) and (it.get("state") == "running"
                                         or (it.get("state") == "queued" and it.get("go"))):
                return True
        return bool(getattr(self, "_autodl_active", None))

    def _exclusive_job_running(self) -> bool:
        return self._job_queue is not None and getattr(self, "_job_exclusive", False)

    def _busy_message(self, exclusive: bool = True) -> Optional[str]:
        if self._job_queue is not None:
            what = (getattr(self, "_job_title", "") or "another task").rstrip("…. ")
            return (f"YUMI is still working on: {what}.\n\n"
                    "Wait for it to finish, then try again. YUMI runs one task at a time "
                    "so two jobs never change a drive at once.")
        if exclusive and self._queue_work_running():
            return ("Copies or downloads in the Add Multiple / Auto Download queue are still "
                    "writing to a drive.\n\nLet them finish (or stop them) first, then try "
                    "again.")
        return None

    def _refuse_if_busy(self, exclusive: bool = True) -> bool:
        """Call at the top of a button handler, before any dialogs. Returns True (and tells
        the user why) if the action must wait."""
        msg = self._busy_message(exclusive)
        if msg:
            messagebox.showinfo("YUMI - one task at a time", msg)
            return True
        return False

    def _set_job_lock(self, locked: bool):
        """Lock the drive picker and the drive-changing buttons while a job runs."""
        self._job_ui_locked = locked
        try:
            self.drive_combo.configure(state="disabled" if locked else "readonly")
        except Exception:
            ignored()
        alive = []
        for b in list(getattr(self, "_job_lock_btns", [])):
            try:
                if b.winfo_exists():
                    b.configure(state="disabled" if locked else "normal")
                    alive.append(b)
            except Exception:
                ignored()
        self._job_lock_btns = alive   # rows rebuilt by Manage Installed drop their old buttons
        self._refresh_wipe_btn_state()
        self._refresh_status_chip()

    def _refresh_status_chip(self, d: Optional[dict] = None):
        chip = getattr(self, "_status_chip", None)
        if chip is None:
            return
        d = d if d is not None else self.selected_drive
        text, fg, bg, tip = _status_chip_words(d, busy=getattr(self, "_job_ui_locked", False))
        if not text:
            chip.pack_forget()
            return
        chip.configure(text=text, fg=C.get(fg, fg), bg=C.get(bg, bg))
        tipobj = getattr(self, "_status_chip_tip", None)
        if tipobj is not None:
            tipobj.text = tip
        if not chip.winfo_manager():
            chip.pack(side="right")

    def _refresh_wipe_btn_state(self, d: Optional[dict] = None):
        """Wipe & Format is greyed out while a job runs and for a protected drive, with a
        hover note saying why (and, for a lock file, how to turn it back on)."""
        btn = getattr(self, "wipe_btn", None)
        if btn is None:
            return
        d = d if d is not None else self.selected_drive
        why = _wipe_disabled_reason(d, busy=getattr(self, "_job_ui_locked", False))
        try:
            btn.configure(state="disabled" if why else "normal")
        except Exception:
            return
        tip = getattr(self, "_wipe_btn_tip", None)
        if tip is not None:
            tip.text = why or ("Erases the whole drive and formats it as one plain drive. "
                               "You'll be asked to confirm.")

    def _tick_job_timer(self, token: int = 0):
        """Once a second while a job runs: elapsed time and a plain-words phase."""
        if self._job_queue is None or token != getattr(self, "_job_timer_token", 0):
            return
        lbl = getattr(self, "_prog_timer_lbl", None)
        if lbl is not None:
            el = _fmt_elapsed(time.time() - getattr(self, "_job_started_at", time.time()))
            phase = getattr(self, "_job_phase", "")
            lbl.configure(text=f"{phase}  \u00b7  {el}" if phase else el, fg=C["muted"])
            if not lbl.winfo_manager():
                lbl.pack(side="right", padx=(0, 8), before=self._prog_copy_btn)
        self.after(1000, lambda: self._tick_job_timer(token))

    def _hide_finish_card(self):
        card = getattr(self, "_finish_card", None)
        if card is not None:
            card.pack_forget()
        lbl = getattr(self, "_prog_timer_lbl", None)
        if lbl is not None:
            lbl.pack_forget()

    def _show_finish_card(self, rc: int):
        """A card tinted by outcome with next steps, shown when a one-off job ends."""
        card = getattr(self, "_finish_card", None)
        if card is None or self._job_queue is not None:
            return          # another job already started (e.g. Add after Prepare): it gets its own card
        for w in card.winfo_children():
            w.destroy()
        el = _fmt_elapsed(time.time() - getattr(self, "_job_started_at", time.time()))
        title = (getattr(self, "_job_title", "") or "Task").rstrip("…. ")
        tone = {0: "success", 2: "warn"}.get(rc, "danger")
        head = {0: f"\u2713  {title} - finished in {el}",
                2: f"{title} - cancelled after {el}"}.get(
                    rc, f"\u2715  {title} - failed after {el}. The log below says why; "
                        "Copy log puts it on the clipboard for a bug report.")
        card.configure(bg=C["panel2"], highlightbackground=C[tone])
        tk.Label(card, text=head, bg=C["panel2"], fg=C[tone], font=UF(9, "bold"),
                 anchor="w", justify="left", wraplength=520).pack(side="left", padx=10, pady=5)
        btns = tk.Frame(card, bg=C["panel2"])
        btns.pack(side="right", padx=6, pady=3)
        d = self.selected_drive or {}
        if rc == 0:
            if d.get("prepared"):
                styled_button(btns, "Add a distro", lambda: self.switch_tab("create"),
                              small=True).pack(side="left", padx=2)
            if d.get("path"):
                styled_button(btns, "Open drive", self._open_selected_drive,
                              small=True).pack(side="left", padx=2)
            if d.get("removable") and d.get("path"):
                styled_button(btns, "Eject", self._eject_selected_drive,
                              small=True).pack(side="left", padx=2)
        styled_button(btns, "\u2715", self._hide_finish_card, small=True).pack(side="left", padx=(6, 0))
        card.pack(fill="x", pady=(2, 4), before=self._prog_bar_frame)

    def _open_selected_drive(self):
        d = self.selected_drive or {}
        if d.get("path"):
            _open_url(str(d["path"]))

    def _eject_selected_drive(self):
        """Safely remove the selected drive (Windows Shell 'Eject'; udisksctl on Linux)."""
        if self._refuse_if_busy(True):
            return
        d = self.selected_drive or {}
        path = str(d.get("path") or "")
        if not path:
            return

        # No background drive checks while ejecting: a check reading the
        # drive at that moment is enough for Windows to refuse.
        self._ejecting = True

        def work():
            ok, msg = _eject_drive(d)
            def done():
                self._ejecting = False
                self._prog_log.configure(state="normal")
                self._prog_log.insert(END, msg + "\n", "success" if ok else "warn")
                self._prog_log.see(END)
                self._prog_log.configure(state="disabled")
                if ok:
                    self._hide_finish_card()
                    self.after(800, self.refresh_drives)
            self.after(0, done)
        threading.Thread(target=work, daemon=True).start()

    def _lockable(self, btn):
        """Register a button that is greyed out while a job runs. Returns the button."""
        self.__dict__.setdefault("_job_lock_btns", []).append(btn)
        return btn

    def _start_job(self, fn, body: dict, title: str = "Working…", on_done=None,
                   cancelable: bool = False):
        exclusive = getattr(fn, "__name__", "") in _EXCLUSIVE_JOBS
        if self._refuse_if_busy(exclusive):
            return
        fp_key = _JOB_FP_KEYS.get(getattr(fn, "__name__", ""))
        if fp_key and not body.get(fp_key):
            # Never start a job that changes a drive without a record of exactly
            # which drive the user confirmed - the worker would refuse it anyway.
            messagebox.showerror(
                "YUMI",
                "YUMI couldn't identify this drive well enough to change it safely, so "
                "nothing was changed.\n\nRefresh the drive list and try again.")
            return
        self._job_queue = queue.Queue()
        self._job_title = title
        self._job_exclusive = exclusive
        self._on_done   = on_done
        self._prog_pct  = 0
        self._hints_shown = set()      # each plain-language hint is shown once per job
        self._prog_pct_val = None
        self._autodl_panel_busy = False   # this job owns the progress panel now
        self._autodl_prog_shown = None

        # Cancelable jobs (currently: Backup/Restore/Clone) get a shared
        # threading.Event passed through in body["cancel_event"] - the job
        # runner checks it between chunks of its own raw copy loop and stops
        # cleanly (see _raw_block_copy/_verify_raw_copy). Everything else
        # (diskpart/Ventoy2Disk.exe/DISM/dd-based jobs) doesn't get one -
        # killing those mid-script is a much easier way to leave a drive
        # half-partitioned or half-formatted than to actually cancel it.
        if cancelable:
            self._job_cancel_event = threading.Event()
            body = dict(body, cancel_event=self._job_cancel_event)
            self._prog_cancel_btn.configure(state="normal", text="Cancel")
            self._prog_cancel_btn.pack(side="right", padx=(0, 6))
        else:
            self._job_cancel_event = None
            self._prog_cancel_btn.pack_forget()

        # Show and reset the inline progress panel
        self._prog_title_lbl.configure(text=title, fg=C["text"])
        self._prog_pct_lbl.configure(text="")
        self._prog_bar.place(relwidth=0)
        self._prog_bar.configure(bg=C["accent"])
        self._prog_log.configure(state="normal")
        self._prog_log.delete("1.0", END)
        self._prog_log.configure(state="disabled")

        # Disable action buttons while job runs
        self.install_btn.configure(state="disabled")
        self.prep_chk.configure(state="disabled")
        self._hide_finish_card()
        self._set_job_lock(True)
        self._job_started_at = time.time()
        self._job_phase = ""
        self._job_timer_token = getattr(self, "_job_timer_token", 0) + 1
        self._tick_job_timer(self._job_timer_token)

        def worker():
            try:
                fn(body, self._job_queue)
            except Exception as exc:
                self._job_queue.put({"type": "error", "text": f"Unexpected error: {exc}"})
                self._job_queue.put({"type": "done", "rc": 1})

        threading.Thread(target=worker, daemon=True).start()

    def _on_cancel_job_click(self):
        if self._job_cancel_event is None:
            return
        if not messagebox.askyesno(
            "Cancel operation",
            "Stop the current operation now?\n\n"
            "The drive will be left in whatever state the copy had reached "
            "- for a restore or clone, that likely means it won't be "
            "usable until you run Restore/Clone again (or Wipe & Format) "
            "to completion.",
            icon="warning",
        ):
            return
        self._job_cancel_event.set()
        self._prog_cancel_btn.configure(state="disabled", text="Cancelling…")

    def _clear_progress(self):
        """Reset the always-visible progress panel to its idle state."""
        # The download summary only rewrites what changed - tell it the panel was wiped
        # (e.g. picking a distro while downloads run) so its next tick repaints everything.
        self._autodl_prog_shown = None
        self._hide_finish_card()
        self._prog_title_lbl.configure(text="Progress", fg=C["muted"])
        self._prog_pct_lbl.configure(text="")
        self._prog_bar.place(relwidth=0)
        self._prog_bar.configure(bg=C["accent"])
        self._prog_cancel_btn.pack_forget()
        self._prog_log.configure(state="normal")
        self._prog_log.delete("1.0", END)
        self._prog_log.configure(state="disabled")

    def _prog_append(self, text: str, typ: str, pct: Optional[int], rc: int = 0,
                     label: Optional[str] = None):
        if pct is not None:
            self._prog_bar.place(relwidth=min(pct / 100, 1.0))
            self._prog_pct_val = pct
            self._prog_pct_lbl.configure(text=f"{pct}%")
        if label:
            # e.g. "ubuntu.iso ... 123/4500 MB" - jobs have always sent this, but it was never shown
            shown = label if len(label) <= 70 else label[:67] + "\u2026"
            lead = f"{self._prog_pct_val}%  " if getattr(self, "_prog_pct_val", None) is not None else ""
            self._prog_pct_lbl.configure(text=lead + shown)
        if text and self._job_queue is not None and typ != "done":
            phase = _job_phase_for(text)
            if phase:
                self._job_phase = phase
        if text:
            self._prog_log.configure(state="normal")
            tag = typ if typ in ("success", "error", "warn") else "log"
            self._prog_log.insert(END, text + "\n", tag)
            if typ == "error":
                hint = friendly_hint(text)
                shown = getattr(self, "_hints_shown", None)
                if hint and shown is not None and hint not in shown:
                    shown.add(hint)
                    self._prog_log.insert(END, "   \u2192 " + hint + "\n", "warn")
            self._prog_log.see(END)
            self._prog_log.configure(state="disabled")
        if typ == "done":
            self._prog_bar.place(relwidth=1.0)
            if rc == 0:
                done_color, done_text = C["success"], "Done ✓"
            elif rc == 2:
                done_color, done_text = C["warn"], "Cancelled"
            else:
                done_color, done_text = C["danger"], "Failed ✗"
            self._prog_bar.configure(bg=done_color)
            self._prog_pct_lbl.configure(text=done_text)
            self._prog_cancel_btn.pack_forget()
            self._job_cancel_event = None
            self.install_btn.configure(state="normal")
            self.prep_chk.configure(state="normal")
            _sd = self.selected_drive
            if rc not in (0, 2) and _sd and not _sd.get("prepared") and not _sd.get("unformatted"):
                self._prog_log.configure(state="normal")
                self._prog_log.insert(
                    END, "   \u2192 If this drive won't prepare, Wipe & Format (Drive Tools tab) "
                         "can reformat it from scratch.\n", "warn")
                self._prog_log.see(END)
                self._prog_log.configure(state="disabled")

    def _poll_job(self):
        jq = self._job_queue
        if jq is not None:
            try:
                while True:
                    msg  = jq.get_nowait()
                    typ  = msg.get("type", "log")
                    text = msg.get("text", "")
                    pct  = msg.get("pct")
                    rc   = msg.get("rc", 0)
                    label = msg.get("label")
                    if typ == "sudo_prompt":
                        # Worker needs a sudo password - show dialog on main thread,
                        # write result back into msg["result"], then signal the event.
                        pw = _ask_sudo_password()
                        msg["result"][0] = pw
                        msg["event"].set()
                        continue
                    self._prog_append(text, typ, pct, rc, label)
                    if typ == "done":
                        self._job_finished_at = time.time()
                        self._job_queue = None
                        self._job_exclusive = False
                        self._set_job_lock(False)
                        lbl = getattr(self, "_prog_timer_lbl", None)
                        if lbl is not None:
                            lbl.pack_forget()
                        # After on_done's drive refresh, so Open drive / Eject see the new state.
                        self.after(1500, lambda rc_=rc: self._show_finish_card(rc_))
                        # Copies queued while a whole-drive job ran were held back; start them now.
                        if getattr(self, "_drop_running", False):
                            self.after(300, self._drop_pump)
                        # Some jobs (e.g. run_prepare) report the device
                        # they actually acted on, which can differ from
                        # what was selected if Ventoy reassigned the
                        # drive letter mid-job - stash it for on_done to
                        # use when it refreshes the drive list.
                        self._last_job_device = msg.get("device")
                        if self._on_done:
                            self.after(200, self._on_done)
                        self._on_done = None
            except queue.Empty:
                pass
        self.after(100, self._poll_job)

    # ── Update check ──────────────────────────────────────────────────────────

    def check_for_updates(self, manual: bool = False):
        """Check yumiusb.com for a newer YUMI PY version.

        manual=True (user clicked "Check for Updates"): always reports a
        result, including "you're up to date" and network-failure messages.
        manual=False (silent startup check): stays quiet unless a newer
        version is actually available, mirroring the YUMI.nsi behavior where
        $RecentVersionDisplay only forces the "up to date" popup on demand.
        """
        if manual and hasattr(self, "_update_check_btn"):
            self._update_check_btn.configure(state="disabled", text="Checking…")

        def worker():
            latest = _fetch_latest_version()
            self.after(0, lambda: self._on_update_check_result(latest, manual))

        threading.Thread(target=worker, daemon=True).start()

    def _on_update_check_result(self, latest: str, manual: bool):
        if manual and hasattr(self, "_update_check_btn"):
            self._update_check_btn.configure(state="normal", text="Check for Updates")

        if not latest:
            if manual:
                messagebox.showwarning(
                    "Update check failed",
                    "Could not check for the latest version.\n\n"
                    "Please check your internet connection and try again.",
                )
            return

        if _parse_version(latest) <= _parse_version(APP_VERSION):
            if manual:
                messagebox.showinfo(
                    "Up to date",
                    f"You're currently using the most recent version of YUMI PY "
                    f"({APP_VERSION}).",
                )
            return

        if not manual:
            # Startup check: ask once per new version, and never on top of a
            # job that's already running.
            if load_settings().get("update_prompted_version") == latest:
                return
            if self._busy_message(False):
                return          # a task is running - ask on a later start instead
            save_settings(update_prompted_version=latest)

        go = messagebox.askyesno(
            "Update available",
            f"You're using YUMI PY {APP_VERSION}.\n\n"
            f"YUMI PY {latest} is available.\n\n"
            "Open the download page now?"
            + ("" if manual else "\n\n(You won't be asked again about this version. "
                                 "Check for Updates in the About tab always works.)"),
        )
        if go:
            _open_url(UPDATE_DOWNLOAD_URL)


# ═════════════════════════════════════════════════════════════════════════
# SECTION 11b: FRIENDLY ERROR HINTS, DIAGNOSTICS, OS IMAGE PRE-CHECK
# ═════════════════════════════════════════════════════════════════════════
# Known failure messages -> one plain-language "what to try". First match wins.
# Messages that already tell the user what to do (e.g. "restart as Administrator")
# deliberately don't match here, so a hint is never just a repeat.
_ERROR_HINTS: List[Tuple["re.Pattern", str]] = [(re.compile(p, re.I), h) for p, h in [
    (r"access is denied|permission denied|winerror 5\b|errno 13|operation not permitted",
     "Windows or the system blocked access. Run YUMI Py as Administrator (right-click > Run as "
     "administrator); on Linux approve the password prompt."),
    (r"sharing violation|used by another process|resource busy|is in use|winerror 32\b",
     "Something is still using the drive. Close File Explorer / file manager windows and any program "
     "that opened files on it (backup, antivirus, disk tools), then try again."),
    (r"no space left|disk full|errno 28|there is not enough space",
     "The drive (or the temporary folder) is full. Free some space, or use a larger drive."),
    (r"verification failed|does not match|checksum|sha-?256|hash mismatch",
     "What was written or downloaded doesn't match the original. Try another USB port or stick, and "
     "download the file again if it came from the internet."),
    (r"404 not found|http error 404",
     "That download link has moved. Click 'Check for Updates', or download the ISO yourself and add it "
     "with 'Add ISO' from a file."),
    (r"timed out|timeout|connection (reset|refused|aborted)|name or service not known|getaddrinfo|"
     r"urlopen error|certificate|network is unreachable|temporary failure in name resolution|"
     r"http error 5\d\d",
     "Network problem. Check your internet connection (and any VPN, proxy or firewall) and try again."),
    (r"numbering (has |appears to have )?(changed|shifted)|renumbered|disk numbering",
     "The disk numbers changed. Unplug other USB drives, click Refresh, and select the drive again."),
    (r"write.?protect|read-only file system",
     "The drive is write-protected (look for a lock switch on the stick) or mounted read-only."),
    (r"createfile failed|could not open the partition|cannot open \\\\\.\\",
     "Windows couldn't open the disk. Make sure no other program is using the drive, re-plug it, and "
     "try again."),
    (r"diskpart could not",
     "Windows refused to change the partitions. Re-plug the drive, check it isn't write-protected, and "
     "try again."),
    (r"no such file or directory.*/dev/|device not found|is not a block device|drive.*(unplugged|removed)",
     "The drive disappeared. Re-plug it, click Refresh, and try again."),
]]


def friendly_hint(text: str) -> Optional[str]:
    """One plain-language suggestion for a known error message, or None."""
    for rx, hint in _ERROR_HINTS:
        if rx.search(text or ""):
            return hint
    return None


def collect_diagnostics(drive: Optional[dict] = None, log_text: str = "", max_log_lines: int = 200) -> str:
    """A paste-able block for bug reports: versions, system, admin state, the selected drive
    (never serial numbers), and the end of the progress log. The home folder is masked."""
    lines = [f"YUMI Py {APP_VERSION}",
             f"Ventoy (bundled): {packaged_ventoy_version() or 'unknown'}",
             f"System: {platform.platform()} ({platform.machine()})",
             f"Python: {sys.version.split()[0]}{' (frozen build)' if getattr(sys, 'frozen', False) else ''}"]
    try:
        elevated = bool(_is_admin()) if IS_WINDOWS else os.geteuid() == 0
    except Exception:
        elevated = None
    lines.append(f"Elevated: {elevated}")
    if drive:
        lines.append("Selected drive:")
        for k in ("label", "fs", "total_gb", "used_gb", "device", "disk_num", "removable", "has_ventoy",
                  "has_yumi", "prepared", "protected"):
            if k in drive:
                lines.append(f"  {k}: {drive.get(k)}")
        try:
            lines.append(f"  installed Ventoy: {installed_ventoy_version(drive) or 'unknown'}")
        except Exception:
            ignored()
        if IS_WINDOWS and str(drive.get("disk_num") or "").isdigit():
            ident = _windows_disk_identity_by_index(int(drive["disk_num"]))
            if ident:
                lines.append(f"  model: {ident.get('model')}  interface: {ident.get('interface')}  "
                             f"bus: {_identity_bus(ident) or 'unknown'}  "
                             f"size: {ident.get('size_gb')} GB  partitions: {ident.get('partitions')}  "
                             f"system disk: {ident.get('is_system')}  boot disk: {ident.get('is_boot')}")
        elif not IS_WINDOWS and isinstance(drive.get("fp"), dict):
            fp = drive["fp"]
            lines.append(f"  model: {fp.get('model')}  bus: {fp.get('bus') or 'unknown'}  "
                         f"size: {round((fp.get('size_bytes') or 0) / 1024**3, 1)} GB")
    else:
        lines.append("Selected drive: none")
    tail = [l for l in (log_text or "").splitlines() if l.strip()][-max_log_lines:]
    if tail:
        lines += ["", f"--- last {len(tail)} log lines ---"] + tail
    noted = errlog_recent(20)
    if noted:
        lines += ["", f"--- last {len(noted)} ignored errors (errors.log) ---"] + noted
    out = "\n".join(lines)
    try:
        home = str(Path.home())
        if home and len(home) > 3:
            out = out.replace(home, "~")
    except Exception:
        ignored()
    return out


class _ForwardReader:
    """Read-only, forward-only view of a stream, so a compressed image can be inspected
    without unpacking it to disk."""

    def __init__(self, fobj):
        self.f = fobj
        self.pos = 0

    def read(self, n: int) -> bytes:
        out = bytearray()
        while len(out) < n:
            chunk = self.f.read(n - len(out))
            if not chunk:
                break
            out += chunk
        self.pos += len(out)
        return bytes(out)

    def skip_to(self, off: int, tick: Optional[Callable[[], None]] = None) -> bool:
        while self.pos < off:
            got = self.read(min(OSIMG_WIN_CHUNK, off - self.pos))
            if not got:
                return False
            if tick:
                tick()
        return True


def _osimg_probe_image(path: str, label: str, tick: Optional[Callable[[], None]] = None) -> dict:
    """Look inside an OS image (.img, or .gz/.xz/.zst without unpacking it to disk) and find the
    ext4 partition labeled `label`. Returns {"found": bool, "root_size": bytes, "root_start": bytes}.
    Reads only as far as the root partition's superblock."""
    import io
    if path.lower().endswith((".gz", ".xz", ".zst", ".zstd")):
        fobj, close = _osimg_open_decompressed(path)
    else:
        fobj = open(path, "rb")
        close = fobj.close
    try:
        rd = _ForwardReader(fobj)
        head = rd.read(OSIMG_WIN_MIB)
        parts = sorted(_osimg_image_partitions(io.BytesIO(head)))
        for start, size in parts:
            off = start + 1024
            if off + 264 <= len(head):
                sb = head[off:off + 264]
            else:
                if off < rd.pos:                       # straddles the end of the buffered head
                    sb = head[off:] + rd.read(off + 264 - rd.pos)
                else:
                    if not rd.skip_to(off, tick):
                        break
                    sb = rd.read(264)
            if _osimg_ext_label_from_sb(sb) == label:
                return {"found": True, "root_size": size, "root_start": start}
        return {"found": False, "root_size": 0, "root_start": 0}
    finally:
        close()


# ═════════════════════════════════════════════════════════════════════════
# SECTION 12: GUI — DIALOGS (Progress, License)
# ═════════════════════════════════════════════════════════════════════════
# ── Progress dialog ────────────────────────────────────────────────────────────

# ── Prepare / Update drive dialog ──────────────────────────────────────────────

class PrepareDriveDialog(Toplevel):
    """Modal "Set up this drive" (fresh install, erases the drive) or "Update the
    YUMI bootloader" (leaves the data partition alone) dialog.

    It replaces the old always-visible sidebar "Drive Options" block and the
    stacked yes/no confirmations: the options now sit in the same place as the
    confirmation, so they are seen right before the drive is erased.

    `vars_` holds the app's shared Tk variables (keys: nosb, fs, reserve,
    reserve_fs, snap). The dialog edits local copies and only writes them back
    when the user confirms, so Cancel changes nothing. `result` is True once
    confirmed.
    """

    FS_HELP = {
        "EXFAT": "Works on Windows, macOS and Linux with no 4 GB file limit. Best for most people.",
        "NTFS":  "Windows-native. Linux and macOS may only be able to read it without extra drivers.",
        "FAT32": "Works almost everywhere, but a single file can't be larger than 4 GB (many ISOs are).",
    }
    PRESET_GB = (8, 16, 32, 64, 128, 256)
    OSIMG_MIN_GB = 6.0
    BOOT_PART_GB = 0.032          # Ventoy's VTOYEFI partition
    # What must stay for ISOs: the hard floor fits one large ISO (Windows ~5-7 GB) with
    # headroom for a second small one; below WARN_DATA_GB the drive holds only a couple.
    MIN_DATA_GB = 8.0
    WARN_DATA_GB = 16.0
    AVG_ISO_GB = 4.5

    def __init__(self, parent, mode: str, name: str, detail: str, total_gb: float,
                 vars_: dict, removable: bool = True, confirm_token: str = "",
                 unreadable: bool = False, version_text: str = "", note_text: str = "",
                 action_text: str = "", findings: Optional[List[dict]] = None,
                 erase_scope: str = "this drive"):
        super().__init__(parent)
        self.result = False
        self._vars = vars_
        self._install = (mode == "install")
        self._total = float(total_gb or 0)
        # ERASE is typed when the drive doesn't look like removable USB, or holds an
        # installed Windows / Linux / macOS or encrypted partitions (strong findings).
        strong = any(f.get("system") and f.get("strong", True) for f in (findings or []))
        self._token = ((confirm_token or "").strip()
                       if (self._install and (not removable or strong)) else "")

        self.title("Set up this drive" if self._install else "Update the YUMI bootloader")
        self.configure(bg=C["bg"])
        self.resizable(False, False)
        try:
            self.transient(parent)
        except Exception:
            ignored()
        wrap = scaled(520)

        self.v_fs    = StringVar(value=vars_["fs"].get())
        self.v_res   = StringVar(value=(vars_["reserve"].get() or "0"))
        self.v_resfs = StringVar(value=vars_["reserve_fs"].get())
        self.v_sb    = BooleanVar(value=not vars_["nosb"].get())    # checked = Secure Boot supported
        self.v_confirm = StringVar()
        # Largest reserve that still leaves MIN_DATA_GB for ISOs (0 when the drive size is unknown).
        self._maxgb = (float(max(0, int(self._total - self.BOOT_PART_GB - self.MIN_DATA_GB)))
                       if self._total else 0.0)
        self._synced = 0.0       # slider position we last set from code (see _on_scale)
        try:   # a remembered reserve from a bigger drive must not carry over
            if self._total and float(self.v_res.get() or 0) > self._maxgb:
                self.v_res.set("0")
        except ValueError:
            self.v_res.set("0")

        def label(parent_, text, fg=None, bold=False, size=9, pady=(0, 0), padx=20, **kw):
            lb = tk.Label(parent_, text=text, bg=parent_.cget("bg"), fg=fg or C["text"],
                          font=UF(size, "bold") if bold else UF(size), justify="left",
                          anchor="w", wraplength=wrap, **kw)
            lb.pack(fill="x", padx=padx, pady=pady)
            return lb

        label(self, "Set up this drive for YUMI" if self._install else "Update the YUMI bootloader",
              bold=True, size=13, pady=(16, 6))

        # ── What drive is this? ───────────────────────────────────────────────
        card = tk.Frame(self, bg=C["panel2"])
        card.pack(fill="x", padx=20)
        label(card, name, bold=True, size=10, pady=(8, 0), padx=12)
        if detail:
            label(card, detail, fg=C["muted"], padx=12)
        if self._install:
            for i, line in enumerate(systems_warning_lines(findings or [])):
                label(card, ("\u26a0  " if i == 0 else "") + line, fg=C["warn"], bold=True,
                      pady=(4, 0), padx=12)
            if any(f.get("system") for f in (findings or [])):
                label(card, systems_erase_sentence(findings), fg=C["warn"], padx=12)
            label(card, f"Everything on {erase_scope} will be erased, {ERASE_ALSO}. "
                        "This cannot be undone.",
                  fg=C["danger"], bold=True, pady=(4, 0), padx=12)
            if unreadable:
                label(card, "YUMI can't read a filesystem on this drive, but it may still hold data "
                            "(for example, an image written to it).", fg=C["warn"], padx=12)
            if not removable:
                label(card, "This doesn't look like a removable USB drive. Make sure it isn't an "
                            "internal or system disk.", fg=C["warn"], bold=True, padx=12)
        else:
            if version_text:
                label(card, version_text, padx=12, pady=(2, 0))
            label(card, "Your ISOs and persistence files are not touched.", fg=C["muted"], padx=12)
            if note_text:
                label(card, note_text, fg=C["muted"], padx=12)
        tk.Frame(card, bg=C["panel2"], height=8).pack()

        # ── Options (fresh install only) ──────────────────────────────────────
        if self._install:
            label(self, "Storage filesystem", bold=True, pady=(14, 2))
            frow = tk.Frame(self, bg=C["bg"])
            frow.pack(fill="x", padx=20)
            self.fs_menu = ttk.Combobox(frow, textvariable=self.v_fs, state="readonly", width=8,
                                        font=UF(9), values=["EXFAT", "NTFS", "FAT32"])
            self.fs_menu.pack(side="left")
            self.fs_help = tk.Label(frow, text="", bg=C["bg"], fg=C["muted"], font=UF(9),
                                    justify="left", anchor="w", wraplength=wrap - scaled(100))
            self.fs_help.pack(side="left", padx=(10, 0), fill="x", expand=True)

            label(self, "Reserved space", bold=True, pady=(14, 0))
            label(self, "Set aside space at the end of the drive that isn't used for ISOs. "
                        "You can't change this later without erasing the drive.",
                  fg=C["muted"], pady=(0, 4))
            rrow = tk.Frame(self, bg=C["bg"])
            rrow.pack(fill="x", padx=20)
            vcmd = (self.register(
                lambda s: re.fullmatch(r"\d{0,4}(\.\d{0,2})?", s) is not None), '%P')
            self.res_entry = tk.Entry(rrow, textvariable=self.v_res, width=6, bg=C["entry_bg"],
                                      fg=C["text"], insertbackground=C["text"], relief="flat",
                                      font=UF(10), validate="key", validatecommand=vcmd)
            self.res_entry.pack(side="left", ipady=3)
            tk.Label(rrow, text="GB", bg=C["bg"], fg=C["muted"], font=UF(9)).pack(
                side="left", padx=(4, 10))
            presets = [("None", "0")]
            presets += [(f"{g} GB", str(g)) for g in self.PRESET_GB
                        if not self._maxgb or g <= self._maxgb][:4]
            if self._maxgb >= 32:
                presets.append(("Half", f"{int(self._maxgb // 2)}"))
            for txt, val in presets:
                styled_button(rrow, txt, lambda v=val: self.v_res.set(v), small=True).pack(
                    side="left", padx=(0, 4))
            self.res_scale = None
            if self._maxgb >= 2:
                step = 1 if self._maxgb <= 256 else (4 if self._maxgb <= 1024 else 16)
                top = int(self._maxgb // step * step)    # Tk rounds "to" up to a multiple of the step
                self.res_scale = tk.Scale(
                    self, from_=0, to=top, resolution=step, orient="horizontal",
                    showvalue=False, bg=C["bg"], fg=C["text"], troughcolor=C["panel2"],
                    activebackground=C["accent2"], highlightthickness=0, bd=0,
                    command=self._on_scale)
                self.res_scale.pack(fill="x", padx=20, pady=(6, 0))
                ends = tk.Frame(self, bg=C["bg"])
                ends.pack(fill="x", padx=20)
                tk.Label(ends, text="0", bg=C["bg"], fg=C["muted"], font=UF(8)).pack(side="left")
                tk.Label(ends, text=f"{top} GB (or type any size)", bg=C["bg"], fg=C["muted"],
                         font=UF(8)).pack(side="right")
            self.layout_lbl = label(self, "", pady=(6, 0))
            self.data_lbl = label(self, "", fg=C["muted"])
            self.osimg_lbl = label(self, "", fg=C["muted"])
            self.err_lbl = label(self, "", fg=C["danger"], bold=True)

            self.resfs_box = tk.Frame(self, bg=C["bg"])
            self.resfs_box.pack(fill="x", padx=20)
            self.resfs_row = tk.Frame(self.resfs_box, bg=C["bg"])
            tk.Label(self.resfs_row, text="Format the reserved space as", bg=C["bg"],
                     fg=C["text"], font=UF(9)).pack(side="left")
            ttk.Combobox(self.resfs_row, textvariable=self.v_resfs, state="readonly", width=8,
                         font=UF(9), values=RESERVE_FS_CHOICES).pack(side="left", padx=(6, 8))
            tk.Label(self.resfs_row, text="NONE leaves it unallocated for you to use later.",
                     bg=C["bg"], fg=C["muted"], font=UF(9)).pack(side="left")

        # ── Secure Boot (install and update) ──────────────────────────────────
        label(self, "Secure Boot", bold=True, pady=(14, 0))
        tk.Checkbutton(self, text="Support Secure Boot (recommended)", variable=self.v_sb,
                       bg=C["bg"], fg=C["text"], activebackground=C["bg"],
                       activeforeground=C["text"], selectcolor=C["panel2"], font=UF(9), bd=0,
                       highlightthickness=0).pack(anchor="w", padx=18)
        label(self, "On: the drive can boot PCs that have Secure Boot enabled (you may be asked to "
                    "enroll a key on first boot). Off: it only boots when Secure Boot is turned "
                    "off in the PC's firmware.", fg=C["muted"])

        # ── Type-to-confirm for drives that don't look like removable USB ─────
        self.confirm_entry = None
        if self._token:
            label(self, f"This drive holds a system or encrypted data, or isn't a removable "
                        f"USB drive. To erase it, type  {self._token}  below:",
                  fg=C["warn"], bold=True, pady=(14, 2))
            self.confirm_entry = tk.Entry(self, textvariable=self.v_confirm, width=24,
                                          bg=C["entry_bg"], fg=C["text"],
                                          insertbackground=C["text"], relief="flat", font=UF(10))
            self.confirm_entry.pack(anchor="w", padx=20, ipady=3)

        # ── Buttons ───────────────────────────────────────────────────────────
        btns = tk.Frame(self, bg=C["bg"])
        btns.pack(fill="x", padx=20, pady=(16, 16))
        if self._install:
            self.go_btn = styled_button(btns, "Erase and set up", self._go, danger=True)
        else:
            self.go_btn = styled_button(btns, action_text or "Update", self._go, accent=True)
        self.go_btn.pack(side="right")
        self.cancel_btn = styled_button(btns, "Cancel", self._cancel)
        self.cancel_btn.pack(side="right", padx=(0, 8))

        for var in (self.v_fs, self.v_res, self.v_confirm):
            var.trace_add("write", self._refresh)
        self.bind("<Escape>", lambda _e: self._cancel())
        self.bind("<Return>", self._on_return)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self._refresh()

        self.update_idletasks()
        try:
            rx = parent.winfo_rootx() + parent.winfo_width() // 2 - self.winfo_width() // 2
            ry = parent.winfo_rooty() + parent.winfo_height() // 2 - self.winfo_height() // 2
            self.geometry(f"+{max(0, rx)}+{max(0, ry)}")
        except Exception:
            ignored()
        try:
            self.grab_set()
        except Exception:
            ignored()
        # Destructive: focus starts on Cancel. Non-destructive update: on the action.
        try:
            (self.confirm_entry or (self.cancel_btn if self._install else self.go_btn)).focus_set()
        except Exception:
            ignored()

    def _on_scale(self, val):
        # Tk runs a Scale's command later (at idle), also for programmatic set() calls, so a
        # flag can't tell "user dragged it" from "we moved it to match the typed number".
        # Compare with the position we last set from code instead: a typed 41 on a 4 GB-step
        # slider (which rests at 40) must not be overwritten by the slider's own rounding.
        v = float(val)
        if v == self._synced:
            return
        self._synced = v
        self.v_res.set(str(int(v)))

    def _reserve_gb(self) -> Optional[float]:
        raw = self.v_res.get().strip()
        if raw in ("", "."):
            return 0.0
        try:
            return max(0.0, float(raw))
        except ValueError:
            return None

    def _refresh(self, *_):
        ok = True
        if self._install:
            self.fs_help.configure(text=self.FS_HELP.get(self.v_fs.get(), ""))
            gb = self._reserve_gb()
            err = ""
            if gb is None:
                err, gb = "Enter the reserved space as a number of GB.", 0.0
            elif self._total and gb > self._maxgb + 1e-9:
                err = (f"Keep at least {self.MIN_DATA_GB:g} GB for your ISOs - "
                       f"the most you can reserve on this drive is {int(self._maxgb)} GB.")
            if self._total:
                data = max(0.0, self._total - gb - self.BOOT_PART_GB)
                layout = (f"ISOs and files: about {data:.1f} GB   \u00b7   Reserved: {gb:g} GB   "
                          f"\u00b7   Boot: 32 MB")
            else:
                layout = f"Reserved: {gb:g} GB at the end of the drive."
            self.layout_lbl.configure(text=layout)
            if self._total:
                n = int(data // self.AVG_ISO_GB)
                if data < self.WARN_DATA_GB:
                    self.data_lbl.configure(
                        text=f"Only room for about {n} typical ISO{'s' if n != 1 else ''}"
                             + (" - consider reserving less." if gb > 0 else " (small drive)."),
                        fg=C["warn"])
                else:
                    self.data_lbl.configure(
                        text=f"Room for roughly {n} typical ISOs (about {self.AVG_ISO_GB:g} GB each).",
                        fg=C["muted"])
            else:
                self.data_lbl.configure(text="")
            if getattr(self, "res_scale", None) is not None:
                self.res_scale.set(min(gb, self._maxgb))
                self._synced = float(self.res_scale.get())
            if gb >= self.OSIMG_MIN_GB:
                self.osimg_lbl.configure(text="✓ Enough room for the OS Image tab (PendriveLinux OS).",
                                         fg=C["success"])
            else:
                self.osimg_lbl.configure(
                    text="The OS Image tab (PendriveLinux OS) needs at least 6 GB reserved.",
                    fg=C["muted"])
            self.err_lbl.configure(text=err)
            if err and not self.err_lbl.winfo_manager():
                self.err_lbl.pack(fill="x", padx=20, before=self.resfs_box)
            elif not err and self.err_lbl.winfo_manager():
                self.err_lbl.pack_forget()
            ok = not err
            if gb > 0:
                if not self.resfs_row.winfo_manager():
                    self.resfs_row.pack(fill="x", pady=(8, 0))
            elif self.resfs_row.winfo_manager():
                self.resfs_row.pack_forget()
        if self._token and self.v_confirm.get().strip().upper() != self._token.upper():
            ok = False
        try:
            self.go_btn.configure(state="normal" if ok else "disabled")
        except Exception:
            ignored()

    def _on_return(self, _e=None):
        w = self.focus_get()
        if isinstance(w, tk.Button):
            w.invoke()

    def _cancel(self):
        self.result = False
        self.destroy()

    def _go(self):
        if str(self.go_btn.cget("state")) == "disabled":
            return
        v = self._vars
        v["nosb"].set(not self.v_sb.get())
        if self._install:
            v["fs"].set(self.v_fs.get())
            v["reserve"].set(self.v_res.get().strip() or "0")
            v["reserve_fs"].set(self.v_resfs.get())
        self.result = True
        self.destroy()


class ProgressDialog(Toplevel):
    def __init__(self, parent, title: str):
        super().__init__(parent)
        self.title(title)
        self.configure(bg=C["bg"])
        self.resizable(True, True)
        self.geometry(f"{scaled_window(620)}x{scaled_window(380)}")
        self.grab_set()

        tk.Label(self, text=title, bg=C["bg"], fg=C["text"],
                 font=UF(11, "bold")).pack(padx=16, pady=(12, 4), anchor="w")
        self.progress_lbl = tk.Label(self, text="", bg=C["bg"], fg=C["muted"],
                                     font=UF(9))
        self.progress_lbl.pack(padx=16, anchor="w")
        self.pbar = ttk.Progressbar(self, mode="determinate", maximum=100)
        self.pbar.pack(fill="x", padx=16, pady=(4, 0))
        style = ttk.Style(self)
        style.configure("TProgressbar", troughcolor=C["panel"], background=C["accent"])

        log_frame = tk.Frame(self, bg=C["bg"])
        log_frame.pack(fill="both", expand=True, padx=16, pady=8)
        sb = tk.Scrollbar(log_frame)
        sb.pack(side="right", fill="y")
        self.log_text = tk.Text(log_frame, bg=C["panel"], fg=C["text"],
                                relief="flat", bd=0, font=MF(9),
                                yscrollcommand=sb.set, state="disabled")
        self.log_text.pack(fill="both", expand=True)
        sb.config(command=self.log_text.yview)

        self.log_text.tag_configure("success", foreground=C["success"])
        self.log_text.tag_configure("error",   foreground=C["danger"])
        self.log_text.tag_configure("warn",    foreground=C["warn"])
        self.log_text.tag_configure("log",     foreground=C["text"])

        self.close_btn = styled_button(self, "Close", self.destroy, small=True)
        self.close_btn.pack(pady=(0, 12))
        self.close_btn.configure(state="disabled")

    def append(self, text: str, typ: str = "log", pct: Optional[int] = None):
        if pct is not None:
            self.pbar["value"] = pct
            self.progress_lbl.configure(text=f"{pct}%")
        if text:
            self.log_text.configure(state="normal")
            tag = typ if typ in ("success", "error", "warn") else "log"
            self.log_text.insert(END, text + "\n", tag)
            self.log_text.see(END)
            self.log_text.configure(state="disabled")
        if typ == "done":
            self.pbar["value"] = 100
            self.close_btn.configure(state="normal")
            self.progress_lbl.configure(text="Done.")


class CustomThemeDialog(Toplevel):
    """Lets the user set a saved-default Ventoy boot menu title/color/
    background image (see save_custom_theme / get_ventoy_theme_source_dir).
    Any image picked is center-cropped and resized to CUSTOM_THEME_BG_W x
    CUSTOM_THEME_BG_H before saving, with a live preview of the crop."""

    PREVIEW_W = 320  # 1024x768 scaled down 1:3.2 for the on-screen preview

    def __init__(self, parent, on_saved: Optional[Callable] = None):
        super().__init__(parent)
        self.on_saved = on_saved
        self._pending_image_path: Optional[Path] = None  # already-cropped temp PNG, staged until Save
        self._preview_photo = None  # keep a reference so Tk doesn't GC it

        self.title("Customize YUMI Boot Menu")
        self.configure(bg=C["bg"])
        self.resizable(False, False)
        self.grab_set()

        outer = tk.Frame(self, bg=C["bg"])
        outer.pack(fill="both", expand=True, padx=16, pady=16)

        tk.Label(outer, text="Customize YUMI Boot Menu", bg=C["bg"], fg=C["text"],
                 font=UF(12, "bold")).pack(anchor="w")
        tk.Label(outer,
                 text="Saved once, applied to every drive you prepare from now on.",
                 bg=C["bg"], fg=C["muted"], font=UF(9)).pack(anchor="w", pady=(0, 10))

        custom = get_custom_theme() or {}

        # Title text
        title_row = tk.Frame(outer, bg=C["bg"])
        title_row.pack(fill="x", pady=(0, 6))
        tk.Label(title_row, text="Boot menu title:", bg=C["bg"], fg=C["muted"],
                 font=UF(9), width=16, anchor="w").pack(side="left")
        self.title_var = StringVar(value=custom.get("title", "YUMI"))
        tk.Entry(title_row, textvariable=self.title_var, width=24,
                 bg=C["panel2"], fg=C["text"], insertbackground=C["text"],
                 relief="flat", font=UF(9)).pack(side="left")

        # Title color
        color_row = tk.Frame(outer, bg=C["bg"])
        color_row.pack(fill="x", pady=(0, 10))
        tk.Label(color_row, text="Title color (hex):", bg=C["bg"], fg=C["muted"],
                 font=UF(9), width=16, anchor="w").pack(side="left")
        self.color_var = StringVar(value=custom.get("title_color", "#ffff00"))
        tk.Entry(color_row, textvariable=self.color_var, width=10,
                 bg=C["panel2"], fg=C["text"], insertbackground=C["text"],
                 relief="flat", font=UF(9)).pack(side="left")
        self.color_swatch = tk.Frame(color_row, width=20, height=20,
                                      bg=self._safe_color(self.color_var.get()),
                                      highlightthickness=1, highlightbackground=C["border"])
        self.color_swatch.pack(side="left", padx=(6, 0))
        self.color_var.trace_add("write", lambda *_: self._update_swatch())

        # Background image
        img_hdr = tk.Frame(outer, bg=C["bg"])
        img_hdr.pack(fill="x")
        tk.Label(img_hdr, text=f"Background image ({CUSTOM_THEME_BG_W}x{CUSTOM_THEME_BG_H}):",
                 bg=C["bg"], fg=C["muted"], font=UF(9)).pack(side="left")

        preview_h = int(self.PREVIEW_W * CUSTOM_THEME_BG_H / CUSTOM_THEME_BG_W)
        self.preview_canvas = tk.Canvas(
            outer, width=self.PREVIEW_W, height=preview_h,
            bg=C["panel"], highlightthickness=1, highlightbackground=C["border"],
        )
        self.preview_canvas.pack(pady=(6, 6))

        btn_row = tk.Frame(outer, bg=C["bg"])
        btn_row.pack(fill="x")
        choose_btn = styled_button(btn_row, "Choose Image...", self._choose_image, small=True)
        choose_btn.pack(side="left")
        if not _PIL_AVAILABLE:
            choose_btn.configure(state="disabled")
            tk.Label(outer, text="Pillow isn't installed in this environment - "
                                  "image customization is unavailable, but title/color still work.",
                     bg=C["bg"], fg=C["warn"], font=UF(8, "italic"),
                     wraplength=self.PREVIEW_W).pack(anchor="w", pady=(2, 0))

        self._load_initial_preview(custom)

        # Save / Reset / Cancel
        tk.Frame(outer, bg=C["border"], height=1).pack(fill="x", pady=(12, 10))
        action_row = tk.Frame(outer, bg=C["bg"])
        action_row.pack(fill="x")
        styled_button(action_row, "Save", self._save, success=True).pack(side="left")
        styled_button(action_row, "Reset to Default", self._reset).pack(side="left", padx=(8, 0))
        styled_button(action_row, "Cancel", self.destroy).pack(side="right")

    def _safe_color(self, value: str) -> str:
        """Tk raises on an invalid color string - fall back to the stock
        yellow rather than letting a bad hex typed mid-edit crash the swatch.
        Queries validity via this dialog's own winfo_rgb rather than
        spinning up a scratch Toplevel() - that was leaving a real blank
        window on screen (never destroyed) every time this ran, which with
        _update_swatch firing on every keystroke meant one extra window
        per character typed into the color field."""
        try:
            self.winfo_rgb(value)
            return value
        except Exception:
            return "#ffff00"

    def _update_swatch(self):
        self.color_swatch.configure(bg=self._safe_color(self.color_var.get()))

    def _load_initial_preview(self, custom: dict):
        if custom.get("has_image") and CUSTOM_THEME_BG_PATH.exists():
            self._show_preview(CUSTOM_THEME_BG_PATH)
        else:
            stock_bg = YUMIFILES / "ventoy" / "theme" / "YUMI" / "background.png"
            if stock_bg.exists():
                self._show_preview(stock_bg)

    def _show_preview(self, image_path: Path):
        if not _PIL_AVAILABLE:
            return
        preview_h = int(self.PREVIEW_W * CUSTOM_THEME_BG_H / CUSTOM_THEME_BG_W)
        img = Image.open(image_path).convert("RGB").resize(
            (self.PREVIEW_W, preview_h), Image.LANCZOS
        )
        self._preview_photo = ImageTk.PhotoImage(img)
        self.preview_canvas.delete("all")
        self.preview_canvas.create_image(0, 0, anchor="nw", image=self._preview_photo)

    def _choose_image(self):
        path = filedialog.askopenfilename(
            parent=self,
            title="Choose a background image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.gif"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            cropped = prepare_custom_theme_image(Path(path))
        except Exception as e:
            messagebox.showerror("Image error", f"Couldn't process that image:\n{e}", parent=self)
            return
        self._pending_image_path = cropped
        self._show_preview(cropped)

    def _save(self):
        title = self.title_var.get().strip() or "YUMI"
        color = self.color_var.get().strip() or "#ffff00"
        try:
            self.winfo_rgb(color)
        except Exception:
            messagebox.showerror("Invalid color", f"'{color}' isn't a valid hex color.", parent=self)
            return
        save_custom_theme(title=title, title_color=color, image_path=self._pending_image_path)
        if self._pending_image_path:
            Path(self._pending_image_path).unlink(missing_ok=True)
        if self.on_saved:
            self.on_saved()
        self.destroy()

    def _reset(self):
        if not messagebox.askyesno(
            "Reset boot menu theme",
            "Remove the custom title/color/image and go back to the default "
            "YUMI boot theme for future installs?",
            parent=self,
        ):
            return
        reset_custom_theme()
        if self.on_saved:
            self.on_saved()
        self.destroy()


# ═════════════════════════════════════════════════════════════════════════
# SECTION 13: APP ENTRY POINT, UPDATE CHECK & ELEVATION HELPERS
# ═════════════════════════════════════════════════════════════════════════
# ── Entry point ────────────────────────────────────────────────────────────────

def _show_license_dialog() -> bool:
    """
    Show a brief disclaimer before the app starts. The GPL only requires
    the license to accompany the program and be available to the user -
    not a click-through ceremony - so this keeps it short with a link to
    the full text rather than forcing a scroll-to-bottom read.
    Returns True if the user clicks Continue, False if they decline/close.

    Shown on every launch - Accept is required to run - unless the user
    ticked "Don't show this again" on a previous Accept, which stores
    disclaimer_accepted in SETTINGS_PATH (see load_settings()/save_settings()
    near BASE_DIR). Accepting WITHOUT the box ticked is for this run only,
    so the notice is not silently dismissed forever by a single click.
    """
    if _SETTINGS.get("disclaimer_accepted"):
        return True

    root = tk.Tk(className="YUMI")
    _init_fonts()  # resolve UI/mono font families now that a Tk root exists
    _init_scale(root)  # resolve display scale now that a Tk root exists
    root.title("YUMI")
    try:
      icon_path = BASE_DIR / "yumi_icon.png"
      if icon_path.exists():
        _disclaimer_icon = PhotoImage(file=str(icon_path))
        root.iconphoto(True, _disclaimer_icon)
      if IS_WINDOWS:
        ico_path = BASE_DIR / "yumi.ico"
        if ico_path.exists():
            root.iconbitmap(default=str(ico_path))
    except Exception:
        ignored()
    # Start at a reasonable default size; this gets replaced below with the
    # window's *actual* required size once content is laid out, so the
    # buttons can never end up pushed outside a stale hardcoded geometry
    # if fonts render larger than expected (e.g. HiDPI/scaling mismatches).
    root.geometry(f"{scaled_window(480)}x{scaled_window(320)}")
    root.configure(bg=C["bg"])
    root.resizable(False, False)

    accepted = {"value": False}

    body = tk.Frame(root, bg=C["bg"])
    body.pack(fill="both", expand=True, padx=24, pady=20)

    tk.Label(
        body, text="YUMI Disclaimer",
        bg=C["bg"], fg=C["text"], font=UF(13, "bold"),
    ).pack(anchor="w")

    notice = (
        "This tool is provided as-is, with no warranty of any kind. "
        "By continuing, you accept full responsibility for any data "
        "loss or damage that may result from its use.\n\n"
        "The YUMI core is free, open-source software released under the GNU "
        "GPL. It bundles Ventoy, 7-Zip, mke2fs, and dd, each under "
        "their own open-source license."
    )
    tk.Label(
        body, text=notice, bg=C["bg"], fg=C["text"],
        font=UF(10), justify="left", wraplength=430,
    ).pack(anchor="w", pady=(12, 0))

    license_path = BASE_DIR / "YUMI-Copying.txt"
    if license_path.exists():
        def _show_license_text(path=license_path, title="YUMI-Copying.txt"):
            # Read and display the license in-app instead of shelling out to
            # an external opener/browser. On Linux, when YUMI is run via
            # sudo/pkexec, BASE_DIR (and this file) live in the root-owned
            # PyInstaller onefile extraction dir (/tmp/_MEIxxxxxx, mode 0700).
            # _open_url() correctly drops privileges to the real desktop user
            # before calling xdg-open, but that means an unprivileged xdg-open
            # can't read a root-only temp file -> "permission denied". Reading
            # the file ourselves (still running as root/this process) and
            # rendering it in a Tk Text widget sidesteps that entirely, and
            # satisfies the GPL requirement that the license be available
            # without forcing a scroll-to-bottom click-through ceremony.
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except Exception as e:
                messagebox.showerror("License", f"Could not read license file:\n{e}")
                return

            win = Toplevel(root)
            win.title(title)
            win.configure(bg=C["bg"])
            win.geometry(f"{scaled_window(640)}x{scaled_window(480)}")

            frame = tk.Frame(win, bg=C["bg"])
            frame.pack(fill="both", expand=True, padx=10, pady=10)

            scrollbar = Scrollbar(frame)
            scrollbar.pack(side="right", fill="y")

            txt_widget = Text(
                frame, wrap="word", bg=C["panel2"], fg=C["text"],
                font=UF(9),
                yscrollcommand=scrollbar.set, relief="flat", bd=0,
                padx=10, pady=10,
            )
            txt_widget.insert("1.0", text)
            txt_widget.configure(state="disabled")
            txt_widget.pack(side="left", fill="both", expand=True)
            scrollbar.configure(command=txt_widget.yview)

            tk.Button(
                win, highlightthickness=0, text="Close", bg=C["panel2"], fg=C["text"],
                activebackground=C["border"], activeforeground=C["text"],
                relief="flat", bd=0, font=UF(10), padx=18, pady=6,
                command=win.destroy,
            ).pack(pady=(0, 10))

            win.transient(root)
            win.grab_set()

        link = tk.Button(
            body, text="View full license (YUMI-Copying.txt)",
            bg=C["bg"], fg=C["accent"], activeforeground=C["accent2"],
            relief="flat", bd=0, highlightthickness=0, cursor="hand2",
            font=UF(9, "underline"),
            command=_show_license_text,
        )
        link.pack(anchor="w", pady=(10, 0))

    notices_path = BASE_DIR / "THIRD_PARTY_NOTICES.txt"
    if license_path.exists() and notices_path.exists():
        tk.Button(
            body, text="Third-party notices (THIRD_PARTY_NOTICES.txt)",
            bg=C["bg"], fg=C["accent"], activeforeground=C["accent2"],
            relief="flat", bd=0, highlightthickness=0, cursor="hand2",
            font=UF(9, "underline"),
            command=lambda: _show_license_text(notices_path, "THIRD_PARTY_NOTICES.txt"),
        ).pack(anchor="w", pady=(4, 0))

    btn_row = tk.Frame(body, bg=C["bg"])
    btn_row.pack(fill="x", side="bottom", pady=(20, 0))

    # Packed after btn_row (both side="bottom") so it sits just above the
    # buttons: Accept is the only thing that proceeds; this box only decides
    # whether the notice is shown again next launch.
    dont_show = tk.BooleanVar(value=False)
    tk.Checkbutton(
        body, text="Don't show this again", variable=dont_show,
        bg=C["bg"], fg=C["text"], activebackground=C["bg"],
        activeforeground=C["text"], selectcolor=C["panel2"],
        highlightthickness=0, bd=0, font=UF(10), cursor="hand2",
    ).pack(anchor="w", side="bottom", pady=(14, 0))

    def _on_accept():
        accepted["value"] = True
        if dont_show.get():
            save_settings(disclaimer_accepted=True)
        root.destroy()

    tk.Button(
        btn_row, highlightthickness=0, text="Accept", bg=C["accent"], fg="#ffffff",
        activebackground=C["accent2"], activeforeground="#ffffff", relief="flat", bd=0,
        font=UF(10, "bold"), padx=18, pady=7,
        command=_on_accept,
    ).pack(side="right")

    tk.Button(
        btn_row, highlightthickness=0, text="Cancel", bg=C["panel2"], fg=C["text"],
        activebackground=C["border"], activeforeground=C["text"], relief="flat", bd=0,
        font=UF(10), padx=18, pady=7,
        command=root.destroy,
    ).pack(side="right", padx=(0, 8))

    root.protocol("WM_DELETE_WINDOW", root.destroy)  # closing = decline

    # Resize to whatever the widgets actually need once laid out, so a
    # scaling/DPI mismatch can never leave the Accept/Cancel buttons
    # clipped outside a stale fixed-size window. Floor at the original
    # default size (never shrink below it), and cap at the screen size.
    root.update_idletasks()
    req_w = max(scaled_window(480), root.winfo_reqwidth() + scaled(16))
    req_h = max(scaled_window(320), root.winfo_reqheight() + scaled(16))
    req_w = min(req_w, root.winfo_screenwidth() - 40)
    req_h = min(req_h, root.winfo_screenheight() - 80)
    root.geometry(f"{req_w}x{req_h}")

    root.eval('tk::PlaceWindow . center')
    root.mainloop()

    return accepted["value"]


def main():
    # Must happen before any Tk()/messagebox call below, including the
    # admin-elevation prompt a few lines down.
    _set_windows_dpi_awareness()

    # Windows: request admin elevation if not already elevated.
    # Check this first - if we relaunch as admin, no point showing the
    # disclaimer twice (once now, once again after relaunch).
    if IS_WINDOWS and not _is_admin():
        answer = messagebox.askyesno(
            "Administrator required",
            "YUMI needs Administrator privileges to prepare drives and create "
            "persistence files.\n\nRestart as Administrator now?",
        )
        if answer:
            _relaunch_as_admin()
            return
        # User said no - continue without elevation (ISO copy still works)

    # Linux: mandatory, not opt-in - a Yes/No dialog with a silent
    # unprivileged fallback would defeat the point (declining, or mistyping
    # the password, just puts you back in today's "prompted again later
    # mid-operation" situation). So: always relaunch as root, retry on a
    # wrong password, and only fall through to running unprivileged if no
    # elevation method exists on this system at all.
    elif not IS_WINDOWS and not _is_root():
        # No intermediate messagebox here on purpose - pkexec/sudo show
        # their own native "Authentication required" dialog immediately
        # after this, which already makes clear elevated privileges are
        # being requested. A YUMI-authored heads-up first just added an
        # extra click in front of the real prompt.
        _relaunch_as_root_linux()
        return

    # Show license/disclaimer - must accept to continue
    if not _show_license_dialog():
        sys.exit(0)

    app = YumiApp()
    style = ttk.Style(app)
    try:
        style.theme_use("clam")
    except Exception:
        ignored()
    # Apply the resolved clean font as the Tk-wide default, and explicitly to
    # ttk widgets (ttk ignores the classic Tk option database in some themes).
    _ui_font = UF(9)
    app.option_add("*Font", _ui_font)
    style.configure(".", font=_ui_font)
    style.configure("TCombobox",
                    fieldbackground=C["entry_bg"],
                    background=C["panel2"],
                    foreground=C["text"],
                    selectbackground=C["panel2"],
                    selectforeground=C["text"],
                    arrowcolor=C["text"],
                    font=_ui_font)
    style.map("TCombobox", fieldbackground=[("readonly", C["entry_bg"])])
    # The Combobox *popdown* (the dropdown list that appears on click) is a
    # separate classic-Tk Listbox that ttk style.configure() above doesn't
    # reach at all - it only has ever picked up Tk's plain default colors
    # (light background, dark text) on every platform and every theme. That's
    # easy to miss in the light theme (close enough to the defaults that
    # nothing looks wrong) but shows up as a stark white popup in the dark
    # theme. This is the actual widget class name Tk uses internally for it.
    app.option_add("*TCombobox*Listbox.background", C["entry_bg"])
    app.option_add("*TCombobox*Listbox.foreground", C["text"])
    app.option_add("*TCombobox*Listbox.selectBackground", C["panel2"])
    app.option_add("*TCombobox*Listbox.selectForeground", C["text"])

    def _on_app_close():
        # If LAN Share was ever started this session, this is what actually
        # kills the headless QEMU child processes it spawned - without it,
        # closing YUMI Py would leave them running in the background.
        if getattr(app, "_lan_server", None):
            try:
                app._lan_server.stop()
            except Exception:
                ignored()
        app.destroy()
    app.protocol("WM_DELETE_WINDOW", _on_app_close)

    app.mainloop()

# ── Update check ────────────────────────────────────────────────────────────
def _parse_version(v: str) -> tuple:
    """Turn '1.10.2' into (1, 10, 2) for a numeric comparison. Falls back to
    an empty tuple for anything that doesn't look like a version number."""
    parts = re.split(r"[._-]", v.strip())
    out = []
    for p in parts:
        if p.isdigit():
            out.append(int(p))
        else:
            break
    return tuple(out)


def _fetch_latest_version(timeout: int = 6) -> str:
    """Download and return the latest version string from UPDATE_CHECK_URL,
    or '' on any failure (offline, timeout, 404, etc.)."""
    try:
        req = urllib.request.Request(
            UPDATE_CHECK_URL, headers={"User-Agent": "YUMI-GUI-Update-Check"}
        )
        ctx = _https_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
        return raw.strip().splitlines()[0].strip() if raw.strip() else ""
    except Exception:
        return ""


# ── Linux browser fix ──────────────────────────────────────────────────────────
def _open_url(url: str) -> None:
    """Open a link in the user's browser (on a worker thread).

    Linux needs care: YUMI runs as root (via sudo or pkexec), and browsers
    refuse to run as root or can't reach the user's desktop session. The
    PyInstaller bundle's LD_LIBRARY_PATH would also leak into the browser and
    can break it. So the opener runs as the original user (SUDO_UID /
    PKEXEC_UID), with the bundle's library path removed and the user's
    HOME / XAUTHORITY / D-Bus session set. Same approach as UUI's _open_url."""
    if not url:
        return
    threading.Thread(target=_open_url_worker, args=(url,), daemon=True).start()


def _open_url_worker(url: str) -> None:
    import webbrowser
    if IS_WINDOWS:
        try:
            os.startfile(url)
            return
        except Exception:
            ignored()
        try:
            subprocess.Popen(["powershell", "-NoProfile", "-Command", f"Start-Process '{url}'"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=_WNOW)
            return
        except Exception:
            ignored()
    elif IS_LINUX:
        env = _clean_subprocess_env() or os.environ.copy()
        popen_kw = {}
        owner = _original_uid_gid()          # None unless root via sudo/pkexec
        if owner:
            import pwd
            uid, gid = owner
            try:
                pw = pwd.getpwuid(uid)
                groups = os.getgrouplist(pw.pw_name, gid)
            except Exception:
                pw, groups = None, [gid]
            runtime = f"/run/user/{uid}"
            if pw:
                env["HOME"] = pw.pw_dir
                env["USER"] = env["LOGNAME"] = pw.pw_name
                xauth = os.path.join(pw.pw_dir, ".Xauthority")
                if not env.get("XAUTHORITY") and os.path.exists(xauth):
                    env["XAUTHORITY"] = xauth
            env["XDG_RUNTIME_DIR"] = runtime
            if os.path.exists(f"{runtime}/bus"):
                env["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={runtime}/bus"
            if not env.get("DISPLAY") and not env.get("WAYLAND_DISPLAY"):
                env["DISPLAY"] = ":0"
            # Run as the user (user/group/extra_groups need Python 3.9+), from
            # a folder they can read (not the root-only onefile extraction dir).
            popen_kw = dict(user=uid, group=gid, extra_groups=groups, cwd="/")
        for cmd in (["xdg-open", url], ["gio", "open", url],
                    ["sensible-browser", url], ["x-www-browser", url]):
            if not shutil.which(cmd[0], path=env.get("PATH")):
                continue
            try:
                proc = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        start_new_session=True, **popen_kw)
            except Exception:
                ignored()
                continue
            try:
                if proc.wait(timeout=3) == 0:
                    return
                # non-zero exit: try the next opener
            except subprocess.TimeoutExpired:
                return               # still running (browser starting) - success
        if owner:                    # don't fall back to a browser running as root
            _url_fallback_message(url)
            return
    try:
        if webbrowser.open_new_tab(url):
            return
    except Exception:
        ignored()
    _url_fallback_message(url)


def _url_fallback_message(url: str) -> None:
    messagebox.showinfo(
        "Open in browser",
        f"Could not launch a browser automatically.\n\nCopy this URL:\n{url}",
    )


def _relaunch_app() -> None:
    """Restart YUMI in a fresh process with no elevation change (used after
    the theme toggle, since THEME is only read once at import time). Mirrors
    the argv handling _relaunch_as_admin() uses below - sys.executable is the
    binary itself for a Nuitka onefile build, so re-passing sys.argv[0] on
    top of that would duplicate it; only skip it in the compiled case."""
    try:
        if getattr(sys, "__compiled__", False):
            args = [sys.executable] + sys.argv[1:]
        else:
            args = [sys.executable] + sys.argv
        if IS_WINDOWS:
            subprocess.Popen(args, creationflags=subprocess.DETACHED_PROCESS)
        else:
            subprocess.Popen(args)
    except Exception as e:
        messagebox.showwarning(
            "Restart needed",
            f"Couldn't restart automatically ({e}).\nPlease close and reopen YUMI "
            "to apply the new theme.",
        )
    sys.exit(0)


def _relaunch_as_admin() -> None:
    import ctypes
    params = " ".join(f'"{a}"' for a in sys.argv)
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
    if rc <= 32:
        messagebox.showwarning(
            "Elevation failed",
            f"UAC elevation failed (code {rc}). Try right-clicking and choosing "
            "'Run as administrator'.",
        )
    sys.exit(0)


def _is_root() -> bool:
    try:
        return os.geteuid() == 0
    except AttributeError:
        return False


def _relaunch_cmd() -> List[str]:
    """The argv to re-invoke this same running program with.

    PyInstaller --onefile builds set sys.executable to the frozen binary
    itself (not a separate interpreter), so re-running
    [sys.executable, *sys.argv[1:]] is correct there.

    Nuitka --onefile builds are different and need their own branch:
    sys.executable is unreliable under Nuitka onefile - it can point at
    the *temp-extracted* python3 interpreter inside this specific
    process's private onefile cache dir (e.g.
    /tmp/onefile_<pid>_<random>/python3), which is torn down as soon as
    this process exits and was never meant to be invoked directly (see
    https://github.com/Nuitka/Nuitka/issues/3672). Using it to relaunch
    produces exactly "env: '/tmp/onefile_.../python3': No such file or
    directory" the moment the original process goes away - e.g. right
    after os.execvp hands off to sudo/pkexec below. Nuitka's own docs
    recommend sys.argv[0] as the reliable way to locate "this onefile
    binary" - and since a Nuitka onefile binary is fully self-contained,
    it can just be re-executed directly with no interpreter in front of
    it, the same way the PyInstaller branch above does.

    Plain (unfrozen, non-Nuitka) execution needs the interpreter path
    plus the script path added explicitly, since sys.executable there is
    genuinely just the interpreter.
    """
    if getattr(sys, "frozen", False):
        return [sys.executable] + sys.argv[1:]
    if "__compiled__" in globals():
        return [os.path.abspath(sys.argv[0])] + sys.argv[1:]
    return [sys.executable, os.path.abspath(sys.argv[0])] + sys.argv[1:]


def _relaunch_as_root_linux() -> None:
    """Re-exec the whole app as root, prompting for a password exactly once
    up front so nothing later in the session (drive prep, permission
    fixes, etc.) needs to ask again.

    Elevation strategy, in order:
      1. Cached/passwordless sudo (NOPASSWD rule or already-cached
         credentials) - silent, no dialog at all.
      2. pkexec - shows a native graphical password dialog. This is the
         important path for a desktop app: it works whether YUMI was
         launched from a terminal or by double-clicking a desktop icon,
         since it doesn't depend on a controlling terminal the way sudo's
         own prompt does.
      3. Plain sudo - falls back to sudo's own TTY password prompt. Only
         useful if there's a controlling terminal (e.g. launched via
         `./yumi_py` from a shell); if launched from a desktop icon with
         neither pkexec nor a cached sudo credential available, sudo has
         nowhere to prompt and will simply fail, same as it always would.

    os.execvp replaces this process outright in every case - there's no
    Python process left afterward to layer any additional prompting on
    top of sudo's/pkexec's own, and no risk of asking for the password
    twice.

    Both sudo and pkexec commonly reset $HOME to /root for the elevated
    process (sudo does this by default via the "always_set_home" sudoers
    setting even when -E is passed; pkexec always does it). Tk/X11 look
    up the X authentication cookie at $XAUTHORITY, falling back to
    $HOME/.Xauthority if that's unset - so once $HOME becomes /root,
    that fallback silently points at a file that doesn't exist, the X11
    connection is refused, and Tk throws trying to open its root window.
    The practical symptom is exactly "enter password, then it instantly
    closes with no visible error" (there's no console attached to a
    desktop-launched binary to show one). The fix is to explicitly
    forward the real DISPLAY/XAUTHORITY values into the elevated
    process ourselves rather than relying on HOME-relative fallbacks.
    """
    has_sudo = bool(shutil.which("sudo"))
    has_pkexec = bool(shutil.which("pkexec"))

    if not has_sudo and not has_pkexec:
        messagebox.showerror(
            "Elevation tool not found",
            "YUMI needs to run as root and requires sudo or pkexec to be "
            "installed.\n\nInstall one of them, or run YUMI manually as root.",
        )
        sys.exit(1)

    cmd = _relaunch_cmd()

    # Capture the *current* (pre-elevation) DISPLAY/XAUTHORITY so we can
    # hand them to the elevated process explicitly, regardless of what
    # HOME gets reset to. If XAUTHORITY isn't set at all, fall back to
    # the conventional ~/.Xauthority path for the real (pre-elevation)
    # user - root can read it fine (root bypasses file permissions), the
    # problem is only ever locating it once HOME points at /root instead.
    display = os.environ.get("DISPLAY", "")
    xauth = os.environ.get("XAUTHORITY") or str(Path.home() / ".Xauthority")

    # Best-effort extra safety net: explicitly allow the root user to
    # connect to this X session. Harmless no-op if xhost isn't installed
    # (e.g. a minimal/Wayland-only system) or the session doesn't use X11.
    if display and shutil.which("xhost"):
        try:
            _run(["xhost", "+SI:localuser:root"], capture_output=True, timeout=3)
        except Exception:
            ignored()

    def _env_wrap(base_cmd: List[str]) -> List[str]:
        """Prefix a command with `env DISPLAY=... XAUTHORITY=...` so the
        elevated process gets the real values no matter how HOME/env
        gets reset by sudo or pkexec."""
        assignments = []
        if display:
            assignments.append(f"DISPLAY={display}")
        if xauth:
            assignments.append(f"XAUTHORITY={xauth}")
        if not assignments:
            return base_cmd
        return ["env"] + assignments + base_cmd

    # 1. Passwordless sudo (cached credentials or a NOPASSWD rule) - no
    #    dialog needed at all.
    if has_sudo:
        try:
            test = _run(["sudo", "-n", "true"], capture_output=True, timeout=3)
        except Exception:
            test = None
        if test is not None and test.returncode == 0:
            try:
                os.execvp("sudo", ["sudo", "-E"] + _env_wrap(cmd))
            except OSError:
                ignored()  # fall through to the other strategies below

    # 2. pkexec - native GUI password dialog, no controlling terminal
    #    required. Preferred over sudo's TTY prompt for a desktop app.
    if has_pkexec:
        try:
            os.execvp("pkexec", ["pkexec"] + _env_wrap(cmd))
        except OSError:
            ignored()  # fall through to plain sudo below

    # 3. Plain sudo - relies on sudo's own TTY prompt, exactly like the
    #    user typing `sudo ./yumi_py` themselves in a terminal.
    if has_sudo:
        try:
            os.execvp("sudo", ["sudo"] + _env_wrap(cmd))
        except OSError as e:
            messagebox.showerror("Elevation failed", f"Could not run sudo: {e}")
            sys.exit(1)

    messagebox.showerror(
        "Elevation failed",
        "Could not elevate to root using pkexec or sudo.",
    )
    sys.exit(1)


if __name__ == "__main__":
    main()