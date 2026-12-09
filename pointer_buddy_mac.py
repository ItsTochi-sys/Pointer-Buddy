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

VERSION = "1.1.0"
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
EAR_STYLE = "fold"  # fold, floppy or pointy
SPOTS = False       # dalmatian-style spots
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

def shade(color, factor):
    """Lighter (factor > 1) or darker (factor < 1) version of a #rrggbb colour."""
    color = color.lstrip("#")
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    if factor < 1:
        r, g, b = (int(v * factor) for v in (r, g, b))
    else:
        r, g, b = (min(255, int(v + (255 - v) * (factor - 1))) for v in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


def mix(a, b, t):
    """Blend two #rrggbb colours (t=0 gives a, t=1 gives b)."""
    a, b = a.lstrip("#"), b.lstrip("#")
    ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(ca, cb))


def apply_look():
    """Recompute colours that follow from his fur colour."""
    g = globals()
    g["FUR_DARK"] = shade(FUR, 0.86)
    g["SPOT_COLOR"] = EAR if SPOTS else shade(FUR, 0.6)
    g["FUR_LIGHT"] = shade(FUR, 1.12)
    g["FUR_SHADE"] = mix(FUR, g["FUR_DARK"], 0.7)
    g["OUTLINE"] = shade(FUR, 0.42) if sum(int(FUR[i:i + 2], 16) for i in (1, 3, 5)) < 690 \
        else "#77706A"
    g["PAW"] = CREAM
    g["EAR_INNER"] = mix(EAR, "#E9A3A0", 0.55)
    g["BROW"] = shade(FUR, 0.72)
    g["MOUTH"] = "#4A1E1A"


apply_look()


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


def tufts(x1, y1, x2, y2, n, depth, lean=0.35, side=1):
    """Points along an edge from (x1, y1) to (x2, y2) with n little fur tufts sticking out.
    side=1 puts them on the left of the direction of travel (on screen)."""
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1
    nx, ny = dy / length * side, -dx / length * side
    out = [x1, y1]
    for i in range(n):
        a = (i + 0.55) / n
        bx, by = x1 + dx * a, y1 + dy * a
        tx = bx + nx * depth - dx / n * lean
        ty = by + ny * depth - dy / n * lean
        cx, cy = x1 + dx * (i + 1) / n, y1 + dy * (i + 1) / n
        out += [tx, ty, tx, ty, cx, cy]
    return out


def tube(pts, w0, w1):
    """A tapering limb or tail along a centre line, as a closed outline (for smooth drawing)."""
    n = len(pts)
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        ax, ay = pts[max(i - 1, 0)]
        bx, by = pts[min(i + 1, n - 1)]
        dx, dy = bx - ax, by - ay
        L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L, dx / L
        w = (w0 + (w1 - w0) * i / max(n - 1, 1)) / 2
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    (x0, y0), (x1_, y1_) = pts[0], pts[1]
    (xa, ya), (xb, yb) = pts[-2], pts[-1]
    L0 = math.hypot(x1_ - x0, y1_ - y0) or 1
    L1 = math.hypot(xb - xa, yb - ya) or 1
    end = (xb + (xb - xa) / L1 * w1 * 0.45, yb + (yb - ya) / L1 * w1 * 0.45)
    start = (x0 - (x1_ - x0) / L0 * w0 * 0.45, y0 - (y1_ - y0) / L0 * w0 * 0.45)
    ring = left + [end] + right[::-1] + [start]
    return [v for p in ring for v in p]


def rotate(pts, ox, oy, angle):
    """Turn a flat list of points round (ox, oy)."""
    ca, sa = math.cos(angle), math.sin(angle)
    out = []
    for i in range(0, len(pts), 2):
        rx, ry = pts[i] - ox, pts[i + 1] - oy
        out += [ox + rx * ca - ry * sa, oy + rx * sa + ry * ca]
    return out


class Ink:
    """Collects the parts of one piece of him (say his body), then draws a single outline
    round the lot and fills it, so it reads as one furry shape with no seams inside."""

    def __init__(self, p, ow=0.75):
        self.p, self.ow, self.parts = p, ow, []

    def blob(self, xy, fill):
        self.parts.append(("blob", list(xy), fill))

    def oval(self, x1, y1, x2, y2, fill):
        self.parts.append(("oval", [x1, y1, x2, y2], fill))

    def draw(self):
        p, ow, line = self.p, self.ow, OUTLINE
        for kind, xy, _ in self.parts:          # the outline: every part, a little fatter
            if kind == "blob":
                p.c.create_polygon(p.pts(*xy), smooth=True, fill=line, outline=line,
                                   width=2 * ow * S)
            else:
                x1, y1, x2, y2 = xy
                p.oval(x1 - ow, y1 - ow, x2 + ow, y2 + ow, fill=line, outline=None)
        for kind, xy, fill in self.parts:       # then the fur on top
            if kind == "blob":
                p.c.create_polygon(p.pts(*xy), smooth=True, fill=fill, outline="", width=0)
            else:
                p.oval(*xy, fill=fill, outline=None)
        self.parts = []


