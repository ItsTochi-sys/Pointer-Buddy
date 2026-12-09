"""
Pointer Buddy for Mac
A tiny puppy who trots along beside your mouse pointer. He does tricks, plays
fetch, naps in his bed, wears seasonal outfits, and handles simple commands
like "open Safari", "volume up" or "remind me at 3pm to call mom".
No AI - everything runs on your Mac. Uses only Python's built-in libraries.

Start him once with:   python3 pointer_buddy_mac.py
He then makes a "Pointer Buddy" app in your Applications folder - use that
(or Spotlight: type "Pointer Buddy") to open him from then on.

Talk to him:
  Click his Dock icon to open his chat box (commands + tricks menu).
  When he's active, the menu bar has a "Buddy" menu with everything.
  Wiggle the mouse next to him to pet him. Click his bed to send him to bed;
  click him to wake him up. Drag the bed to move it.

Shortcuts (work after you allow "Input Monitoring" - see the note in the chat box):
  Ctrl+Shift+Space   open / close the chat box
  Ctrl+Shift+B       throw his ball
  Ctrl+Shift+H       hide / show him
  Ctrl+Shift+Q       quit
"""

import ctypes
import ctypes.util
import json
import math
import os
import platform
import plistlib
import queue
import random
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
import traceback
import webbrowser
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

VERSION = "1.0.0"
UPDATE_REPO = "ItsTochi-sys/Pointer-Buddy"    # where new versions are published
FROZEN = getattr(sys, "frozen", False)       # True when installed as "Pointer Buddy.app"
APP_DIR = os.path.dirname(sys.executable if FROZEN else os.path.abspath(__file__))
RES_DIR = getattr(sys, "_MEIPASS", APP_DIR)  # his icon and sounds
if FROZEN:   # installed: keep your settings in your Library folder
    DATA_DIR = os.path.expanduser("~/Library/Application Support/PointerBuddy")
    os.makedirs(DATA_DIR, exist_ok=True)
else:
    DATA_DIR = APP_DIR

# ---------------- settings you can tweak ----------------
SCALE = 1.0           # 1.3 = bigger, 0.8 = even smaller
FOLLOW_SPEED = 0.22   # 0.05 = lazy and floaty, 1.0 = glued to the pointer
POPUP_EVERY = 60      # seconds between pop-up tips
BUBBLE_SECONDS = 5    # how long a tip bubble stays up
SLEEP_SECONDS = 30    # pointer still this long -> he goes to his bed for a nap
BED = True            # his floating bed (drag it anywhere). False = he naps by the pointer
BED_WHEN_IDLE = True  # go to bed by himself when you're idle (click him to wake him)
BED_WALK_SPEED = 4    # how fast he strolls to bed (points per frame)
RUN_SPEED = 22        # top speed when he dashes back to the pointer

OUTFIT = "auto"     # auto (changes with the seasons), none, santa, party, witch, sunglasses, flowers
BIRTHDAY = ""       # your birthday as "MM-DD" (e.g. "07-14") - party hat that day!
MOODS = True        # sleepy late at night, bouncy in the morning
IDLE_TRICKS = True  # little things he does by himself while you're not moving
SOUND = "on"        # "on" = dog sounds, "off" = silent
NOTIFICATIONS = True  # reminders also show up as Mac notifications
HOTKEYS = True      # Ctrl+Shift shortcuts (needs Input Monitoring permission)
UPDATE_CHECK = True # check once a day for a new version of Buddy

FUR = "#D9A066"
FUR_DARK = "#BE8447"
EAR = "#B06A30"
CREAM = "#F4E4C8"
LINE = "#6B4022"
EYE_IRIS = "#6B3A1E"
NOSE = "#1D1818"
TONGUE = "#E8737B"
COLLAR = "#2F6FC0"
TAG = "#B9C0C7"
BUBBLE_COLOR = "#FFFDF8"
BUBBLE_EDGE = "#3A3A3A"
TEXT_COLOR = "#222222"
Z_COLOR = "#5A5A5A"
CHAT_BG = "#FFFDF8"
BED_RIM = "#3E78C4"
BED_RIM_DARK = "#24508C"
CUSHION = "#F3E7D3"
CUSHION_SHADE = "#D9C6A4"
UI_FONT = "Helvetica Neue"

TIPS = [
    "Wiggle your mouse next to me for pets!",
    "Click my Dock icon to chat with me.",
    "I know tricks! Try sit, spin, roll over, or play dead.",
    "Try: remind me in 10 minutes to stretch.",
    "Try: open Safari, or open youtube.",
    "Click my bed and I'll take a nap.",
]
# ---------------------------------------------------------

PREF_NAMES = ("OUTFIT", "BIRTHDAY", "SCALE", "FOLLOW_SPEED", "SLEEP_SECONDS", "BED",
              "BED_WHEN_IDLE", "IDLE_TRICKS", "MOODS", "SOUND", "POPUP_EVERY",
              "NOTIFICATIONS", "HOTKEYS", "UPDATE_CHECK")


def _apply_saved_prefs():
    path = os.path.join(DATA_DIR, "buddy_settings.json")
    try:
        with open(path, encoding="utf-8") as f:
            prefs = json.load(f).get("prefs", {})
    except (OSError, ValueError, AttributeError):
        return
    g = globals()
    for name, value in prefs.items():
        if name in PREF_NAMES:
            default = g.get(name)
            if isinstance(default, bool) != isinstance(value, bool):
                continue
            if isinstance(default, float) and isinstance(value, (int, float)):
                g[name] = float(value)
            elif type(value) is type(default):
                g[name] = value


_apply_saved_prefs()

S = SCALE                       # macOS already handles Retina sharpness
DOG_W, DOG_H = 52 * S, 40 * S
MARGIN = 4 * S
GAP = 6 * S
OFFSET_X = 16 * S
OFFSET_Y = 6 * S
W, H = int(300 * S), int(150 * S)
BED_UNITS_W = 86
BED_W, BED_H = int(BED_UNITS_W * S), int(34 * S)
TOP_PAD = 24 * S
BALL_R = 6 * S
BALL_PX = int(BALL_R * 2 + 4)
CLEAR = "systemTransparent"     # Tk's see-through colour on macOS

HERE = APP_DIR
LOG_FILE = os.path.join(DATA_DIR, "buddy_log.txt")
ICON_PNG = os.path.join(RES_DIR, "buddy.png")
ICON_ICNS = os.path.join(RES_DIR, "buddy.icns")
SHOW_FLAG = os.path.join(tempfile.gettempdir(), "pointer_buddy_show.flag")
APP_PATH = os.path.expanduser("~/Applications/Pointer Buddy.app")
LAUNCH_AGENT = os.path.expanduser("~/Library/LaunchAgents/com.pointerbuddy.puppy.plist")


def log_error(message):
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}\n")
    except OSError:
        pass


# =====================================================================
#  Talking to macOS (Objective-C runtime via ctypes - no extra installs)
# =====================================================================

class CGRect(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double),
                ("w", ctypes.c_double), ("h", ctypes.c_double)]


_objc = None


def objc():
    global _objc
    if _objc is None:
        lib = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        lib.objc_getClass.restype = ctypes.c_void_p
        lib.objc_getClass.argtypes = [ctypes.c_char_p]
        lib.sel_registerName.restype = ctypes.c_void_p
        lib.sel_registerName.argtypes = [ctypes.c_char_p]
        ctypes.cdll.LoadLibrary(ctypes.util.find_library("AppKit"))
        _objc = lib
    return _objc


def msg(obj, selector, *args, restype=ctypes.c_void_p, argtypes=(), struct_return=False):
    """Send an Objective-C message: msg(window, "setHasShadow:", False, argtypes=(c_bool,))."""
    lib = objc()
    fname = ("objc_msgSend_stret" if struct_return and platform.machine() == "x86_64"
             else "objc_msgSend")
    fn = ctypes.CFUNCTYPE(restype, ctypes.c_void_p, ctypes.c_void_p, *argtypes)((fname, lib))
    return fn(obj, lib.sel_registerName(selector.encode()), *args)


def ns_class(name):
    return objc().objc_getClass(name.encode())


def ns_string(text):
    return msg(ns_class("NSString"), "stringWithUTF8String:", text.encode("utf-8"),
               argtypes=(ctypes.c_char_p,))


def ns_app():
    return msg(ns_class("NSApplication"), "sharedApplication")


def ns_windows_titled(title):
    """The macOS window(s) behind a Tk window, found by its title."""
    found = []
    wins = msg(ns_app(), "windows")
    count = msg(wins, "count", restype=ctypes.c_ulong)
    for i in range(count):
        w = msg(wins, "objectAtIndex:", i, argtypes=(ctypes.c_ulong,))
        t = msg(w, "title")
        name = msg(t, "UTF8String", restype=ctypes.c_char_p) if t else None
        if name and name.decode("utf-8", "replace") == title:
            found.append(w)
    return found


def mac_window_setup(tk_window, title, click_through):
    """No shadow, on every desktop Space, and (optionally) clicks pass through."""
    tk_window.title(title)
    tk_window.update_idletasks()
    try:
        for w in ns_windows_titled(title):
            msg(w, "setHasShadow:", False, restype=None, argtypes=(ctypes.c_bool,))
            msg(w, "setCollectionBehavior:", 1 | 16 | 256, restype=None,
                argtypes=(ctypes.c_ulong,))
            msg(w, "setIgnoresMouseEvents:", bool(click_through), restype=None,
                argtypes=(ctypes.c_bool,))
        return True
    except Exception as e:
        log_error(f"Window setup ({title}): {e}")
        return False


def set_click_through(title, on):
    try:
        for w in ns_windows_titled(title):
            msg(w, "setIgnoresMouseEvents:", bool(on), restype=None, argtypes=(ctypes.c_bool,))
    except Exception:
        pass


def activate_app():
    try:
        msg(ns_app(), "activateIgnoringOtherApps:", True, restype=None,
            argtypes=(ctypes.c_bool,))
    except Exception:
        pass


def set_dock_icon(path):
    try:
        if os.path.isfile(path):
            img = msg(msg(ns_class("NSImage"), "alloc"), "initWithContentsOfFile:",
                      ns_string(path), argtypes=(ctypes.c_void_p,))
            if img:
                msg(ns_app(), "setApplicationIconImage:", img, restype=None,
                    argtypes=(ctypes.c_void_p,))
    except Exception as e:
        log_error(f"Dock icon: {e}")


_screens_cache = (0.0, None)


def screens():
    """Every display as ((left, top, right, bottom), work_area) in Tk's coordinates
    (top-left of the main display is 0,0). Work area leaves out the menu bar and Dock."""
    global _screens_cache
    if time.time() - _screens_cache[0] < 2 and _screens_cache[1]:
        return _screens_cache[1]
    result = []
    try:
        arr = msg(ns_class("NSScreen"), "screens")
        n = msg(arr, "count", restype=ctypes.c_ulong)
        main_h = None
        for i in range(n):
            s = msg(arr, "objectAtIndex:", i, argtypes=(ctypes.c_ulong,))
            f = msg(s, "frame", restype=CGRect, struct_return=True)
            v = msg(s, "visibleFrame", restype=CGRect, struct_return=True)
            if main_h is None:
                main_h = f.h

            def flip(r):
                top = main_h - (r.y + r.h)
                return (int(r.x), int(top), int(r.x + r.w), int(top + r.h))
            result.append((flip(f), flip(v)))
    except Exception:
        result = []
    if not result:
        w_, h_ = _tk_screen_size
        result = [((0, 0, w_, h_), (0, 25, w_, h_ - 70))]
    _screens_cache = (time.time(), result)
    return result


_tk_screen_size = (1440, 900)


def virtual_screen():
    rects = [r for r, _ in screens()]
    left = min(r[0] for r in rects)
    top = min(r[1] for r in rects)
    right = max(r[2] for r in rects)
    bottom = max(r[3] for r in rects)
    return left, top, right - left, bottom - top


def monitor_at(x, y):
    best = None
    for rect, work in screens():
        if rect[0] <= x < rect[2] and rect[1] <= y < rect[3]:
            return rect, work
        d = math.hypot(max(rect[0] - x, 0, x - rect[2]), max(rect[1] - y, 0, y - rect[3]))
        if best is None or d < best[0]:
            best = (d, rect, work)
    return best[1], best[2]


def work_area():
    return screens()[0][1]


# ---- keyboard (Ctrl+Shift shortcuts) ----
_cg = None
MAC_KEYS = {"space": 49, "b": 11, "h": 4, "q": 12}


def _quartz():
    global _cg
    if _cg is None:
        _cg = ctypes.cdll.LoadLibrary(
            "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
        _cg.CGEventSourceKeyState.argtypes = [ctypes.c_int32, ctypes.c_uint16]
        _cg.CGEventSourceKeyState.restype = ctypes.c_bool
        _cg.CGEventSourceFlagsState.argtypes = [ctypes.c_int32]
        _cg.CGEventSourceFlagsState.restype = ctypes.c_uint64
    return _cg


def ctrl_shift_down():
    try:
        flags = _quartz().CGEventSourceFlagsState(0)
        return bool(flags & 0x40000) and bool(flags & 0x20000)
    except Exception:
        return False


def key_down(name):
    try:
        return bool(_quartz().CGEventSourceKeyState(0, MAC_KEYS[name]))
    except Exception:
        return False


# ---- things he can do on your Mac ----
def run_quiet(args, timeout=10):
    try:
        return subprocess.run(args, capture_output=True, timeout=timeout).stdout.decode(
            "utf-8", "replace").strip()
    except Exception as e:
        log_error(f"{args[0]}: {e}")
        return ""


def osascript(script):
    return run_quiet(["osascript", "-e", script])


def notify(title, text):
    def esc(s):
        return s.replace("\\", "\\\\").replace('"', '\\"')
    threading.Thread(target=osascript, daemon=True,
                     args=(f'display notification "{esc(text)}" with title "{esc(title)}" '
                           f'sound name "Glass"',)).start()


def change_volume(change):
    if change == "mute":
        muted = osascript("output muted of (get volume settings)") == "true"
        osascript(f"set volume output muted {'false' if muted else 'true'}")
    else:
        step = 12 if change == "up" else -12
        osascript("set volume output volume ((output volume of (get volume settings)) "
                  f"+ ({step}))")


def lock_screen():
    run_quiet(["pmset", "displaysleepnow"])


APP_INDEX = {}
APP_ALIASES = {"chrome": "google chrome", "vs code": "visual studio code",
               "vscode": "visual studio code", "code": "visual studio code",
               "settings": "system settings", "system preferences": "system settings",
               "preferences": "system settings", "word": "microsoft word",
               "excel": "microsoft excel", "powerpoint": "microsoft powerpoint",
               "outlook": "microsoft outlook", "teams": "microsoft teams",
               "app store": "app store", "files": "finder", "file explorer": "finder",
               "explorer": "finder", "notepad": "textedit", "text editor": "textedit",
               "task manager": "activity monitor", "cmd": "terminal",
               "command prompt": "terminal", "paint": "preview", "camera": "photo booth"}
APPS = {"finder": "/System/Library/CoreServices/Finder.app"}


def build_app_index():
    index = {"finder": "/System/Library/CoreServices/Finder.app"}
    roots = ["/Applications", "/Applications/Utilities", "/System/Applications",
             "/System/Applications/Utilities", os.path.expanduser("~/Applications")]
    for root in roots:
        try:
            names = os.listdir(root)
        except OSError:
            continue
        for name in names:
            if name.endswith(".app"):
                index.setdefault(name[:-4].lower(), os.path.join(root, name))
            elif os.path.isdir(os.path.join(root, name)) and root == "/Applications":
                try:   # apps inside folders, e.g. /Applications/Microsoft Office/...
                    for inner in os.listdir(os.path.join(root, name)):
                        if inner.endswith(".app"):
                            index.setdefault(inner[:-4].lower(), os.path.join(root, name, inner))
                except OSError:
                    pass
    if "system settings" not in index and "system preferences" in index:
        index["system settings"] = index["system preferences"]
    APP_INDEX.clear()
    APP_INDEX.update(index)


def mac_folder(name):
    folders = {"downloads": "~/Downloads", "documents": "~/Documents", "desktop": "~/Desktop",
               "pictures": "~/Pictures", "music": "~/Music", "videos": "~/Movies",
               "movies": "~/Movies", "home": "~"}
    path = os.path.expanduser(folders.get(name.lower().strip(), name))
    if os.path.isdir(path):
        return path
    raise ValueError(f"couldn't find the folder '{name}'")


# ---- starting by himself ----
def python_for_launch():
    return sys.executable


def starts_at_login():
    return os.path.isfile(LAUNCH_AGENT)


def set_start_at_login(on):
    try:
        if on:
            os.makedirs(os.path.dirname(LAUNCH_AGENT), exist_ok=True)
            with open(LAUNCH_AGENT, "wb") as f:
                plistlib.dump({"Label": "com.pointerbuddy.puppy",
                               "ProgramArguments": [sys.executable] if FROZEN else
                               [python_for_launch(), os.path.abspath(__file__), "--here"],
                               "RunAtLoad": True, "ProcessType": "Interactive",
                               "WorkingDirectory": HERE}, f)
        elif os.path.isfile(LAUNCH_AGENT):
            os.remove(LAUNCH_AGENT)
        return True
    except OSError as e:
        log_error(f"Start at login: {e}")
        return False


def make_app_bundle():
    """A double-clickable 'Pointer Buddy' app that starts him quietly (no Terminal)."""
    def esc(s):
        return s.replace("\\", "\\\\").replace('"', '\\"')
    script = ('do shell script "nohup " & quoted form of "' + esc(python_for_launch()) +
              '" & " " & quoted form of "' + esc(os.path.abspath(__file__)) +
              '" & " --here > /dev/null 2>&1 &"')
    try:
        os.makedirs(os.path.dirname(APP_PATH), exist_ok=True)
        subprocess.run(["osacompile", "-o", APP_PATH, "-e", script], capture_output=True,
                       timeout=30)
        if os.path.isfile(ICON_ICNS):
            import shutil
            shutil.copyfile(ICON_ICNS, os.path.join(APP_PATH, "Contents", "Resources",
                                                    "applet.icns"))
            os.utime(APP_PATH, None)   # nudge Finder to show the new icon
        return os.path.isdir(APP_PATH)
    except Exception as e:
        log_error(f"Making the app: {e}")
        return False


# ---- one Buddy at a time ----
_lock_file = None


def first_copy(announce=True):
    global _lock_file
    import fcntl
    _lock_file = open(os.path.join(tempfile.gettempdir(), "pointer_buddy.lock"), "w")
    try:
        fcntl.flock(_lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        if not announce:
            _lock_file.close()
            return False
        try:
            with open(SHOW_FLAG, "w") as f:
                f.write("show")
        except OSError:
            pass
        return False


def detach_from_terminal():
    """Started from Terminal? Start a quiet copy that keeps running after Terminal closes."""
    if FROZEN or "--here" in sys.argv or not sys.stdin or not sys.stdin.isatty():
        return False
    try:
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "--here"], cwd=HERE,
                         start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("Pointer Buddy is starting in the background - you can close this window.")
        return True
    except OSError:
        return False


# ---- sounds ----
SOUNDS_FOLDER = "sounds"


def load_sounds():
    folder = os.path.join(RES_DIR, SOUNDS_FOLDER)
    found = {}
    for name in ("woof", "woof_woof", "yelp", "howl", "pant", "shake"):
        path = os.path.join(folder, name + ".wav")
        if os.path.isfile(path):
            found[name] = path
    if "woof" not in found or "woof_woof" not in found:
        try:
            one, two = make_bark_files()
            found.setdefault("woof", one)
            found.setdefault("woof_woof", two)
        except Exception:
            pass
    return found


# =====================================================================
#  Updates: new versions come from the GitHub repository's releases
# =====================================================================

SCRIPT_NAME = os.path.basename(os.path.abspath(__file__))


def version_tuple(text):
    nums = [int(n) for n in re.findall(r"\d+", str(text))[:3]]
    return tuple(nums + [0] * (3 - len(nums)))


def _web_json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": f"PointerBuddy/{VERSION}",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def latest_release():
    """(tag, notes, page_url) of the newest published version."""
    try:
        data = _web_json(f"https://api.github.com/repos/{UPDATE_REPO}/releases/latest")
        return data.get("tag_name", ""), (data.get("body") or "").strip(), data.get("html_url", "")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    # No release published yet: use the highest version tag instead.
    tags = [t.get("name", "") for t in _web_json(f"https://api.github.com/repos/{UPDATE_REPO}/tags")]
    tags = [t for t in tags if re.fullmatch(r"v?\d+(\.\d+)*", t)]
    if tags:
        best = max(tags, key=version_tuple)
        return best, "", f"https://github.com/{UPDATE_REPO}/tree/{best}"
    # No tags either: read the version written in the newest program file.
    source = _raw_file("main")
    found = re.search(r'^VERSION = "([^"]+)"', source, re.M)
    if not found:
        return "", "", ""
    return "v" + found.group(1), "", f"https://github.com/{UPDATE_REPO}"


def _raw_file(ref):
    url = f"https://raw.githubusercontent.com/{UPDATE_REPO}/{ref}/{SCRIPT_NAME}"
    req = urllib.request.Request(url, headers={"User-Agent": f"PointerBuddy/{VERSION}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8")


def download_update(tag):
    """Fetch the new program file, make sure it's valid Python, keep a backup, swap it in."""
    try:
        source = _raw_file(tag)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        source = _raw_file("main")                # version only exists on the main branch
    compile(source, SCRIPT_NAME, "exec")          # refuses anything that isn't valid Python
    found = re.search(r'^VERSION = "([^"]+)"', source, re.M)
    if not found or version_tuple(found.group(1)) <= version_tuple(VERSION):
        raise ValueError("the downloaded file isn't a newer Buddy")
    me = os.path.abspath(__file__)
    backup = os.path.join(APP_DIR, SCRIPT_NAME.replace(".py", ".backup.py"))
    with open(me, "rb") as f_old, open(backup, "wb") as f_bak:
        f_bak.write(f_old.read())
    tmp = me + ".new"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(source)
    os.replace(tmp, me)
    return found.group(1)

# =====================================================================
#  Shared puppy code (same as the Windows version)
# =====================================================================

def rounded_rect(c, x1, y1, x2, y2, r, **kw):
    r = max(1, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1,
           x2, y1 + r, x2, y1 + r, x2, y2 - r, x2, y2 - r, x2, y2,
           x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2, x1, y2,
           x1, y2 - r, x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


def greeting():
    hour = datetime.now().hour
    part = "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"
    return f"Good {part}! Woof!"


def shorten(text, limit):
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut + "... (more in chat)"


class Pen:
    """Draws in the puppy's own little coordinate grid (52 x 40, facing right),
    flipping and scaling into the window."""

    def __init__(self, c, left, top, facing_right):
        self.c, self.left, self.top, self.right = c, left, top, facing_right

    def x(self, v):
        return self.left + (v if self.right else 52 - v) * S

    def y(self, v):
        return self.top + v * S

    def pts(self, *xy):
        out = []
        for i in range(0, len(xy), 2):
            out += [self.x(xy[i]), self.y(xy[i + 1])]
        return out

    def oval(self, x1, y1, x2, y2, fill, outline=LINE, width=1):
        a, b = sorted((self.x(x1), self.x(x2)))
        self.c.create_oval(a, self.y(y1), b, self.y(y2), fill=fill,
                           outline=outline, width=width * S if outline else 0)

    def circle(self, cx, cy, r, fill, outline=LINE, width=1):
        self.oval(cx - r, cy - r, cx + r, cy + r, fill, outline, width)

    def blob(self, *xy, fill, outline=LINE):
        self.c.create_polygon(self.pts(*xy), smooth=True, fill=fill,
                              outline=outline, width=S)

    def stroke(self, *xy, fill, width, smooth=False):
        self.c.create_line(self.pts(*xy), fill=fill, width=width * S,
                           capstyle="round", joinstyle="round", smooth=smooth)

    def outlined_stroke(self, *xy, fill, width, smooth=False):
        self.stroke(*xy, fill=LINE, width=width + 2, smooth=smooth)
        self.stroke(*xy, fill=fill, width=width, smooth=smooth)

    def arc(self, x1, y1, x2, y2, start, extent, width=1, color=LINE):
        a, b = sorted((self.x(x1), self.x(x2)))
        if not self.right:
            start = 180 - start - extent
        self.c.create_arc(a, self.y(y1), b, self.y(y2), start=start,
                          extent=extent, style="arc", outline=color,
                          width=width * S)


def draw_bed(c, ox, oy, part):
    """Draw the bed at (ox, oy) on canvas c. part = "back" (rim + cushion) or "front" (front lip)."""
    u = S

    def X(v):
        return ox + v * u

    def Y(v):
        return oy + v * u

    if part == "back":
        c.create_oval(X(1), Y(1), X(BED_UNITS_W - 1), Y(32), fill=BED_RIM,
                      outline=BED_RIM_DARK, width=1.2 * u)
        c.create_oval(X(9), Y(7), X(BED_UNITS_W - 9), Y(24), fill=CUSHION,
                      outline=CUSHION_SHADE, width=u)
        c.create_arc(X(14), Y(9), X(BED_UNITS_W - 14), Y(22), start=20, extent=140,
                     style="arc", outline="#FFFFFF", width=1.2 * u)
        return

    # Front lip: band between the cushion's lower edge and the bed's outer lower edge
    cx = BED_UNITS_W / 2
    outer, inner = [], []
    for i in range(25):
        a = math.pi * i / 24
        outer += [X(cx + (cx - 1) * math.cos(a)), Y(17.5 + 15 * math.sin(a))]
        inner += [X(cx + (cx - 9) * math.cos(a)), Y(15.5 + 8.5 * math.sin(a))]
    pts = outer
    for i in range(24, -1, -1):
        pts += inner[2 * i:2 * i + 2]
    c.create_polygon(pts, fill=BED_RIM, outline=BED_RIM_DARK, width=1.2 * u)
    # little paw print on the front
    px, py = cx, 28.3
    c.create_oval(X(px - 2.2), Y(py - 1.2), X(px + 2.2), Y(py + 2), fill="#FFFFFF", outline="")
    for dx, dy in ((-2.6, -2.2), (-0.9, -3.3), (0.9, -3.3), (2.6, -2.2)):
        c.create_oval(X(px + dx - 0.8), Y(py + dy - 0.8), X(px + dx + 0.8), Y(py + dy + 0.8),
                      fill="#FFFFFF", outline="")


def settings_path():
    return os.path.join(DATA_DIR, "buddy_settings.json")


def load_settings():
    try:
        with open(settings_path(), encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(data):
    try:
        with open(settings_path(), "w", encoding="utf-8") as f:
            json.dump(data, f)
    except OSError:
        pass


TRICK_WORDS = {
    "sit": "sit", "sit down": "sit",
    "spin": "spin", "turn around": "spin", "twirl": "spin", "do a spin": "spin",
    "roll over": "roll", "roll": "roll",
    "beg": "beg",
    "play dead": "dead", "bang": "dead",
    "speak": "speak", "bark": "speak",
    "paw": "paw", "shake": "paw", "shake hands": "paw", "give me your paw": "paw",
    "give paw": "paw", "high five": "paw", "give me five": "paw",
    "jump": "jump", "hop": "jump",
    "lie down": "lie", "lay down": "lie", "down": "lie",
    "good boy": "wag", "good dog": "wag", "good puppy": "wag", "whos a good boy": "wag",
    "i love you": "wag", "love you": "wag", "good job": "wag",
    "fetch": "fetch", "play fetch": "fetch", "lets play fetch": "fetch",
    "throw the ball": "fetch", "ball": "fetch", "go get it": "fetch",
    "stretch": "bow", "yawn": "yawn", "scratch": "scratch", "chase your tail": "chase",
}


AI_TRICKS = {"play_dead": "dead", "lie_down": "lie", "happy": "wag", "roll_over": "roll",
             "shake": "paw", "high_five": "paw", "dance": "spin"}


TRICK_TIME = {"sit": 3.0, "spin": 1.3, "roll": 2.2, "beg": 2.6, "dead": 3.2, "speak": 1.4,
              "paw": 2.6, "jump": 1.2, "lie": 3.5, "wag": 2.0, "bow": 1.9, "yawn": 1.6,
              "scratch": 1.8, "chase": 1.8, "sniff": 1.6}


TRICK_LINES = {"sit": "*sits nicely*", "spin": "Wheee!", "roll": "Rolling over!",
               "beg": "Pretty please?", "dead": "Bang... *flop*", "speak": "Woof! Woof!",
               "paw": "Here's my paw!", "jump": "Boing!", "lie": "*lies down*",
               "wag": "Aww, I love you too!"}


IDLE_MOVES = {
    "normal": [("scratch", 2), ("yawn", 1), ("bow", 2), ("chase", 1), ("sniff", 2),
               ("lie", 1), ("wag", 1)],
    "sleepy": [("yawn", 4), ("lie", 3), ("bow", 1), ("scratch", 1)],
    "excited": [("chase", 3), ("jump", 2), ("wag", 2), ("spin", 2), ("bow", 1), ("sniff", 1)],
}


def parse_trick(text):
    """'Sit, Buddy!' -> 'sit'. Only whole short commands count, not questions."""
    t = re.sub(r"[^a-z ]", "", text.lower().replace("'", ""))
    words = [w for w in t.split() if w not in ("buddy", "please", "now", "hey", "ok", "okay")]
    return TRICK_WORDS.get(" ".join(words))


def current_mood():
    if not MOODS:
        return "normal"
    hour = datetime.now().hour
    if hour >= 23 or hour < 5:
        return "sleepy"
    if 6 <= hour < 10:
        return "excited"
    return "normal"


def seasonal_outfit():
    d = datetime.now()
    md = d.strftime("%m-%d")
    if (BIRTHDAY and md == BIRTHDAY.strip()) or md == "01-01":
        return "party"
    if d.month == 12:
        return "santa"
    if d.month == 10 and d.day >= 24:
        return "witch"
    if d.month in (6, 7, 8):
        return "sunglasses"
    if d.month in (4, 5):
        return "flowers"
    return "none"


SITES = {"youtube": "https://www.youtube.com", "google": "https://www.google.com",
         "gmail": "https://mail.google.com", "google maps": "https://maps.google.com",
         "maps": "https://maps.google.com", "google drive": "https://drive.google.com",
         "netflix": "https://www.netflix.com", "amazon": "https://www.amazon.com",
         "facebook": "https://www.facebook.com", "instagram": "https://www.instagram.com",
         "twitter": "https://x.com", "x": "https://x.com", "reddit": "https://www.reddit.com",
         "wikipedia": "https://www.wikipedia.org", "github": "https://github.com",
         "linkedin": "https://www.linkedin.com", "twitch": "https://www.twitch.tv",
         "claude": "https://claude.ai", "outlook web": "https://outlook.live.com"}


FOLDER_WORDS = {"downloads": "downloads", "download": "downloads", "documents": "documents",
                "docs": "documents", "desktop": "desktop", "pictures": "pictures",
                "photos folder": "pictures", "music": "music", "videos": "videos"}


NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                "seven": 7, "eight": 8, "nine": 9, "ten": 10, "fifteen": 15, "twenty": 20,
                "thirty": 30, "forty five": 45, "half an": 0.5, "half a": 0.5}


NUM = r"(\d+(?:\.\d+)?|an?|one|two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty|thirty|forty five|half an?)"


UNIT = r"(seconds?|secs?|minutes?|mins?|hours?|hrs?|days?)"


TIME = r"(\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)?|noon|midnight)"


def find_app(name):
    """'chrome' -> the Google Chrome shortcut, if it's installed."""
    n = APP_ALIASES.get(name.lower().strip(), name.lower().strip())
    if not n:
        return None
    if n in APP_INDEX:
        return APP_INDEX[n]
    matches = [k for k in APP_INDEX if f" {n} " in f" {k} "]
    if matches:
        return APP_INDEX[min(matches, key=len)]
    return None


def amount(word):
    word = word.strip()
    return float(word) if re.fullmatch(r"\d+(?:\.\d+)?", word) else NUMBER_WORDS.get(word, 1)


def seconds_for(num, unit):
    n = amount(num)
    u = unit[0]
    return n * {"s": 1, "m": 60, "h": 3600, "d": 86400}[u]


def clock_time(text, tomorrow=False):
    """'3pm' / '15:30' / 'noon' -> the next timestamp at that time."""
    text = text.replace(".", "").replace(" ", "")
    now = datetime.now()
    if text == "noon":
        hour, minute, ampm = 12, 0, "fixed"
    elif text == "midnight":
        hour, minute, ampm = 0, 0, "fixed"
    else:
        m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?(am|pm)?", text)
        if not m:
            return None
        hour, minute, ampm = int(m.group(1)), int(m.group(2) or 0), m.group(3)
        if hour > 23 or minute > 59:
            return None
        if ampm == "pm" and hour < 12:
            hour += 12
        elif ampm == "am" and hour == 12:
            hour = 0
    base = now + timedelta(days=1) if tomorrow else now
    options = [base.replace(hour=hour, minute=minute, second=0, microsecond=0)]
    if ampm is None and hour <= 12:   # "at 3" - whichever 3 o'clock comes next
        options.append(options[0] + timedelta(hours=12) if hour < 12 else options[0] - timedelta(hours=12))
    future = [o for o in options if o.timestamp() > time.time()]
    if not future:
        future = [min(options) + timedelta(days=1)]
    return min(future).timestamp()


def pretty_minutes(minutes):
    if minutes < 1:
        n, unit = round(minutes * 60), "second"
    elif minutes < 60:
        n, unit = round(minutes, 1), "minute"
    else:
        n, unit = round(minutes / 60, 1), "hour"
    n = int(n) if float(n).is_integer() else n
    return f"{n} {unit}{'' if n == 1 else 's'}"


def when_phrase(at):
    same_day = datetime.fromtimestamp(at).date() == datetime.now().date()
    return ("at " if same_day else "") + nice_time(at)


def you_form(text):
    swaps = {"my": "your", "me": "you", "i": "you", "i'm": "you're", "myself": "yourself",
             "mine": "yours", "am": "are"}
    return " ".join(swaps.get(w.lower(), w) for w in text.split())


def parse_instant(text):
    """Understand simple commands on the spot. Returns (actions, reply) or None."""
    t = text.strip().lower()
    t = re.sub(r"[.!?]+$", "", t)
    t = re.sub(r"^((hey|ok|okay|hi)\s+)?(buddy[,\s]+)", "", t)
    t = re.sub(r"^((please|can you|could you|would you|will you)\s+)+", "", t)
    t = re.sub(r"(\s+(please|for me|now|thanks|thank you))+$", "", t).strip()
    t = t.replace("’", "'")

    if t in ("what time is it", "whats the time", "what's the time", "time", "what is the time"):
        return [], f"It's {datetime.now():%I:%M %p}.".replace(" 0", " ")
    if t in ("whats the date", "what's the date", "what day is it", "what is the date",
             "what's today's date", "whats today", "what's today", "date"):
        now = datetime.now()
        return [], f"It's {now:%A, %B} {now.day}, {now:%Y}."

    if t in ("volume up", "turn it up", "turn the volume up", "turn up the volume", "louder"):
        return [{"type": "volume", "change": "up"}], "Louder it is!"
    if t in ("volume down", "turn it down", "turn the volume down", "turn down the volume",
             "quieter", "softer"):
        return [{"type": "volume", "change": "down"}], "Turning it down."
    if t in ("mute", "unmute", "mute the sound", "mute the volume", "unmute the sound",
             "mute volume", "mute sound"):
        return [{"type": "volume", "change": "mute"}], "Done!"
    if re.fullmatch(r"lock (my |the )?(pc|computer|screen|laptop|mac|macbook)", t):
        return [{"type": "lock_pc"}], "Locking your Mac. See you soon!"

    m = re.fullmatch(r"(search|google|look up)( the web| google| online| the internet)?( for)? (.+)", t)
    if m:
        return [{"type": "search_web", "query": m.group(4)}], f"Searching for {m.group(4)}!"

    m = re.fullmatch(r"(open|launch|start|run|go to|show me)( up)? (my |the )?(.+?)"
                     r"( app| application| program| folder| website| site)?", t)
    if m:
        target = m.group(4).strip()
        if target in FOLDER_WORDS:
            return ([{"type": "open_folder", "folder": FOLDER_WORDS[target]}],
                    f"Opening your {FOLDER_WORDS[target].capitalize()} folder!")
        if target in SITES:
            return [{"type": "open_url", "url": SITES[target]}], f"Opening {target.title()}!"
        if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+(/\S*)?", target):
            return [{"type": "open_url", "url": target}], f"Opening {target}!"
        if find_app(target) or target in APPS:
            return [{"type": "open_app", "name": target}], f"Opening {target.title()}!"

    n_, u_ = "(?P<n>" + NUM[1:], "(?P<u>" + UNIT[1:]
    m = (re.fullmatch(rf"(?:set |start )?(?:an? )?(?:timer|alarm)(?: for)? {n_}[ -]{u_}", t)
         or re.fullmatch(rf"(?:set |start )?(?:an? )?{n_}[ -]{u_} (?:timer|alarm)", t))
    if m:
        minutes = seconds_for(m.group("n"), m.group("u")) / 60
        return [{"type": "set_timer", "minutes": minutes, "label": ""}], \
            f"Timer set for {pretty_minutes(minutes)}!"

    for pattern, order in (
            (rf"remind me (?:in|after) {NUM} {UNIT} (?:to|that|about) (.+)", ("n", "u", "x")),
            (rf"remind me (?:to|that|about) (.+?) (?:in|after) {NUM} {UNIT}", ("x", "n", "u"))):
        m = re.fullmatch(pattern, t)
        if m:
            parts = dict(zip(order, m.groups()))
            at = time.time() + seconds_for(parts["n"], parts["u"])
            what = parts["x"]
            return ([{"type": "set_reminder", "minutes": (at - time.time()) / 60, "text": what}],
                    f"Okay! I'll remind you to {you_form(what)} {when_phrase(at)}.")
    for pattern, order in (
            (rf"remind me (tomorrow )?(?:at|by) {TIME}( tomorrow)? (?:to|that|about) (.+)",
             ("d1", "tm", "d2", "x")),
            (rf"remind me (?:to|that|about) (.+?) (tomorrow )?(?:at|by) {TIME}( tomorrow)?",
             ("x", "d1", "tm", "d2"))):
        m = re.fullmatch(pattern, t)
        if m:
            parts = dict(zip(order, m.groups()))
            at = clock_time(parts["tm"], tomorrow=bool(parts["d1"] or parts["d2"]))
            if at:
                what = parts["x"]
                when = datetime.fromtimestamp(at).strftime("%Y-%m-%d %H:%M")
                return ([{"type": "set_reminder", "when": when, "text": what}],
                        f"Okay! I'll remind you to {you_form(what)} {when_phrase(at)}.")
    return None


def parse_when(value):
    """'2026-12-31 15:00' / '15:00' / '3:00 PM' -> a timestamp in the future."""
    value = str(value).strip().replace("T", " ")
    now = datetime.now()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %I:%M %p"):
        try:
            return datetime.strptime(value, fmt).timestamp()
        except ValueError:
            pass
    for fmt in ("%H:%M", "%I:%M %p", "%I %p", "%I:%M%p", "%I%p"):
        try:
            t = datetime.strptime(value.upper(), fmt)
            when = now.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)
            if when.timestamp() <= time.time():
                when = when.replace(day=now.day) + timedelta(days=1)
            return when.timestamp()
        except ValueError:
            pass
    raise ValueError(f"I couldn't understand the time '{value}'")


def nice_time(ts):
    when, now = datetime.fromtimestamp(ts), datetime.now()
    clock = when.strftime("%I:%M %p").lstrip("0")
    if when.date() == now.date():
        return clock
    if when.date() == (now + timedelta(days=1)).date():
        return "tomorrow at " + clock
    return f"{when:%a %b} {when.day} at {clock}"


def make_bark_files():
    """Synthesise a little 'woof' and 'woof woof' as WAV files. Returns their paths."""
    rate = 22050
    rnd = random.Random(7)

    def woof(start_hz, length):
        samples, phase = [], 0.0
        n = int(rate * length)
        for i in range(n):
            t = i / rate
            p = i / n
            hz = start_hz * (1 - 0.5 * p) * (1 + 0.04 * math.sin(t * 90))
            phase += 2 * math.pi * hz / rate
            tone = (0.62 * math.sin(phase) + 0.3 * math.sin(2 * phase + 0.3)
                    + 0.14 * math.sin(3 * phase + 0.6))
            breath = (rnd.random() * 2 - 1) * 0.35 * math.exp(-t / 0.025)
            env = min(1.0, t / 0.008) * (1 - p) ** 1.6
            samples.append(math.tanh(1.8 * (tone + breath) * env) * 0.8)
        return samples

    def wav(samples):
        data = b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32000)) for s in samples)
        return (b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt "
                + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16)
                + b"data" + struct.pack("<I", len(data)) + data)

    one = woof(760, 0.17)
    two = one + [0.0] * int(rate * 0.09) + woof(640, 0.19)
    folder = tempfile.gettempdir()
    paths = []
    for name, samples in (("buddy_woof.wav", one), ("buddy_woof_woof.wav", two)):
        path = os.path.join(folder, name)
        with open(path, "wb") as f:
            f.write(wav(samples))
        paths.append(path)
    return paths