HEAD_SCALE = 1.12   # puppies have big heads


class ScaledPen:
    """A Pen that draws everything a bit bigger (or smaller) round a centre point."""

    def __init__(self, base, cx, cy, k):
        self.base, self.cx, self.cy, self.k = base, cx, cy, k
        self.c, self.right = base.c, base.right

    def x(self, v):
        return self.base.x(self.cx + (v - self.cx) * self.k)

    def y(self, v):
        return self.base.y(self.cy + (v - self.cy) * self.k)

    def __getattr__(self, name):          # oval, blob, stroke... use our x() and y()
        fn = getattr(type(self.base), name)
        return lambda *a, **kw: fn(self, *a, **kw)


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

    def blob(self, *xy, fill, outline=LINE, width=1):
        self.c.create_polygon(self.pts(*xy), smooth=True, fill=fill,
                              outline=outline, width=width * S)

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

    def paw(self, p, x, y, color=None):
        """A paw resting on the ground at (x, y) = its front-bottom, facing right."""
        col = color or PAW
        p.blob(x - 4.6, y - 0.3, x - 4.2, y - 2.4, x - 1.5, y - 3.1, x + 0.6, y - 2.2,
               x + 0.9, y - 0.2, fill=col, outline=OUTLINE, width=0.75)
        for tx in (-1.4, -2.9):
            p.stroke(x + tx, y - 1.1, x + tx + 0.3, y - 0.1, fill=shade(col, 0.72), width=0.45)

    def tail(self, p, base, pts, now, lk, width=4.2):
        """Fluffy tail: thick at the base, a pale tuft at the tip, wagging round its base."""
        wag = math.sin(now * lk["wag_speed"]) * lk["wag_amp"]
        bx, by = base
        flat = [v for xy in pts for v in xy]
        flat = rotate(flat, bx, by, wag)
        cl = list(zip(flat[0::2], flat[1::2]))
        ink = Ink(p)
        ink.blob(tube(cl, width * 1.05, width * 0.7), FUR)
        tx, ty = cl[-1]
        px_, py_ = cl[-2]
        L = math.hypot(tx - px_, ty - py_) or 1
        ux, uy = (tx - px_) / L, (ty - py_) / L
        w = width * 0.36
        ink.blob([tx - uy * w, ty + ux * w, tx + ux * 1.6 - uy * w * 0.8, ty + uy * 1.6 + ux * w * 0.8,
                  tx + ux * 3, ty + uy * 3, tx + ux * 3, ty + uy * 3,
                  tx + ux * 1.6 + uy * w * 0.8, ty + uy * 1.6 - ux * w * 0.8,
                  tx + uy * w, ty - ux * w], FUR)
        ink.draw()
        p.blob(tx - uy * w * 0.7 + ux * 0.4, ty + ux * w * 0.7 + uy * 0.4, tx + ux * 2.7, ty + uy * 2.7,
               tx + ux * 2.7, ty + uy * 2.7, tx + uy * w * 0.7 + ux * 0.4, ty - ux * w * 0.7 + uy * 0.4,
               tx + ux * 1.2, ty + uy * 1.2, fill=FUR_LIGHT, outline="")

    def limb(self, p, *xy, color=FUR, width=4.4, paw=True, smooth=False):
        """A leg along the given points (top first), tapering, with a paw at the bottom."""
        cl = list(zip(xy[0::2], xy[1::2]))
        ink = Ink(p)
        ink.blob(tube(cl, width, width * 0.72), color)
        ink.draw()
        if paw:
            x, y = cl[-1]
            p.oval(x - 2.5, y - 1.6, x + 2.6, y + 1.7, fill=PAW, outline=OUTLINE, width=0.7)
            p.stroke(x + 0.3, y - 0.4, x + 0.5, y + 1.2, fill=shade(PAW, 0.72), width=0.45)
            p.stroke(x - 1.1, y - 0.4, x - 1.0, y + 1.2, fill=shade(PAW, 0.72), width=0.45)

    def leg(self, p, pts, color, width, foot=True):
        """Like limb, but the paw sits flat on the ground facing forward."""
        cl = list(zip(pts[0::2], pts[1::2]))
        ink = Ink(p)
        ink.blob(tube(cl, width, width * 0.7), color)
        ink.draw()
        if foot:
            x, y = cl[-1]
            self.paw(p, x + 2.4, y + 1.1, PAW if color == FUR else shade(PAW, 0.9))

    def collar(self, p, x1, y1, x2, y2):
        """Collar round his neck from the back of the neck (x1, y1) to the throat (x2, y2)."""
        if self.neckwear() == "scarf":   # cold out: a cosy striped scarf instead
            p.outlined_stroke(x1, y1, x2, y2, fill="#C8323C", width=4.4)
            p.stroke(x1 + (x2 - x1) * 0.35, y1 + (y2 - y1) * 0.35 - 1.5,
                     x1 + (x2 - x1) * 0.35, y1 + (y2 - y1) * 0.35 + 1.5, fill="white", width=1.2)
            p.outlined_stroke(x1 + 1, y1 + 2, x1 - 1.5, y1 + 9, fill="#C8323C", width=3)
            p.stroke(x1 - 0.6, y1 + 6.5, x1 + 0.6, y1 + 6.5, fill="white", width=1)
            return
        mx, my = (x1 + x2) / 2 + 0.8, (y1 + y2) / 2 + 0.3
        p.stroke(x1, y1, mx, my, x2, y2, fill=shade(COLLAR, 0.6), width=3.2, smooth=True)
        p.stroke(x1, y1, mx, my, x2, y2, fill=COLLAR, width=2.3, smooth=True)
        p.stroke(x1 + 0.3, y1 - 0.5, mx + 0.2, my - 0.6, x2 - 0.1, y2 - 0.6,
                 fill=shade(COLLAR, 1.35), width=0.5, smooth=True)
        p.oval(mx - 0.9, my - 1.1, mx + 0.9, my + 1.1, fill="#C9CFD5", outline="#7D858C", width=0.5)
        p.stroke(x2, y2 + 0.8, x2 + 0.2, y2 + 1.8, fill="#7D858C", width=0.5)
        p.circle(x2 + 0.3, y2 + 3.1, 1.45, fill=TAG, outline="#7D858C", width=0.6)
        p.circle(x2 - 0.1, y2 + 2.7, 0.4, fill="white", outline=None)

    def spots(self, p, where):
        if SPOTS:
            for x, y, r in where:
                p.oval(x - r * 1.2, y - r, x + r * 1.2, y + r, fill=SPOT_COLOR, outline=None)

    def ears_far(self, p, hx, hy, style, flop=0.0):
        col = shade(EAR, 0.85)
        if style == "pointy":
            p.blob(hx + 0.5, hy - 6, hx + 1.8, hy - 11, hx + 3.6, hy - 16.5, hx + 3.6, hy - 16.5,
                   hx + 6.2, hy - 10, hx + 6, hy - 5, fill=col, outline=OUTLINE, width=0.75)
        elif style == "floppy":
            p.blob(hx + 0.5, hy - 6.5, hx + 4, hy - 8.2, hx + 6.5, hy - 6, hx + 6, hy - 3,
                   fill=col, outline=OUTLINE, width=0.75)
        else:
            p.blob(hx + 0.6, hy - 7.4, hx + 1.6, hy - 12.2, hx + 4.2, hy - 13.4, hx + 6.2, hy - 10.6,
                   hx + 4.8, hy - 9.8 + flop * 0.4, hx + 4.4, hy - 6.4, fill=col, outline=OUTLINE,
                   width=0.75)

    def ears_near(self, p, hx, hy, style, flop=0.0):
        if style == "pointy":   # tall and pointed (husky, corgi)
            p.blob(hx - 7.2, hy - 4.5, hx - 6.8, hy - 11, hx - 5, hy - 18 + flop * 0.3,
                   hx - 5, hy - 18 + flop * 0.3, hx - 1.8, hy - 12, hx + 0.6, hy - 7.6,
                   fill=EAR, outline=OUTLINE, width=0.75)
            p.blob(hx - 5.6, hy - 6.5, hx - 5.2, hy - 11.5, hx - 4.6, hy - 15.4, hx - 4.6, hy - 15.4,
                   hx - 2.6, hy - 11.5, hx - 1.4, hy - 8, fill=EAR_INNER, outline="")
            p.blob(*tufts(hx - 5.4, hy - 6.6, hx - 2.2, hy - 7.6, 3, 1.4, side=-1),
                   hx - 3.6, hy - 6.2, fill=FUR_LIGHT, outline="")
        elif style == "floppy":   # hangs down by the cheek
            p.blob(hx - 3.5, hy - 7.6, hx - 8, hy - 7, hx - 10.2, hy - 2, hx - 10.4, hy + 4 + flop,
                   hx - 8.8, hy + 8 + flop, hx - 6.6, hy + 7.2 + flop, hx - 5, hy + 1,
                   hx - 1.6, hy - 4.8, fill=EAR, outline=OUTLINE, width=0.75)
            p.blob(hx - 8.4, hy - 3.5, hx - 9.2, hy + 2.5 + flop, hx - 8.1, hy + 6.4 + flop,
                   hx - 7.4, hy + 1, fill=shade(EAR, 0.86), outline="")
        else:   # stands up, tip folds forward (like the reference pup)
            p.blob(hx - 6.2, hy - 5, hx - 6.8, hy - 10, hx - 5.4, hy - 14.2, hx - 2.8, hy - 15.4,
                   hx + 0.4, hy - 13.8 + flop * 0.4, hx + 2.2, hy - 11.2 + flop,
                   hx + 0.8, hy - 10.8 + flop, hx - 1.2, hy - 11.8, hx - 0.6, hy - 9.4,
                   hx + 0.6, hy - 7.2, fill=EAR, outline=OUTLINE, width=0.75)
            p.blob(hx - 5.2, hy - 6.4, hx - 5.6, hy - 10.4, hx - 4, hy - 12.8, hx - 2, hy - 11.8,
                   hx - 1.6, hy - 8.8, hx - 0.6, hy - 7, fill=EAR_INNER, outline="")
            p.blob(hx - 4.8, hy - 14.2, hx - 2.8, hy - 15.4, hx + 0.4, hy - 13.8 + flop * 0.4,
                   hx + 2.2, hy - 11.2 + flop, hx + 0.8, hy - 10.8 + flop, hx - 1.4, hy - 12.2,
                   hx - 3.4, hy - 12.8, fill=shade(EAR, 0.8), outline="")
            p.stroke(hx - 4.4, hy - 12.9, hx - 1.4, hy - 12.2, hx + 0.8, hy - 10.8 + flop,
                     fill=OUTLINE, width=0.5, smooth=True)
            p.blob(*tufts(hx - 5.4, hy - 6.4, hx - 1.4, hy - 7.2, 3, 1.4, side=-1),
                   hx - 3, hy - 5.6, fill=FUR_LIGHT, outline="")

    def draw_head(self, p, hx, hy, lk, now, flop=0.0, ears=True):
        """Head centred at (hx, hy) in his own grid, nose pointing right. Returns (hx, hy)."""
        style = EAR_STYLE if EAR_STYLE in ("fold", "floppy", "pointy") else "fold"
        p = ScaledPen(p, hx, hy, HEAD_SCALE)
        if ears:
            self.ears_far(p, hx, hy, style, flop)
        ink = Ink(p)
        ink.blob([hx - 7.6, hy - 0.6, hx - 6.8, hy - 5.4, hx - 3, hy - 8.4, hx + 2, hy - 8.8,
                  hx + 5.4, hy - 6.6, hx + 7, hy - 3.6, hx + 9.8, hy - 2.6, hx + 12.6, hy - 1.8,
                  hx + 14.2, hy + 0.2, hx + 14, hy + 2.6, hx + 12.4, hy + 3.8, hx + 9.6, hy + 4.6,
                  hx + 6.8, hy + 6.2, hx + 3.4, hy + 7]
                 + tufts(hx + 1.6, hy + 7.2, hx - 6.2, hy + 4.4, 4, 1.6, side=-1)
                 + [hx - 7.8, hy + 2.4], FUR)
        ink.draw()
        p.blob(hx - 5.6, hy - 5.6, hx - 1.8, hy - 7.8, hx + 2.6, hy - 7.6, hx - 0.6, hy - 6.4,
               hx - 4.6, hy - 4.2, fill=FUR_DARK, outline="")              # shade on top
        if SPOTS:
            p.circle(hx - 3.5, hy - 3.5, 1.5, fill=SPOT_COLOR, outline=None)
            p.circle(hx - 5.2, hy + 2.2, 1.1, fill=SPOT_COLOR, outline=None)
        # the pale blaze up his forehead, muzzle and cheek fluff
        p.blob(hx + 2.4, hy - 8.4, hx + 3.6, hy - 8.4, hx + 6, hy - 4.6, hx + 7.6, hy - 2.8,
               hx + 5.6, hy - 2.4, hx + 3.6, hy - 5, fill=CREAM, outline="")
        p.blob(hx + 4.8, hy - 1.6, hx + 7.6, hy - 2.7, hx + 10.4, hy - 2.2, hx + 13.2, hy - 1.2,
               hx + 13.8, hy + 1.8, hx + 12.2, hy + 3.6, hx + 9.4, hy + 4.4, hx + 6.6, hy + 6,
               hx + 3, hy + 6.6, *tufts(hx + 1, hy + 6.6, hx - 3.6, hy + 4.4, 3, 1.2, side=-1),
               hx - 1.6, hy + 2.6, hx + 2, hy + 1.2, fill=CREAM, outline="")
        p.stroke(hx + 6.4, hy - 2.4, hx + 9, hy - 1.6, hx + 12, hy - 1.2, fill=shade(CREAM, 0.88),
                 width=0.5, smooth=True)                                       # bridge of the nose
        # nose
        p.blob(hx + 11.6, hy - 1.6, hx + 13.4, hy - 2.2, hx + 15, hy - 1.2, hx + 15.2, hy + 0.8,
               hx + 14, hy + 1.9, hx + 12.4, hy + 1.6, hx + 11.4, hy + 0.2, fill=NOSE, outline="")
        p.blob(hx + 12.6, hy - 1.4, hx + 14, hy - 1.6, hx + 14.4, hy - 0.8, hx + 13, hy - 0.6,
               fill=shade(NOSE, 2.6), outline="")
        p.stroke(hx + 13.2, hy + 1.8, hx + 13, hy + 3, fill=OUTLINE, width=0.5)

        mouth = lk["mouth"]
        lip = OUTLINE
        if mouth == "open":
            p.blob(hx + 13, hy + 3, hx + 9.6, hy + 4.4, hx + 6.2, hy + 3.9, hx + 6.8, hy + 6.6,
                   hx + 9.6, hy + 8, hx + 12, hy + 6.4, fill=MOUTH, outline=lip)
            p.blob(hx + 7.6, hy + 6, hx + 9.6, hy + 5.4, hx + 11.4, hy + 6.2, hx + 9.6, hy + 7.6,
                   fill=TONGUE, outline="")
        elif mouth == "yawn":
            p.blob(hx + 13, hy + 3, hx + 9, hy + 3.6, hx + 5.8, hy + 4, hx + 6, hy + 8.4,
                   hx + 9.6, hy + 11, hx + 12.4, hy + 8.6, fill=MOUTH, outline=lip)
            p.blob(hx + 7.2, hy + 8.4, hx + 9.6, hy + 7.4, hx + 11.4, hy + 8.4, hx + 9.6, hy + 10.4,
                   fill=TONGUE, outline="")
        elif mouth == "tongue":
            p.stroke(hx + 13, hy + 3, hx + 9.6, hy + 4.6, hx + 6.4, hy + 3.8, hx + 5.6, hy + 2.9,
                     fill=lip, width=0.6, smooth=True)
            p.blob(hx + 8.2, hy + 4.4, hx + 11, hy + 4.2, hx + 10.8, hy + 8.4, hx + 9.6, hy + 10,
                   hx + 8.4, hy + 8.6, fill=TONGUE, outline=shade(TONGUE, 0.7))
            p.stroke(hx + 9.6, hy + 5.2, hx + 9.6, hy + 8, fill=shade(TONGUE, 0.78), width=0.4)
        elif mouth == "sleep":
            p.stroke(hx + 13, hy + 3, hx + 10.4, hy + 4.2, hx + 8, hy + 4, fill=lip, width=0.6,
                     smooth=True)
        elif mouth == "ball":
            p.stroke(hx + 13, hy + 3, hx + 10, hy + 4.2, hx + 7.6, hy + 3.8, fill=lip, width=0.6,
                     smooth=True)
        else:   # smile
            p.stroke(hx + 13, hy + 3, hx + 9.6, hy + 4.6, hx + 6.4, hy + 3.8, hx + 5.6, hy + 2.9,
                     fill=lip, width=0.6, smooth=True)

        ex, ey = hx + 3.2, hy - 1.8
        eyes = lk["eyes"]
        if eyes == "happy":
            p.arc(ex - 2.6, ey - 1.2, ex + 2.6, ey + 3.4, 20, 140, width=0.9, color=OUTLINE)
        elif eyes == "closed":
            p.arc(ex - 2.6, ey - 2.8, ex + 2.6, ey + 1.4, 200, 140, width=0.9, color=OUTLINE)
            p.stroke(ex - 2.3, ey + 0.3, ex - 3.2, ey + 0.9, fill=OUTLINE, width=0.5)
        elif eyes == "dead":
            p.stroke(ex - 1.8, ey - 1.8, ex + 1.8, ey + 1.8, fill=OUTLINE, width=0.9)
            p.stroke(ex - 1.8, ey + 1.8, ex + 1.8, ey - 1.8, fill=OUTLINE, width=0.9)
        else:
            p.oval(ex - 2.5, ey - 2.7, ex + 2.5, ey + 2.6, fill="#FBF7F0", outline=OUTLINE, width=0.6)
            p.oval(ex - 1.5, ey - 2.4, ex + 2.4, ey + 2.4, fill=EYE_IRIS, outline=None)
            p.oval(ex - 0.6, ey - 1.6, ex + 1.9, ey + 1.6, fill=shade(EYE_IRIS, 0.35), outline=None)
            p.circle(ex + 1.2, ey - 1.1, 0.75, fill="white", outline=None)
            p.circle(ex - 0.4, ey + 1.2, 0.35, fill="white", outline=None)
            if eyes == "sleepy":   # heavy eyelid
                p.blob(ex - 2.9, ey - 3.2, ex + 2.9, ey - 3.2, ex + 2.9, ey - 0.1, ex - 2.9, ey - 0.1,
                       fill=FUR, outline="")
                p.stroke(ex - 2.6, ey - 0.2, ex + 2.6, ey - 0.2, fill=OUTLINE, width=0.7)
            else:
                p.arc(ex - 2.6, ey - 2.9, ex + 2.6, ey + 2.6, 25, 130, width=0.8, color=OUTLINE)
        # brow: a little tuft of darker fur
        if eyes == "sad":      # worried brow
            p.stroke(ex - 2.6, ey - 3.6, ex + 2.2, ey - 5, fill=BROW, width=1.1)
        else:
            p.stroke(ex - 2.8, ey - 4, ex, ey - 4.8, ex + 2.6, ey - 4.2, fill=BROW, width=1.1,
                     smooth=True)

        if ears:
            self.ears_near(p, hx, hy, style, flop)
        self.draw_outfit(p, hx, hy, lk)
        return hx, hy

    def neckwear(self):
        return "collar"

    def draw_outfit(self, p, hx, hy, lk):
        kind = self.outfit_now()
        if kind in ("santa", "party", "witch"):
            hx, hy = hx + 0.5, hy + 1.0     # settle the hat onto his head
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

    # ----- poses (his grid is 52 x 40, facing right, ground at about y = 38.5) -----
    def draw_dog(self, p, now, lk):
        trot = self.walk
        step = math.sin(self.phase)
        bob = abs(step) * -1.2 * trot if trot > 0.15 else math.sin(now * 2.5) * 0.4
        b = bob

        def swing(sign):
            return step * sign * 0.32 * trot

        def hind(x, sign, color, w):
            a = swing(sign)
            pts = rotate([x, 26 + b, x - 1.8, 30.5 + b, x - 3.4, 33.6 + b, x - 2.6, 37.4], x,
                         26 + b, a)
            pts[-1] = min(pts[-1], 37.4) - max(0.0, step * sign) * 1.6 * trot
            self.leg(p, pts, color, w)

        def front(x, sign, color, w):
            a = swing(sign)
            pts = rotate([x, 25 + b, x + 0.3, 31 + b, x + 0.2, 37.4], x, 25 + b, a)
            pts[-1] = min(pts[-1], 37.4) - max(0.0, step * sign) * 1.8 * trot
            self.leg(p, pts, color, w)

        self.tail(p, (13, 21 + b), [(13, 21 + b), (9.6, 17 + b), (8.4, 12 + b), (10, 7.6 + b)],
                  now, lk, width=3.6)
        hind(18.6, 1, FUR_DARK, 3.4)
        front(31.2, -1, FUR_DARK, 3.3)
        a = swing(-1)
        thigh = rotate([11.6, 24 + b, 13, 20.2 + b, 18, 20.2 + b, 21.6, 24.4 + b, 21, 29 + b,
                        17.4, 31.2 + b, 13.4, 29.6 + b], 17, 24 + b, a * 0.4)
        ink = Ink(p)
        ink.blob([11.4, 23 + b, 12.6, 19.6 + b, 17, 18.2 + b, 24, 18.6 + b, 29.6, 17 + b,
                  33.6, 14 + b, 37, 11 + b, 41.6, 13.6 + b, 41, 19 + b, 38.6, 23.4 + b]
                 + tufts(38.4, 25 + b, 35.6, 31 + b, 3, 1.4, side=-1)
                 + [33, 31.4 + b, 28, 30 + b, 22.4, 29.2 + b, 17.6, 30.6 + b, 13, 29 + b], FUR)
        ink.blob(thigh, FUR)
        ink.draw()
        p.blob(12.6, 20.6 + b, 17, 19 + b, 24, 19.4 + b, 29.8, 17.8 + b, 33.4, 15.2 + b,
               31.4, 19.4 + b, 24.4, 21.2 + b, 18, 21.4 + b, 14, 23 + b,
               fill=FUR_SHADE, outline="")                                      # darker back
        p.blob(21, 28.4 + b, 27, 28.8 + b, 32, 29.8 + b, 27.6, 30.2 + b, 22, 29.4 + b,
               fill=CREAM, outline="")                                            # pale belly
        self.spots(p, [(17, 22 + b, 1.8), (24, 26 + b, 1.5), (14, 26 + b, 1.2),
                       (30, 22.5 + b, 1.1)])
        hind(17.4, -1, FUR, 3.9)
        p.blob(*thigh, fill=FUR, outline="")                     # thigh over the top of the leg
        p.stroke(*rotate([20.6, 23.6 + b, 21.4, 26.6 + b, 20, 29.4 + b], 17, 24 + b, a * 0.4),
                 fill=FUR_SHADE, width=0.7, smooth=True)
        front(34, 1, FUR, 3.8)
        p.blob(31, 21 + b, 35.6, 20.6 + b, 37.4, 25 + b, 35, 28 + b, 31.6, 27 + b,
               fill=FUR, outline="")                             # shoulder over the top of the leg
        p.blob(36.4, 19.4 + b, 39.6, 20 + b, 39.4, 23.6 + b,
               *tufts(38.6, 25 + b, 35.8, 30.4 + b, 3, 1.2, side=-1),
               34.6, 28.6 + b, 34.4, 24 + b, fill=CREAM, outline="")             # chest ruff
        self.collar(p, 32.2, 16.8 + b, 38.4, 21.4 + b)
        tilt = 0.8 if lk["mouth"] == "open" else 0
        return self.draw_head(p, 37 + lk["head_dx"], 12.5 + b - tilt + lk["head_dy"],
                              lk, now, flop=step * trot)

    def draw_sitting(self, p, now, lk):
        pose = lk["pose"]
        self.tail(p, (14, 36), [(14, 36), (8.6, 37.2), (5, 35.4), (5, 31.4)], now, lk, width=3.4)
        perch = pose == "perch"
        if perch:      # front legs dangle over the window's edge
            sw = math.sin(now * 2.2) * 1.6
            self.limb(p, 31, 28, 30.6 - sw, 45, color=FUR_DARK, width=3.3)
        elif pose == "beg":
            self.limb(p, 31, 22, 35.5, 24, 37.5, 20.5, color=FUR_DARK, width=3.3)
        else:
            self.leg(p, [31.2, 24, 31.4, 31, 31.4, 37.3], FUR_DARK, 3.3)
        thigh = [11.4, 33, 12.6, 27.4, 17.6, 24.4, 23.4, 27, 25.2, 32.6, 23.4, 37.4, 16, 38.5,
                 12, 37.6]
        ink = Ink(p)
        ink.blob([10.6, 34, 12.4, 28.4, 17, 22.6, 23.6, 18.4, 28.6, 14.6, 33.2, 10.4, 40, 10.6,
                  40.6, 16.4, 39, 21.4]
                 + tufts(38.8, 22.6, 37.2, 31.4, 3, 1.4, side=-1)
                 + [35.6, 35.4, 30, 38.2, 19, 38.6, 12.4, 37.8], FUR)
        ink.blob(thigh, FUR)
        ink.draw()
        p.blob(12.2, 30.4, 15, 25.4, 20.4, 20.6, 26.4, 16.2, 31.4, 12.6, 30.4, 16.4, 25.6, 20.6,
               20, 24.6, 15, 29.4, fill=FUR_SHADE, outline="")                 # darker back
        self.spots(p, [(14, 30, 1.6), (21, 22, 1.6), (23, 29, 1.3)])
        if pose == "scratch":    # back leg scratching behind the ear
            s = math.sin(now * 30) * 1.4
            self.limb(p, 20, 31, 25, 22 + s, 28, 17 + s, smooth=True, width=3.6)
            p.blob(*thigh, fill=FUR, outline="")
        elif not perch:
            p.blob(*thigh, fill=FUR, outline="")
            self.paw(p, 29.6, 38.5)                                  # back paw, flat on the ground
            p.blob(*thigh[8:12], 26.4, 37.2, 23.2, 38, fill=FUR, outline="")
        p.stroke(23.6, 27.6, 25, 31.4, 23.8, 35.6, fill=FUR_SHADE, width=0.7, smooth=True)
        p.blob(31, 18.6, 36.2, 17.6, 38.4, 22, 36.6, 26.4, 32, 26.2, fill=FUR, outline="")  # shoulder
        p.blob(36.2, 17.6, 39.8, 18.2, 39.6, 21.4, *tufts(38.8, 22.6, 37.4, 31, 3, 1.2, side=-1),
               35.6, 34, 33.4, 30, 33.6, 22.4, fill=CREAM, outline="")               # chest ruff
        if perch:
            sw = math.sin(now * 2.2) * 1.6
            self.limb(p, 34.6, 28, 35 + sw, 45.5, width=3.7)
        elif pose == "wave":       # waving hello
            w = math.sin(now * 10) * 2.2
            self.limb(p, 34, 24.6, 37.6, 17 + w, 38.8, 11 + w, width=3.7)
        elif pose == "beg":
            self.limb(p, 33.8, 23.6, 38.2, 25.4, 40.4, 21.4, width=3.7)
        elif pose == "paw":   # offers his paw
            self.limb(p, 34, 24.6, 39.2, 22.8, 43.2, 20.6, width=3.7)
        else:
            self.leg(p, [34.8, 24.6, 35, 31, 35, 37.3], FUR, 3.7)
        self.collar(p, 32, 15, 38.4, 19.6)
        tilt = -1.2 if pose == "scratch" else 0
        return self.draw_head(p, 37 + lk["head_dx"], 10.5 + tilt + lk["head_dy"], lk, now)

    def draw_bow(self, p, now, lk):
        """Play bow / big stretch: front down, bottom up."""
        self.tail(p, (13, 17.6), [(13, 17.6), (9.6, 12), (9.2, 6.4), (11.6, 3)], now, lk, width=3.4)
        self.leg(p, [17.6, 21, 16.2, 28.6, 17.2, 37.3], FUR_DARK, 3.3)
        self.limb(p, 33, 31.6, 39, 34.6, 44.4, 36, color=FUR_DARK, width=3.2)
        ink = Ink(p)
        ink.blob([10.6, 20, 12.4, 15.6, 18, 15, 26, 18.6, 33, 22.6, 37, 20, 43, 22.6, 42.6, 28.6]
                 + tufts(41.6, 30.4, 37.4, 34.6, 3, 1.3, side=-1)
                 + [33, 34.2, 27, 30.6, 20.4, 26.6, 14, 26], FUR)
        thigh = [10.8, 20.6, 12.6, 16.6, 17.6, 16.4, 20.6, 20.4, 19.4, 25.6, 14.6, 27, 11.6, 24.6]
        ink.blob(thigh, FUR)
        ink.draw()
        p.blob(12.4, 16.6, 18, 16, 26, 19.4, 32.4, 23.4, 26, 21.6, 18, 18.4, 13.6, 19,
               fill=FUR_SHADE, outline="")
        self.leg(p, [15.2, 22, 13.4, 29.4, 14.2, 37.3], FUR, 3.7)
        p.blob(*thigh, fill=FUR, outline="")
        self.limb(p, 35, 32.6, 41.4, 35.4, 47.4, 36.8, width=3.6)
        p.blob(38, 27.6, 41.8, 29.4, *tufts(41.4, 30.6, 38, 33.8, 2, 1.1, side=-1), 35.6, 32,
               fill=CREAM, outline="")
        self.collar(p, 34.4, 23.4, 38.6, 30.4)
        return self.draw_head(p, 40 + lk["head_dx"], 24 + lk["head_dy"], lk, now)

    def draw_belly(self, p, now, lk):
        """Lying on his back - for rolling over and playing dead."""
        self.tail(p, (13, 33), [(13, 33), (8.4, 35.4), (4.4, 34.6), (3, 32.4)], now,
                  dict(lk, wag_amp=lk["wag_amp"] * 0.5), width=3.2)
        w = (lambda i: math.sin(now * 16 + i * 1.7) * 1.6) if lk["legs_wiggle"] else (lambda i: 0)
        self.limb(p, 18.6, 29, 17.4 + w(0), 24, 19 + w(0), 20, color=FUR_DARK, width=3.3)
        self.limb(p, 31.6, 29, 31 + w(1), 20.4, color=FUR_DARK, width=3.2)
        ink = Ink(p)
        ink.blob([11, 31.4, 13.4, 26.4, 20, 24.6, 28, 24.4, 35, 25.4, 40.4, 28.4, 40.6, 34.4,
                  35, 37.6, 26, 38.4, 17, 38.2, 12, 36.2], FUR)
        ink.draw()
        p.blob(14.6, 27.6, 20, 25.4, 28, 25.2, 34.6, 26.4, 33, 29.4, 25, 29.8, 17, 30.4,
               fill=CREAM, outline="")                                    # his tummy, facing up
        p.blob(12.6, 35, 20, 37.4, 30, 37.6, 37, 36.6, 30, 36.4, 20, 36.2, fill=FUR_SHADE,
               outline="")
        self.limb(p, 21.4, 28.4, 20 + w(2), 23.4, 22 + w(2), 19, width=3.7)
        self.limb(p, 34.6, 28, 35 + w(3), 19, width=3.6)
        ear = PAW if False else EAR
        p.blob(36.6, 30.6, 34, 35.4, 36.4, 38.4, 39.4, 37.4, 39.8, 33.4, fill=ear, outline=OUTLINE,
               width=0.75)                                                # ear flopped on the floor
        return self.draw_head(p, 42, 29.5, lk, now, ears=False)

    def draw_lying(self, p, now, lk, asleep=False):
        breathe = math.sin(now * 1.6) * 0.5
        if asleep:   # tail curled along the ground
            ink = Ink(p)
            ink.blob(tube([(13, 33), (8.4, 35.4), (8, 37.8), (14, 38.6)], 3.4, 2.4), FUR)
            ink.draw()
            p.blob(*tube([(9.4, 37.4), (11.6, 38.4), (14, 38.6)], 1.6, 1.2), fill=FUR_LIGHT,
                   outline="")
        else:
            self.tail(p, (13, 31), [(13, 31), (8.4, 30), (5.4, 27), (6, 22.6)], now, lk, width=3.4)
        self.limb(p, 31, 33.4, 37, 35.4, 42.4, 36.4, color=FUR_DARK, width=3.2)
        thigh = [11, 33.4, 12.6, 28.6, 18, 27, 23.6, 30, 24.4, 35.4, 21, 38.5, 14, 38.5]
        ink = Ink(p)
        ink.blob([10.2, 33, 12.6, 27.4 - breathe, 20, 25.4 - breathe, 28, 24.6 - breathe,
                  33.6, 22.6 - breathe, 38.6, 24.6, 39.6, 29.4]
                 + tufts(39.2, 30.6, 37, 35.4, 2, 1.2, side=-1)
                 + [33, 37.8, 24, 38.6, 14, 38.6, 11, 36.6], FUR)
        ink.blob(thigh, FUR)
        ink.draw()
        p.blob(12.6, 28, 20, 26.2 - breathe, 28, 25.4 - breathe, 33.4, 23.4 - breathe, 28, 27.4,
               20, 28.4, 14, 30.4, fill=FUR_SHADE, outline="")
        self.spots(p, [(16, 31, 1.6), (23, 30, 1.4), (28, 28, 1.1)])
        self.paw(p, 27.4, 38.6)
        p.blob(*thigh, fill=FUR, outline="")
        p.stroke(23.4, 30.6, 24.2, 34.4, 22.4, 37.4, fill=FUR_SHADE, width=0.7, smooth=True)
        self.limb(p, 33.6, 34.6, 40, 36.8, 46.2, 37.4, width=3.6)
        p.blob(35.4, 28, 38.8, 28.6, 38.6, 31.6, 36.8, 34.4, 34.2, 33.6, fill=CREAM, outline="")
        if asleep:
            self.collar(p, 31.6, 24.6, 35.6, 30.6)
            ears_down = dict(lk, eyes="closed", mouth="smile" if self.petting else "sleep")
            return self.draw_head(p, 36.4, 29.2, ears_down, now, flop=2.4)
        self.collar(p, 30.8, 25.4, 35.6, 31.2)
        return self.draw_head(p, 37.5, 24, lk, now)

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