WOOF_WORDS = re.compile(r"\b(woof|arf|ruff|bark)(\s*[-,]?\s*(woof|arf|ruff))*\b[!.]*",
                        re.IGNORECASE)


class Buddy:
    def __init__(self):
        global _tk_screen_size
        self.root = tk.Tk()
        _tk_screen_size = (self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        self.root.report_callback_exception = (
            lambda *exc: log_error("".join(traceback.format_exception(*exc))))
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparent", True)
        self.root.config(bg=CLEAR)
        self.c = tk.Canvas(self.root, width=W, height=H, bg=CLEAR, highlightthickness=0)
        self.c.pack()
        self.font = (UI_FONT, -int(12 * S))
        self.zfont = (UI_FONT, -int(9 * S), "bold")

        px, py = self.root.winfo_pointerxy()
        self.x, self.y = float(px), float(py)
        self.root.geometry(f"{W}x{H}+{int(self.x)}+{int(self.y)}")
        mac_window_setup(self.root, "PointerBuddyDog", click_through=True)
        set_dock_icon(ICON_PNG)

        now = time.time()
        self.flip_x = self.flip_y = False
        self.facing_right = False
        self.visible = True
        self.keys_was = {}
        self.last_pointer = (px, py)
        self.last_move = now
        self.walk = 0.0
        self.phase = 0.0
        self.tip_index = -1
        self.msg = ""
        self.bubble_start = self.bubble_end = 0.0
        self.say(greeting(), BUBBLE_SECONDS, start=now + 0.4)
        self.next_popup = now + POPUP_EVERY
        self.next_topmost = now + 2
        self.next_flag_check = 0.0

        # These exist for the shared puppy code; the Mac version has no AI tasks
        self.ui = queue.Queue()
        self.thinking = self.busy = self.listening = False
        self.chat_open = False
        saved = load_settings()
        self.reminders = [r for r in saved.get("reminders", [])
                          if isinstance(r, dict) and "at" in r]

        self.sound = SOUND
        self.sounds = load_sounds()
        self.shake_until = 0.0
        self.panted = False
        self.state = "follow"
        self.state_since = now
        self.anim = None
        self.next_idle = now + 8
        self.resting = False
        self.petting = False
        self.pet_until = 0.0
        self.last_pant = 0.0
        self.ptr_hist = []
        self.hearts = []
        self.next_heart = 0.0
        self.outfit = None
        self.mouth_off = (DOG_W, 30 * S)
        self.mouth_at = (0.0, 0.0)
        self.ball = None
        self.wake_request = False
        self.bed_request = False
        self.clickable = False
        self.settings_win = None
        self.update_info = None
        self.next_update_check = now + 90
        self.root.after(500, lambda: self.bark(2))
        self.root.after(2500, self.greet_after_update)

        self.build_menubar()
        self.build_chat()
        self.build_bed()
        self.build_ball()
        self.root.createcommand("::tk::mac::ReopenApplication", self.dock_clicked)
        self.root.createcommand("::tk::mac::Quit", self.shutdown)
        self.root.createcommand("::tk::mac::ShowPreferences", self.open_settings)
        threading.Thread(target=build_app_index, daemon=True).start()
        self.root.after(3000, self.first_run_setup)

        self.tick()
        self.root.mainloop()

    # ---------- sound ----------
    def play(self, name):
        path = self.sounds.get(name)
        if self.sound == "off" or not path:
            return
        try:
            subprocess.Popen(["afplay", path], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError:
            pass

    def say_reply(self, text):
        bubble = shorten(text, 220)
        self.say(bubble, min(30, max(5, len(bubble) * 0.07)))
        if WOOF_WORDS.search(text):
            self.bark(1)

    # ---------- main loop ----------
    def tick(self):
        now = time.time()
        px, py = self.root.winfo_pointerxy()
        if HOTKEYS:
            cs = ctrl_shift_down()
            if cs and key_down("q"):
                self.shutdown()
                return
            if self.pressed_once("h", cs and key_down("h")):
                self.toggle()
            if self.pressed_once("b", cs and key_down("b")) and self.visible:
                self.throw_ball()
            if self.pressed_once("space", cs and key_down("space")):
                self.close_chat() if self.chat_open else self.open_chat()
        self.process_ui(now)
        self.check_timers(now)
        self.check_show_flag(now)
        self.check_updates_due(now)
        if self.visible:
            self.update(now, px, py)
            self.update_ball(now)
        self.root.after(16, self.tick)

    def toggle(self):
        self.visible = not self.visible
        for win in (self.root, self.bed):
            if win is None:
                continue
            if self.visible:
                win.deiconify()
            else:
                win.withdraw()
        if self.visible:
            self.root.lift()
            self.root.attributes("-topmost", True)

    def dock_clicked(self):
        if not self.visible:
            self.toggle()
        self.open_chat()

    def check_show_flag(self, now):
        if now < self.next_flag_check:
            return
        self.next_flag_check = now + 1
        if os.path.exists(SHOW_FLAG):
            try:
                os.remove(SHOW_FLAG)
            except OSError:
                pass
            if not self.visible:
                self.toggle()
            if self.state in ("to_bed", "sleeping"):
                self.wake_request = True
            self.say("I'm right here! Woof!", 3)
            self.bark(1)

    def check_timers(self, now):
        due = [r for r in self.reminders if now >= r["at"]]
        if not due:
            return
        for r in due:
            self.reminders.remove(r)
            late = now - r["at"] > 120
            text = r.get("text", "")
            if r.get("kind") == "timer":
                msg_ = f"Time's up!{f' ({text})' if text else ''} Awoooo!"
            elif late:
                msg_ = f"While I was away, you had a reminder: {text} ({nice_time(r['at'])})"
            else:
                msg_ = f"Reminder: {text}! Awoooo!"
            self.say(msg_, 15)
            self.log_add("buddy", "Buddy: ", msg_)
            if NOTIFICATIONS:
                notify("Buddy", msg_.replace(" Awoooo!", ""))
        self.play("howl")
        if self.state in ("sleeping", "to_bed"):
            self.wake_request = True
        self.last_move = now
        self.save_reminders()

    # ---------- windows: bed and ball ----------
    def build_bed(self):
        self.bed = None
        self.bed_dragging = False
        self.in_bed = False
        if not BED:
            return
        b = tk.Toplevel(self.root)
        b.overrideredirect(True)
        b.attributes("-topmost", True)
        b.attributes("-transparent", True)
        b.config(bg=CLEAR)
        cv = tk.Canvas(b, width=BED_W, height=BED_H, bg=CLEAR, highlightthickness=0,
                       cursor="fleur")
        cv.pack()
        draw_bed(cv, 0, 0, "back")
        draw_bed(cv, 0, 0, "front")
        self.bed_front_ids = cv.find_all()[-6:]
        self.bed_canvas = cv
        saved = load_settings()
        vx, vy, vw, vh = virtual_screen()
        if "bed_x" in saved and "bed_y" in saved:
            x, y = int(saved["bed_x"]), int(saved["bed_y"])
        else:   # bottom-right of the main screen, above the Dock
            _, _, right, bottom = work_area()
            x, y = int(right - BED_W - 40 * S), int(bottom - BED_H - 16 * S)
        x = min(max(x, vx), vx + vw - BED_W)
        y = min(max(y, vy), vy + vh - BED_H)
        self.bed_pos = (x, y)
        b.geometry(f"{BED_W}x{BED_H}+{x}+{y}")
        mac_window_setup(b, "PointerBuddyBed", click_through=False)
        cv.bind("<ButtonPress-1>", self.bed_press)
        cv.bind("<B1-Motion>", self.bed_drag)
        cv.bind("<ButtonRelease-1>", self.bed_release)
        for ev in ("<Button-2>", "<Button-3>", "<Control-Button-1>"):   # right/ctrl-click: menu
            cv.bind(ev, self.bed_menu)
        self.c.bind("<ButtonRelease-1>", self.buddy_clicked)
        self.bed = b
        self.root.lift()

    def build_ball(self):
        b = tk.Toplevel(self.root)
        b.overrideredirect(True)
        b.attributes("-topmost", True)
        b.attributes("-transparent", True)
        b.config(bg=CLEAR)
        cv = tk.Canvas(b, width=BALL_PX, height=BALL_PX, bg=CLEAR, highlightthickness=0)
        cv.pack()
        c, r = BALL_PX / 2, BALL_R
        cv.create_oval(c - r, c - r, c + r, c + r, fill="#D4E23A", outline="#8FA11A", width=S)
        cv.create_arc(c - r * 1.6, c - r * 0.9, c + r * 0.2, c + r * 0.9, start=-50, extent=100,
                      style="arc", outline="white", width=1.2 * S)
        cv.create_arc(c - r * 0.2, c - r * 0.9, c + r * 1.6, c + r * 0.9, start=130, extent=100,
                      style="arc", outline="white", width=1.2 * S)
        b.geometry(f"{BALL_PX}x{BALL_PX}+0+0")
        mac_window_setup(b, "PointerBuddyBall", click_through=True)
        b.withdraw()
        self.ball_win = b

    def set_clickable(self, on):
        """Normally clicks pass straight through him. In bed, he can be clicked."""
        if on == self.clickable:
            return
        self.clickable = on
        set_click_through("PointerBuddyDog", not on)
        self.c.configure(cursor="pointinghand" if on else "")

    # ---------- menus ----------
    def trick_menu(self, parent):
        m = tk.Menu(parent, tearoff=False)
        for label, name in (("Sit", "sit"), ("Spin", "spin"), ("Roll over", "roll"),
                            ("Beg", "beg"), ("Paw", "paw"), ("Play dead", "dead"),
                            ("Speak", "speak"), ("Jump", "jump"), ("Lie down", "lie"),
                            ("Good boy!", "wag")):
            m.add_command(label=label, command=lambda n=name: self.do_trick(n))
        return m

    def build_menubar(self):
        bar = tk.Menu(self.root)
        m = tk.Menu(bar, tearoff=False)
        m.add_command(label="Chat with Buddy", command=self.open_chat)
        m.add_cascade(label="Tricks", menu=self.trick_menu(m))
        m.add_command(label="Throw the ball", command=lambda: self.throw_ball(from_dog=True))
        m.add_command(label="Send to bed / wake up", command=self.bed_clicked)
        m.add_separator()
        m.add_command(label="Show / hide Buddy", command=self.toggle)
        m.add_command(label="Settings...", command=self.open_settings)
        m.add_command(label="Check for updates...", command=self.install_update)
        bar.add_cascade(label="Buddy", menu=m)
        self.menubar = bar
        self.root.config(menu=bar)

    def bed_menu(self, e):
        self.drag_moved = True        # so letting go of the click doesn't also count
        self.bed_dragging = False
        self.popup_menu(e.x_root, e.y_root)

    def popup_menu(self, x, y):
        m = tk.Menu(self.root, tearoff=False)
        m.add_command(label="Chat with Buddy", command=self.open_chat)
        m.add_cascade(label="Tricks", menu=self.trick_menu(m))
        m.add_command(label="Throw the ball", command=lambda: self.throw_ball(from_dog=True))
        m.add_command(label="Wake up" if self.state in ("to_bed", "sleeping") else "Send to bed",
                      command=self.bed_clicked)
        m.add_separator()
        m.add_command(label="Settings...", command=self.open_settings)
        m.add_command(label="Quit Buddy", command=self.shutdown)
        m.tk_popup(x, y)

    # ---------- chat box (commands and tricks - no AI) ----------
    def build_chat(self):
        w = tk.Toplevel(self.root)
        w.title("Buddy")
        w.attributes("-topmost", True)
        w.configure(bg=CHAT_BG, menu=self.menubar)
        w.resizable(False, False)
        w.protocol("WM_DELETE_WINDOW", self.close_chat)
        font = (UI_FONT, -int(13 * S))
        bold = (UI_FONT, -int(13 * S), "bold")
        small = (UI_FONT, -int(11 * S))
        pad = int(8 * S)
        self.log = tk.Text(w, width=44, height=12, wrap="word", font=font, bg=CHAT_BG,
                           fg=TEXT_COLOR, relief="flat", padx=pad, pady=pad,
                           state="disabled", highlightthickness=0)
        self.log.tag_configure("you", foreground=COLLAR, font=bold)
        self.log.tag_configure("buddy", foreground="#9A5A22", font=bold)
        self.log.tag_configure("note", foreground="#8A8A8A")
        self.log.pack(fill="both", expand=True)

        tricks = tk.Frame(w, bg=CHAT_BG)
        tricks.pack(fill="x", padx=pad, pady=(0, int(6 * S)))
        menu = [("Sit", "sit"), ("Spin", "spin"), ("Roll over", "roll"), ("Beg", "beg"),
                ("Paw", "paw"), ("Play dead", "dead"), ("Speak", "speak"), ("Jump", "jump"),
                ("Lie down", "lie"), ("Good boy!", "wag"), ("Fetch", "fetch"), ("Bed", "bed")]
        for i, (label, name) in enumerate(menu):
            tk.Button(tricks, text=label, font=small, highlightbackground=CHAT_BG,
                      command=lambda n=name: self.menu_trick(n)).grid(
                row=i // 6, column=i % 6, sticky="ew", padx=1, pady=1)
        for col in range(6):
            tricks.grid_columnconfigure(col, weight=1)

        row = tk.Frame(w, bg=CHAT_BG)
        row.pack(fill="x", padx=pad, pady=(0, int(4 * S)))
        self.entry = tk.Entry(row, font=font, highlightthickness=1)
        self.entry.pack(side="left", fill="x", expand=True, ipady=int(3 * S))
        tk.Button(row, text="Send", command=self.send, font=font,
                  highlightbackground=CHAT_BG).pack(side="left", padx=(int(6 * S), 0))
        tk.Button(row, text="Settings", command=self.open_settings, font=font,
                  highlightbackground=CHAT_BG).pack(side="left", padx=(int(4 * S), 0))
        tk.Label(w, text="Return to send  -  Esc to close  -  type \"help\" for ideas",
                 bg=CHAT_BG, fg="#8A8A8A", font=small).pack(pady=(0, int(6 * S)))
        self.entry.bind("<Return>", lambda e: self.send())
        self.entry.bind("<Key>", lambda e: setattr(self, "last_move", time.time()))
        w.bind("<Escape>", lambda e: self.close_chat())
        self.log_add("note", "", "Hi! I'm Buddy. I can do tricks (click the buttons, or type "
                                 "sit, spin, fetch...) and simple jobs like \"open Safari\", "
                                 "\"open youtube\", \"search for pancakes\", \"volume up\", "
                                 "\"set a timer for 5 minutes\" or \"remind me at 3pm to call "
                                 "mom\". Type \"help\" any time.")
        w.withdraw()
        self.chat = w

    def open_chat(self, *_):
        self.chat.update_idletasks()
        px, py = self.root.winfo_pointerxy()
        (ml, mt, mr, mb), _ = monitor_at(px, py)
        cw, ch = self.chat.winfo_reqwidth(), self.chat.winfo_reqheight()
        x = min(max(px + int(40 * S), ml), mr - cw - 10)
        y = min(max(py + int(60 * S), mt + 30), mb - ch - 40)
        self.chat.geometry(f"+{int(x)}+{int(y)}")
        self.chat.deiconify()
        self.chat.lift()
        activate_app()
        self.chat.focus_force()
        self.entry.focus_set()
        self.chat_open = True
        self.last_move = time.time()

    def close_chat(self):
        self.chat.withdraw()
        self.chat_open = False
        self.last_move = time.time()

    def send(self):
        text = self.entry.get().strip()
        if not text:
            return
        self.entry.delete(0, "end")
        self.submit(text)

    def submit(self, text):
        self.last_move = time.time()
        low = text.lower().strip()
        if low in ("help", "/help", "what can you do", "?"):
            self.log_add("you", "You: ", text)
            self.log_add("buddy", "Buddy: ", HELP_TEXT)
            self.say("Here's what I can do!", 3)
            return
        if low in ("/settings", "settings"):
            self.open_settings()
            return
        if low.rstrip("!.?") in ("update", "/update", "update yourself", "install the update",
                                 "install update", "check for updates", "check for update"):
            self.log_add("you", "You: ", text)
            self.install_update()
            return
        if low.rstrip("!.?") in ("/version", "version", "what version are you"):
            self.log_add("you", "You: ", text)
            self.log_add("buddy", "Buddy: ", f"I'm Pointer Buddy version {VERSION}.")
            return
        if low in ("/reminders", "what are my reminders", "show my reminders"):
            self.log_add("you", "You: ", text)
            self.log_add("buddy", "Buddy: ", "Coming up:\n" + "\n".join(
                f"- {r['text'] or 'timer'} - {nice_time(r['at'])}" for r in self.reminders)
                if self.reminders else "You have no reminders right now.")
            return
        if low in ("/reminders clear", "cancel all reminders", "clear my reminders"):
            self.reminders = []
            self.save_reminders()
            self.log_add("note", "", "All reminders cancelled.")
            return
        if low.startswith("/outfit"):
            choice = low[7:].strip() or "auto"
            options = ("auto", "none", "santa", "party", "witch", "sunglasses", "flowers")
            if choice in options:
                self.outfit = choice
                self.log_add("note", "", f"Outfit: {choice}.")
                self.start_anim("spin")
            else:
                self.log_add("note", "", f"Try one of: {', '.join(options)}")
            return

        self.log_add("you", "You: ", text)
        trick = parse_trick(text)
        if trick:
            self.do_trick(trick)
            return
        instant = parse_instant(text)
        if instant:
            actions, reply = instant
            self.log_add("buddy", "Buddy: ", reply)
            self.say_reply(reply)
            if actions:
                threading.Thread(target=self.execute, args=(actions,), daemon=True).start()
            return
        reply = ("Hmm, I don't know that one yet! I'm a simple puppy on this Mac - type "
                 "\"help\" to see what I can do.")
        self.log_add("buddy", "Buddy: ", reply)
        self.say("Hmm, I don't know that one. Type help!", 4)
        self.anim = None
        self.start_anim("spin")   # a confused little spin

    def process_ui(self, now):
        while True:
            try:
                kind, *args = self.ui.get_nowait()
            except queue.Empty:
                return
            if kind == "reminder":
                self.add_reminder(*args)
            elif kind == "trick":
                self.do_trick(args[0])
            elif kind == "fetch":
                self.throw_ball(from_dog=True)
            elif kind == "note":
                self.log_add("note", "", args[0])
            elif kind == "bubble":
                self.say(args[0], 4)
            elif kind == "update_available":
                self.update_available(*args)
            elif kind == "update_done":
                self.say(f"Updated to {args[0]}! Restarting...", 3)
                self.restart_after_update(args[0])
            elif kind == "error":
                self.log_add("buddy", "Buddy: ", args[0])
                self.say(shorten(args[0], 220), 6)
                self.play("yelp")

    def execute(self, actions):
        for a in actions:
            try:
                self.do_action(a)
            except Exception as e:
                self.ui.put(("error", f"Oops, I couldn't do that: {e}"))
            time.sleep(0.2)

    def do_action(self, a):
        t = a["type"]
        if t == "open_app":
            name = str(a.get("name", "")).strip()
            target = find_app(name) or APPS.get(name.lower())
            if target:
                subprocess.Popen(["open", target])
            elif subprocess.run(["open", "-a", name], capture_output=True).returncode != 0:
                raise ValueError(f"I couldn't find an app called {name}")
        elif t == "open_url":
            url = str(a.get("url", ""))
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            webbrowser.open(url)
        elif t == "search_web":
            webbrowser.open("https://www.google.com/search?q="
                            + urllib.parse.quote_plus(str(a.get("query", ""))))
        elif t == "open_folder":
            subprocess.Popen(["open", mac_folder(str(a.get("folder", "")))])
        elif t == "set_timer":
            minutes = max(0.1, float(a.get("minutes", 1)))
            self.ui.put(("reminder", time.time() + minutes * 60, str(a.get("label", "")), "timer"))
        elif t == "set_reminder":
            if a.get("minutes") is not None:
                at = time.time() + max(0.1, float(a["minutes"])) * 60
            else:
                at = parse_when(a.get("when", ""))
            self.ui.put(("reminder", at, str(a.get("text", "")).strip() or "your reminder",
                         "reminder"))
        elif t == "volume":
            change_volume(str(a.get("change", "up")).lower())
        elif t == "lock_pc":
            lock_screen()
        else:
            raise ValueError(f"I don't know how to '{t}'")

    # ---------- updates ----------
    def check_updates_due(self, now):
        if not UPDATE_CHECK or now < self.next_update_check:
            return
        self.next_update_check = now + 6 * 3600
        today = datetime.now().strftime("%Y-%m-%d")
        if load_settings().get("update_checked") == today and not self.update_info:
            return
        self.check_updates(manual=False)

    def check_updates(self, manual=True):
        def work():
            try:
                tag, notes, page = latest_release()
                data = load_settings()
                data["update_checked"] = datetime.now().strftime("%Y-%m-%d")
                save_settings(data)
                if tag and version_tuple(tag) > version_tuple(VERSION):
                    self.ui.put(("update_available", tag, notes, page))
                elif manual:
                    self.ui.put(("bubble", f"I'm up to date! (version {VERSION})"))
                    self.ui.put(("note", f"Buddy {VERSION} is the newest version."))
            except Exception as e:
                log_error(f"Update check: {e}")
                if manual:
                    self.ui.put(("note", f"I couldn't check for updates right now ({e})."))
        threading.Thread(target=work, daemon=True).start()

    def update_available(self, tag, notes, page):
        first_time = not self.update_info
        self.update_info = (tag, notes, page)
        if not first_time:
            return
        what = f"\nWhat's new:\n{shorten(notes, 400)}" if notes else ""
        how = ("Say or type \"update\" (or use the tray menu) and I'll open the download page."
               if FROZEN else
               "Say or type \"update\" (or use the tray menu) and I'll update myself - "
               "it takes a few seconds.")
        self.log_add("note", "", f"A new version of Buddy is out: {tag} (you have {VERSION}).{what}\n{how}")
        self.say(f"Ooh, there's a new version of me ({tag})! Type \"update\" to get it.", 8)
        self.bark(1)

    def install_update(self):
        if not self.update_info:
            self.say("Let me check for updates...", 3)
            self.check_updates(manual=True)
            return
        tag, notes, page = self.update_info
        if FROZEN:   # installed apps update by running the new installer
            webbrowser.open(page or f"https://github.com/{UPDATE_REPO}/releases/latest")
            self.say("Opening the download page - run the new installer and I'll be updated!", 6)
            return
        self.say(f"Updating to {tag}... back in a moment!", 6)

        def work():
            try:
                new_version = download_update(tag)
                data = load_settings()
                data["just_updated"] = new_version
                save_settings(data)
                self.ui.put(("update_done", new_version))
            except Exception as e:
                log_error(f"Update failed: {e}")
                self.ui.put(("error", f"The update didn't work ({e}). I'm still on {VERSION}."))
        threading.Thread(target=work, daemon=True).start()

    def greet_after_update(self):
        data = load_settings()
        new = data.pop("just_updated", None)
        if new:
            save_settings(data)
            self.say(f"I just updated myself to version {new}! Woof!", 5, start=time.time() + 1)
            self.log_add("note", "", f"Buddy updated to version {new}.")

    def restart_after_update(self, version):
        try:
            subprocess.Popen([sys.executable, os.path.abspath(__file__), "--here", "--after-update"],
                             cwd=APP_DIR, start_new_session=True, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as e:
            self.ui.put(("error", f"Updated to {version}, but I couldn't restart myself ({e})."))
            return
        self.root.after(300, self.shutdown)

    # ---------- first run, settings, quitting ----------
    def first_run_setup(self):
        data = load_settings()
        if FROZEN or (data.get("app_made") and os.path.isdir(APP_PATH)):
            return   # an installed copy is already an app

        def work():
            ok = make_app_bundle()
            data2 = load_settings()
            data2["app_made"] = True
            save_settings(data2)
            if ok:
                self.ui.put(("note", "I made a \"Pointer Buddy\" app in your Applications folder "
                                     "(the one in your home folder). Open me with it, or with "
                                     "Spotlight - and drag it to your Dock if you like!"))
                self.ui.put(("bubble", "I made you an app to open me! Woof!"))
        threading.Thread(target=work, daemon=True).start()

    def open_settings(self, *_):
        if self.settings_win is not None:
            try:
                self.settings_win.deiconify()
                self.settings_win.lift()
                activate_app()
                return
            except tk.TclError:
                self.settings_win = None
        from tkinter import ttk
        w = tk.Toplevel(self.root)
        self.settings_win = w
        w.title("Buddy settings")
        w.configure(bg=CHAT_BG, menu=self.menubar)
        w.resizable(False, False)
        w.protocol("WM_DELETE_WINDOW", self.close_settings)
        pad = int(12 * S)
        g = globals()
        v = {"OUTFIT": tk.StringVar(value=g["OUTFIT"]),
             "BIRTHDAY": tk.StringVar(value=g["BIRTHDAY"]),
             "SCALE": tk.DoubleVar(value=g["SCALE"]),
             "FOLLOW_SPEED": tk.DoubleVar(value=g["FOLLOW_SPEED"]),
             "SLEEP_SECONDS": tk.IntVar(value=int(g["SLEEP_SECONDS"])),
             "BED": tk.BooleanVar(value=g["BED"]),
             "BED_WHEN_IDLE": tk.BooleanVar(value=g["BED_WHEN_IDLE"]),
             "IDLE_TRICKS": tk.BooleanVar(value=g["IDLE_TRICKS"]),
             "MOODS": tk.BooleanVar(value=g["MOODS"]),
             "TIPS": tk.BooleanVar(value=g["POPUP_EVERY"] < 10 ** 6),
             "SOUND": tk.BooleanVar(value=self.sound != "off"),
             "NOTIFICATIONS": tk.BooleanVar(value=g["NOTIFICATIONS"]),
             "HOTKEYS": tk.BooleanVar(value=g["HOTKEYS"]),
             "UPDATE_CHECK": tk.BooleanVar(value=g["UPDATE_CHECK"]),
             "LOGIN": tk.BooleanVar(value=starts_at_login())}
        f = tk.Frame(w, bg=CHAT_BG, padx=pad, pady=pad)
        f.pack(fill="both", expand=True)
        f.grid_columnconfigure(1, weight=1)
        r = 0

        def row(label, widget, note=""):
            nonlocal r
            tk.Label(f, text=label, bg=CHAT_BG).grid(row=r, column=0, sticky="w", pady=3)
            widget.grid(row=r, column=1, sticky="ew", pady=3, padx=(8, 0))
            if note:
                tk.Label(f, text=note, bg=CHAT_BG, fg="#888888").grid(row=r, column=2,
                                                                      sticky="w", padx=8)
            r += 1

        def check(text, var):
            nonlocal r
            tk.Checkbutton(f, text=text, variable=var, bg=CHAT_BG).grid(
                row=r, column=0, columnspan=3, sticky="w", pady=2)
            r += 1

        def slider(var, lo, hi, step):
            return tk.Scale(f, variable=var, from_=lo, to=hi, resolution=step,
                            orient="horizontal", bg=CHAT_BG, length=220)

        row("Outfit", ttk.Combobox(f, textvariable=v["OUTFIT"], state="readonly",
                                   values=["auto", "none", "santa", "party", "witch",
                                           "sunglasses", "flowers"]), "auto = by season")
        row("Your birthday", tk.Entry(f, textvariable=v["BIRTHDAY"]), "MM-DD")
        row("Size", slider(v["SCALE"], 0.6, 2.0, 0.1), "after restart")
        row("Follow speed", slider(v["FOLLOW_SPEED"], 0.05, 1.0, 0.05))
        row("Nap after (seconds)", slider(v["SLEEP_SECONDS"], 10, 600, 10))
        check("He has a bed (after restart)", v["BED"])
        check("Goes to bed by himself when I'm idle", v["BED_WHEN_IDLE"])
        check("Does little tricks on his own", v["IDLE_TRICKS"])
        check("Moods by time of day", v["MOODS"])
        check("Shows tips now and then", v["TIPS"])
        check("Dog sounds", v["SOUND"])
        check("Show reminders as Mac notifications too", v["NOTIFICATIONS"])
        check("Ctrl+Shift keyboard shortcuts", v["HOTKEYS"])
        check("Start Buddy when I log in", v["LOGIN"])
        check(f"Check for new versions once a day (you have {VERSION})", v["UPDATE_CHECK"])
        tk.Label(f, bg=CHAT_BG, fg="#888888", justify="left", wraplength=420,
                 text="Shortcuts need permission: System Settings > Privacy & Security > "
                      "Input Monitoring > turn on Python (or Terminal).").grid(
            row=r, column=0, columnspan=3, sticky="w", pady=(8, 0))
        r += 1
        bar = tk.Frame(f, bg=CHAT_BG)
        bar.grid(row=r, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        saved_label = tk.Label(bar, text="", bg=CHAT_BG, fg="#2E8B57")
        saved_label.pack(side="left")

        def save():
            prefs = {}
            for name in ("OUTFIT", "BIRTHDAY", "SCALE", "FOLLOW_SPEED", "SLEEP_SECONDS", "BED",
                         "BED_WHEN_IDLE", "IDLE_TRICKS", "MOODS", "NOTIFICATIONS", "HOTKEYS",
                         "UPDATE_CHECK"):
                value = v[name].get()
                prefs[name] = round(value, 2) if isinstance(value, float) else value
            prefs["POPUP_EVERY"] = 60 if v["TIPS"].get() else 10 ** 9
            prefs["SOUND"] = "on" if v["SOUND"].get() else "off"
            g.update(prefs)
            self.sound = prefs["SOUND"]
            self.outfit = None
            self.next_popup = time.time() + POPUP_EVERY
            data = load_settings()
            data["prefs"] = prefs
            save_settings(data)
            if v["LOGIN"].get() != starts_at_login():
                set_start_at_login(v["LOGIN"].get())
            saved_label.configure(text="Saved!")
            self.say("Got it! Woof!", 2)

        tk.Button(bar, text="Close", command=self.close_settings,
                  highlightbackground=CHAT_BG).pack(side="right")
        tk.Button(bar, text="Save", command=save, highlightbackground=CHAT_BG).pack(
            side="right", padx=6)
        self.place_near_pointer(w)
        activate_app()
        w.focus_force()

    def close_settings(self):
        if self.settings_win is not None:
            self.settings_win.destroy()
            self.settings_win = None

    def shutdown(self, *_):
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def say(self, msg, seconds, start=None):
        self.msg = msg
        self.bubble_start = time.time() if start is None else start
        self.bubble_end = self.bubble_start + seconds

    def bark(self, times=1):
        self.play("woof_woof" if times > 1 else "woof")

    def next_tip(self):
        self.tip_index = (self.tip_index + 1) % len(TIPS)
        return TIPS[self.tip_index]

    def pressed_once(self, name, down):
        fired = down and not self.keys_was.get(name, False)
        self.keys_was[name] = down
        return fired

    def update(self, now, px, py):
        moved = (px, py) != self.last_pointer
        if moved:
            self.last_pointer = (px, py)
            # Hovering over or dragging the bed doesn't wake him
            if not (self.bed_dragging or self.pointer_on_bed(px, py)):
                self.last_move = now
        self.ptr_hist = [h for h in self.ptr_hist if now - h[0] < 0.9] + [(now, px, py)]
        self.check_petting(now, px, py)

        busy = self.chat_open or self.thinking or self.busy or self.listening
        woken = busy or self.last_move > self.state_since
        mood = current_mood()
        nap_after = SLEEP_SECONDS * (0.5 if mood == "sleepy" else 1)

        # ---- tricks and idle moves ----
        if self.anim and now >= self.anim["end"]:
            if self.anim["name"] == "roll":
                self.facing_right = not self.facing_right
            self.anim = None
        idle_for = now - self.last_move
        if self.anim and self.anim["kind"] == "idle" and (idle_for < 0.2 or self.state != "follow"):
            self.anim = None   # you moved: he snaps out of it
        if (IDLE_TRICKS and self.state == "follow" and not busy and not self.anim
                and not self.petting and idle_for > 3 and self.walk < 0.1
                and now >= self.next_idle and now > self.bubble_end):
            moves = IDLE_MOVES.get(mood, IDLE_MOVES["normal"])
            name = random.choices([m[0] for m in moves], [m[1] for m in moves])[0]
            self.start_anim(name, kind="idle", now=now)
            self.next_idle = now + random.uniform(6, 12)
        self.resting = (self.state == "follow" and idle_for > 7 and not self.anim
                        and self.walk < 0.1)

        # ---- what is he doing? ----
        # With a bed, only a click wakes him (or sends him to bed). Without one,
        # moving the mouse wakes him like before.
        clicked_awake, self.wake_request = self.wake_request, False
        if self.bed is not None:
            woken = clicked_awake
        if self.state == "follow":
            idle_nap = (BED_WHEN_IDLE or self.bed is None) and not busy and \
                not self.petting and now - self.last_move > nap_after
            if self.bed_request or idle_nap:
                self.state = "to_bed" if self.bed is not None else "sleeping"
                self.state_since = now
                self.anim = None
                self.bubble_end = min(self.bubble_end, now)   # hide bubble
        self.bed_request = False
        if self.state == "to_bed":
            if woken:
                self.state, self.state_since = "follow", now
        elif self.state == "sleeping":
            if woken:
                self.wake_up(now)
        elif self.state == "waking":
            if now >= self.shake_until:
                self.state, self.state_since = "follow", now
                self.in_bed = False
                self.next_popup = now + POPUP_EVERY
        sleepy = self.state == "sleeping"
        if self.bed is not None:   # he can be clicked only while he's (going) to bed
            self.set_clickable(self.state in ("to_bed", "sleeping"))

        if self.thinking:
            self.msg = "Hmm" + "." * (int(now * 3) % 4)
            self.bubble_end = max(self.bubble_end, now + 1)
        elif (self.state == "follow" and not busy and not self.anim and now >= self.next_popup
              and now > self.bubble_end):
            self.say(self.next_tip(), BUBBLE_SECONDS)
            self.next_popup = now + POPUP_EVERY

        # ---- where should he be? ----
        vx, vy, vw, vh = virtual_screen()

        def flips_for(ax, ay):
            self.set_flips(ax + OFFSET_X - MARGIN + W > vx + vw, ay + OFFSET_Y - MARGIN + H > vy + vh)

        def beside(ax, ay):   # window position that puts him next to a point
            left, top = self.dog_box()
            tx = ax - OFFSET_X - (left + DOG_W) if self.flip_x else ax + OFFSET_X - left
            ty = ay - OFFSET_Y - (top + DOG_H) if self.flip_y else ay + OFFSET_Y - top
            return tx, ty

        going_to_bed = self.state == "to_bed" or (self.in_bed and self.state in ("sleeping", "waking"))
        if going_to_bed:
            bx, by = self.bed_pos
            dog_left = bx + (BED_W - DOG_W) / 2
            dog_top = by + BED_H * 0.78 - DOG_H
            self.set_flips(dog_left - MARGIN + W > vx + vw, dog_top - MARGIN + H > vy + vh)
            left, top = self.dog_box()
            tx, ty = dog_left - left, dog_top - top
        elif self.state == "fetch" and self.ball:
            flips_for(self.ball["x"], self.ball["y"])
            # aim his mouth at the ball (mouth side depends on which way he faces)
            mo_x, mo_y = self.mouth_offset(self.ball["x"] > self.x + self.dog_box()[0] + DOG_W / 2)
            tx, ty = self.ball["x"] - mo_x, self.ball["y"] - mo_y
        else:
            flips_for(px, py)
            tx, ty = beside(px, py)

        old_x, old_y = self.x, self.y
        frozen = self.petting or (self.anim and self.anim["kind"] == "trick")
        if self.state == "to_bed":       # a calm stroll to bed
            dist = math.hypot(tx - self.x, ty - self.y)
            step = BED_WALK_SPEED * S * (0.7 if mood == "sleepy" else 1)
            if dist <= step:
                self.x, self.y = tx, ty
                self.state, self.state_since = "sleeping", now
                self.in_bed = True
            else:
                self.x += (tx - self.x) / dist * step
                self.y += (ty - self.y) / dist * step
        elif going_to_bed:               # tucked in (and carried along if you drag the bed)
            self.x, self.y = tx, ty
        elif frozen and self.state == "follow":
            pass                         # holding still for pets / a trick
        else:                            # following the pointer (or chasing the ball)
            speed_k = 0.35 if self.state == "fetch" else FOLLOW_SPEED
            mx, my = (tx - self.x) * speed_k, (ty - self.y) * speed_k
            d = math.hypot(mx, my)
            cap = RUN_SPEED * S
            if d > cap:
                mx, my = mx / d * cap, my / d * cap
            self.x += mx
            self.y += my
        self.root.geometry(f"+{int(self.x)}+{int(self.y)}")
        if self.bed is not None:
            self.show_bed_front(not self.in_bed)

        # ---- fetch: catch the ball, bring it back ----
        if self.state == "fetch" and self.ball and not self.ball["held"]:
            mx_, my_ = self.mouth_at
            if math.hypot(self.ball["x"] - mx_, self.ball["y"] - my_) < 14 * S:
                self.ball["held"] = True
                self.state, self.state_since = "bring", now
        elif self.state == "bring":
            if math.hypot(tx - self.x, ty - self.y) < 10 * S:
                self.drop_ball(now)

        # Trot animation driven by how fast he's moving
        dx = self.x - old_x
        speed = math.hypot(dx, self.y - old_y) if not going_to_bed or self.state == "to_bed" else 0
        self.phase += speed / (2.5 * S)
        self.walk += (min(1.0, speed / (2 * S)) - self.walk) * 0.2
        # Face the way he's running; when standing, face the pointer
        if abs(dx) > 0.6 * S and speed:
            self.facing_right = dx > 0
        elif self.walk < 0.1 and self.state == "follow" and not self.anim:
            self.facing_right = self.flip_x

        if now >= self.next_topmost:
            self.root.attributes("-topmost", True)
            self.root.lift()
            if self.ball_win is not None and self.ball:
                self.ball_win.lift()
            self.next_topmost = now + 2

        self.draw(now, sleepy)

    def wake_up(self, now, quietly=False):
        self.state, self.state_since = "waking", now
        self.last_move = now   # a fresh start, so he doesn't head straight back to bed
        if not quietly:
            self.say("I'm awake!", 2.5)
        self.play("shake")
        self.shake_until = now + 1.3

    def start_anim(self, name, kind="trick", now=None):
        now = time.time() if now is None else now
        if self.state in ("sleeping", "to_bed", "waking") and kind == "trick":
            self.state, self.in_bed = "follow", False
        self.anim = {"name": name, "start": now, "end": now + TRICK_TIME.get(name, 2.0),
                     "kind": kind}
        if kind == "trick":
            self.last_move = now
            line = TRICK_LINES.get(name)
            if line:
                self.say(line, TRICK_TIME.get(name, 2.0) + 0.5)
            if name in ("speak", "jump"):
                self.bark(2 if name == "speak" else 1)
            elif name == "wag":
                self.play("pant")
            elif name == "dead":
                self.play("yelp")
        elif name == "yawn":
            pass

    def do_trick(self, name):
        if name == "fetch":
            self.throw_ball(from_dog=True)
        elif name in TRICK_TIME:
            self.start_anim(name)
        else:
            self.say("I don't know that one yet!", 3)

    def outfit_now(self):
        kind = self.outfit or OUTFIT
        return seasonal_outfit() if kind == "auto" else kind

    def check_petting(self, now, px, py):
        """Quick little back-and-forth wiggles right next to him = pets."""
        was = self.petting
        hist = self.ptr_hist
        if len(hist) > 6:
            xs = [h[1] for h in hist]
            ys = [h[2] for h in hist]
            turns, last_sign = 0, 0
            for a, b in zip(xs, xs[1:]):
                d = b - a
                if abs(d) >= 1.5 * S:
                    sign = 1 if d > 0 else -1
                    if last_sign and sign != last_sign:
                        turns += 1
                    last_sign = sign
            near = math.hypot(px - (self.x + self.dog_box()[0] + DOG_W / 2),
                              py - (self.y + self.dog_box()[1] + DOG_H / 2)) < 130 * S
            if (turns >= 4 and max(xs) - min(xs) < 110 * S and max(ys) - min(ys) < 70 * S
                    and near and self.state in ("follow", "sleeping")):
                self.pet_until = now + 0.6
        self.petting = now < self.pet_until
        if self.petting and not was:
            if self.state == "follow":
                self.anim = None
            if now - self.last_pant > 4:
                self.last_pant = now
                self.play("pant")

    def throw_ball(self, from_dog=False):
        now = time.time()
        if from_dog or len(self.ptr_hist) < 3:
            x, y = self.mouth_at if self.mouth_at != (0.0, 0.0) else self.last_pointer
            direction = -1 if self.facing_right else 1
            vx, vy = direction * random.uniform(14, 22) * S, -random.uniform(14, 22) * S
        else:
            t0, x0, y0 = self.ptr_hist[max(0, len(self.ptr_hist) - 7)]
            t1, x, y = self.ptr_hist[-1]
            frames = max(1.0, (t1 - t0) / 0.016)
            vx, vy = (x - x0) / frames * 1.3, (y - y0) / frames * 1.3
            if math.hypot(vx, vy) < 3 * S:   # mouse wasn't moving: a nice lob
                vx, vy = random.choice((-1, 1)) * random.uniform(12, 20) * S, -random.uniform(14, 22) * S
        top = 45 * S
        sp = math.hypot(vx, vy)
        if sp > top:
            vx, vy = vx / sp * top, vy / sp * top
        self.ball = {"x": float(x), "y": float(y), "vx": vx, "vy": vy, "held": False,
                     "born": now}
        if self.state in ("sleeping", "to_bed", "waking"):
            self.in_bed = False
        self.anim = None
        self.state, self.state_since = "fetch", now
        self.last_move = now
        self.say("Ball!!", 1.5)
        self.bark(1)
        self.ball_win.deiconify()
        self.ball_win.lift()

    def update_ball(self, now):
        b = self.ball
        if not b:
            return
        if b["held"]:
            b["x"], b["y"] = self.mouth_at
        else:
            vx_, vy_, vw_, vh_ = virtual_screen()
            floor = monitor_at(b["x"], b["y"])[1][3] - BALL_R   # that screen's taskbar
            b["vy"] += 0.9 * S
            b["x"] += b["vx"]
            b["y"] += b["vy"]
            if b["y"] >= floor:
                b["y"] = floor
                b["vy"] = -b["vy"] * 0.55 if abs(b["vy"]) > 2.5 * S else 0.0
                b["vx"] *= 0.86
            if b["y"] >= floor - 0.5:
                b["vx"] *= 0.97
            if b["y"] < vy_ + BALL_R:
                b["y"], b["vy"] = vy_ + BALL_R, abs(b["vy"]) * 0.6
            if b["x"] < vx_ + BALL_R:
                b["x"], b["vx"] = vx_ + BALL_R, abs(b["vx"]) * 0.7
            if b["x"] > vx_ + vw_ - BALL_R:
                b["x"], b["vx"] = vx_ + vw_ - BALL_R, -abs(b["vx"]) * 0.7
            if now - b["born"] > 30:   # lost it? never mind
                self.drop_ball(now, quiet=True)
                return
        self.ball_win.geometry(f"+{int(b['x'] - BALL_PX / 2)}+{int(b['y'] - BALL_PX / 2)}")

    def drop_ball(self, now, quiet=False):  # noqa
        self.ball = None
        self.ball_win.withdraw()
        self.state, self.state_since = "follow", now
        if not quiet:
            self.say("Again? Again?! Woof!", 3)
            self.bark(2)
            self.start_anim("wag", kind="idle", now=now)

    def mouth_offset(self, facing_right):
        """Where his mouth is inside his window when facing this way."""
        left, top = self.dog_box()
        lx = 37 + 11
        x = left + (lx if facing_right else 52 - lx) * S
        return x, top + (12.5 + 7) * S

    def dog_box(self):
        """Top-left corner of the puppy's box inside the window."""
        left = W - MARGIN - DOG_W if self.flip_x else MARGIN
        top = H - MARGIN - DOG_H if self.flip_y else TOP_PAD
        return left, top

    def bubble_scale(self, now):
        if now < self.bubble_start or now > self.bubble_end:
            return 0.0
        pop = 0.12
        if now < self.bubble_start + pop:
            return (now - self.bubble_start) / pop
        if now > self.bubble_end - pop:
            return (self.bubble_end - now) / pop
        return 1.0

    def add_reminder(self, at, text, kind="reminder"):
        self.reminders.append({"at": float(at), "text": text, "kind": kind})
        self.reminders.sort(key=lambda r: r["at"])
        self.save_reminders()
        if kind == "timer":
            mins = max(1, round((at - time.time()) / 60))
            self.log_add("note", "", f"Timer set for {mins} minute{'s' if mins != 1 else ''}.")
        else:
            self.log_add("note", "", f"Reminder set: {text} - {nice_time(at)}.")

    def save_reminders(self):
        data = load_settings()
        data["reminders"] = self.reminders
        save_settings(data)

    def bed_press(self, e):
        self.bed_dragging = True
        self.drag_moved = False
        self.drag_start = (e.x_root, e.y_root)
        self.drag_offset = (e.x_root - self.bed_pos[0], e.y_root - self.bed_pos[1])

    def bed_drag(self, e):
        if not self.drag_moved and math.hypot(e.x_root - self.drag_start[0],
                                              e.y_root - self.drag_start[1]) < 5 * S:
            return   # tiny wobble - still counts as a click
        self.drag_moved = True
        x = e.x_root - self.drag_offset[0]
        y = e.y_root - self.drag_offset[1]
        self.bed_pos = (x, y)
        self.bed.geometry(f"+{x}+{y}")

    def bed_release(self, e):
        self.bed_dragging = False
        if self.drag_moved:
            data = load_settings()
            data["bed_x"], data["bed_y"] = self.bed_pos
            save_settings(data)
        else:
            self.bed_clicked()

    def bed_clicked(self):
        if self.state in ("to_bed", "sleeping"):
            self.wake_request = True          # clicking his bed while he's in it wakes him too
        else:
            self.go_to_bed()

    def go_to_bed(self):
        if self.bed is None:
            return
        if self.ball:
            self.drop_ball(time.time(), quiet=True)
        self.anim = None
        self.state = "follow"
        self.bed_request = True
        self.say("Bedtime? Okay!", 2)

    def buddy_clicked(self, e=None):
        if self.state in ("to_bed", "sleeping"):
            self.wake_request = True

    def pointer_on_bed(self, px, py):
        if self.bed is None:
            return False
        x, y = self.bed_pos
        return x <= px <= x + BED_W and y <= py <= y + BED_H

    def show_bed_front(self, show):
        state = "normal" if show else "hidden"
        for item in self.bed_front_ids:
            self.bed_canvas.itemconfigure(item, state=state)

    def set_flips(self, fx, fy):
        """Change which side the bubble goes, without making Buddy jump."""
        if (fx, fy) == (self.flip_x, self.flip_y):
            return
        old_left, old_top = self.dog_box()
        self.flip_x, self.flip_y = fx, fy
        new_left, new_top = self.dog_box()
        self.x += old_left - new_left
        self.y += old_top - new_top

    def log_add(self, tag, label, text):
        self.log.configure(state="normal")
        if label:
            self.log.insert("end", label, tag)
        body_tag = tag if tag in ("note", "plan") else ()
        self.log.insert("end", text + "\n\n", body_tag)
        self.log.configure(state="disabled")
        self.log.see("end")

    def menu_trick(self, name):
        if name == "bed":
            self.go_to_bed()
        else:
            self.do_trick(name)

    def place_near_pointer(self, w):
        w.update_idletasks()
        px, py = self.root.winfo_pointerxy()
        (ml, mt, mr, mb), _ = monitor_at(px, py)
        ww, wh = w.winfo_reqwidth(), w.winfo_reqheight()
        x = min(max(px + int(30 * S), ml), mr - ww - 10)
        y = min(max(py + int(30 * S), mt), mb - wh - 60)
        w.geometry(f"+{int(x)}+{int(y)}")

    def look(self, now, sleepy, talking):
        """Decide his pose and expression for this frame."""
        lk = {"pose": "stand", "eyes": "open", "mouth": "smile", "wag_speed": 4,
              "wag_amp": 0.12, "hop": 0.0, "flip": False, "head_dx": 0.0, "head_dy": 0.0,
              "legs_wiggle": True}
        mood = current_mood()
        if mood == "sleepy":
            lk["eyes"] = "sleepy"
        if mood == "excited":
            lk["wag_amp"] = 0.2
        if sleepy:
            lk["pose"] = "sleep"
            return lk
        if self.resting:
            lk["pose"] = "sit"

        a = self.anim
        if a:
            name, k = a["name"], (now - a["start"]) / max(0.01, a["end"] - a["start"])
            if name in ("sit", "beg", "paw"):
                lk["pose"] = name
                if name != "sit":
                    lk["mouth"], lk["wag_speed"], lk["wag_amp"] = "tongue", 14, 0.35
            elif name == "spin" or name == "chase":
                fast = 0.08 if name == "chase" else 0.12
                lk["flip"] = int((now - a["start"]) / fast) % 2 == 1
                lk["hop"] = abs(math.sin((now - a["start"]) * 12)) * 2.5
                lk["mouth"], lk["wag_speed"], lk["wag_amp"] = "tongue", 16, 0.4
            elif name == "jump":
                lk["hop"] = abs(math.sin(k * math.pi * 2)) * 10
                lk["mouth"], lk["eyes"] = "tongue", "happy"
            elif name == "roll":
                if 0.2 < k < 0.8:
                    lk["pose"], lk["eyes"], lk["mouth"] = "belly", "happy", "tongue"
                else:
                    lk["pose"] = "lie"
                lk["flip"] = k >= 0.8
            elif name == "dead":
                lk["pose"], lk["eyes"], lk["mouth"], lk["legs_wiggle"] = "belly", "dead", "tongue", False
                if k > 0.85:   # ...and he's back!
                    lk["pose"], lk["eyes"], lk["hop"] = "stand", "happy", 5
            elif name == "lie":
                lk["pose"], lk["wag_speed"], lk["wag_amp"] = "lie", 6, 0.2
            elif name == "speak":
                lk["mouth"], lk["wag_speed"], lk["wag_amp"] = "open", 16, 0.4
                lk["head_dy"] = -1 if math.sin(now * 14) > 0 else 0
            elif name == "wag":
                lk["eyes"], lk["mouth"], lk["wag_speed"], lk["wag_amp"] = "happy", "tongue", 18, 0.45
                lk["hop"] = abs(math.sin(k * math.pi * 3)) * 3
            elif name == "scratch":
                lk["pose"], lk["eyes"] = "scratch", "happy"
            elif name == "yawn":
                lk["pose"], lk["eyes"], lk["mouth"] = "sit", "closed", "yawn"
            elif name == "bow":
                lk["pose"], lk["wag_speed"], lk["wag_amp"] = "bow", 10, 0.3
                if 0.3 < k < 0.75:
                    lk["eyes"], lk["mouth"] = "closed", "yawn"
            elif name == "sniff":
                lk["head_dx"], lk["head_dy"] = 1.5, 7 + math.sin(now * 20) * 0.6
                lk["eyes"] = "open"

        if self.petting:
            lk["eyes"], lk["mouth"], lk["wag_speed"], lk["wag_amp"] = "happy", "tongue", 18, 0.45
        if talking and lk["pose"] not in ("belly",):
            lk["mouth"] = "open" if math.sin(now * 12) > -0.3 else "smile"
            lk["wag_speed"], lk["wag_amp"] = 18, 0.45
        if self.state == "bring":
            lk["mouth"] = "ball"
        return lk

    def draw(self, now, sleepy):
        c = self.c
        c.delete("all")
        left, top = self.dog_box()
        if now < self.shake_until:   # shaking off after a nap
            left += math.sin(now * 55) * 1.8 * S * (self.shake_until - now) / 1.3
        t = self.bubble_scale(now)
        talking = t > 0 and not sleepy and not self.thinking
        lk = self.look(now, sleepy, talking)
        facing = self.facing_right != lk["flip"]
        pen = Pen(c, left, top - lk["hop"] * S, facing)
        pose = lk["pose"]
        if pose == "sleep":
            head = self.draw_lying(pen, now, lk, asleep=True)
        elif pose == "lie":
            head = self.draw_lying(pen, now, lk)
        elif pose in ("sit", "beg", "paw", "scratch"):
            head = self.draw_sitting(pen, now, lk)
        elif pose == "bow":
            head = self.draw_bow(pen, now, lk)
        elif pose == "belly":
            head = self.draw_belly(pen, now, lk)
        else:
            head = self.draw_dog(pen, now, lk)
        self.mouth_at = (self.x + pen.x(head[0] + 11), self.y + pen.y(head[1] + 7))
        head_y = pen.y(head[1])
        if self.in_bed and self.bed is not None:   # bed's front lip in front of him
            draw_bed(c, self.bed_pos[0] - int(self.x), self.bed_pos[1] - int(self.y), "front")
        if sleepy:
            self.draw_zzz(c, pen, now)
        if self.petting or (self.anim and self.anim["name"] == "wag"):
            if now >= self.next_heart:
                self.hearts.append((pen.x(head[0]) + random.uniform(-8, 8) * S,
                                    pen.y(head[1] - 9), now))
                self.next_heart = now + 0.28
        self.draw_hearts(c, now)
        if t > 0:
            self.draw_bubble(c, left, head_y, t)

    def tail(self, p, base, pts, now, lk, width=4.2):
        wag = math.sin(now * lk["wag_speed"]) * lk["wag_amp"]
        bx, by = base
        ca, sa = math.cos(wag), math.sin(wag)
        out = []
        for x, y in pts:
            rx, ry = x - bx, y - by
            out += [bx + rx * ca - ry * sa, by + rx * sa + ry * ca]
        p.outlined_stroke(*out, fill=FUR, width=width, smooth=True)
        p.circle(out[-2], out[-1], 1.9, fill=CREAM, outline=None)

    def limb(self, p, *xy, color=FUR, width=4.4, paw=True, smooth=False):
        p.outlined_stroke(*xy, fill=color, width=width, smooth=smooth)
        if paw:
            x, y = xy[-2], xy[-1]
            p.oval(x - 2.7, y - 1.6, x + 2.7, y + 2, fill=CREAM)

    def collar(self, p, x1, y1, x2, y2):
        p.stroke(x1, y1, x2, y2, fill=COLLAR, width=3.2)
        p.circle(x2 + 0.6, y2 + 2.1, 1.5, fill=TAG, outline="#7D858C")

    def draw_head(self, p, hx, hy, lk, now, flop=0.0, ears=True):
        """Head centred at (hx, hy) in his own grid. Returns (hx, hy)."""
        if ears:   # far ear, behind the head
            p.blob(hx, hy - 6.5, hx + 2.5, hy - 13, hx + 6.5, hy - 12, hx + 5, hy - 7, fill=EAR)
        p.circle(hx, hy, 10.2, fill=FUR)
        p.oval(hx + 1.5, hy + 0.5, hx + 13, hy + 8.5, fill=CREAM)            # muzzle
        p.oval(hx + 9.8, hy - 0.2, hx + 14, hy + 3.2, fill=NOSE, outline=None)  # nose
        p.circle(hx + 11.3, hy + 0.6, 0.6, fill="white", outline=None)

        mouth = lk["mouth"]
        if mouth == "open":
            p.blob(hx + 5, hy + 5.2, hx + 12, hy + 5.6, hx + 9.5, hy + 8.6, hx + 6.5, hy + 8,
                   fill="#5A2A22")
            p.oval(hx + 6.6, hy + 6.4, hx + 10, hy + 9.4, fill=TONGUE, outline=None)
        elif mouth == "yawn":
            p.oval(hx + 5, hy + 3.6, hx + 12.5, hy + 11.5, fill="#5A2A22")
            p.oval(hx + 6.5, hy + 8, hx + 11, hy + 11.2, fill=TONGUE, outline=None)
        elif mouth == "tongue":
            p.oval(hx + 7, hy + 5.2, hx + 10.2, hy + 11, fill=TONGUE)
            p.arc(hx + 5.5, hy + 2.5, hx + 12, hy + 6.8, 200, 110, width=1)
        elif mouth == "ball":
            p.arc(hx + 6.5, hy + 3.5, hx + 12, hy + 7.2, 200, 110, width=1)
        else:
            p.arc(hx + 5.5, hy + 2.5, hx + 12, hy + 6.8, 200, 110, width=1)

        ex, ey = hx + 3.2, hy - 1.8
        eyes = lk["eyes"]
        if eyes == "happy":
            p.arc(ex - 2.8, ey - 1.2, ex + 2.8, ey + 3.6, 20, 140, width=1.5)
        elif eyes == "closed":
            p.arc(ex - 2.8, ey - 3, ex + 2.8, ey + 1.4, 200, 140, width=1.4)
        elif eyes == "dead":
            p.stroke(ex - 2, ey - 2, ex + 2, ey + 2, fill=LINE, width=1.3)
            p.stroke(ex - 2, ey + 2, ex + 2, ey - 2, fill=LINE, width=1.3)
        else:
            p.circle(ex, ey, 3.1, fill="white")
            p.circle(ex + 0.5, ey + 0.2, 2.2, fill=EYE_IRIS, outline=None)
            p.circle(ex + 0.7, ey + 0.3, 1.1, fill=NOSE, outline=None)
            p.circle(ex + 1.3, ey - 0.8, 0.7, fill="white", outline=None)
            if eyes == "sleepy":   # heavy eyelid
                p.blob(ex - 3.4, ey - 3.6, ex + 3.4, ey - 3.6, ex + 3.4, ey - 0.2,
                       ex - 3.4, ey - 0.2, fill=FUR, outline=None)
                p.stroke(ex - 3, ey - 0.3, ex + 3, ey - 0.3, fill=LINE, width=1)
        p.arc(ex - 3.2, ey - 5.5, ex + 3.2, ey - 1.5, 30, 120, width=1.1)       # brow

        if ears:   # near ear: stands up and back, tip folds forward
            p.blob(hx - 6, hy - 3.5, hx - 9.5, hy - 9.5, hx - 9, hy - 14, hx - 5.5, hy - 13.5 + flop,
                   hx - 1.5, hy - 11 + flop, hx - 1, hy - 7, fill=EAR)
            p.blob(hx - 7, hy - 8.5, hx - 5.5, hy - 12.2 + flop, hx - 2.5, hy - 10.5 + flop,
                   hx - 4.5, hy - 7.5, fill="#8F5426", outline=None)
        self.draw_outfit(p, hx, hy, lk)
        return hx, hy

    def draw_outfit(self, p, hx, hy, lk):
        kind = self.outfit_now()
        if kind == "santa":
            p.blob(hx - 8.5, hy - 8.5, hx + 7, hy - 9.5, hx + 1.5, hy - 16, hx - 5, hy - 19.5,
                   hx - 11.5, hy - 17.5, fill="#D7263D", outline="#8E1426")
            p.stroke(hx - 9, hy - 8, hx + 7.5, hy - 9, fill="white", width=3.4)
            p.circle(hx - 12, hy - 17, 2.2, fill="white", outline="#BBBBBB")
        elif kind == "party":
            p.c.create_polygon(p.pts(hx - 6, hy - 8.5, hx + 5, hy - 9.6, hx - 1.8, hy - 22),
                               fill="#8E5BD9", outline="#5B3596", width=S)
            p.stroke(hx - 4.4, hy - 12.5, hx + 3, hy - 13.2, fill="#F6D04D", width=1.4)
            p.stroke(hx - 3.2, hy - 16.5, hx + 1.3, hy - 17, fill="#F6D04D", width=1.4)
            p.circle(hx - 1.8, hy - 22.5, 1.8, fill="#F25F8A", outline=None)
        elif kind == "witch":
            p.oval(hx - 10, hy - 11, hx + 10, hy - 7.5, fill="#3B2458", outline="#22133A")
            p.c.create_polygon(p.pts(hx - 5.5, hy - 9.5, hx + 5, hy - 9.5, hx - 4, hy - 23),
                               fill="#3B2458", outline="#22133A", width=S)
            p.stroke(hx - 5.2, hy - 11, hx + 4.8, hy - 11, fill="#F28C28", width=1.8)
        elif kind == "sunglasses" and lk["eyes"] not in ("closed", "dead"):
            ex, ey = hx + 3.2, hy - 1.8
            p.stroke(hx - 8, hy - 3.5, ex - 3, ey - 1, fill="#1B1B1B", width=1.2)
            p.oval(ex - 3.6, ey - 2.8, ex + 3.6, ey + 2.6, fill="#1B1B1B", outline="#000000")
            p.stroke(ex - 1.8, ey - 1.3, ex - 0.2, ey - 1.9, fill="#FFFFFF", width=0.9)
        elif kind == "flowers":
            for fx, fy, col in ((hx - 5.5, hy - 9.2, "#F27BA5"), (hx - 0.5, hy - 10.6, "#F6D04D"),
                                (hx + 4.5, hy - 9.6, "#7EC8F2")):
                for a in range(5):
                    ang = a * 2 * math.pi / 5
                    p.circle(fx + math.cos(ang) * 1.6, fy + math.sin(ang) * 1.6, 1.3,
                             fill=col, outline=None)
                p.circle(fx, fy, 1, fill="#FFF3B0", outline=None)

    def draw_dog(self, p, now, lk):
        trot = self.walk
        step = math.sin(self.phase)
        bob = abs(step) * -1.2 * trot if trot > 0.15 else math.sin(now * 2.5) * 0.4

        def leg(x, phase_sign, color):
            swing = step * phase_sign * 2.2 * trot
            lift = max(0.0, step * phase_sign) * 1.8 * trot
            self.limb(p, x, 27 + bob, x + swing, 37 - lift, color=color)

        self.tail(p, (13, 22 + bob), [(13, 22 + bob), (8, 18 + bob), (6.5, 12 + bob),
                                      (9, 8 + bob)], now, lk)
        leg(18, 1, FUR_DARK)
        leg(35, -1, FUR_DARK)
        p.oval(11, 18.5 + bob, 39, 32 + bob, fill=FUR)
        p.oval(29, 20.5 + bob, 39.5, 31.5 + bob, fill=CREAM, outline=None)
        leg(15, -1, FUR)
        leg(32, 1, FUR)
        self.collar(p, 31, 16.5 + bob, 35, 23.5 + bob)
        tilt = 0.8 if lk["mouth"] == "open" else 0
        return self.draw_head(p, 37 + lk["head_dx"], 12.5 + bob - tilt + lk["head_dy"],
                              lk, now, flop=step * trot)

    def draw_sitting(self, p, now, lk):
        pose = lk["pose"]
        self.tail(p, (14, 36), [(14, 36), (8, 37), (4.5, 34), (6, 30.5)], now, lk, width=4)
        p.oval(10, 24, 27, 38.5, fill=FUR)                     # haunch
        p.oval(17, 13.5, 36, 36.5, fill=FUR)                   # upright body
        p.oval(27.5, 17, 36.5, 34, fill=CREAM, outline=None)    # chest
        if pose == "scratch":    # back leg scratching behind the ear
            s = math.sin(now * 30) * 1.4
            self.limb(p, 20, 31, 25, 22 + s, 28, 17 + s, smooth=True)
        else:
            p.oval(19, 35.5, 28.5, 39, fill=CREAM)              # back paw
        self.limb(p, 30, 26, 30.5, 37.2, color=FUR_DARK)        # far front leg
        if pose == "beg":
            self.limb(p, 31, 22, 35.5, 24, 37.5, 20.5, smooth=True, color=FUR_DARK)
            self.limb(p, 33, 23, 38, 25, 40, 21.5, smooth=True)
        elif pose == "paw":   # offers his paw
            self.limb(p, 33, 24, 39, 22.5, 43, 20.5, smooth=True)
        else:
            self.limb(p, 33.5, 26, 34, 37.2)
        self.collar(p, 31, 13.5, 35, 20.5)
        tilt = -1.2 if pose == "scratch" else 0
        return self.draw_head(p, 37 + lk["head_dx"], 10.5 + tilt + lk["head_dy"], lk, now)

    def draw_bow(self, p, now, lk):
        """Play bow / big stretch: front down, bottom up."""
        self.tail(p, (13, 18), [(13, 18), (9.5, 12), (9, 6), (12, 3)], now, lk)
        self.limb(p, 17, 22, 17, 37.2, color=FUR_DARK)
        self.limb(p, 14.5, 22, 14.5, 37.2)
        p.blob(10, 21, 15, 15.5, 27, 18.5, 39, 26, 40, 32.5, 31, 34, 21, 29, 12, 27, fill=FUR)
        p.oval(28, 25, 40, 33, fill=CREAM, outline=None)
        self.limb(p, 33, 32, 45, 36.6, color=FUR_DARK)
        self.limb(p, 35, 33, 47.5, 37.4)
        self.collar(p, 34, 23, 37.5, 29)
        return self.draw_head(p, 40, 24, lk, now)

    def draw_belly(self, p, now, lk):
        """Lying on his back - for rolling over and playing dead."""
        p.outlined_stroke(13, 33, 7, 35.5, 3.5, 33, fill=FUR, width=4, smooth=True)
        w = (lambda i: math.sin(now * 16 + i * 1.7) * 1.6) if lk["legs_wiggle"] else (lambda i: 0)
        for i, x in enumerate((17, 31)):
            self.limb(p, x, 29, x + w(i), 20, color=FUR_DARK, width=4)
        p.oval(11, 25, 40, 37.5, fill=FUR)
        p.oval(15, 25.5, 36, 31.5, fill=CREAM, outline=None)
        for i, x in enumerate((20, 34)):
            self.limb(p, x, 28, x + w(i + 2), 19, width=4)
        p.blob(35, 31, 33, 36.5, 37.5, 37.5, 39.5, 33, fill=EAR)   # floppy ear
        return self.draw_head(p, 42, 29.5, lk, now, ears=False)

    def draw_lying(self, p, now, lk, asleep=False):
        breathe = math.sin(now * 1.6) * 0.5
        if asleep:   # tail curled along the ground
            p.outlined_stroke(13, 31, 8, 34, 7, 37, 14, 38, fill=FUR, width=4.2, smooth=True)
        else:
            self.tail(p, (13, 31), [(13, 31), (8, 30), (5, 27), (6, 23)], now, lk)
        p.oval(10, 25 - breathe, 40, 38, fill=FUR)
        p.oval(30, 29, 40, 37.5, fill=CREAM, outline=None)
        p.oval(36, 35, 44, 38.8, fill=CREAM)
        p.oval(39, 34.4, 47, 38.2, fill=CREAM)
        p.stroke(31, 25, 34, 31, fill=COLLAR, width=3.2)
        hy = 26.5 if asleep else 24
        if asleep:
            p.blob(30, 22, 28, 16, 32, 15.5, 35, 19, fill=EAR)
            p.circle(37, hy, 8.8, fill=FUR)
            p.oval(38.5, hy + 1, 49, hy + 8.2, fill=CREAM)
            p.oval(46, hy + 1, 50, hy + 4.2, fill=NOSE, outline=None)
            if self.petting:   # smiles in his sleep
                p.arc(43, hy + 3.5, 48.5, hy + 7, 200, 110, width=1)
            p.arc(37.5, hy - 3.5, 43, hy + 0.5, 200, 140, width=1.2)
            p.blob(32, 20, 33, 17, 37.5, 18, 38.5, 24, 35, 26, fill=EAR)
            self.draw_outfit(p, 37, hy + 1.8, {"eyes": "closed"})
            return 37, hy
        return self.draw_head(p, 37.5, hy, lk, now)

    def draw_hearts(self, c, now):
        alive = []
        for x, y, born in self.hearts:
            age = now - born
            if age > 1.2:
                continue
            alive.append((x, y, born))
            s = (2.6 - age) * S
            yy = y - age * 22 * S
            xx = x + math.sin(age * 6 + born) * 3 * S
            col = "#F25F8A" if age < 0.8 else "#F7A1BC"
            c.create_oval(xx - s, yy - s, xx, yy, fill=col, outline="")
            c.create_oval(xx, yy - s, xx + s, yy, fill=col, outline="")
            c.create_polygon(xx - s, yy - s / 2, xx + s, yy - s / 2, xx, yy + s,
                             fill=col, outline="")
        self.hearts = alive

    def draw_zzz(self, c, p, now):
        for i in range(2):
            k = (now * 0.6 + i * 0.5) % 1.0
            x = p.x(30 - k * 8)
            y = p.y(16 - k * 12)
            c.create_text(x, y, text="z", font=self.zfont, fill=Z_COLOR)

    def draw_bubble(self, c, left, head_y, t):
        pad = 7 * S
        if self.flip_x:
            right = left - GAP
            max_w = right - MARGIN - 2 * pad
        else:
            bleft = left + DOG_W + GAP
            max_w = W - MARGIN - bleft - 2 * pad

        text = c.create_text(0, 0, text=self.msg, anchor="nw", width=max_w,
                             font=self.font, fill=TEXT_COLOR)
        x1, y1, x2, y2 = c.bbox(text)
        bw, bh = (x2 - x1) + 2 * pad, (y2 - y1) + 2 * pad
        if self.flip_x:
            bx1, bx2 = right - bw, right
        else:
            bx1, bx2 = bleft, bleft + bw
        by1 = min(max(head_y - bh / 2, 2 * S), H - 2 * S - bh)
        by2 = by1 + bh

        # Pop animation: grow from the side nearest the puppy
        ay = min(max(head_y, by1), by2)
        ax = bx2 if self.flip_x else bx1
        sx1, sx2 = ax + (bx1 - ax) * t, ax + (bx2 - ax) * t
        sy1, sy2 = ay + (by1 - ay) * t, ay + (by2 - ay) * t
        rounded_rect(c, sx1, sy1, sx2, sy2, 8 * S * t,
                     fill=BUBBLE_COLOR, outline=BUBBLE_EDGE, width=1.2 * S)

        if t > 0.6:
            ty = min(max(head_y, by1 + 7 * S), by2 - 7 * S)
            if self.flip_x:
                base_x, tip_x = bx2 - 1.2 * S, bx2 + GAP - 1 * S
            else:
                base_x, tip_x = bx1 + 1.2 * S, bx1 - GAP + 1 * S
            top_pt, bot_pt, tip = (base_x, ty - 3.5 * S), (base_x, ty + 3.5 * S), (tip_x, head_y)
            c.create_polygon(*top_pt, *tip, *bot_pt, fill=BUBBLE_COLOR, outline="")
            c.create_line(*top_pt, *tip, fill=BUBBLE_EDGE, width=1.2 * S)
            c.create_line(*bot_pt, *tip, fill=BUBBLE_EDGE, width=1.2 * S)

        if t > 0.9:
            c.coords(text, bx1 + pad, by1 + pad)
            c.tag_raise(text)
        else:
            c.delete(text)


HELP_TEXT = """Here's what I can do:
- Tricks: sit, spin, roll over, beg, paw, play dead, speak, jump, lie down, fetch, good boy
- Open things: open Safari, open Notes, open youtube, open github.com, open my downloads
- Search: search for pancake recipes
- Sound: volume up, volume down, mute
- Time: set a timer for 10 minutes, remind me at 3pm to call mom, remind me in 20 minutes to stretch, what time is it
- Lock: lock my mac
- Extras: /outfit santa, /reminders, settings
Wiggle the mouse next to me for pets, click my bed for a nap, and Ctrl+Shift+B throws my ball!"""


def self_test():
    """Can this copy start? Checks the pieces that packaging sometimes leaves out."""
    report = os.path.join(DATA_DIR, "selftest.txt")
    try:
        import ssl  # noqa: F401  (needed for updates)
        root = tk.Tk()
        root.withdraw()
        root.update_idletasks()
        if float(root.tk.call("info", "patchlevel")[:3]) < 8.6:
            raise RuntimeError("this Python's Tk is too old for see-through windows - "
                               "use Python from python.org")
        root.destroy()
        objc()   # the bridge to macOS for click-through and the Dock icon
        missing = [n for n in ("woof", "howl") if not os.path.isfile(
            os.path.join(RES_DIR, SOUNDS_FOLDER, n + ".wav"))]
        if missing:
            raise FileNotFoundError(f"sounds missing: {missing}")
        if os.path.isfile(report):
            os.remove(report)
        return 0
    except Exception:
        try:
            with open(report, "w", encoding="utf-8") as f:
                f.write(traceback.format_exc())
        except OSError:
            pass
        return 1


def main():
    if not sys.stdout or not sys.stderr or not sys.stderr.isatty():
        try:
            log = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
            if not sys.stdout or not sys.stdout.isatty():
                sys.stdout = log
            sys.stderr = log
        except OSError:
            pass
    try:   # even a hard crash leaves a note in buddy_log.txt
        import faulthandler
        crash_log = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
        crash_log.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}] Buddy {VERSION} starting\n")
        faulthandler.enable(file=crash_log)
    except Exception:
        pass
    if "--selftest" in sys.argv:   # used by build_mac.py to check a packaged copy works
        sys.exit(self_test())
    if detach_from_terminal():
        return          # a quiet copy is starting; Terminal can be closed
    if "--after-update" in sys.argv:   # wait for the old copy to finish closing
        for _ in range(60):
            if first_copy(announce=False):
                break
            time.sleep(0.25)
        else:
            return
    elif not first_copy():
        return          # he's already running - that copy will pop up and say hi
    try:
        Buddy()
    except Exception:
        log_error(traceback.format_exc())
        try:
            from tkinter import messagebox
            messagebox.showerror("Pointer Buddy", "Buddy ran into a problem and had to close.\n"
                                 "The details are in buddy_log.txt next to his program.")
        except Exception:
            pass


if __name__ == "__main__":
    main()
