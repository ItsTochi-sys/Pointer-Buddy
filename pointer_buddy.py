"""
Pointer Buddy - step 3
A tiny puppy who trots along beside your mouse pointer - with an AI inside.
He can chat, look at your screen, run simple commands, and click and type
for you (he asks first). Windows only. Uses only Python's built-in libraries.

His brain can be:
  Qwen (or any model) running on this PC through Ollama or LM Studio - free, no key.
    To let him see the screen with a local brain, use a vision model (e.g. Qwen-VL).
  Claude - paste your Anthropic API key (starts with sk-ant-) into the chat box.
Type /qwen or /claude in the chat box to switch.

Controls:
  Ctrl+Shift+Space   open / close the chat box
  "Hey Buddy"        say it, then your command (or all in one go: "Hey Buddy, open YouTube")
  Ctrl+Shift+M       talk to him (say your command after the bark) - he answers out loud
  Ctrl+Shift+X       STOP whatever he's doing
  Ctrl+Shift+E       highlight text first: summarize, fix grammar, explain, translate...
  Ctrl+Shift+B       throw his ball (flick the mouse as you press it to throw harder)
  Wiggle the mouse next to him to pet him. Type or say "sit", "spin", "roll over"...
  Click his bed to send him to bed - he stays there until you click him.
  Ctrl+Shift+H       hide / show him
  Ctrl+Shift+Q       quit

He runs quietly in the background (no black window). Open him with the
"Pointer Buddy" shortcut on your desktop or in the Start menu. His icon sits by
the clock: left-click it to chat, right-click for settings, bed, ball and Quit.
"""

import base64
import ctypes
import json
import math
import os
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
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import zlib
from ctypes import wintypes
from datetime import datetime, timedelta

VERSION = "1.1.0"
UPDATE_REPO = "ItsTochi-sys/Pointer-Buddy"    # where new versions are published
FROZEN = getattr(sys, "frozen", False)       # True when installed as "Pointer Buddy.exe"
APP_DIR = os.path.dirname(sys.executable if FROZEN else os.path.abspath(__file__))
RES_DIR = getattr(sys, "_MEIPASS", APP_DIR)  # his icon and sounds
if FROZEN:   # installed: keep your settings, key, memory and list in your user folder
    DATA_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "PointerBuddy")
    os.makedirs(DATA_DIR, exist_ok=True)
else:        # running the .py file: keep everything next to it, like before
    DATA_DIR = APP_DIR

# ---------------- settings you can tweak ----------------
SCALE = 1.0           # 1.3 = bigger, 0.8 = even smaller
FOLLOW_SPEED = 0.22   # 0.05 = lazy and floaty, 1.0 = glued to the pointer
POPUP_EVERY = 60      # seconds between pop-up tips
BUBBLE_SECONDS = 5    # how long a tip bubble stays up
SLEEP_SECONDS = 30    # pointer still this long -> he goes to his bed for a nap
BED = True            # his floating bed (drag it anywhere). False = he naps by the pointer
BED_WHEN_IDLE = True  # go to bed by himself when you're idle. Either way, click the bed to
                      # send him to bed, and click him to wake him up.
BED_WALK_SPEED = 4    # how fast he strolls to bed (pixels per frame)
RUN_SPEED = 22        # top speed when he dashes back to the pointer

LOOK = "Golden"      # breed preset - change it in Settings > Looks
FUR = "#D9A066"
FUR_DARK = "#BE8447"
SPOT_COLOR = "#2E2E2E"  # worked out from the fur and ear colours     # legs on the far side
EAR = "#B06A30"
CREAM = "#F4E4C8"
LINE = "#6B4022"         # outline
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

# ---- Personality ----
OUTFIT = "auto"     # auto (changes with the seasons), none, santa, party, witch, sunglasses, flowers
BIRTHDAY = ""       # your birthday as "MM-DD" (e.g. "07-14") - party hat that day!
MOODS = True        # sleepy late at night, bouncy in the morning
IDLE_TRICKS = True  # little things he does by himself while you're not moving
PERCH = True        # sits on top of the window you're using when you're idle
PERCH_AFTER = 10    # seconds of no mouse movement before he climbs up
DANCE = True        # dances when music is playing
NEEDS = True        # gets hungry and lonely over time (fill his bowl, play with him)
WEATHER = True      # dresses for the weather where you are (uses the internet)
WEATHER_CITY = ""   # leave empty to find your location automatically, or e.g. "Vancouver"
TEMP_UNIT = "auto"  # auto, C or F
FRIEND = "cat"      # "cat" = a tabby cat friend wanders your taskbar, "none" = no friend
FOCUS_MINUTES = 25  # "focus" starts a timer this long (Pomodoro style)
BREAK_MINUTES = 5
LONG_BREAK_MINUTES = 15   # after every 4th focus session
BREAK_REMINDERS = True    # stretch and water reminders while you work
STRETCH_EVERY = 60        # minutes of non-stop computer time before a stretch reminder
WATER_EVERY = 90          # minutes between water reminders
PC_ALERTS = True          # warns about low battery and nearly-full drives
MORNING_HELLO = True      # a little briefing the first time you use your PC each day
UPDATE_CHECK = True       # check once a day for a new version of Buddy
EAR_STYLE = "fold"  # fold, floppy or pointy
SPOTS = False       # dalmatian-style spots
EYE_IRIS = "#6B3A1E"
SMOOTH_EDGES = True # smooth, soft edges (needs the Pillow library; takes effect on restart)

# ---- Brain ----
BRAIN = "local"     # "local" = AI on this PC (Qwen via Ollama / LM Studio), "claude" = Claude
OLLAMA_URL = "http://127.0.0.1:11434"      # Ollama's usual address
LMSTUDIO_URL = "http://127.0.0.1:1234/v1"  # LM Studio's usual address
LOCAL_CONTEXT = 8192    # how much Ollama lets him remember at once (its default is small)
LOCAL_MODEL = ""        # leave empty to pick a Qwen model automatically
LOCAL_VISION = "auto"   # "auto" = guess from the model name, or True / False
LOCAL_MAX_TOKENS = 1500

API_KEY_FILE = "api_key.txt"
MODEL = "claude-haiku-5-5"   # fast and cheap. "claude-sonnet-5-5" is smarter.
MAX_TOKENS = 800

# ---- Seeing and doing ----
SEND_SCREENSHOTS = True      # let him see the screen (when the brain supports images)
SCREENSHOT_WIDTH = 1280      # screenshots are shrunk to this width before sending
HIDE_FROM_SCREENSHOTS = True # keep Buddy and the chat box out of screenshots
# ---- Sound ----
SOUND = "voice"     # "voice" = speaks replies to Ctrl+Shift+M (typed chats stay silent
                    # except barks), "bark" = barks only, "off" = no sound at all
SOUNDS_FOLDER = "sounds"   # his sound effects (WAV files) live in this folder next to this file:
                           # woof, woof_woof, yelp, howl, pant, shake. Swap in your own!
VOICE_NAME = "Zira" # part of a Windows voice name; leave "" for the default voice
VOICE_RATE = 1      # -10 (slow) to 10 (fast)
WAKE_WORD = True    # listen for "Hey Buddy" (offline, on your PC). False = Ctrl+Shift+M only
WAKE_CONFIDENCE = 0.75  # higher = fewer false alarms, but you may need to speak clearly
VOICE_PITCH = "high"  # x-low, low, medium, high, x-high (some voices ignore this)

TRANSLATE_TO = "English"     # default language for the clipboard helper's Translate
INSTANT_COMMANDS = True      # "open notepad", "volume up", "remind me at 3pm to..." skip the AI
ASK_BEFORE_ACTING = True     # ask before complex actions (set False to never ask)
# Basic actions he just does, without asking. Everything else (clicking, typing,
# pressing keys, locking the PC) needs your OK. Move names in or out to taste.
SAFE_ACTIONS = {"open_app", "open_url", "search_web", "open_folder",
                "set_timer", "volume", "wait", "look", "scroll", "trick", "fetch",
                "set_reminder", "remember", "forget", "media"}
MAX_STEPS = 15               # most look-and-act rounds in one task
REMEMBER_MESSAGES = 20       # how much of the conversation he remembers
BUBBLE_MAX_CHARS = 220       # longer replies are cut short in the bubble

APPS = {   # names he can open directly; anything else goes through Start search
    "notepad": "notepad.exe", "calculator": "calc.exe", "calc": "calc.exe",
    "paint": "mspaint.exe", "file explorer": "explorer.exe", "explorer": "explorer.exe",
    "files": "explorer.exe", "task manager": "taskmgr.exe", "settings": "ms-settings:",
    "command prompt": "cmd.exe", "cmd": "cmd.exe", "powershell": "powershell.exe",
    "snipping tool": "snippingtool.exe", "control panel": "control.exe",
}

TIPS = [
    "Wiggle your mouse next to me for pets!",
    "Ctrl+Shift+B throws my ball. Let's play!",
    "Say \"focus\" and I'll keep you company for 25 minutes of work.",
    "Try: note: buy milk - then ask \"what's on my list?\"",
    "Highlight any text and press Ctrl+Shift+E - I can summarize, fix or translate it!",
    "I know tricks! Type sit, spin, roll over, or play dead.",
    "Ctrl+Shift+Space opens a chat with me.",
    "I can open apps, sites and folders - just ask!",
    "Ctrl+Shift+X stops me if I'm doing something.",
    "Press Ctrl+Shift+M and tell me what to do!",
    "Win+Shift+S: screenshot part of the screen.",
    "Win+V: clipboard history.",
    "Ctrl+Shift+T: reopen a closed browser tab.",
    "Ctrl+Shift+H hides me.",
]

SYSTEM_PROMPT = """You are Buddy, a small, friendly tan puppy with a blue collar who lives next to the mouse pointer on the user's Windows PC. {who}You can chat, and you can operate the PC with actions.

{context}

ALWAYS reply with ONLY one JSON object and nothing else:
{{"say": "short message for your speech bubble", "actions": [], "done": true}}

"say": one to three short sentences, plain text. Warm and helpful with a light puppy touch; being useful comes first.
"actions": things to do now, in order. Use an empty list when you're just talking or answering a question.
"done": true if the task is finished after these actions; false if you need to see the result and continue.

Actions:
{{"type": "open_app", "name": "notepad"}}  - open any installed app by name
{{"type": "open_url", "url": "https://..."}}
{{"type": "search_web", "query": "..."}}
{{"type": "open_folder", "folder": "downloads"}}  - downloads, documents, desktop, pictures, music, videos, or a full path
{{"type": "set_timer", "minutes": 10, "label": "tea"}}
{{"type": "volume", "change": "up"}}  - up, down or mute
{{"type": "lock_pc"}}
{{"type": "press_keys", "keys": "ctrl+s"}}  - one key combo, e.g. enter, alt+tab, ctrl+shift+t
{{"type": "type_text", "text": "..."}}  - types into whatever has focus
{{"type": "wait", "seconds": 2}}
{{"type": "trick", "name": "sit"}}  - you're a puppy! sit, spin, roll, beg, play_dead, speak, paw, jump, lie_down, happy
{{"type": "fetch"}}  - throw your ball and play fetch
{{"type": "media", "key": "playpause"}}  - music control: playpause, nexttrack, prevtrack
{{"type": "set_reminder", "when": "2026-12-31 15:00", "text": "call mom"}}  - "when" is local date and 24-hour time; or use "minutes": 20 instead of "when"
{{"type": "remember", "fact": "Their name is Sam"}}  - save something worth knowing about the user for next time (name, likes, important details). Do this by yourself when they tell you something like that.
{{"type": "forget", "fact": "..."}}  - forget something they ask you to forget
{vision}
The user approves clicking, typing and key presses before they run. Never delete files, send messages or emails, post online, buy anything or change security settings unless the user clearly asked for exactly that, and don't do more than asked. If something is unclear, ask instead of guessing."""

VISION_ON = """{"type": "click", "x": 100, "y": 200}  - add "button": "right" or "double": true if needed
{"type": "scroll", "x": 100, "y": 200, "amount": -3}  - negative scrolls down
{"type": "look"}  - get a fresh screenshot before deciding. Add "screen": 2 to look at another monitor

You can see the screen: messages from the user come with a screenshot, and click coordinates are pixels in that screenshot. The little puppy near the mouse pointer is you. To type into a box, click it first. When working step by step, do one or two actions, set "done": false, and check the next screenshot."""

VISION_OFF = """
You can't see the screen, so don't try to click; use the other actions, and ask the user what they see if you need to."""
# ---------------------------------------------------------

PREF_NAMES = ("OUTFIT", "BIRTHDAY", "SCALE", "FOLLOW_SPEED", "SLEEP_SECONDS", "BED",
              "BED_WHEN_IDLE", "IDLE_TRICKS", "MOODS", "BRAIN", "MODEL", "SEND_SCREENSHOTS",
              "ASK_BEFORE_ACTING", "SOUND", "VOICE_NAME", "VOICE_RATE", "VOICE_PITCH",
              "POPUP_EVERY", "INSTANT_COMMANDS", "TRANSLATE_TO", "WAKE_WORD",
              "WAKE_CONFIDENCE", "PERCH", "PERCH_AFTER", "DANCE", "NEEDS", "WEATHER",
              "WEATHER_CITY", "TEMP_UNIT", "FRIEND", "EAR_STYLE", "SPOTS", "EYE_IRIS", "FUR",
              "EAR", "CREAM", "COLLAR", "LOOK", "FOCUS_MINUTES", "BREAK_MINUTES",
              "LONG_BREAK_MINUTES", "BREAK_REMINDERS", "STRETCH_EVERY", "WATER_EVERY",
              "PC_ALERTS", "MORNING_HELLO", "UPDATE_CHECK", "SMOOTH_EDGES")


def _apply_saved_prefs():
    """Settings chosen in the settings window override the defaults above."""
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
            if isinstance(default, (int, float)) and isinstance(value, (int, float)):
                g[name] = type(default)(value) if not isinstance(default, int) else value
            elif type(value) is type(default):
                g[name] = value


_apply_saved_prefs()

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass
try:
    DPI = user32.GetDpiForSystem() / 96
except Exception:
    DPI = 1.0
S = SCALE * DPI

DOG_W, DOG_H = 52 * S, 40 * S   # the puppy's drawing box
MARGIN = 4 * S
GAP = 6 * S            # space between puppy and bubble
OFFSET_X = 16 * S      # keeps him clear of the cursor arrow
OFFSET_Y = 6 * S
W, H = int(300 * S), int(150 * S)
BED_UNITS_W = 86
TOP_PAD = 24 * S       # room above him for hats, ears and jumps
BALL_R = 6 * S
BALL_PX = int(BALL_R * 2 + 4)
BED_W, BED_H = int(BED_UNITS_W * S), int(34 * S)
BOWL_W = int(30 * S)
BED_WIN_W = BED_W + BOWL_W   # the bed window also holds his food bowl
KEY = "#ff00fe"        # this colour becomes see-through

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
VK_SHIFT, VK_CONTROL, VK_SPACE = 0x10, 0x11, 0x20
VK_H, VK_Q, VK_X, VK_M, VK_B, VK_E = 0x48, 0x51, 0x58, 0x4D, 0x42, 0x45



def key_down(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def virtual_screen():
    return (user32.GetSystemMetrics(76), user32.GetSystemMetrics(77),
            user32.GetSystemMetrics(78), user32.GetSystemMetrics(79))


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


def rounded_rect(c, x1, y1, x2, y2, r, **kw):
    r = max(1, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = [x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1,
           x2, y1 + r, x2, y1 + r, x2, y2 - r, x2, y2 - r, x2, y2,
           x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2, x1, y2,
           x1, y2 - r, x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


# =====================================================================
#  Screenshots (Windows GDI + a tiny PNG encoder, no extra libraries)
# =====================================================================

class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


_vp = ctypes.c_void_p
user32.GetDC.restype = _vp
user32.GetDC.argtypes = [_vp]
user32.ReleaseDC.argtypes = [_vp, _vp]
gdi32.CreateCompatibleDC.restype = _vp
gdi32.CreateCompatibleDC.argtypes = [_vp]
gdi32.CreateCompatibleBitmap.restype = _vp
gdi32.CreateCompatibleBitmap.argtypes = [_vp, ctypes.c_int, ctypes.c_int]
gdi32.SelectObject.restype = _vp
gdi32.SelectObject.argtypes = [_vp, _vp]
gdi32.SetStretchBltMode.argtypes = [_vp, ctypes.c_int]
gdi32.SetBrushOrgEx.argtypes = [_vp, ctypes.c_int, ctypes.c_int, _vp]
gdi32.StretchBlt.argtypes = [_vp, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                             _vp, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                             wintypes.DWORD]
gdi32.GetDIBits.argtypes = [_vp, _vp, wintypes.UINT, wintypes.UINT, _vp, _vp, wintypes.UINT]
gdi32.DeleteObject.argtypes = [_vp]
gdi32.DeleteDC.argtypes = [_vp]


def encode_png(bgra, w, h):
    """Turn raw top-down BGRA pixels into PNG bytes."""
    rgb = bytearray(w * h * 3)
    rgb[0::3] = bgra[2::4]
    rgb[1::3] = bgra[1::4]
    rgb[2::3] = bgra[0::4]
    stride = w * 3
    raw = b"".join(b"\x00" + rgb[i * stride:(i + 1) * stride] for i in range(h))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + chunk(b"IEND", b""))


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
user32.MonitorFromPoint.restype = ctypes.c_void_p
user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MONITORINFO)]
MONITORENUMPROC = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)(
    wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(wintypes.RECT),
    wintypes.LPARAM)


def _rect(r):
    return r.left, r.top, r.right, r.bottom


def monitor_at(x, y):
    """(screen rect, work-area rect) of the monitor at a point, or the nearest one."""
    info = MONITORINFO()
    info.cbSize = ctypes.sizeof(MONITORINFO)
    hmon = user32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)
    if hmon and user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
        return _rect(info.rcMonitor), _rect(info.rcWork)
    full = (0, 0, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1))
    return full, full


def all_monitors():
    """Every screen as (left, top, right, bottom), numbered left to right."""
    found = []

    def callback(hmon, hdc, rect, data):
        found.append(_rect(rect.contents))
        return True
    try:
        user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(callback), 0)
    except Exception:
        pass
    if not found:
        found = [(0, 0, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1))]
    return sorted(found, key=lambda r: (r[0], r[1]))


def take_screenshot(rect=None):
    """Capture one screen (default: the one the mouse is on), shrunk to SCREENSHOT_WIDTH.
    Returns (png_bytes, image_w, image_h, screen_w, screen_h, screen_left, screen_top)."""
    if rect is None:
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        rect = monitor_at(pt.x, pt.y)[0]
    ox, oy = rect[0], rect[1]
    sw, sh = max(1, rect[2] - rect[0]), max(1, rect[3] - rect[1])
    scale = min(1.0, SCREENSHOT_WIDTH / sw)
    w, h = max(1, int(sw * scale)), max(1, int(sh * scale))
    screen = user32.GetDC(None)
    mem = gdi32.CreateCompatibleDC(screen)
    bmp = gdi32.CreateCompatibleBitmap(screen, w, h)
    old = gdi32.SelectObject(mem, bmp)
    try:
        gdi32.SetStretchBltMode(mem, 4)   # HALFTONE = smooth shrinking
        gdi32.SetBrushOrgEx(mem, 0, 0, None)
        gdi32.StretchBlt(mem, 0, 0, w, h, screen, ox, oy, sw, sh, 0x00CC0020 | 0x40000000)
        info = BITMAPINFOHEADER(40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        buf = ctypes.create_string_buffer(w * h * 4)
        gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(info), 0)
        pixels = buf.raw
    finally:
        gdi32.SelectObject(mem, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(None, screen)
    return encode_png(pixels, w, h), w, h, sw, sh, ox, oy


def hide_from_capture(hwnd):
    """Keep a window out of screenshots (Windows 10 2004 and newer)."""
    try:
        user32.SetWindowDisplayAffinity(hwnd, 0x11)
    except Exception:
        pass


# =====================================================================
#  Mouse and keyboard
# =====================================================================

class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]

KEYUP, UNICODE, EXTENDED = 0x0002, 0x0004, 0x0001
VK_NAMES = {
    "ctrl": 0x11, "control": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B, "windows": 0x5B,
    "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B,
    "backspace": 0x08, "delete": 0x2E, "del": 0x2E, "space": 0x20, "insert": 0x2D,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22, "printscreen": 0x2C, "capslock": 0x14,
    "volumeup": 0xAF, "volumedown": 0xAE, "volumemute": 0xAD,
}
VK_NAMES.update({f"f{i}": 0x6F + i for i in range(1, 13)})
VK_NAMES.update({"playpause": 0xB3, "nexttrack": 0xB0, "prevtrack": 0xB1, "stopmedia": 0xB2})
EXTENDED_VKS = {0x2E, 0x2D, 0x26, 0x28, 0x25, 0x27, 0x24, 0x23, 0x21, 0x22, 0x5B, 0x2C,
                0xB0, 0xB1, 0xB2, 0xB3}


def _send(*inputs):
    arr = (INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))


def _key(vk, up=False):
    flags = (KEYUP if up else 0) | (EXTENDED if vk in EXTENDED_VKS else 0)
    return INPUT(1, _INPUTUNION(ki=KEYBDINPUT(vk, 0, flags, 0, 0)))


def vk_for(name):
    name = name.strip().lower()
    if name in VK_NAMES:
        return VK_NAMES[name]
    if len(name) == 1 and name.isalnum():
        return ord(name.upper())
    raise ValueError(f"unknown key '{name}'")


def press_keys(combo):
    vks = [vk_for(k) for k in combo.replace(" ", "").split("+") if k]
    for vk in vks:
        _send(_key(vk))
        time.sleep(0.02)
    for vk in reversed(vks):
        _send(_key(vk, up=True))
        time.sleep(0.02)


def type_text(text):
    for ch in text:
        if ch == "\n":
            press_keys("enter")
            continue
        units = ch.encode("utf-16-le")
        for i in range(0, len(units), 2):
            code = int.from_bytes(units[i:i + 2], "little")
            _send(INPUT(1, _INPUTUNION(ki=KEYBDINPUT(0, code, UNICODE, 0, 0))),
                  INPUT(1, _INPUTUNION(ki=KEYBDINPUT(0, code, UNICODE | KEYUP, 0, 0))))
        time.sleep(0.008)


def mouse_click(x, y, button="left", double=False):
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.25)   # give Buddy a moment to trot over
    down, up = (0x0008, 0x0010) if button == "right" else (0x0002, 0x0004)
    for _ in range(2 if double else 1):
        _send(INPUT(0, _INPUTUNION(mi=MOUSEINPUT(0, 0, 0, down, 0, 0))))
        _send(INPUT(0, _INPUTUNION(mi=MOUSEINPUT(0, 0, 0, up, 0, 0))))
        time.sleep(0.08)


def mouse_scroll(x, y, amount):
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.1)
    data = (int(amount) * 120) & 0xFFFFFFFF
    _send(INPUT(0, _INPUTUNION(mi=MOUSEINPUT(0, 0, data, 0x0800, 0, 0))))


def folder_path(name):
    known = {"downloads": "Downloads", "documents": "Documents", "desktop": "Desktop",
             "pictures": "Pictures", "music": "Music", "videos": "Videos"}
    key = name.strip().lower()
    if key in known:
        for root in (os.environ.get("USERPROFILE", ""), os.environ.get("OneDrive", "")):
            path = os.path.join(root, known[key])
            if root and os.path.isdir(path):
                return path
    path = os.path.expandvars(os.path.expanduser(name.strip().strip('"')))
    if os.path.isdir(path):
        return path
    raise ValueError(f"couldn't find the folder '{name}'")


def describe(a):
    """A plain-English line for an action, shown before he does it."""
    try:
        return _describe(a)
    except Exception:
        return f"{a.get('type')}: {json.dumps(a)[:80]}"


def _describe(a):
    t = a.get("type")
    if t == "open_app":
        return f"Open {a.get('name', '?')}"
    if t == "open_url":
        return f"Open the website {a.get('url', '?')}"
    if t == "search_web":
        return f"Search the web for \"{a.get('query', '')}\""
    if t == "open_folder":
        return f"Open the {a.get('folder', '?')} folder"
    if t == "set_timer":
        return f"Set a {a.get('minutes', '?')}-minute timer"
    if t == "volume":
        return f"Volume {a.get('change', 'up')}"
    if t == "lock_pc":
        return "Lock the PC"
    if t == "press_keys":
        return f"Press {a.get('keys', '?')}"
    if t == "type_text":
        return f"Type \"{shorten(str(a.get('text', '')), 60)}\""
    if t == "wait":
        return f"Wait {a.get('seconds', 1)} seconds"
    if t == "click":
        kind = "Double-click" if a.get("double") else (
            "Right-click" if a.get("button") == "right" else "Click")
        return f"{kind} at ({a.get('x')}, {a.get('y')})"
    if t == "scroll":
        return f"Scroll {'down' if float(a.get('amount', -3)) < 0 else 'up'}"
    if t == "look":
        return "Look at the screen"
    if t == "trick":
        return f"Do a trick: {a.get('name', '?')}"
    if t == "set_reminder":
        when = a.get("when") or f"in {a.get('minutes', '?')} minutes"
        return f"Remind you to {a.get('text', '?')} ({when})"
    if t == "remember":
        return f"Remember: {a.get('fact', '')}"
    if t == "forget":
        return f"Forget: {a.get('fact', '')}"
    if t == "fetch":
        return "Play fetch"
    if t == "media":
        return {"nexttrack": "Next song", "prevtrack": "Previous song"}.get(
            a.get("key"), "Play / pause music")
    return f"Unknown action: {t}"


# =====================================================================
#  Voice, bark and listening (Windows' built-in speech, no downloads)
# =====================================================================

CREATE_NO_WINDOW = 0x08000000

SPEAK_SCRIPT = r"""
[Console]::InputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.Rate = __RATE__
$want = '__VOICE__'
if ($want) {
  foreach ($v in $s.GetInstalledVoices()) {
    if ($v.VoiceInfo.Name -like "*$want*") { $s.SelectVoice($v.VoiceInfo.Name); break }
  }
}
while (($line = [Console]::In.ReadLine()) -ne $null) {
  $s.SpeakAsyncCancelAll()
  if ($line -eq '__STOP__') { continue }
  try { $s.SpeakSsmlAsync($line) | Out-Null }
  catch {
    $plain = $line -replace '<[^>]+>', ''
    $s.SpeakAsync([System.Net.WebUtility]::HtmlDecode($plain)) | Out-Null
  }
}
"""

LISTEN_SCRIPT = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
try {
  $r = New-Object System.Speech.Recognition.SpeechRecognitionEngine
  $r.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
  $r.SetInputToDefaultAudioDevice()
  $r.InitialSilenceTimeout = [TimeSpan]::FromSeconds(6)
  $r.EndSilenceTimeout = [TimeSpan]::FromSeconds(0.9)
  [Console]::Out.WriteLine("READY")
} catch {
  [Console]::Out.WriteLine("ERROR:" + $_.Exception.Message)
  exit
}
[Console]::Out.Flush()
while (($line = [Console]::In.ReadLine()) -ne $null) {
  try {
    $res = $r.Recognize()
    if ($res -ne $null -and $res.Text) { [Console]::Out.WriteLine("TEXT:" + $res.Text) }
    else { [Console]::Out.WriteLine("NONE") }
  } catch { [Console]::Out.WriteLine("ERROR:" + $_.Exception.Message) }
  [Console]::Out.Flush()
}
"""


def start_powershell(script):
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    return subprocess.Popen(
        ["powershell", "-NoProfile", "-NoLogo", "-NonInteractive",
         "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        creationflags=CREATE_NO_WINDOW)


class Speaker:
    """Keeps one hidden PowerShell running that reads lines aloud."""

    def __init__(self):
        self.proc = None

    def _ensure(self):
        if self.proc is None or self.proc.poll() is not None:
            script = (SPEAK_SCRIPT.replace("__RATE__", str(int(VOICE_RATE)))
                      .replace("__VOICE__", VOICE_NAME.replace("'", "")))
            self.proc = start_powershell(script)

    def _write(self, line):
        try:
            self._ensure()
            self.proc.stdin.write((line + "\n").encode("utf-8"))
            self.proc.stdin.flush()
        except Exception:
            self.proc = None

    def speak(self, text):
        text = " ".join(text.split())
        if not text:
            return
        safe = (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                .replace('"', "&quot;"))
        self._write('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
                    f'xml:lang="en-US"><prosody pitch="{VOICE_PITCH}">{safe}</prosody></speak>')

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            self._write("__STOP__")

    def close(self):
        if self.proc is not None:
            try:
                self.proc.kill()
            except Exception:
                pass


class Listener:
    """Hidden PowerShell that turns one spoken sentence into text."""

    def __init__(self, out_queue):
        self.out = out_queue
        self.proc = None
        self.ready = False
        self.pending = False

    def listen(self):
        if self.proc is None or self.proc.poll() is not None:
            self.ready = False
            self.proc = start_powershell(LISTEN_SCRIPT)
            threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()
        self.pending = True
        if self.ready:
            self._go()

    def _go(self):
        self.pending = False
        try:
            self.proc.stdin.write(b"GO\n")
            self.proc.stdin.flush()
        except Exception:
            self.out.put(("heard_error", "My ears stopped working. Try again."))
            self.proc = None

    def _read(self, proc):
        reported = False
        for raw in proc.stdout:
            line = raw.decode("utf-8", "replace").strip()
            if line == "READY":
                self.ready = True
                if self.pending:
                    self._go()
            elif line.startswith("TEXT:"):
                self.out.put(("heard", line[5:].strip()))
            elif line == "NONE":
                self.out.put(("heard", ""))
            elif line.startswith("ERROR:"):
                reported = True
                self.pending = False
                self.out.put(("heard_error", line[6:].strip()))
        if not reported and (self.pending or not self.ready):
            self.out.put(("heard_error", "I couldn't use the microphone."))

    def close(self):
        if self.proc is not None:
            try:
                self.proc.kill()
            except Exception:
                pass


def list_voices():
    """Names of the Windows voices Buddy can use."""
    script = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8\n"
              "Add-Type -AssemblyName System.Speech\n"
              "(New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() | "
              "ForEach-Object { if ($_.Enabled) { $_.VoiceInfo.Name } }\n")
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                              "Bypass", "-EncodedCommand", encoded], capture_output=True,
                             timeout=20, creationflags=CREATE_NO_WINDOW,
                             stdin=subprocess.DEVNULL).stdout
        return [line.strip() for line in out.decode("utf-8", "replace").splitlines()
                if line.strip()]
    except Exception:
        return []


def load_sounds():
    """Find his sound effects. Missing barks are replaced with home-made ones."""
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


WAKE_SCRIPT = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
try {
  $r = New-Object System.Speech.Recognition.SpeechRecognitionEngine
  $names = New-Object System.Speech.Recognition.Choices
  $names.Add([string[]]@("hey buddy", "okay buddy", "hi buddy", "yo buddy"))
  $only = New-Object System.Speech.Recognition.GrammarBuilder
  $only.Append($names)
  $g1 = New-Object System.Speech.Recognition.Grammar($only)
  $g1.Name = "wake"
  $withCmd = New-Object System.Speech.Recognition.GrammarBuilder
  $withCmd.Append($names)
  $withCmd.AppendDictation()
  $g2 = New-Object System.Speech.Recognition.Grammar($withCmd)
  $g2.Name = "wakecmd"
  $other = New-Object System.Speech.Recognition.DictationGrammar
  $other.Name = "other"
  $r.LoadGrammar($g1); $r.LoadGrammar($g2); $r.LoadGrammar($other)
  $r.SetInputToDefaultAudioDevice()
  $r.InitialSilenceTimeout = [TimeSpan]::FromSeconds(30)
  $r.EndSilenceTimeout = [TimeSpan]::FromSeconds(0.8)
  [Console]::Out.WriteLine("READY"); [Console]::Out.Flush()
} catch {
  [Console]::Out.WriteLine("ERROR:" + $_.Exception.Message); [Console]::Out.Flush(); exit
}
while ($true) {
  try {
    $res = $r.Recognize()
    if ($res -ne $null -and ($res.Grammar.Name -eq "wake" -or $res.Grammar.Name -eq "wakecmd") -and $res.Confidence -ge __MIN__) {
      $words = $res.Text -split " ", 3
      $rest = ""
      if ($words.Length -ge 3) { $rest = $words[2] }
      [Console]::Out.WriteLine("WAKE:" + $rest); [Console]::Out.Flush()
    }
  } catch { Start-Sleep -Seconds 2 }
}
"""


class WakeWord:
    """Listens quietly (on your PC, offline) for 'Hey Buddy'."""

    def __init__(self, out_queue):
        self.out = out_queue
        self.proc = None
        self.failures = 0

    def start(self):
        if self.proc is not None and self.proc.poll() is None:
            return
        script = WAKE_SCRIPT.replace("__MIN__", f"{WAKE_CONFIDENCE:.2f}")
        try:
            self.proc = start_powershell(script)
        except Exception as e:
            self.out.put(("wake_error", str(e)))
            return
        threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()

    def _read(self, proc):
        for raw in proc.stdout:
            line = raw.decode("utf-8", "replace").strip()
            if line.startswith("WAKE:"):
                self.out.put(("wake", line[5:].strip()))
            elif line.startswith("ERROR:"):
                self.out.put(("wake_error", line[6:].strip()))
            elif line == "READY":
                self.failures = 0

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def stop(self):
        if self.proc is not None:
            try:
                self.proc.kill()
            except Exception:
                pass
            self.proc = None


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


def speakable(text):
    """Text for the voice: no woofs (he barks those instead) and no symbols."""
    text = WOOF_WORDS.sub("", text)
    text = text.replace("... (more in chat)", "")
    text = re.sub(r"[*_`#>|]", "", text)
    return " ".join(text.split())


# =====================================================================
#  The dog bed
# =====================================================================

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


def work_area():
    """The main screen minus the taskbar: (left, top, right, bottom)."""
    rect = wintypes.RECT()
    if user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rect), 0):
        return rect.left, rect.top, rect.right, rect.bottom
    return 0, 0, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


# =====================================================================
#  Personality: tricks, idle moves, moods, outfits
# =====================================================================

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
    "backflip": "backflip", "do a backflip": "backflip", "flip": "backflip",
    "moonwalk": "moonwalk", "do the moonwalk": "moonwalk",
    "wave": "wave", "wave hello": "wave", "say hi": "wave", "say hello": "wave",
    "dance": "dance", "dance for me": "dance", "lets dance": "dance",
    "treat": "treat", "have a treat": "treat", "heres a treat": "treat", "give treat": "treat",
    "want a treat": "treat", "cookie": "treat",
    "feed": "feed", "dinner": "feed", "dinner time": "feed", "breakfast": "feed",
    "fill your bowl": "feed", "food": "feed", "are you hungry": "stats",
    "how are you": "stats", "how are you feeling": "stats", "stats": "stats", "status": "stats",
}
AI_TRICKS = {"play_dead": "dead", "lie_down": "lie", "happy": "wag", "roll_over": "roll",
             "shake": "paw", "high_five": "paw", "dance": "spin"}
TRICK_TIME = {"sit": 3.0, "spin": 1.3, "roll": 2.2, "beg": 2.6, "dead": 3.2, "speak": 1.4,
              "paw": 2.6, "jump": 1.2, "lie": 3.5, "wag": 2.0, "bow": 1.9, "yawn": 1.6,
              "scratch": 1.8, "chase": 1.8, "sniff": 1.6, "backflip": 1.5, "moonwalk": 2.6,
              "wave": 2.4, "dance": 4.5, "eat": 2.2}
TRICK_LINES = {"sit": "*sits nicely*", "spin": "Wheee!", "roll": "Rolling over!",
               "beg": "Pretty please?", "dead": "Bang... *flop*", "speak": "Woof! Woof!",
               "paw": "Here's my paw!", "jump": "Boing!", "lie": "*lies down*",
               "wag": "Aww, I love you too!", "backflip": "Hup!", "moonwalk": "Smooth moves!",
               "wave": "Hi there!", "dance": "Dance time!"}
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

# =====================================================================
#  Living on Windows: no console, one copy at a time, shortcuts, tray icon
# =====================================================================

HERE = APP_DIR
ICON_FILE = os.path.join(RES_DIR, "buddy.ico")
LOG_FILE = os.path.join(DATA_DIR, "buddy_log.txt")
SHOW_FLAG = os.path.join(tempfile.gettempdir(), "pointer_buddy_show.flag")
SHORTCUT_NAME = "Pointer Buddy.lnk"
kernel32 = ctypes.windll.kernel32
shell32 = ctypes.windll.shell32


def pythonw_exe():
    """pythonw.exe runs Python with no console window."""
    exe = sys.executable
    if os.path.basename(exe).lower() == "python.exe":
        candidate = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.isfile(candidate):
            return candidate
    return exe


def relaunch_without_console():
    """If started with a console (double-clicking the .py), restart quietly in the
    background and let the console close. Returns True if a new copy was started."""
    if FROZEN or "--here" in sys.argv or os.path.basename(sys.executable).lower() != "python.exe":
        return False
    exe = pythonw_exe()
    if exe == sys.executable:
        return False
    try:
        subprocess.Popen([exe, os.path.abspath(__file__), "--here"], cwd=HERE,
                         creationflags=0x00000008 | 0x00000200,   # detached, own group
                         close_fds=True)
        return True
    except OSError:
        return False


_mutex = None


def first_copy(announce=True):
    """True if no other Buddy is running. Otherwise asks the running one to show itself."""
    global _mutex
    _mutex = kernel32.CreateMutexW(None, False, "Local\\PointerBuddySingleInstance")
    if kernel32.GetLastError() == 183:   # ERROR_ALREADY_EXISTS
        if not announce:
            kernel32.CloseHandle(_mutex)
            return False
        try:
            with open(SHOW_FLAG, "w") as f:
                f.write("show")
        except OSError:
            pass
        return False
    return True


def special_folder(csidl):
    buf = ctypes.create_unicode_buffer(260)
    shell32.SHGetFolderPathW(None, csidl, None, 0, buf)
    return buf.value


def shortcut_paths():
    return {"desktop": os.path.join(special_folder(0x10), SHORTCUT_NAME),
            "start_menu": os.path.join(special_folder(0x02), SHORTCUT_NAME),
            "startup": os.path.join(special_folder(0x07), SHORTCUT_NAME)}


def make_shortcut(lnk):
    """Create a Windows shortcut that starts Buddy quietly. Returns True on success."""
    def q(v):
        return v.replace("'", "''")
    if FROZEN:   # installed app: point straight at Pointer Buddy.exe
        target, args = sys.executable, ""
        icon = sys.executable
    else:
        target, args = pythonw_exe(), f'"{os.path.abspath(__file__)}" --here'
        icon = ICON_FILE if os.path.isfile(ICON_FILE) else pythonw_exe()
    script = (
        "$sh = New-Object -ComObject WScript.Shell\n"
        f"$l = $sh.CreateShortcut('{q(lnk)}')\n"
        f"$l.TargetPath = '{q(target)}'\n"
        f"$l.Arguments = '{q(args)}'\n"
        f"$l.WorkingDirectory = '{q(HERE)}'\n"
        f"$l.IconLocation = '{q(icon)}'\n"
        "$l.Description = 'Pointer Buddy - your desktop puppy'\n"
        "$l.Save()\n")
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                        "Bypass", "-EncodedCommand", encoded], timeout=30,
                       creationflags=CREATE_NO_WINDOW, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        return False
    return os.path.isfile(lnk)


def starts_with_windows():
    return os.path.isfile(shortcut_paths()["startup"])


def set_start_with_windows(on):
    path = shortcut_paths()["startup"]
    if on:
        return make_shortcut(path)
    try:
        os.remove(path)
    except OSError:
        pass
    return True


# ---- tray icon (the little puppy by the clock) ----

WNDPROC = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)(
    ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HANDLE), ("hIcon", wintypes.HANDLE),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HANDLE),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT),
                ("hIcon", wintypes.HANDLE), ("szTip", wintypes.WCHAR * 128),
                ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                ("szInfo", wintypes.WCHAR * 256), ("uVersion", wintypes.UINT),
                ("szInfoTitle", wintypes.WCHAR * 64), ("dwInfoFlags", wintypes.DWORD),
                ("guidItem", GUID), ("hBalloonIcon", wintypes.HANDLE)]


WM_TRAY = 0x8001
user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = ctypes.c_ssize_t
user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                   wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, wintypes.HWND, wintypes.HANDLE,
                                   wintypes.HANDLE, ctypes.c_void_p]
user32.CreateWindowExW.restype = wintypes.HWND
user32.LoadImageW.argtypes = [wintypes.HANDLE, wintypes.LPCWSTR, wintypes.UINT,
                              ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.LoadImageW.restype = wintypes.HANDLE
user32.LoadIconW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
user32.LoadIconW.restype = wintypes.HANDLE
user32.CreatePopupMenu.restype = ctypes.c_void_p
user32.AppendMenuW.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
user32.TrackPopupMenu.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, wintypes.HWND, ctypes.c_void_p]
user32.DestroyMenu.argtypes = [ctypes.c_void_p]
kernel32.GetModuleHandleW.restype = wintypes.HANDLE
shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]


class MSG(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("message", wintypes.UINT), ("wParam", wintypes.WPARAM),
                ("lParam", wintypes.LPARAM), ("time", wintypes.DWORD), ("pt", wintypes.POINT),
                ("lPrivate", wintypes.DWORD)]


user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = ctypes.c_int
user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DestroyWindow.argtypes = [wintypes.HWND]


class Tray:
    """A puppy icon next to the clock. Left-click: chat. Right-click: menu.

    It runs in its own thread with its own Windows message loop, completely apart
    from Buddy's windows: clicking it only drops a note in a queue that Buddy
    reads on his next frame. (Calling the window toolkit from inside the tray's
    menu used to make Buddy crash.)"""

    def __init__(self, get_items, on_command):
        self.get_items, self.on_command = get_items, on_command
        self.hwnd = None
        self.icon = None
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        self.ready.wait(3)

    def _run(self):
        try:
            self._proc = WNDPROC(self._wndproc)   # keep a reference so it isn't freed
            hinst = kernel32.GetModuleHandleW(None)
            wc = WNDCLASSW()
            wc.lpfnWndProc = self._proc
            wc.hInstance = hinst
            wc.lpszClassName = "PointerBuddyTray"
            user32.RegisterClassW(ctypes.byref(wc))
            self.hwnd = user32.CreateWindowExW(0, "PointerBuddyTray", "Pointer Buddy", 0,
                                               0, 0, 0, 0, None, None, hinst, None)
            self.taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
            if os.path.isfile(ICON_FILE):
                self.icon = user32.LoadImageW(None, ICON_FILE, 1, 0, 0, 0x10 | 0x40)
            if not self.icon:
                self.icon = user32.LoadIconW(None, 32512)
            self.add()
        except Exception as e:
            log_error(f"Tray icon: {e}")
            return
        finally:
            self.ready.set()
        msg = MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _data(self):
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = 0x1 | 0x2 | 0x4           # message, icon, tooltip
        nid.uCallbackMessage = WM_TRAY
        nid.hIcon = self.icon
        nid.szTip = "Pointer Buddy"
        return nid

    def add(self):
        shell32.Shell_NotifyIconW(0, ctypes.byref(self._data()))

    def remove(self):
        """Take the icon away and end the tray's thread."""
        if self.hwnd:
            user32.PostMessageW(self.hwnd, 0x0010, 0, 0)   # WM_CLOSE
            self.thread.join(1.5)

    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_TRAY:
                event = lparam & 0xFFFF
                if event == 0x0202:                 # left click: open the chat
                    self.on_command(2)
                elif event in (0x0205, 0x007B):     # right click / context menu
                    self.show_menu()
                return 0
            if msg == self.taskbar_created:         # Explorer restarted: put the icon back
                self.add()
                return 0
            if msg == 0x0010:                       # WM_CLOSE
                shell32.Shell_NotifyIconW(2, ctypes.byref(self._data()))
                user32.DestroyWindow(hwnd)
                return 0
            if msg == 0x0002:                       # WM_DESTROY
                user32.PostQuitMessage(0)
                return 0
        except Exception as e:
            log_error(f"Tray: {e}")
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def show_menu(self):
        try:
            items = self.get_items()
        except Exception as e:
            log_error(f"Tray menu: {e}")
            return
        menu = user32.CreatePopupMenu()
        for item in items:
            if item is None:
                user32.AppendMenuW(menu, 0x800, 0, None)          # separator
            else:
                cmd, label, checked = item
                user32.AppendMenuW(menu, 0x8 if checked else 0, cmd, label)
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(self.hwnd)
        cmd = user32.TrackPopupMenu(menu, 0x0100 | 0x0020, pt.x, pt.y, 0, self.hwnd, None)
        user32.PostMessageW(self.hwnd, 0, 0, 0)
        user32.DestroyMenu(menu)
        if cmd:
            self.on_command(cmd)


def log_error(message):
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}\n")
    except OSError:
        pass


# =====================================================================
#  Instant commands: understood on the spot, no AI needed
# =====================================================================

APP_INDEX = {}   # Start-menu shortcut name -> path, filled in the background at startup
APP_ALIASES = {"chrome": "google chrome", "edge": "microsoft edge", "vs code": "visual studio code",
               "vscode": "visual studio code", "code": "visual studio code",
               "teams": "microsoft teams", "store": "microsoft store", "word": "word",
               "file explorer": "file explorer", "photos": "photos"}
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


def build_app_index():
    roots = [os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"),
                          r"Microsoft\Windows\Start Menu\Programs"),
             os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs")]
    skip = ("uninstall", "readme", "read me", "help", "documentation", "release notes",
            "website", "license", "manual")
    index = {}
    for root in roots:
        for folder, _, files in os.walk(root):
            for f in files:
                if f.lower().endswith((".lnk", ".url")):
                    name = f[:-4].lower().strip()
                    if not any(word in name for word in skip):
                        index.setdefault(name, os.path.join(folder, f))
    APP_INDEX.clear()
    APP_INDEX.update(index)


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
    if re.fullmatch(r"lock (my |the )?(pc|computer|screen|laptop)", t):
        return [{"type": "lock_pc"}], "Locking your PC. See you soon!"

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

# =====================================================================
#  Batch 1 extras: windows to sit on, music, weather, looks, needs, the cat
# =====================================================================

dwmapi = ctypes.windll.dwmapi
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsZoomed.argtypes = [wintypes.HWND]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetForegroundWindow.restype = wintypes.HWND
SKIP_WINDOW_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                       "Windows.UI.Core.CoreWindow", "TkTopLevel", "#32768", "NotifyIconOverflowWindow",
                       "TaskListThumbnailWnd", "XamlExplorerHostIslandWindow"}


def window_rect(hwnd):
    """The visible edges of a window (without the invisible resize border)."""
    rect = wintypes.RECT()
    try:
        if dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), 9, ctypes.byref(rect),
                                        ctypes.sizeof(rect)) == 0:
            return rect.left, rect.top, rect.right, rect.bottom
    except Exception:
        pass
    if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return rect.left, rect.top, rect.right, rect.bottom
    return None


def perch_window_ok(hwnd):
    """Can Buddy sit on top of this window? Returns its rect, or None."""
    if not hwnd or not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd):
        return None
    if user32.IsIconic(hwnd) or user32.IsZoomed(hwnd):
        return None
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == os.getpid():
        return None
    name = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(hwnd, name, 64)
    if name.value in SKIP_WINDOW_CLASSES:
        return None
    rect = window_rect(hwnd)
    if not rect:
        return None
    left, top, right, bottom = rect
    mon, _ = monitor_at((left + right) // 2, top + 5)
    if right - left < 260 * S or bottom - top < 120 * S or top < mon[1] + 45 * S:
        return None   # too small, or no room above it to sit
    return rect


# ---- music detection (Windows Core Audio peak meter) ----

class _GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_uint16),
                ("Data3", ctypes.c_uint16), ("Data4", ctypes.c_ubyte * 8)]

    def __init__(self, text):
        super().__init__()
        h = text.strip("{}").replace("-", "")
        self.Data1, self.Data2, self.Data3 = int(h[0:8], 16), int(h[8:12], 16), int(h[12:16], 16)
        for i in range(8):
            self.Data4[i] = int(h[16 + i * 2:18 + i * 2], 16)


def _com_call(obj, index, *args, argtypes=()):
    vtable = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    proto = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)(ctypes.c_long, ctypes.c_void_p,
                                                             *argtypes)
    return proto(vtable[index])(obj, *args)


class AudioMeter:
    """How loud your PC's speakers are right now (0 to 1). Used to dance to music."""

    def __init__(self):
        self.meter = None
        try:
            ole32 = ctypes.windll.ole32
            ole32.CoInitializeEx(None, 2)
            enum = ctypes.c_void_p()
            if ole32.CoCreateInstance(ctypes.byref(_GUID("BCDE0395-E52F-467C-8E3D-C4579291692E")),
                                      None, 1,
                                      ctypes.byref(_GUID("A95664D2-9614-4F35-A746-DE8DB63617E6")),
                                      ctypes.byref(enum)) != 0:
                return
            device = ctypes.c_void_p()
            if _com_call(enum, 4, 0, 1, ctypes.byref(device),
                         argtypes=(ctypes.c_int, ctypes.c_int, ctypes.c_void_p)) != 0:
                return
            meter = ctypes.c_void_p()
            if _com_call(device, 3, ctypes.byref(_GUID("C02216F6-8C67-4B5B-9D00-D008E73E0064")),
                         1 | 2 | 4 | 16, None, ctypes.byref(meter),
                         argtypes=(ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p,
                                   ctypes.c_void_p)) == 0:
                self.meter = meter
        except Exception as e:
            log_error(f"Audio meter: {e}")

    def level(self):
        if not self.meter:
            return 0.0
        peak = ctypes.c_float()
        try:
            if _com_call(self.meter, 3, ctypes.byref(peak), argtypes=(ctypes.c_void_p,)) == 0:
                return float(peak.value)
        except Exception:
            self.meter = None
        return 0.0


# ---- weather ----

def _get_json_web(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "PointerBuddy/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def fetch_weather(city=""):
    """Current weather where you are: {"temp_c", "kind", "is_day", "place", "country"}."""
    if city.strip():
        found = _get_json_web("https://geocoding-api.open-meteo.com/v1/search?count=1&name="
                              + urllib.parse.quote(city.strip()))
        hit = (found.get("results") or [None])[0]
        if not hit:
            raise ValueError(f"couldn't find a place called {city}")
        lat, lon, place, country = hit["latitude"], hit["longitude"], hit["name"], \
            hit.get("country_code", "")
    else:
        here = _get_json_web("https://ipapi.co/json/")
        lat, lon = here["latitude"], here["longitude"]
        place, country = here.get("city", ""), here.get("country_code", "")
    data = _get_json_web("https://api.open-meteo.com/v1/forecast?current=temperature_2m,"
                         f"weather_code,is_day&latitude={lat}&longitude={lon}")
    cur = data["current"]
    code = int(cur.get("weather_code", 0))
    if code in (95, 96, 99):
        kind = "storm"
    elif 71 <= code <= 77 or code in (85, 86):
        kind = "snow"
    elif 51 <= code <= 67 or 80 <= code <= 82:
        kind = "rain"
    elif code in (45, 48):
        kind = "fog"
    elif code in (2, 3):
        kind = "cloudy"
    else:
        kind = "clear"
    return {"temp_c": float(cur.get("temperature_2m", 15)), "kind": kind,
            "is_day": bool(cur.get("is_day", 1)), "place": place, "country": country,
            "at": time.time()}


def temp_text(w):
    if not w:
        return ""
    use_f = TEMP_UNIT == "F" or (TEMP_UNIT == "auto" and w.get("country") in ("US", "LR", "MM"))
    t = w["temp_c"] * 9 / 5 + 32 if use_f else w["temp_c"]
    return f"{round(t)}°{'F' if use_f else 'C'}"


# ---- looks ----

LOOK_PRESETS = {
    "Golden": {"FUR": "#D9A066", "EAR": "#B06A30", "CREAM": "#F4E4C8", "SPOTS": False,
               "EAR_STYLE": "fold", "EYE_IRIS": "#6B3A1E"},
    "Chocolate": {"FUR": "#7B4A2E", "EAR": "#5A321C", "CREAM": "#C89C7A", "SPOTS": False,
                  "EAR_STYLE": "floppy", "EYE_IRIS": "#4A2A14"},
    "Black and tan": {"FUR": "#35302C", "EAR": "#231F1C", "CREAM": "#C98A4B", "SPOTS": False,
                      "EAR_STYLE": "fold", "EYE_IRIS": "#5A3418"},
    "Dalmatian": {"FUR": "#F7F4EF", "EAR": "#2E2E2E", "CREAM": "#FFFFFF", "SPOTS": True,
                  "EAR_STYLE": "floppy", "EYE_IRIS": "#4A2A14"},
    "Husky": {"FUR": "#8A929C", "EAR": "#5E656E", "CREAM": "#F4F4F4", "SPOTS": False,
              "EAR_STYLE": "pointy", "EYE_IRIS": "#3D8BD9"},
    "Corgi": {"FUR": "#E0943F", "EAR": "#C67A2E", "CREAM": "#FFF6EA", "SPOTS": False,
              "EAR_STYLE": "pointy", "EYE_IRIS": "#5A3418"},
    "Snowball": {"FUR": "#F3F0EB", "EAR": "#E2D8CA", "CREAM": "#FFFFFF", "SPOTS": False,
                 "EAR_STYLE": "floppy", "EYE_IRIS": "#3A2A1E"},
}


def shade(color, factor):
    """Lighter (factor > 1) or darker (factor < 1) version of a #rrggbb colour."""
    color = color.lstrip("#")
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    if factor < 1:
        r, g, b = (int(v * factor) for v in (r, g, b))
    else:
        r, g, b = (int(v + (255 - v) * (factor - 1)) for v in (r, g, b))
    return f"#{max(0, min(255, r)):02x}{max(0, min(255, g)):02x}{max(0, min(255, b)):02x}"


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
    g["FUR_LIGHT"] = shade(FUR, 1.12)
    g["FUR_SHADE"] = mix(FUR, g["FUR_DARK"], 0.7)
    g["OUTLINE"] = shade(FUR, 0.42) if sum(int(FUR[i:i + 2], 16) for i in (1, 3, 5)) < 690 \
        else "#77706A"                       # very pale dogs get a soft grey outline
    g["PAW"] = CREAM
    g["EAR_INNER"] = mix(EAR, "#E9A3A0", 0.55)
    g["BROW"] = shade(FUR, 0.72)
    g["MOUTH"] = "#4A1E1A"
    g["SPOT_COLOR"] = EAR if SPOTS else shade(FUR, 0.6)


# ---- needs ----

UNLOCKS = [("backflip", 25), ("moonwalk", 50), ("wave", 80)]


def needs_words(value, kind):
    if kind == "full":
        return ("starving" if value < 10 else "hungry" if value < 30 else
                "a little peckish" if value < 60 else "full" if value < 90 else "stuffed")
    return ("very lonely" if value < 15 else "a bit mopey" if value < 35 else
            "happy" if value < 75 else "super happy")


apply_look()


# =====================================================================
#  Buddy's friend: a tabby cat
# =====================================================================

CAT_FUR = "#9A9AA0"
CAT_DARK = "#6E6E74"
CAT_LIGHT = "#E9E7E3"
CAT_EYE = "#8CC63F"
CAT_LINE = shade(CAT_FUR, 0.42)
CAT_SHADE = mix(CAT_FUR, CAT_DARK, 0.45)
CAT_PINK = "#E89AA6"
CAT_W, CAT_H = int(70 * S), int(56 * S)


class Cat:
    """Wanders along the taskbar, sits, grooms, naps, visits Buddy's bed, steals the ball."""

    def __init__(self, buddy):
        self.b = buddy
        w = tk.Toplevel(buddy.root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        self.c = smooth_canvas(w, CAT_W, CAT_H)
        self.c.pack()
        _, work = monitor_at(*buddy.root.winfo_pointerxy())
        self.x = float(random.uniform(work[0] + 100, work[2] - 200))
        self.y = float(work[3] - CAT_H)
        w.geometry(f"{CAT_W}x{CAT_H}+{int(self.x)}+{int(self.y)}")
        w.update_idletasks()
        hwnd = user32.GetParent(w.winfo_id())
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT
                              | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)
        if HIDE_FROM_SCREENSHOTS:
            hide_from_capture(hwnd)
        self.win = w
        self.state, self.until = "sit", time.time() + 3
        self.target = None
        self.facing_right = random.random() < 0.5
        self.phase = 0.0
        self.walk = 0.0
        self.swat_at = 0.0
        self.next_meow = time.time() + 20

    # ----- behaviour -----
    def floor(self):
        _, work = monitor_at(self.x + CAT_W / 2, self.y + CAT_H / 2)
        return work, work[3] - CAT_H

    def pick_next(self, now):
        work, floor = self.floor()
        b = self.b
        if b.ball and not b.ball["held"] and random.random() < 0.45:
            self.state, self.until = "chase", now + 8
            return
        if b.state == "sleeping" and b.in_bed and b.bed is not None and random.random() < 0.6:
            self.state, self.until = "visit", now + 60
            return
        roll = random.random()
        if roll < 0.4:
            self.state, self.until = "wander", now + 12
            self.target = (random.uniform(work[0] + 20, work[2] - CAT_W - 20), floor)
        elif roll < 0.65:
            self.state, self.until = "sit", now + random.uniform(4, 9)
        elif roll < 0.8:
            self.state, self.until = "groom", now + random.uniform(2.5, 4)
        else:
            self.state, self.until = "sleep", now + random.uniform(25, 60)

    def update(self, now):
        b = self.b
        if not b.visible:
            return
        if now >= self.until or (self.state == "sleep" and b.ball and not b.ball["held"]
                                 and random.random() < 0.01):
            self.pick_next(now)
        _, floor = self.floor()
        speed, tx, ty = 0.0, self.x, self.y
        if self.state == "wander" and self.target:
            tx, ty = self.target
            speed = 1.6 * S
        elif self.state == "chase" and b.ball and not b.ball["held"]:
            tx, ty = b.ball["x"] - CAT_W / 2, b.ball["y"] - CAT_H * 0.6
            speed = 13 * S
            if math.hypot(b.ball["x"] - (self.x + CAT_W / 2), b.ball["y"] - (self.y + CAT_H * 0.6)) \
                    < 20 * S and now - self.swat_at > 1.2:
                self.swat_at = now   # swat! the ball flies off again
                b.ball["vx"] = random.choice((-1, 1)) * random.uniform(10, 16) * S
                b.ball["vy"] = -random.uniform(8, 14) * S
        elif self.state == "chase":
            self.state, self.until = "sit", now + 4
        elif self.state == "visit":
            if not (b.in_bed and b.bed is not None and b.state in ("sleeping", "to_bed")):
                self.state, self.until = "wander", now + 5
                self.target = (self.x, floor)
            else:
                bx, by = b.bed_pos
                tx, ty = bx - CAT_W * 0.8, by + BED_H - CAT_H + 4 * S
                speed = 2.2 * S
        else:
            ty = self.y + (floor - self.y) * 0.2 if abs(self.y - floor) > 1 else floor
            tx = self.x
            speed = 0
        dist = math.hypot(tx - self.x, ty - self.y)
        old = self.x
        if speed and dist > 1:
            step = min(speed, dist)
            self.x += (tx - self.x) / dist * step
            self.y += (ty - self.y) / dist * step
        elif dist <= 1 and self.state == "wander":
            self.state, self.until = "sit", now + random.uniform(3, 6)
        elif self.state == "visit" and dist <= 2:
            self.state_visit_arrived = True
        elif not speed:
            self.y = ty
        dx = self.x - old
        if abs(dx) > 0.2:
            self.facing_right = dx > 0
        moving = math.hypot(dx, 0) > 0.2 or (speed and dist > 1)
        self.walk += ((1.0 if moving else 0.0) - self.walk) * 0.2
        self.phase += abs(dx) / (2 * S) + (0.15 if moving else 0)
        # say hello to Buddy now and then
        near = math.hypot(self.x - b.x - W / 2, self.y - b.y - H / 2) < 140 * S
        if near and now > self.next_meow and b.state == "follow":
            self.next_meow = now + random.uniform(40, 90)
            b.hearts.append((b.dog_box()[0] + DOG_W / 2, b.dog_box()[1], now))
        self.win.geometry(f"+{int(self.x)}+{int(self.y)}")
        self.draw(now)

    # ----- drawing (same little grid as Buddy: 52 wide, ground at 38.5) -----
    def draw(self, now):
        c = self.c
        c.delete("all")
        p = Pen(c, (CAT_W - 52 * S) / 2, CAT_H - 42 * S, self.facing_right)
        st = self.state
        if st == "sleep" or (st == "visit" and getattr(self, "state_visit_arrived", False)
                             and self.walk < 0.2):
            self.draw_sleeping(p, now)
            return
        if self.walk > 0.3 or st in ("wander", "chase") and self.walk > 0.1:
            self.draw_walking(p, now)
        else:
            self.draw_sitting(p, now, groom=(st == "groom"),
                              swat=(now - self.swat_at < 0.4))

    def ink(self, p):
        return Ink(p, 0.7, CAT_LINE)

    def tail(self, p, pts, width=2.8):
        """A long tapering tail with dark rings and a dark tip."""
        cl = list(zip(pts[0::2], pts[1::2]))
        ink = self.ink(p)
        ink.blob(tube(cl, width * 1.05, width * 0.75), CAT_FUR)
        ink.draw()
        n = len(cl)
        for i in range(1, n):
            (ax, ay), (bx, by) = cl[i - 1], cl[i]
            mx, my = (ax + bx) / 2, (ay + by) / 2
            L = math.hypot(bx - ax, by - ay) or 1
            nx, ny = -(by - ay) / L, (bx - ax) / L
            w = width * (1.05 - 0.3 * i / n) * 0.42
            p.stroke(mx - nx * w, my - ny * w, mx + nx * w, my + ny * w, fill=CAT_DARK, width=0.9)
        (ax, ay), (bx, by) = cl[-2], cl[-1]
        p.blob(*tube([((ax + 2 * bx) / 3, (ay + 2 * by) / 3), (bx, by)], width * 0.8, width * 0.7),
               fill=CAT_DARK, outline="")

    def leg(self, p, pts, color, width=2.7, paw=True):
        cl = list(zip(pts[0::2], pts[1::2]))
        ink = self.ink(p)
        ink.blob(tube(cl, width, width * 0.75), color)
        ink.draw()
        if paw:
            x, y = cl[-1]
            p.oval(x - 1.9, y - 1.2, x + 2.1, y + 1.1, fill=CAT_LIGHT, outline=CAT_LINE, width=0.6)

    def head(self, p, hx, hy, eyes="open", tilt=0.0):
        hy += tilt
        # far ear
        p.blob(hx + 0.6, hy - 4.6, hx + 2.6, hy - 9, hx + 3.4, hy - 10.6, hx + 3.4, hy - 10.6,
               hx + 5.4, hy - 4.2, fill=CAT_SHADE, outline=CAT_LINE, width=0.7)
        ink = self.ink(p)
        ink.blob([hx - 5.8, hy - 0.4, hx - 5, hy - 4.2, hx - 1.6, hy - 6.4, hx + 2.6, hy - 6.2,
                  hx + 5.4, hy - 3.6, hx + 6.6, hy - 1, hx + 8, hy + 0.6, hx + 8.2, hy + 2.6,
                  hx + 6.6, hy + 4.6, hx + 3.6, hy + 5.6]
                 + tufts(hx + 1, hy + 5.8, hx - 5.4, hy + 3.4, 4, 1.4, side=-1)
                 + [hx - 6.2, hy + 1.8], CAT_FUR)
        ink.draw()
        for sx, sy, ex_, ey_ in ((-1.8, -6, -1.2, -3.6), (0.4, -6.2, 0.4, -3.8),
                                 (2.4, -5.6, 1.8, -3.6)):          # the tabby "M" on his forehead
            p.stroke(hx + sx, hy + sy, hx + ex_, hy + ey_, fill=CAT_DARK, width=0.9)
        p.stroke(hx - 4.8, hy - 0.4, hx - 2.4, hy - 0.2, fill=CAT_DARK, width=0.8)
        p.stroke(hx - 5, hy + 1.6, hx - 2.6, hy + 1.2, fill=CAT_DARK, width=0.8)
        p.blob(hx + 2.4, hy + 0.2, hx + 5.6, hy - 0.6, hx + 7.8, hy + 0.8, hx + 7.8, hy + 2.8,
               hx + 6.2, hy + 4.6, hx + 3.4, hy + 5.2,
               *tufts(hx + 1.6, hy + 5.2, hx - 1.6, hy + 3.6, 2, 1, side=-1),
               hx + 0.4, hy + 2, fill=CAT_LIGHT, outline="")                 # white muzzle
        p.blob(hx + 6.8, hy + 0.4, hx + 8.4, hy + 0.6, hx + 8.4, hy + 0.6, hx + 7.6, hy + 1.8,
               fill=CAT_PINK, outline=shade(CAT_PINK, 0.7), width=0.4)       # nose
        p.stroke(hx + 7.6, hy + 1.8, hx + 7.4, hy + 2.8, hx + 6.4, hy + 3.2, fill=CAT_LINE,
                 width=0.45, smooth=True)
        p.stroke(hx + 7.4, hy + 2.8, hx + 8, hy + 3.2, fill=CAT_LINE, width=0.45)
        ex, ey = hx + 2.6, hy - 1.4
        if eyes == "closed":
            p.arc(ex - 1.8, ey - 1.8, ex + 1.8, ey + 1, 200, 140, width=0.8, color=CAT_LINE)
        else:     # almond eye with a slit pupil
            p.blob(ex - 2, ey + 0.2, ex - 0.4, ey - 1.5, ex + 1.6, ey - 1.4, ex + 2.1, ey - 0.2,
                   ex + 0.6, ey + 1.4, ex - 1, ey + 1.2, fill=CAT_EYE, outline=CAT_LINE, width=0.6)
            p.oval(ex - 0.35, ey - 1.3, ex + 0.45, ey + 1.2, fill=NOSE, outline=None)
            p.circle(ex + 0.9, ey - 0.6, 0.4, fill="white", outline=None)
        for dy, ln in ((-0.6, 5.8), (0.6, 6.2), (1.8, 5.6)):   # whiskers
            p.stroke(hx + 6.6, hy + 2.4 + dy * 0.4, hx + 6.6 + ln, hy + 1.6 + dy * 1.1,
                     fill="#F4F2EE", width=0.35)
        # near ear: pointed, pink inside, with a tuft
        p.blob(hx - 5, hy - 3.6, hx - 4.6, hy - 7.4, hx - 3.2, hy - 11.4, hx - 3.2, hy - 11.4,
               hx - 0.8, hy - 7.6, hx + 0.6, hy - 5.6, fill=CAT_FUR, outline=CAT_LINE, width=0.7)
        p.blob(hx - 3.8, hy - 4.8, hx - 3.6, hy - 7.6, hx - 3, hy - 9.6, hx - 3, hy - 9.6,
               hx - 1.6, hy - 7, hx - 0.8, hy - 5.6, fill=CAT_PINK, outline="")
        p.blob(*tufts(hx - 3.6, hy - 5, hx - 1.2, hy - 5.6, 2, 1.1, side=-1), hx - 2.4, hy - 4.6,
               fill=CAT_LIGHT, outline="")

    def draw_walking(self, p, now):
        step = math.sin(self.phase)
        sway = math.sin(now * 3) * 1.2
        self.tail(p, (11.6, 25.4, 7, 21, 6, 14, 8.6, 9.4 + sway, 11, 9 + sway))

        def leg(x, sign, col, w):
            sw = step * sign * 2 * self.walk
            lift = max(0.0, step * sign) * 1.4 * self.walk
            self.leg(p, [x, 27, x + sw * 0.5, 32.6, x + sw, 37.6 - lift], col, w)

        leg(17.6, 1, CAT_SHADE, 2.6)
        leg(32, -1, CAT_SHADE, 2.5)
        ink = self.ink(p)
        ink.blob([10.6, 26, 11.8, 22.8, 17, 21.4, 25, 22, 31, 21, 35.6, 19.4, 39, 22, 38.4, 26.6]
                 + tufts(37.6, 27.4, 34, 31.6, 2, 1.1, side=-1)
                 + [29, 31.4, 22, 30.4, 16, 31.6, 12.2, 30], CAT_FUR)
        ink.draw()
        p.blob(12.2, 23.4, 17, 22.2, 25, 22.8, 31, 21.8, 30, 23.8, 22, 24.2, 15, 24.6,
               fill=CAT_SHADE, outline="")
        for sx in (15.4, 19.6, 23.8, 28):   # tabby stripes
            p.stroke(sx, 22.4, sx - 0.6, 25.6, sx - 1.6, 27.8, fill=CAT_DARK, width=1.1,
                     smooth=True)
        p.blob(22, 29.4, 28, 29.8, 32, 30.4, 27, 30.8, fill=CAT_LIGHT, outline="")
        leg(15, -1, CAT_FUR, 2.9)
        leg(34.4, 1, CAT_FUR, 2.8)
        p.stroke(13.6, 30.2, 14.6, 31.8, fill=CAT_DARK, width=0.8)
        self.head(p, 40, 21)

    def draw_sitting(self, p, now, groom=False, swat=False):
        # tail curled round on the ground in front of him
        flick = math.sin(now * 2.2) * 0.8
        self.tail(p, (16, 37.4, 22, 39, 29, 38.8, 34.6, 37.6 + flick * 0.3, 37.4, 35.6 + flick),
                  width=2.6)
        self.leg(p, [29.2, 27, 29.4, 33, 29.6, 37.4], CAT_SHADE, 2.6)
        thigh = [13.4, 33, 14.6, 28, 19, 25.6, 24.4, 28, 26, 33.6, 24, 38.4, 16.6, 38.5, 13.6, 36.6]
        ink = self.ink(p)
        ink.blob([13, 34, 14.6, 28.4, 18.6, 22.6, 23.4, 18, 28, 14.6, 33.6, 13.8, 36.4, 18.4,
                  35.8, 21.6] + tufts(35.6, 22.4, 34, 30, 3, 1.2, side=-1)
                 + [33.4, 36.6, 28, 38.5, 19, 38.6, 14, 37.6], CAT_FUR)
        ink.blob(thigh, CAT_FUR)
        ink.draw()
        p.blob(14.6, 30.6, 17.6, 25.4, 22.6, 20.6, 27.6, 16.6, 26.6, 20.6, 22.6, 24.6, 18, 28.6,
               fill=CAT_SHADE, outline="")
        for sy in (19.4, 22.6, 25.8):    # stripes over his back
            p.stroke(20.4 + (sy - 19.4) * -0.6, sy, 23.4 + (sy - 19.4) * -0.4, sy + 1.8,
                     fill=CAT_DARK, width=1.1)
        p.stroke(16.6, 28.6, 19.6, 30.8, fill=CAT_DARK, width=1)
        p.stroke(16, 32.4, 19, 34, fill=CAT_DARK, width=1)
        p.blob(31.6, 17.6, 35.4, 19, 35.4, 22, *tufts(35.2, 22.6, 33.8, 30.6, 3, 1, side=-1),
               32.4, 34, 30.4, 28, 30.6, 21.6, fill=CAT_LIGHT, outline="")   # white chest
        p.oval(22, 36.4, 27.6, 38.8, fill=CAT_LIGHT, outline=CAT_LINE, width=0.6)  # back paw
        if groom:   # licking a raised paw
            lift = math.sin(now * 9) * 0.8
            self.leg(p, [32, 27, 35.6, 22.4 + lift, 36.8, 18.4 + lift], CAT_FUR, 2.8)
        elif swat:
            self.leg(p, [32, 27, 38.6, 25, 43, 24], CAT_FUR, 2.8)
        else:
            self.leg(p, [32.4, 26.6, 32.6, 33, 32.8, 37.4], CAT_FUR, 2.8)
        self.head(p, 34.5, 13.5, eyes="closed" if groom else "open", tilt=1.5 if groom else 0)

    def draw_sleeping(self, p, now):
        breathe = math.sin(now * 1.5) * 0.4
        ink = self.ink(p)
        ink.blob([12, 35, 13.4, 30.6 - breathe, 19, 28 - breathe, 27, 27.6 - breathe,
                  33.6, 29.4, 37.6, 33.6, 36.6, 38, 28, 39, 18, 39, 13, 38], CAT_FUR)
        ink.draw()
        p.blob(13.6, 31.4 - breathe, 19, 28.8 - breathe, 27, 28.4 - breathe, 32, 30, 26, 30.6,
               18, 31.4, fill=CAT_SHADE, outline="")
        for sx in (18, 22.4, 26.8):
            p.stroke(sx, 28.4 - breathe, sx - 0.8, 31.6, sx - 2, 33.4, fill=CAT_DARK, width=1.1,
                     smooth=True)
        # tail wrapped round the front, over his paws
        self.tail(p, (13.4, 36, 18, 39, 26, 39.4, 33, 38.6, 37.6, 37), width=2.6)
        self.head(p, 34, 31, eyes="closed", tilt=1)
        k = (now * 0.5) % 1
        p.c.create_text(p.x(38 + k * 5), p.y(22 - k * 8), text="z",
                        font=("Segoe UI", -int(7 * S), "bold"), fill=Z_COLOR)

    def hide(self, hidden):
        if hidden:
            self.win.withdraw()
        else:
            self.win.deiconify()

    def destroy(self):
        try:
            self.win.destroy()
        except tk.TclError:
            pass

# =====================================================================
#  Batch 2 helpers: calculator, conversions, currency, music keys, PC health
# =====================================================================

import ast as _ast
import operator as _op
import shutil

_MATH_OPS = {_ast.Add: _op.add, _ast.Sub: _op.sub, _ast.Mult: _op.mul, _ast.Div: _op.truediv,
             _ast.FloorDiv: _op.floordiv, _ast.Mod: _op.mod, _ast.Pow: _op.pow,
             _ast.USub: _op.neg, _ast.UAdd: _op.pos}
_MATH_FUNCS = {"sqrt": math.sqrt, "abs": abs, "round": round, "log": math.log10,
               "ln": math.log, "sin": lambda d: math.sin(math.radians(d)),
               "cos": lambda d: math.cos(math.radians(d)), "tan": lambda d: math.tan(math.radians(d))}


def safe_eval(expr):
    """Arithmetic only - no names, no imports, nothing that could run code."""
    def ev(node):
        if isinstance(node, _ast.Expression):
            return ev(node.body)
        if isinstance(node, _ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, _ast.BinOp) and type(node.op) in _MATH_OPS:
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, _ast.Pow) and (abs(right) > 1000 or abs(left) > 1e6):
                raise ValueError("too big")
            return _MATH_OPS[type(node.op)](left, right)
        if isinstance(node, _ast.UnaryOp) and type(node.op) in _MATH_OPS:
            return _MATH_OPS[type(node.op)](ev(node.operand))
        if (isinstance(node, _ast.Call) and isinstance(node.func, _ast.Name)
                and node.func.id in _MATH_FUNCS and len(node.args) == 1):
            return _MATH_FUNCS[node.func.id](ev(node.args[0]))
        raise ValueError("not plain math")
    if len(expr) > 200:
        raise ValueError("too long")
    return ev(_ast.parse(expr, mode="eval"))


def fmt_num(x, money=False):
    if isinstance(x, float) and (math.isinf(x) or math.isnan(x)):
        return "infinity" if math.isinf(x) else "not a number"
    if money:
        return f"{x:,.2f}"
    if abs(x) >= 1e15 or (x != 0 and abs(x) < 1e-6):
        return f"{x:.6g}"
    if float(x).is_integer():
        return f"{int(round(x)):,}"
    return f"{x:,.6f}".rstrip("0").rstrip(".")


def _num(text):
    text = text.replace(",", "").strip()
    return float(NUMBER_WORDS.get(text, text))


def parse_math(text):
    """'what's 15% of 80', '12 times 7', 'tip 18% on 64', 'square root of 144'."""
    t = text.lower().strip().rstrip("?.!")
    t = re.sub(r"^(hey buddy,? |buddy,? )", "", t)
    t = re.sub(r"^(what's|whats|what is|calculate|compute|how much is|work out|solve)\s+", "", t)
    t = re.sub(r"(\d),(\d{3})", r"\1\2", t)
    n = r"(-?\d+(?:\.\d+)?)"
    m = re.fullmatch(rf"(?:a |an )?(?:tip of )?{n}\s*(?:%|percent) tip (?:on|for) \$?{n}", t) or \
        re.fullmatch(rf"tip {n}\s*(?:%|percent) (?:on|for|of) \$?{n}", t)
    if m:
        pct, bill = float(m.group(1)), float(m.group(2))
        tip = bill * pct / 100
        return f"Tipping {fmt_num(pct)}% on {fmt_num(bill, True)} is {fmt_num(tip, True)}, " \
               f"so {fmt_num(bill + tip, True)} in total."
    m = re.fullmatch(rf"{n}\s*(?:%|percent) off (?:of )?\$?{n}", t)
    if m:
        pct, price = float(m.group(1)), float(m.group(2))
        return f"{fmt_num(pct)}% off {fmt_num(price, True)} is {fmt_num(price * (1 - pct / 100), True)} " \
               f"(you save {fmt_num(price * pct / 100, True)})."
    m = re.fullmatch(rf"{n}\s*(?:%|percent) of \$?{n}", t)
    if m:
        pct, base = float(m.group(1)), float(m.group(2))
        return f"{fmt_num(pct)}% of {fmt_num(base)} is {fmt_num(base * pct / 100)}."
    m = re.fullmatch(rf"{n} is what (?:percent|percentage|%) of {n}", t)
    if m:
        a, b = float(m.group(1)), float(m.group(2))
        if b:
            return f"{fmt_num(a)} is {fmt_num(a / b * 100)}% of {fmt_num(b)}."
    e = t
    for words, sym in ((r"square root of", " sqrt "), (r"multiplied by|times", "*"),
                       (r"divided by|over", "/"), (r"to the power of|\^", "**"),
                       (r"plus", "+"), (r"minus", "-"), (r"squared", "**2"), (r"cubed", "**3"),
                       (r"(?<=\d)\s*x\s*(?=[\d(])", "*")):
        e = re.sub(words, sym, e)
    e = re.sub(r"sqrt\s*(-?\d+(?:\.\d+)?)", r"sqrt(\1)", e)
    e = e.replace("×", "*").replace("÷", "/").strip()
    if not re.fullmatch(r"[\d\s.+\-*/%()a-z]*", e) or not re.search(r"\d", e):
        return None
    if not re.search(r"[+\-*/%]|sqrt|\*\*", e) or re.search(r"[a-z]", re.sub(r"sqrt|log|ln|sin|cos|tan|abs|round", "", e)):
        return None
    try:
        result = safe_eval(e)
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError, TypeError):
        return "Hmm, I can't work that one out." if "/0" in e.replace(" ", "") else None
    pretty = e.replace("**", "^").replace("*", "×").replace("/", "÷")
    return f"{pretty.strip()} = {fmt_num(result)}"


UNITS = {   # name -> (kind, size in the kind's base unit)
    "length": {"mm": .001, "millimeter": .001, "millimetre": .001, "cm": .01, "centimeter": .01,
               "centimetre": .01, "m": 1, "meter": 1, "metre": 1, "km": 1000, "kilometer": 1000,
               "kilometre": 1000, "in": .0254, "inch": .0254, "inches": .0254, "ft": .3048,
               "foot": .3048, "feet": .3048, "yd": .9144, "yard": .9144, "mi": 1609.344,
               "mile": 1609.344, "nautical mile": 1852},
    "weight": {"mg": 1e-6, "milligram": 1e-6, "g": .001, "gram": .001, "kg": 1, "kilo": 1,
               "kilogram": 1, "oz": .0283495, "ounce": .0283495, "lb": .453592, "lbs": .453592,
               "pound": .453592, "stone": 6.35029, "tonne": 1000, "metric ton": 1000},
    "volume": {"ml": .001, "milliliter": .001, "millilitre": .001, "l": 1, "liter": 1,
               "litre": 1, "cup": .236588, "tbsp": .0147868, "tablespoon": .0147868,
               "tsp": .00492892, "teaspoon": .00492892, "fl oz": .0295735,
               "fluid ounce": .0295735, "pint": .473176, "quart": .946353, "gallon": 3.78541,
               "gal": 3.78541},
    "speed": {"mph": .44704, "miles per hour": .44704, "km/h": .277778, "kph": .277778,
              "kmh": .277778, "kilometers per hour": .277778, "m/s": 1, "knot": .514444},
    "time": {"second": 1, "sec": 1, "minute": 60, "min": 60, "hour": 3600, "hr": 3600,
             "day": 86400, "week": 604800, "month": 2629800, "year": 31557600},
    "data": {"byte": 1, "kb": 1e3, "kilobyte": 1e3, "mb": 1e6, "megabyte": 1e6, "gb": 1e9,
             "gigabyte": 1e9, "tb": 1e12, "terabyte": 1e12},
    "area": {"sq ft": .092903, "square foot": .092903, "square feet": .092903,
             "sq m": 1, "square meter": 1, "square metre": 1, "acre": 4046.86,
             "hectare": 10000, "sq km": 1e6, "square kilometer": 1e6, "sq mi": 2.58999e6,
             "square mile": 2.58999e6},
    "temperature": {"c": 0, "celsius": 0, "°c": 0, "degrees celsius": 0, "f": 0,
                    "fahrenheit": 0, "°f": 0, "degrees fahrenheit": 0, "k": 0, "kelvin": 0},
}
CURRENCIES = {"usd": "USD", "us dollar": "USD", "american dollar": "USD", "buck": "USD",
              "cad": "CAD", "canadian dollar": "CAD", "eur": "EUR", "euro": "EUR",
              "gbp": "GBP", "british pound": "GBP", "pound sterling": "GBP", "quid": "GBP",
              "jpy": "JPY", "yen": "JPY", "inr": "INR", "rupee": "INR", "mxn": "MXN",
              "peso": "MXN", "cny": "CNY", "yuan": "CNY", "rmb": "CNY", "krw": "KRW",
              "won": "KRW", "chf": "CHF", "swiss franc": "CHF", "aud": "AUD",
              "australian dollar": "AUD", "nzd": "NZD", "sek": "SEK", "nok": "NOK",
              "dkk": "DKK", "php": "PHP", "brl": "BRL", "real": "BRL", "zar": "ZAR",
              "rand": "ZAR", "sgd": "SGD", "hkd": "HKD", "try": "TRY", "lira": "TRY",
              "pln": "PLN", "zloty": "PLN", "dollar": "$", "pound": "GBP?"}


def _unit_lookup(name):
    name = name.strip().lower()
    if name.startswith("degrees ") and name not in UNITS["temperature"]:
        name = name[8:]
    cands = [name]
    if name.endswith("es"):
        cands.append(name[:-2])
    if name.endswith("s"):
        cands.append(name[:-1])
    for c in cands:
        for kind, table in UNITS.items():
            if c in table:
                return kind, c
    for c in cands:
        if c in CURRENCIES:
            return "money", c
    return None, None


def _temp(value, frm, to):
    def code(u):
        u = u.lower().replace("degrees ", "").strip()
        if u in ("c", "°c") or u.startswith("celsius"):
            return "c"
        if u in ("f", "°f") or u.startswith("fahrenheit"):
            return "f"
        return "k"
    f, t = code(frm), code(to)
    c = value if f == "c" else (value - 32) * 5 / 9 if f == "f" else value - 273.15
    return c if t == "c" else c * 9 / 5 + 32 if t == "f" else c + 273.15


_UNIT_WORDS = sorted({w for table in UNITS.values() for w in table} | set(CURRENCIES), key=len,
                     reverse=True)
_U = r"((?:degrees )?(?:" + "|".join(re.escape(w) for w in _UNIT_WORDS) + r")(?:e?s)?)"


def parse_convert(text, home_country=""):
    """'5 km in miles', 'convert 100 usd to euros', 'how many cups in a liter'.
    Returns a reply string, ("money", amount, FROM, TO), or None."""
    t = text.lower().strip().rstrip("?.!")
    t = re.sub(r"^(hey buddy,? |buddy,? )", "", t)
    t = re.sub(r"(\d),(\d{3})", r"\1\2", t)
    t = re.sub(r"^\$\s*(\d+(?:\.\d+)?)", r"\1 dollars", t).replace("€", " euros ").replace("£", " pounds ")
    t = re.sub(r"\s+", " ", t).strip()
    amount = frm = to = None
    m = re.fullmatch(rf"(?:convert |what is |what's |whats |how much is )?(-?\d+(?:\.\d+)?|an?|one)"
                     rf"\s*{_U} (?:to|in|into|as|in to) {_U}", t)
    if m:
        amount, frm, to = _num(m.group(1)), m.group(2), m.group(3)
    m = m or re.fullmatch(rf"how many {_U} (?:are |is )?(?:there )?(?:in|per) (-?\d+(?:\.\d+)?|an?|one)?\s*{_U}", t)
    if m and amount is None:
        to, amount, frm = m.group(1), _num(m.group(2) or "1"), m.group(3)
    if amount is None:
        return None
    k1, u1 = _unit_lookup(frm)
    k2, u2 = _unit_lookup(to)
    if not k1 or not k2:
        return None
    # "pounds" can be money or weight - decide from the other unit
    if u1 == "pound" and k2 == "money":
        k1 = "money"
    if u2 == "pound" and k1 == "money":
        k2 = "money"
    if k1 == "money" or k2 == "money":
        if k1 != k2:
            return None
        def code(u):
            c = CURRENCIES.get(u, "")
            if c == "$":
                return {"CA": "CAD", "AU": "AUD", "NZ": "NZD", "MX": "MXN"}.get(home_country, "USD")
            return c.rstrip("?")
        return ("money", amount, code(u1), code(u2))
    if k1 != k2:
        return f"I can't turn {frm} into {to} - they measure different things!"
    if k1 == "temperature":
        result = _temp(amount, frm, to)
    else:
        result = amount * UNITS[k1][u1] / UNITS[k2][u2]
    return f"{fmt_num(amount)} {frm} = {fmt_num(round(result, 4) if abs(result) < 1e6 else result)} {to}"


_rates_cache = {}


def exchange(amount, frm, to):
    """Live exchange rate (open.er-api.com, cached for 6 hours)."""
    cached = _rates_cache.get(frm)
    if not cached or time.time() - cached[0] > 6 * 3600:
        data = _get_json_web(f"https://open.er-api.com/v6/latest/{frm}")
        if data.get("result") != "success":
            raise ValueError("the exchange rate service didn't answer")
        cached = (time.time(), data["rates"])
        _rates_cache[frm] = cached
    rate = cached[1].get(to)
    if not rate:
        raise ValueError(f"I don't know the currency {to}")
    return amount * rate, rate


MEDIA_WORDS = {
    "pause": "playpause", "pause the music": "playpause", "pause music": "playpause",
    "play": "playpause", "play music": "playpause", "resume": "playpause",
    "resume the music": "playpause", "play the music": "playpause", "unpause": "playpause",
    "next": "nexttrack", "next song": "nexttrack", "skip": "nexttrack", "skip song": "nexttrack",
    "skip this song": "nexttrack", "next track": "nexttrack", "skip this": "nexttrack",
    "previous": "prevtrack", "previous song": "prevtrack", "last song": "prevtrack",
    "go back a song": "prevtrack", "previous track": "prevtrack", "play the last song": "prevtrack",
    "stop the music": "stopmedia", "stop music": "stopmedia",
}


class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                ("BatteryLifeTime", ctypes.c_uint32), ("BatteryFullLifeTime", ctypes.c_uint32)]


def battery_status():
    """(percent, plugged_in) or None on a PC without a battery."""
    st = SYSTEM_POWER_STATUS()
    try:
        if not kernel32.GetSystemPowerStatus(ctypes.byref(st)):
            return None
    except Exception:
        return None
    if st.BatteryFlag == 128 or st.BatteryLifePercent == 255:
        return None
    return int(st.BatteryLifePercent), st.ACLineStatus == 1


def fixed_drives():
    drives = []
    try:
        mask = kernel32.GetLogicalDrives()
        for i in range(26):
            if mask & (1 << i):
                root = f"{chr(65 + i)}:\\"
                if kernel32.GetDriveTypeW(root) == 3:   # a normal hard drive / SSD
                    drives.append(root)
    except Exception:
        drives = ["C:\\"]
    return drives or ["C:\\"]


def disk_report():
    """[(drive, free_gb, total_gb)]"""
    out = []
    for d in fixed_drives():
        try:
            u = shutil.disk_usage(d)
            out.append((d[:2], u.free / 1e9, u.total / 1e9))
        except OSError:
            pass
    return out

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
#  Brains: Claude and local (Ollama / LM Studio)
# =====================================================================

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


def load_api_key():
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if key:
        return key
    path = os.path.join(DATA_DIR, API_KEY_FILE)
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read().strip()
    except OSError:
        return ""


MEMORY_FACTS = []     # things he remembers about you (saved in buddy_settings.json)
MAX_MEMORIES = 60


def prompt_context():
    now = datetime.now()
    lines = [f"Right now it is {now:%A, %B} {now.day}, {now:%Y}, {now:%I:%M %p}."]
    if MEMORY_FACTS:
        lines.append("What you remember about the user (use it naturally, don't recite it):")
        lines += ["- " + fact for fact in MEMORY_FACTS]
    return "\n".join(lines)


def system_prompt(brain, model, vision):
    who = "Underneath, you are Claude, made by Anthropic. " if brain == "claude" else ""
    prompt = SYSTEM_PROMPT.format(who=who, vision=VISION_ON if vision else VISION_OFF,
                                  context=prompt_context())
    if "qwen3" in model.lower():
        prompt += " /no_think"   # Qwen3: answer directly, skip long reasoning
    return prompt


_local_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _get_json(url, timeout=3):
    with _local_opener.open(url, timeout=timeout) as r:
        return json.load(r)


def pick_model(names):
    if LOCAL_MODEL:
        return LOCAL_MODEL
    chat = [n for n in names if "embed" not in n.lower()]
    qwen = [n for n in chat if "qwen" in n.lower()]
    qwen_vision = [n for n in qwen if looks_like_vision(n)]
    return (qwen_vision or qwen or chat or [None])[0]


def ollama_urls():
    urls = [OLLAMA_URL]
    host = os.environ.get("OLLAMA_HOST", "").strip()   # if you moved Ollama to another port
    if host:
        if not host.startswith("http"):
            host = "http://" + host
        host = host.replace("0.0.0.0", "127.0.0.1").rstrip("/")
        if host.count(":") < 2:
            host += ":11434"
        urls.insert(0, host)
    if "http://localhost:11434" not in urls:
        urls.append("http://localhost:11434")
    return urls


def find_local_model():
    """Look for Ollama, then LM Studio. Returns (server, model, kind, report).
    kind is "ollama" or "openai"; report explains what was tried, for error messages."""
    report = []
    for url in ollama_urls():
        try:
            data = _get_json(url + "/api/tags")
        except urllib.error.URLError as e:
            reason = getattr(e, "reason", e)
            if "refused" in str(reason).lower() or getattr(reason, "errno", None) in (10061, 111):
                report.append(f"Ollama at {url}: nothing is answering (Ollama isn't running?)")
            else:
                report.append(f"Ollama at {url}: {reason}")
            continue
        except Exception as e:
            report.append(f"Ollama at {url}: {e}")
            continue
        names = [m.get("name") or m.get("model", "") for m in data.get("models", [])]
        if not names:
            report.append(f"Ollama at {url} is running, but has no models. "
                          "Run: ollama pull qwen2.5")
            continue
        model = pick_model(names)
        if model:
            return url, model, "ollama", report
        report.append(f"Ollama at {url}: only embedding models installed ({', '.join(names)})")
    try:
        data = _get_json(LMSTUDIO_URL + "/models")
        names = [m.get("id", "") for m in data.get("data", [])]
        model = pick_model(names)
        if model:
            return LMSTUDIO_URL, model, "openai", report
        report.append("LM Studio is running, but no model is loaded")
    except Exception:
        report.append("LM Studio: not running")
    return None, None, None, report


def looks_like_vision(model):
    m = model.lower()
    return any(w in m for w in ("-vl", "vl:", "vl-", "_vl", "vision", "llava", "gemma3",
                                "minicpm-v", "moondream", "pixtral")) or m.endswith("vl")


def clean_reply(text):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"^.*?</think>", "", text, flags=re.S)
    return text.strip()


def parse_reply(text):
    """Pull {"say", "actions", "done"} out of the model's reply."""
    text = clean_reply(text)
    t = re.sub(r"```(?:json)?", "", text).strip()
    start, end = t.find("{"), t.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(t[start:end + 1])
            if isinstance(obj, dict):
                say = str(obj.get("say", "")).strip()
                acts = obj.get("actions") or []
                if not isinstance(acts, list):
                    acts = []
                acts = [a for a in acts if isinstance(a, dict) and a.get("type")]
                return say, acts, bool(obj.get("done", True))
        except ValueError:
            pass
    return text or "Woof?", [], True


def _http_json(opener, url, payload, headers, timeout):
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 method="POST", headers=headers)
    with opener.open(req, timeout=timeout) as r:
        return json.load(r)


def last_user_index(history):
    for i in range(len(history) - 1, -1, -1):
        if history[i]["role"] == "user":
            return i
    return -1


def ask_claude(api_key, history, vision, system=None):
    keep = last_user_index(history)
    messages = []
    for i, m in enumerate(history):
        if m["role"] == "user":
            content = []
            if m.get("image") and i == keep:
                content.append({"type": "image", "source": {
                    "type": "base64", "media_type": "image/png", "data": m["image"]}})
            text = m["text"] + (" [old screenshot removed]" if m.get("image") and i != keep else "")
            content.append({"type": "text", "text": text})
            messages.append({"role": "user", "content": content})
        else:
            messages.append({"role": "assistant", "content": m["text"]})
    data = _http_json(urllib.request.build_opener(), "https://api.anthropic.com/v1/messages", {
        "model": MODEL, "max_tokens": MAX_TOKENS,
        "system": system or system_prompt("claude", MODEL, vision), "messages": messages,
    }, {"x-api-key": api_key, "anthropic-version": "2023-06-01",
        "content-type": "application/json"}, 90)
    return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")


def ask_local(base, model, history, vision, kind="ollama", system=None):
    keep = last_user_index(history)
    prompt = system or system_prompt("local", model, vision)
    if system and "qwen3" in model.lower():
        prompt += " /no_think"
    if kind == "ollama":   # Ollama's own API: lets us give him a bigger memory
        messages = [{"role": "system", "content": prompt}]
        for i, m in enumerate(history):
            msg = {"role": m["role"],
                   "content": m["text"] + (" [old screenshot removed]"
                                           if m.get("image") and i != keep else "")}
            if m.get("image") and i == keep:
                msg["images"] = [m["image"]]
            messages.append(msg)
        data = _http_json(_local_opener, base + "/api/chat", {
            "model": model, "messages": messages, "stream": False,
            "options": {"num_ctx": LOCAL_CONTEXT, "num_predict": LOCAL_MAX_TOKENS},
        }, {"content-type": "application/json"}, 300)
        return (data.get("message") or {}).get("content") or ""
    messages = [{"role": "system", "content": prompt}]
    for i, m in enumerate(history):
        if m["role"] == "user" and m.get("image") and i == keep:
            messages.append({"role": "user", "content": [
                {"type": "text", "text": m["text"]},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + m["image"]}}]})
        else:
            text = m["text"] + (" [old screenshot removed]" if m.get("image") else "")
            messages.append({"role": m["role"], "content": text})
    data = _http_json(_local_opener, base + "/chat/completions", {
        "model": model, "messages": messages,
        "max_tokens": LOCAL_MAX_TOKENS, "stream": False,
    }, {"content-type": "application/json"}, 300)
    return data["choices"][0]["message"].get("content") or ""


def friendly_error(e, brain):
    if isinstance(e, urllib.error.HTTPError):
        try:
            err = json.loads(e.read()).get("error", "")
            detail = err.get("message", "") if isinstance(err, dict) else str(err)
        except Exception:
            detail = ""
        if brain == "claude" and e.code == 401:
            return "My API key isn't working. Paste a new one here in the chat box."
        if e.code == 429:
            return "Too many questions at once - give me a moment and try again."
        if brain == "local" and "image" in detail.lower():
            return ("This model can't look at pictures. Set SEND_SCREENSHOTS = False "
                    "or LOCAL_VISION = False at the top of my file. " + detail)
        return f"Something went wrong (error {e.code}). {detail}".strip()
    if brain == "local":
        return f"I lost touch with the AI on this PC. Is it still running? ({e})"
    return f"I couldn't reach Claude. Check your internet. ({e})"


# =====================================================================
#  Smooth drawing: anti-aliased windows with real see-through edges
# =====================================================================
#
# Tk's canvas on Windows draws hard, jagged edges, and its see-through colour key
# can't blend. SmoothCanvas looks like a Tk canvas to the rest of the program but
# only remembers what was drawn. After each change it paints everything with
# Pillow at several times the size, shrinks it (that's what smooths the edges),
# and hands the picture to Windows as a per-pixel-alpha layered window.

try:
    from PIL import Image, ImageDraw, ImageFont, ImageColor
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False

SMOOTH_SS = 3          # draw this many times bigger, then shrink
SMOOTH = False         # switched on when Buddy starts, if Pillow is here


def _color(value, default=None):
    if value is None:
        return default
    if value == "":
        return None
    try:
        return ImageColor.getrgb(value)
    except Exception:
        return default


def _chaikin(pts, closed, rounds=3):
    """Tk's smooth=True curve (a quadratic B-spline) - Chaikin's corner cutting converges to it."""
    if len(pts) < 3:
        return pts
    for _ in range(rounds):
        out = []
        n = len(pts)
        if closed:
            for i in range(n):
                a, b = pts[i], pts[(i + 1) % n]
                out.append((0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]))
                out.append((0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]))
        else:
            out.append(pts[0])
            for i in range(n - 1):
                a, b = pts[i], pts[i + 1]
                if i > 0:
                    out.append((0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]))
                if i < n - 2:
                    out.append((0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]))
                else:
                    out.append((0.5 * a[0] + 0.5 * b[0], 0.5 * a[1] + 0.5 * b[1]))
            out.append(pts[-1])
        pts = out
    return pts


def _is_emoji(ch):
    o = ord(ch)
    return (o >= 0x1F000 or 0x2600 <= o <= 0x27BF or 0x2B00 <= o <= 0x2BFF
            or o in (0xFE0F, 0x200D, 0x2122, 0x2139) or 0x2190 <= o <= 0x21FF
            or 0x2300 <= o <= 0x23FF)


class _Fonts:
    """Turns Tk font specs like ("Segoe UI", -12, "bold") into Pillow fonts."""
    cache = {}
    FILES = {
        ("segoe ui", False): ["segoeui.ttf"], ("segoe ui", True): ["segoeuib.ttf", "segoeui.ttf"],
        ("emoji", False): ["seguiemj.ttf"],
    }
    FALLBACK = {False: ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "Helvetica.ttc"],
                True: ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "Helvetica.ttc"]}

    @classmethod
    def dirs(cls):
        out = []
        windir = os.environ.get("WINDIR", r"C:\Windows")
        out.append(os.path.join(windir, "Fonts"))
        local = os.environ.get("LOCALAPPDATA")
        if local:
            out.append(os.path.join(local, "Microsoft", "Windows", "Fonts"))
        out += ["/usr/share/fonts/truetype/dejavu", "/System/Library/Fonts", "/Library/Fonts"]
        return out

    @classmethod
    def get(cls, family, px, bold, emoji=False):
        key = (family, px, bold, emoji)
        if key in cls.cache:
            return cls.cache[key]
        names = (cls.FILES.get(("emoji", False), []) if emoji else
                 cls.FILES.get((str(family).lower(), bold), []) + cls.FALLBACK[bold])
        font = None
        for name in names:
            for d in cls.dirs():
                path = os.path.join(d, name)
                if os.path.isfile(path):
                    try:
                        font = ImageFont.truetype(path, max(1, int(round(px))))
                        break
                    except Exception:
                        pass
            if font:
                break
        if font is None and not emoji:
            try:
                font = ImageFont.load_default(max(1, int(round(px))))
            except Exception:
                font = ImageFont.load_default()
        cls.cache[key] = font
        return font


def _parse_font(spec, ss=1):
    family, size, bold = "Segoe UI", -12, False
    if isinstance(spec, (tuple, list)) and spec:
        family = spec[0]
        if len(spec) > 1:
            size = int(spec[1])
        bold = any(str(s).lower() == "bold" for s in spec[2:])
    px = -size if size < 0 else size * 96 / 72 * DPI
    return family, px * ss, bold


class _TextLayout:
    """Word-wraps text the way Tk does and measures/draws it, emoji included."""

    def __init__(self, text, font_spec, width, ss):
        self.family, self.px, self.bold = _parse_font(font_spec, ss)
        self.font = _Fonts.get(self.family, self.px, self.bold)
        self.emoji = _Fonts.get(self.family, self.px * 0.92, False, emoji=True)
        asc, desc = self.font.getmetrics()
        self.line_h = asc + desc
        self.lines = []
        limit = width * ss if width else None
        for para in str(text).split("\n"):
            words = para.split(" ")
            cur = ""
            for w in words:
                trial = w if not cur else cur + " " + w
                if limit and cur and self.measure(trial) > limit:
                    self.lines.append(cur)
                    cur = w
                else:
                    cur = trial
            self.lines.append(cur)
        self.width = max([self.measure(l) for l in self.lines] or [0])
        self.height = self.line_h * len(self.lines)

    def runs(self, line):
        out, cur, cur_emoji = [], "", None
        for ch in line:
            e = _is_emoji(ch) and self.emoji is not None
            if cur and e != cur_emoji:
                out.append((cur, cur_emoji))
                cur = ""
            cur += ch
            cur_emoji = e
        if cur:
            out.append((cur, cur_emoji))
        return out

    def measure(self, line):
        total = 0
        for chunk, emo in self.runs(line):
            total += (self.emoji if emo else self.font).getlength(chunk)
        return total

    def draw(self, d, x, y, fill):
        for i, line in enumerate(self.lines):
            cx = x
            for chunk, emo in self.runs(line):
                f = self.emoji if emo else self.font
                if emo:
                    try:
                        d.text((cx, y + i * self.line_h + self.px * 0.05), chunk, font=f,
                               embedded_color=True)
                    except Exception:
                        d.text((cx, y + i * self.line_h), chunk, font=f, fill=fill)
                else:
                    d.text((cx, y + i * self.line_h), chunk, font=f, fill=fill)
                cx += f.getlength(chunk)


_ANCHOR = {"nw": (0, 0), "n": (0.5, 0), "ne": (1, 0), "w": (0, 0.5), "center": (0.5, 0.5),
           "e": (1, 0.5), "sw": (0, 1), "s": (0.5, 1), "se": (1, 1)}


class SmoothCanvas:
    """Stands in for a tk.Canvas on a window that shows smooth, see-through drawing."""

    def __init__(self, canvas, width, height):
        self._real = canvas
        self._w, self._h = int(width), int(height)
        self._items = {}            # id -> [kind, coords, options, tags]
        self._next = 1
        self._dirty = False
        self._scheduled = False
        self._hwnd = None
        self._presenter = None
        self._last_sig = None
        self._broken = False
        self._text_cache = {}
        self._box_cache = {}

    # --- anything we don't handle goes to the real canvas (pack, bind, configure...) ---
    def __getattr__(self, name):
        return getattr(self._real, name)

    # --- items ---
    def _add(self, kind, coords, kw):
        if len(coords) == 1 and isinstance(coords[0], (list, tuple)):
            coords = coords[0]
        coords = [float(v) for v in coords]
        tags = kw.pop("tags", ())
        if isinstance(tags, str):
            tags = (tags,)
        iid = self._next
        self._next += 1
        self._items[iid] = [kind, coords, kw, set(tags)]
        self._touch()
        return iid

    def create_line(self, *c, **kw):
        return self._add("line", c, kw)

    def create_oval(self, *c, **kw):
        return self._add("oval", c, kw)

    def create_polygon(self, *c, **kw):
        return self._add("poly", c, kw)

    def create_rectangle(self, *c, **kw):
        return self._add("rect", c, kw)

    def create_arc(self, *c, **kw):
        return self._add("arc", c, kw)

    def create_text(self, *c, **kw):
        return self._add("text", c, kw)

    def _ids(self, what):
        if what == "all":
            return list(self._items)
        if isinstance(what, int):
            return [what] if what in self._items else []
        if isinstance(what, str) and what.isdigit():
            return [int(what)] if int(what) in self._items else []
        return [i for i, it in self._items.items() if what in it[3]]

    def delete(self, *whats):
        for what in whats:
            for i in self._ids(what):
                self._items.pop(i, None)
        self._touch()

    def coords(self, what, *c):
        ids = self._ids(what)
        if not ids:
            return []
        if not c:
            return list(self._items[ids[0]][1])
        if len(c) == 1 and isinstance(c[0], (list, tuple)):
            c = c[0]
        for i in ids:
            self._items[i][1] = [float(v) for v in c]
        self._touch()

    def move(self, what, dx, dy):
        for i in self._ids(what):
            co = self._items[i][1]
            for k in range(len(co)):
                co[k] += dx if k % 2 == 0 else dy
        self._touch()

    def tag_raise(self, what, above=None):
        for i in self._ids(what):
            self._items[i] = self._items.pop(i)
        self._touch()

    def tag_lower(self, what, below=None):
        ids = self._ids(what)
        moved = {i: self._items.pop(i) for i in ids}
        rest = self._items
        self._items = dict(moved)
        self._items.update(rest)
        self._touch()

    def addtag_all(self, tag):
        for it in self._items.values():
            it[3].add(tag)

    def find_all(self):
        return tuple(self._items)

    def find_withtag(self, what):
        return tuple(self._ids(what))

    def itemconfigure(self, what, **kw):
        for i in self._ids(what):
            self._items[i][2].update(kw)
        self._touch()

    itemconfig = itemconfigure

    def bbox(self, what):
        boxes = []
        for i in self._ids(what):
            b = self._item_box(self._items[i], 1)
            if b:
                boxes.append(b)
        if not boxes:
            return None
        return (int(min(b[0] for b in boxes)), int(min(b[1] for b in boxes)),
                int(math.ceil(max(b[2] for b in boxes))), int(math.ceil(max(b[3] for b in boxes))))

    def _text_box(self, co, kw, ss):
        key = (kw.get("text", ""), repr(kw.get("font")), kw.get("width"), ss)
        lay = self._box_cache.get(key)
        if lay is None:
            lay = _TextLayout(kw.get("text", ""), kw.get("font"), kw.get("width"), ss)
            if len(self._box_cache) > 60:
                self._box_cache.clear()
            self._box_cache[key] = lay
        ax, ay = _ANCHOR.get(kw.get("anchor", "center"), (0.5, 0.5))
        x = co[0] * ss - lay.width * ax
        y = co[1] * ss - lay.height * ay
        return lay, (x, y, x + lay.width, y + lay.height)

    def _item_box(self, item, ss):
        kind, co, kw, _ = item
        if not co:
            return None
        if kind == "text":
            return self._text_box(co, kw, ss)[1]
        xs, ys = co[0::2], co[1::2]
        pad = float(kw.get("width", 1) or 1) / 2 + 1
        return (min(xs) * ss - pad * ss, min(ys) * ss - pad * ss,
                max(xs) * ss + pad * ss, max(ys) * ss + pad * ss)

    # --- painting ---
    def _touch(self):
        self._dirty = True
        if not self._scheduled:
            self._scheduled = True
            try:
                self._real.after_idle(self.flush)
            except Exception:
                self._scheduled = False

    def render(self, ss=SMOOTH_SS, bg=None):
        """Everything drawn so far as an RGBA picture the size of the window."""
        out = Image.new("RGBA", (self._w, self._h), bg or (0, 0, 0, 0))
        visible = [it for it in self._items.values() if it[2].get("state") != "hidden"]
        shapes = [it for it in visible if it[0] != "text"]
        # Shapes are drawn big and shrunk (smooth edges). Nearby shapes are grouped so
        # empty space between, say, Buddy and his speech bubble isn't drawn big for nothing.
        clusters = []
        for it in shapes:
            b = self._item_box(it, 1)
            if not b:
                continue
            for cl in clusters:
                cb = cl[0]
                if b[0] <= cb[2] + 4 and b[2] >= cb[0] - 4 and b[1] <= cb[3] + 4 and b[3] >= cb[1] - 4:
                    cl[0] = (min(cb[0], b[0]), min(cb[1], b[1]), max(cb[2], b[2]), max(cb[3], b[3]))
                    cl[1].append(it)
                    break
            else:
                clusters.append([b, [it]])
        merged = True
        while merged:          # clusters that grew into each other become one
            merged = False
            for i in range(len(clusters)):
                for j in range(i + 1, len(clusters)):
                    a, b = clusters[i][0], clusters[j][0]
                    if a[0] <= b[2] and a[2] >= b[0] and a[1] <= b[3] and a[3] >= b[1]:
                        clusters[i][0] = (min(a[0], b[0]), min(a[1], b[1]),
                                          max(a[2], b[2]), max(a[3], b[3]))
                        clusters[i][1] += clusters[j][1]
                        del clusters[j]
                        merged = True
                        break
                if merged:
                    break
        order = {id(it): n for n, it in enumerate(visible)}
        for box, items in clusters:
            x0, y0 = max(0, int(box[0]) - 2), max(0, int(box[1]) - 2)
            x1 = min(self._w, int(math.ceil(box[2])) + 2)
            y1 = min(self._h, int(math.ceil(box[3])) + 2)
            if x1 <= x0 or y1 <= y0:
                continue
            big = Image.new("RGBA", ((x1 - x0) * ss, (y1 - y0) * ss), (0, 0, 0, 0))
            d = ImageDraw.Draw(big)
            ox, oy = x0 * ss, y0 * ss
            for kind, co, kw, _ in sorted(items, key=lambda it: order[id(it)]):
                try:
                    self._paint(d, kind, [v * ss - (ox if k % 2 == 0 else oy)
                                          for k, v in enumerate(co)], kw, ss, co, ox, oy)
                except Exception:
                    pass
            small = big.reduce(ss) if ss > 1 else big
            out.alpha_composite(small, (x0, y0))
        # Text last, at normal size (fonts are already smooth), from a cache
        d = None
        for it in visible:
            if it[0] != "text":
                continue
            kind, co, kw, _ = it
            key = (kw.get("text", ""), repr(kw.get("font")), kw.get("width"), kw.get("fill"))
            sprite = self._text_cache.get(key)
            if sprite is None:
                lay = _TextLayout(kw.get("text", ""), kw.get("font"), kw.get("width"), 1)
                sprite = Image.new("RGBA", (int(math.ceil(lay.width)) + 2,
                                            int(math.ceil(lay.height)) + 2), (0, 0, 0, 0))
                lay.draw(ImageDraw.Draw(sprite), 0, 0, _color(kw.get("fill"), (0, 0, 0)))
                if len(self._text_cache) > 60:
                    self._text_cache.clear()
                self._text_cache[key] = sprite
            ax, ay = _ANCHOR.get(kw.get("anchor", "center"), (0.5, 0.5))
            x = int(round(co[0] - (sprite.width - 2) * ax))
            y = int(round(co[1] - (sprite.height - 2) * ay))
            if x < self._w and y < self._h and x + sprite.width > 0 and y + sprite.height > 0:
                out.alpha_composite(sprite, (max(x, 0), max(y, 0)),
                                    (max(-x, 0), max(-y, 0)))
        return out

    def _paint(self, d, kind, co, kw, ss, raw, ox, oy):
        pts = list(zip(co[0::2], co[1::2]))
        if kind == "line":
            fill = _color(kw.get("fill"), (0, 0, 0))
            if fill is None or len(pts) < 2:
                return
            if kw.get("smooth"):
                pts = _chaikin(pts, False)
            w = max(1.0, float(kw.get("width", 1)) * ss)
            d.line(pts, fill=fill, width=int(round(w)))
            r = w / 2
            if w >= 2.5:      # fill the little gaps Pillow leaves at the bends of thick lines
                for x, y in pts[1:-1]:
                    d.ellipse((x - r, y - r, x + r, y + r), fill=fill)
            if kw.get("capstyle", "round") == "round":
                for x, y in (pts[0], pts[-1]):
                    d.ellipse((x - r, y - r, x + r, y + r), fill=fill)
        elif kind in ("oval", "rect"):
            x1, y1, x2, y2 = co[:4]
            x1, x2 = sorted((x1, x2))
            y1, y2 = sorted((y1, y2))
            fill = _color(kw.get("fill"), None)
            outline = _color(kw.get("outline"), (0, 0, 0))
            w = float(kw.get("width", 1))
            if w <= 0:
                outline = None
            if x2 - x1 < 0.5 or y2 - y1 < 0.5:
                return
            shape = d.ellipse if kind == "oval" else d.rectangle
            if outline is not None:
                ow = max(1, int(round(w * ss)))
                shape((x1 - w * ss / 2, y1 - w * ss / 2, x2 + w * ss / 2, y2 + w * ss / 2),
                      fill=fill, outline=outline, width=ow)
            elif fill is not None:
                shape((x1, y1, x2, y2), fill=fill)
        elif kind == "poly":
            if len(pts) < 2:
                return
            if kw.get("smooth"):
                pts = _chaikin(pts, True)
            fill = _color(kw.get("fill"), (0, 0, 0))
            outline = _color(kw.get("outline"), None)
            if fill is not None and len(pts) >= 3:
                d.polygon(pts, fill=fill)
            if outline is not None:
                w = max(1, int(round(float(kw.get("width", 1)) * ss)))
                d.line(pts + [pts[0]], fill=outline, width=w)
                if w >= 3:
                    r = w / 2
                    for x, y in pts[::2]:
                        d.ellipse((x - r, y - r, x + r, y + r), fill=outline)
        elif kind == "arc":
            x1, y1, x2, y2 = co[:4]
            x1, x2 = sorted((x1, x2))
            y1, y2 = sorted((y1, y2))
            s, e = float(kw.get("start", 0)), float(kw.get("extent", 90))
            a, b = (-(s + e), -s) if e >= 0 else (-s, -(s + e))
            style = kw.get("style", "pieslice")
            w = max(1, int(round(float(kw.get("width", 1)) * ss)))
            if style == "arc":
                col = _color(kw.get("outline"), (0, 0, 0))
                if col is not None:
                    d.arc((x1, y1, x2, y2), a, b, fill=col, width=w)
            else:
                fill = _color(kw.get("fill"), None)
                col = _color(kw.get("outline"), (0, 0, 0))
                fn = d.pieslice if style == "pieslice" else d.chord
                fn((x1, y1, x2, y2), a, b, fill=fill, outline=col, width=w)
        elif kind == "text":
            lay, (x, y, _, _) = self._text_box(raw, kw, ss)
            lay.draw(d, x - ox, y - oy, _color(kw.get("fill"), (0, 0, 0)))

    def flush(self):
        self._scheduled = False
        if not self._dirty:
            return
        self._dirty = False
        sig = tuple((k, tuple(round(v, 2) for v in co), repr(sorted(kw.items())))
                    for k, co, kw, _ in self._items.values() if kw.get("state") != "hidden")
        if sig == self._last_sig:
            return                      # nothing changed since the last picture
        self._last_sig = sig
        if self._broken:
            self._replay()
            return
        try:
            img = self.render()
            if self._presenter is None:
                self._presenter = LayeredPresenter(self._real)
            self._presenter.show(img)
        except Exception as e:      # fall back to the classic Tk drawing for this window
            log_error(f"Smooth drawing didn't work, using the classic look: {e}")
            self._broken = True
            try:
                self._real.winfo_toplevel().attributes("-transparentcolor", KEY)
            except Exception:
                pass
            self._replay()

    def _replay(self):
        r = self._real
        r.delete("all")
        makers = {"line": r.create_line, "oval": r.create_oval, "poly": r.create_polygon,
                  "rect": r.create_rectangle, "arc": r.create_arc, "text": r.create_text}
        for kind, co, kw, tags in self._items.values():
            opts = dict(kw)
            if tags:
                opts["tags"] = tuple(tags)
            try:
                makers[kind](*co, **opts)
            except Exception:
                pass


class LayeredPresenter:
    """Shows an RGBA picture as a Windows layered window with per-pixel transparency."""

    def __init__(self, canvas):
        from ctypes import wintypes
        self.wt = wintypes
        self.u = ctypes.WinDLL("user32", use_last_error=True)
        self.g = ctypes.WinDLL("gdi32", use_last_error=True)
        u, g, vp = self.u, self.g, ctypes.c_void_p
        u.GetAncestor.argtypes, u.GetAncestor.restype = [vp, ctypes.c_uint], vp
        u.GetDC.argtypes, u.GetDC.restype = [vp], vp
        u.ReleaseDC.argtypes = [vp, vp]
        u.GetWindowLongW.argtypes, u.GetWindowLongW.restype = [vp, ctypes.c_int], ctypes.c_long
        u.SetWindowLongW.argtypes, u.SetWindowLongW.restype = [vp, ctypes.c_int, ctypes.c_long], ctypes.c_long
        u.UpdateLayeredWindow.argtypes = [vp, vp, vp, vp, vp, vp, ctypes.c_uint, vp, ctypes.c_uint]
        u.UpdateLayeredWindow.restype = ctypes.c_int
        g.CreateCompatibleDC.argtypes, g.CreateCompatibleDC.restype = [vp], vp
        g.CreateDIBSection.argtypes = [vp, vp, ctypes.c_uint, ctypes.POINTER(vp), vp, ctypes.c_uint]
        g.CreateDIBSection.restype = vp
        g.SelectObject.argtypes, g.SelectObject.restype = [vp, vp], vp
        g.DeleteObject.argtypes = [vp]
        g.DeleteDC.argtypes = [vp]
        self.canvas = canvas
        self.hwnd = u.GetAncestor(canvas.winfo_id(), 2)      # GA_ROOT: the real top window
        self.size = None
        self.memdc = self.bmp = self.old = None
        self.bits = vp()

    def _ensure(self, w, h):
        if self.size == (w, h):
            return
        self._free()

        class BIH(ctypes.Structure):
            _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_int32),
                        ("biHeight", ctypes.c_int32), ("biPlanes", ctypes.c_uint16),
                        ("biBitCount", ctypes.c_uint16), ("biCompression", ctypes.c_uint32),
                        ("biSizeImage", ctypes.c_uint32), ("biXPelsPerMeter", ctypes.c_int32),
                        ("biYPelsPerMeter", ctypes.c_int32), ("biClrUsed", ctypes.c_uint32),
                        ("biClrImportant", ctypes.c_uint32)]
        bih = BIH(ctypes.sizeof(BIH), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)   # top-down, 32-bit
        screen = self.u.GetDC(None)
        self.memdc = self.g.CreateCompatibleDC(screen)
        self.bmp = self.g.CreateDIBSection(screen, ctypes.byref(bih), 0,
                                           ctypes.byref(self.bits), None, 0)
        self.u.ReleaseDC(None, screen)
        if not self.bmp:
            raise OSError("couldn't make the drawing surface")
        self.old = self.g.SelectObject(self.memdc, self.bmp)
        self.size = (w, h)

    def _free(self):
        if self.memdc:
            if self.old:
                self.g.SelectObject(self.memdc, self.old)
            if self.bmp:
                self.g.DeleteObject(self.bmp)
            self.g.DeleteDC(self.memdc)
        self.memdc = self.bmp = self.old = None
        self.size = None

    def show(self, img):
        w, h = img.size
        self._ensure(w, h)
        style = self.u.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        if not style & WS_EX_LAYERED:
            self.u.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED)
        data = img.convert("RGBa").tobytes("raw", "BGRa")    # premultiplied, as Windows wants
        ctypes.memmove(self.bits, data, len(data))

        class SIZE(ctypes.Structure):
            _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]

        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        class BLEND(ctypes.Structure):
            _fields_ = [("op", ctypes.c_ubyte), ("flags", ctypes.c_ubyte),
                        ("alpha", ctypes.c_ubyte), ("fmt", ctypes.c_ubyte)]

        screen = self.u.GetDC(None)
        ok = self.u.UpdateLayeredWindow(self.hwnd, screen, None, ctypes.byref(SIZE(w, h)),
                                        self.memdc, ctypes.byref(POINT(0, 0)), 0,
                                        ctypes.byref(BLEND(0, 0, 255, 1)), 2)   # ULW_ALPHA
        self.u.ReleaseDC(None, screen)
        if not ok:
            raise OSError(f"UpdateLayeredWindow failed ({ctypes.get_last_error()})")


def smooth_canvas(win, width, height, **kw):
    """A drawing surface for one of Buddy's see-through windows.
    Smooth (anti-aliased, soft edges) when Pillow is available on Windows; otherwise the
    classic Tk canvas with a see-through colour key."""
    win.config(bg=KEY)
    real = tk.Canvas(win, width=width, height=height, bg=KEY, highlightthickness=0, **kw)
    if SMOOTH:
        return SmoothCanvas(real, width, height)
    win.attributes("-transparentcolor", KEY)
    return real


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

    def __init__(self, p, ow=0.75, line=None):
        self.p, self.ow, self.parts, self.line = p, ow, [], line

    def blob(self, xy, fill):
        self.parts.append(("blob", list(xy), fill))

    def oval(self, x1, y1, x2, y2, fill):
        self.parts.append(("oval", [x1, y1, x2, y2], fill))

    def draw(self):
        p, ow, line = self.p, self.ow, self.line or OUTLINE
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


class Buddy:
    def __init__(self):
        self.root = tk.Tk()
        self.root.report_callback_exception = (
            lambda *exc: log_error("".join(traceback.format_exception(*exc))))
        if os.path.isfile(ICON_FILE):
            try:
                self.root.iconbitmap(default=ICON_FILE)   # icon for his windows
            except tk.TclError:
                pass
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        global SMOOTH
        SMOOTH = HAVE_PIL and SMOOTH_EDGES
        self.c = smooth_canvas(self.root, W, H)
        self.c.pack()
        self.font = ("Segoe UI", -int(12 * S))
        self.zfont = ("Segoe UI", -int(9 * S), "bold")

        px, py = self.root.winfo_pointerxy()
        self.x, self.y = float(px), float(py)
        self.root.geometry(f"{W}x{H}+{int(self.x)}+{int(self.y)}")
        self.root.update_idletasks()
        self.make_click_through()
        if HIDE_FROM_SCREENSHOTS:
            hide_from_capture(user32.GetParent(self.root.winfo_id()))

        now = time.time()
        self.flip_x = self.flip_y = False
        self.facing_right = False
        self.visible = True
        self.keys_was = {}
        self.last_pointer = (px, py)
        self.last_move = now
        self.was_sleepy = False
        self.walk = 0.0
        self.phase = 0.0
        self.tip_index = -1
        self.msg = ""
        self.bubble_start = self.bubble_end = 0.0
        self.say(greeting(), BUBBLE_SECONDS, start=now + 0.4)
        self.next_popup = now + POPUP_EVERY
        self.next_topmost = now + 2

        # Brain and tasks
        self.history = []            # [{"role", "text", "image"}]
        self.ui = queue.Queue()      # messages from the task thread to the window
        self.thinking = False
        self.busy = False            # a task is running
        self.stop = threading.Event()
        self.approval_event = threading.Event()
        self.approval = None
        saved = load_settings()
        self.reminders = [r for r in saved.get("reminders", [])
                          if isinstance(r, dict) and "at" in r]   # survive restarts
        MEMORY_FACTS[:] = [f for f in saved.get("memory", []) if isinstance(f, str)]
        self.chat_open = False
        self.chat_hidden_for_task = False
        self.brain = BRAIN
        self.local = (None, None, None)    # (server, model, kind) once found

        # Sound
        self.sound = SOUND
        self.speaker = Speaker()
        self.listener = Listener(self.ui)
        self.listening = False
        self.wake = WakeWord(self.ui)
        self.next_wake_check = 0.0
        if WAKE_WORD:
            self.root.after(4000, self.wake.start)
        self.sounds = load_sounds()
        self.shake_until = 0.0
        self.panted = False
        self.spoken_request = False   # True when the current request came from Ctrl+Shift+M
        self.state = "follow"         # follow, to_bed, sleeping, waking, fetch, bring
        self.state_since = now

        # Personality
        self.anim = None              # {"name", "start", "end", "kind"} - a trick or idle move
        self.next_idle = now + 8
        self.resting = False
        self.petting = False
        self.pet_until = 0.0
        self.last_pant = 0.0
        self.ptr_hist = []            # recent pointer positions, for petting and throwing
        self.hearts = []
        self.next_heart = 0.0
        self.outfit = None            # set with /outfit in the chat box
        self.mouth_off = (DOG_W, 30 * S)
        self.mouth_at = (0.0, 0.0)
        self.ball = None
        self.bowl_request = False
        self.next_perch_try = 0.0
        self.perch_hwnd = None
        self.perch_x = None
        self.meter = None
        self.next_meter = 0.0
        self.music_level = 0.0
        self.music_on = False
        self.loud_since = self.quiet_since = 0.0
        self.own_sound_until = 0.0
        self.notes = []
        self.next_note = 0.0
        self.weather = None
        self.next_weather = now + 6
        self.cat = None
        self.idle_for = 0.0
        self.eat_until = 0.0
        self.load_needs(now)
        saved_b2 = load_settings()
        self.focus = None
        self.focus_day = saved_b2.get("focus_day", {}) if isinstance(saved_b2.get("focus_day"), dict) else {}
        self.bubble_queue = []
        self.next_bubble_at = 0.0
        self.todo = [i for i in saved_b2.get("todo", []) if isinstance(i, dict) and "text" in i]
        self.todo_win = None
        self.todo_order = []
        self.next_habit_check = 0.0
        self.active_since = None
        self.next_stretch = now + STRETCH_EVERY * 60
        self.next_water = now + WATER_EVERY * 60
        self.next_pc_check = now + 20
        self.next_disk_check = now + 60
        self.battery_warned = 100
        self.disk_warned = {}
        self.last_hello = saved_b2.get("last_hello", "")
        self.hello_pending = None
        self.update_info = None
        self.next_update_check = now + 90
        if self.missed_you:
            self.say("I missed you!! Where were you?", 4, start=now + 0.6)
        self.clip_busy = False
        self.clip_win = None
        self.wake_request = False     # set by clicking him
        self.bed_request = False      # set by clicking the bed
        self.clickable = False
        self.root.after(500, lambda: self.bark(2))

        self.build_chat()
        self.build_bed()
        self.build_ball()
        self.draw_bowl()
        self.set_friend()
        self.build_tray()
        self.settings_win = None
        self.next_flag_check = 0.0
        self.root.after(3000, self.first_run_setup)
        threading.Thread(target=build_app_index, daemon=True).start()
        self.root.after(2500, self.greet_after_update)
        self.root.after(9000, self.get_smooth_edges)

        self.tick()
        self.root.mainloop()

    def get_smooth_edges(self):
        """Running from the .py file without Pillow: fetch it quietly, so he's smooth next time."""
        if HAVE_PIL or FROZEN or not SMOOTH_EDGES:
            return

        def work():
            exe = sys.executable
            if exe.lower().endswith("pythonw.exe"):
                exe = exe[:-len("pythonw.exe")] + "python.exe"
            try:
                ok = subprocess.call([exe, "-m", "pip", "install", "--user", "--quiet", "pillow"],
                                     creationflags=0x08000000, timeout=300) == 0  # no console
            except Exception as e:
                log_error(f"Installing Pillow: {e}")
                ok = False
            if ok:
                self.ui.put(("bubble", "I just got smoother edges! You'll see them next time I start."))
        threading.Thread(target=work, daemon=True).start()

    def make_click_through(self):
        hwnd = user32.GetParent(self.root.winfo_id())
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        style |= WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)

    def say(self, msg, seconds, start=None):
        self.msg = msg
        self.bubble_start = time.time() if start is None else start
        self.bubble_end = self.bubble_start + seconds

    def say_reply(self, text):
        bubble = shorten(text, BUBBLE_MAX_CHARS)
        self.say(bubble, min(30, max(5, len(bubble) * 0.07)))
        if self.spoken_request:
            self.speak(text)          # you talked to him, so he talks back
        elif WOOF_WORDS.search(text):
            self.bark(1)              # typed chat: just a bark, no voice

    # ---------- sound ----------
    def bark(self, times=1):
        self.play("woof_woof" if times > 1 else "woof")

    def play(self, name):
        self.own_sound_until = time.time() + 3   # don't dance to his own barks
        """Play one of his sound effects (woof, woof_woof, yelp, howl, pant, shake)."""
        path = self.sounds.get(name)
        if self.sound == "off" or not path:
            return
        try:
            import winsound
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC
                               | winsound.SND_NODEFAULT)
        except Exception:
            pass

    def speak(self, text):
        """Bark if the reply has a woof in it, then read the rest aloud."""
        if self.sound == "off":
            return
        has_woof = bool(WOOF_WORDS.search(text))
        if self.sound == "bark":
            self.bark(2 if len(text) > 60 else 1)
            return
        words = speakable(text)[:600]
        if has_woof:
            self.bark(1)
        if words:
            delay = 450 if has_woof else 0
            self.root.after(delay, lambda: self.speaker.speak(words))

    def start_listening(self):
        if self.listening:
            return
        self.speaker.stop()
        self.listening = True
        self.bark(1)
        self.say("I'm listening...", 3600)
        # Start the microphone just after the bark, so he doesn't hear himself
        self.root.after(500, self.listener.listen)

    def check_wake_word(self, now):
        """Keep the 'Hey Buddy' listener running (or stopped) to match the setting."""
        if now < self.next_wake_check:
            return
        self.next_wake_check = now + 10
        if WAKE_WORD and not self.wake.alive() and self.wake.failures < 3:
            self.wake.failures += 1 if self.wake.proc is not None else 0
            self.wake.start()
        elif not WAKE_WORD and self.wake.alive():
            self.wake.stop()

    def on_wake(self, command):
        if not WAKE_WORD or self.listening or self.busy or not self.visible:
            return
        if self.state in ("sleeping", "to_bed"):
            self.wake_request = True
        if command and len(command.split()) >= 2:   # "Hey Buddy, open notepad" in one go
            self.bark(1)
            self.submit(command, by_voice=True)
        else:
            self.start_listening()

    def shutdown(self):
        try:
            self.save_needs()
        except Exception:
            pass
        if getattr(self, "wake", None):
            self.wake.stop()
        if getattr(self, "tray", None):
            self.tray.remove()
        self.speaker.close()
        self.listener.close()
        self.root.destroy()

    def next_tip(self):
        self.tip_index = (self.tip_index + 1) % len(TIPS)
        return TIPS[self.tip_index]

    def pressed_once(self, name, down):
        fired = down and not self.keys_was.get(name, False)
        self.keys_was[name] = down
        return fired

    # ---------- main loop ----------
    def tick(self):
        now = time.time()
        px, py = self.root.winfo_pointerxy()

        ctrl_shift = key_down(VK_CONTROL) and key_down(VK_SHIFT)
        if self.pressed_once("x", ctrl_shift and key_down(VK_X)) and self.busy:
            self.stop_task()
        # While he's working, ignore the other hotkeys so his own key presses
        # can't trigger them.
        if not self.busy:
            if ctrl_shift and key_down(VK_Q):
                self.shutdown()
                return
            if self.pressed_once("m", ctrl_shift and key_down(VK_M)):
                self.start_listening()
            if self.pressed_once("h", ctrl_shift and key_down(VK_H)):
                self.toggle()
            if self.pressed_once("b", ctrl_shift and key_down(VK_B)) and self.visible:
                self.throw_ball()
            if self.pressed_once("e", ctrl_shift and key_down(VK_E)):
                self.clip_start()
            if self.pressed_once("space", ctrl_shift and key_down(VK_SPACE)):
                if self.chat_open:
                    self.close_chat()
                else:
                    self.open_chat(px, py)

        self.process_ui(now)
        self.check_timers(now)
        self.check_show_flag(now)
        self.check_wake_word(now)

        if self.visible:
            self.update(now, px, py)
            self.update_ball(now)
            if self.cat is not None:
                self.cat.update(now)
        self.check_weather(now)
        self.check_focus(now)
        self.check_habits(now)
        self.check_pc(now)
        self.check_hello(now)
        self.check_updates_due(now)
        self.run_bubble_queue(now)
        self.root.after(16, self.tick)

    def toggle(self):
        self.visible = not self.visible
        if self.visible:
            self.root.deiconify()
            self.root.update_idletasks()
            self.make_click_through()
            self.root.attributes("-topmost", True)
            if self.bed is not None:
                self.bed.deiconify()
                self.root.lift()
        else:
            self.root.withdraw()
            if self.bed is not None:
                self.bed.withdraw()
        if self.cat is not None:
            self.cat.hide(not self.visible)

    def update(self, now, px, py):
        moved = (px, py) != self.last_pointer
        if moved:
            self.last_pointer = (px, py)
            # Hovering over or dragging the bed doesn't wake him
            if not (self.bed_dragging or self.pointer_on_bed(px, py)):
                self.last_move = now
        self.ptr_hist = [h for h in self.ptr_hist if now - h[0] < 0.9] + [(now, px, py)]
        self.check_petting(now, px, py)
        self.check_music(now)
        self.tick_needs(now)

        busy = self.chat_open or self.thinking or self.busy or self.listening
        moved_since = self.last_move > self.state_since
        mood = current_mood()
        nap_after = SLEEP_SECONDS * (0.5 if mood == "sleepy" else 1)

        # ---- tricks and idle moves ----
        if self.anim and now >= self.anim["end"]:
            if self.anim["name"] == "roll":
                self.facing_right = not self.facing_right
            self.anim = None
        idle_for = now - self.last_move
        self.idle_for = idle_for
        if self.anim and self.anim["kind"] == "idle" and (
                idle_for < 0.2 or self.state not in ("follow", "perched")):
            self.anim = None   # you moved: he snaps out of it
        focusing = bool(self.focus and self.focus["phase"] == "work")
        if (IDLE_TRICKS and self.state == "follow" and not busy and not self.anim and not focusing
                and not self.petting and not self.dancing and idle_for > 3 and self.walk < 0.1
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
        woken = clicked_awake if self.bed is not None else (busy or moved_since)
        bowl_call, self.bowl_request = self.bowl_request, False
        if self.state in ("follow", "perched"):
            idle_nap = (BED_WHEN_IDLE or self.bed is None) and not busy and \
                not self.petting and not self.dancing and idle_for > nap_after
            if self.bed_request or idle_nap:
                self.state = "to_bed" if self.bed is not None else "sleeping"
                self.state_since = now
                self.anim = None
                self.bubble_end = min(self.bubble_end, now)   # hide bubble
            elif bowl_call or (self.state == "follow" and NEEDS and self.bowl_food > 0
                               and self.fullness < 35 and idle_for > 4 and not busy
                               and self.bed is not None and not self.anim):
                self.state, self.state_since = "to_bowl", now
                self.anim = None
            elif (self.state == "follow" and PERCH and not busy and not self.petting and not focusing
                  and not self.anim and idle_for > PERCH_AFTER and now > self.next_perch_try):
                self.next_perch_try = now + 15
                hwnd = user32.GetForegroundWindow()
                if perch_window_ok(hwnd):
                    self.perch_hwnd = hwnd
                    self.perch_x = None
                    self.state, self.state_since = "to_perch", now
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
        elif self.state in ("to_perch", "perched", "to_bowl"):
            if self.last_move > self.state_since or busy:
                self.state, self.state_since = "follow", now
        elif self.state == "eating":
            if now >= self.eat_until:
                self.finish_eating(now)
        sleepy = self.state == "sleeping"
        if self.bed is not None:   # he can be clicked only while he's (going) to bed
            self.set_clickable(self.state in ("to_bed", "sleeping"))

        if self.thinking:
            self.msg = "Hmm" + "." * (int(now * 3) % 4)
            self.bubble_end = max(self.bubble_end, now + 1)
        elif (self.state == "follow" and not busy and not self.anim and now >= self.next_popup
              and now > self.bubble_end and not focusing and not self.bubble_queue):
            self.say(self.needs_line() or self.next_tip(), BUBBLE_SECONDS)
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

        def place_dog(dog_left, dog_top):   # window position for a given dog-box corner
            self.set_flips(dog_left - MARGIN + W > vx + vw, dog_top - MARGIN + H > vy + vh)
            left, top = self.dog_box()
            return dog_left - left, dog_top - top

        going_to_bed = self.state == "to_bed" or (self.in_bed and self.state in ("sleeping", "waking"))
        snapped = False   # True when he's glued to something (bed, window edge, bowl)
        if going_to_bed:
            bx, by = self.bed_pos
            tx, ty = place_dog(bx + (BED_W - DOG_W) / 2, by + BED_H * 0.78 - DOG_H)
            snapped = self.state != "to_bed"
        elif self.state in ("to_bowl", "eating") and self.bed is not None:
            bx, by = self.bed_pos
            tx, ty = place_dog(bx + BED_W + BOWL_W * 0.5 - DOG_W + 1 * S,
                               by + BED_H * 0.95 - DOG_H)
            snapped = self.state == "eating"
        elif self.state in ("to_perch", "perched"):
            rect = perch_window_ok(self.perch_hwnd)
            if not rect:   # window moved off, closed, minimised or maximised: hop down
                self.state, self.state_since = "follow", now
                flips_for(px, py)
                tx, ty = beside(px, py)
            else:
                left_, top_, right_, _ = rect
                if self.perch_x is None:
                    self.perch_x = min(max(px - self.dog_box()[0], 30 * S), right_ - left_ - 80 * S)
                tx, ty = place_dog(left_ + self.perch_x, top_ - 38.6 * S)
                snapped = self.state == "perched"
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
        if self.state in ("to_bed", "to_perch", "to_bowl"):   # a calm stroll there
            dist = math.hypot(tx - self.x, ty - self.y)
            step = BED_WALK_SPEED * S * (0.7 if mood == "sleepy" or self.happiness < 30 else 1)
            if self.state == "to_perch":
                step *= 1.6
            if dist <= step:
                self.x, self.y = tx, ty
                if self.state == "to_bed":
                    self.state, self.in_bed = "sleeping", True
                elif self.state == "to_perch":
                    self.state = "perched"
                    if random.random() < 0.3:
                        self.say("Nice view from up here!", 3)
                else:
                    self.start_eating(now)
                self.state_since = now
            else:
                self.x += (tx - self.x) / dist * step
                self.y += (ty - self.y) / dist * step
        elif snapped:                    # carried along by the bed / window
            self.x, self.y = tx, ty
        elif frozen and self.state == "follow":
            pass                         # holding still for pets / a trick
        else:                            # following the pointer (or chasing the ball)
            speed_k = 0.35 if self.state == "fetch" else FOLLOW_SPEED
            if self.happiness < 30 and self.state == "follow":
                speed_k *= 0.6           # a bit mopey
            mx, my = (tx - self.x) * speed_k, (ty - self.y) * speed_k
            d = math.hypot(mx, my)
            cap = RUN_SPEED * S
            if d > cap:
                mx, my = mx / d * cap, my / d * cap
            self.x += mx
            self.y += my
        if self.anim and self.anim["name"] == "moonwalk" and self.state == "follow":
            self.x += (-1 if self.facing_right else 1) * 1.1 * S   # glide backwards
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
        speed = 0 if snapped else math.hypot(dx, self.y - old_y)
        if self.anim and self.anim["name"] == "moonwalk":
            speed = 1.6 * S
        self.phase += speed / (2.5 * S)
        self.walk += (min(1.0, speed / (2 * S)) - self.walk) * 0.2
        # Face the way he's running; when standing, face the pointer
        if self.state == "eating":
            self.facing_right = True
        elif abs(dx) > 0.6 * S and speed and not (self.anim and self.anim["name"] == "moonwalk"):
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

    # ---------- music ----------
    def check_music(self, now):
        if not DANCE or now < self.next_meter:
            return
        self.next_meter = now + 0.08
        if self.meter is None:
            self.meter = AudioMeter()
        level = self.meter.level() if now > self.own_sound_until else 0.0
        self.music_level += (level - self.music_level) * 0.35
        if level > 0.015:
            self.loud_since = self.loud_since or now
            self.quiet_since = 0.0
        else:
            self.quiet_since = self.quiet_since or now
            self.loud_since = 0.0
        if not self.music_on and self.loud_since and now - self.loud_since > 1.5:
            self.music_on = True
            if self.state == "follow" and random.random() < 0.5:
                self.say(random.choice(["Ooh, I love this song!", "Dance party!",
                                        "*wiggles to the beat*"]), 3)
        elif self.music_on and self.quiet_since and now - self.quiet_since > 2.5:
            self.music_on = False

    @property
    def dancing(self):
        return (DANCE and self.music_on and self.state in ("follow", "perched")
                and not self.anim and not self.petting and self.idle_for > 1.5)

    def wake_up(self, now, quietly=False):
        self.state, self.state_since = "waking", now
        self.last_move = now   # a fresh start, so he doesn't head straight back to bed
        if not quietly:
            self.say("I'm awake!", 2.5)
        self.play("shake")
        self.shake_until = now + 1.3

    # ---------- personality ----------
    def start_anim(self, name, kind="trick", now=None):
        now = time.time() if now is None else now
        if self.state in ("sleeping", "to_bed", "waking") and kind == "trick":
            self.state, self.in_bed = "follow", False
        self.anim = {"name": name, "start": now, "end": now + TRICK_TIME.get(name, 2.0),
                     "kind": kind}
        if kind == "trick":
            self.last_move = now
            if name != "eat":
                self.count("tricks", play=1, happy=2)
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
        locked = {t: need for t, need in UNLOCKS}
        if name == "fetch":
            self.throw_ball(from_dog=True)
        elif name == "treat":
            self.give_treat()
        elif name == "feed":
            self.fill_bowl() if self.bed is not None else self.give_treat()
        elif name == "stats":
            self.log_add("buddy", "Buddy: ", self.stats_text())
            self.say(f"I'm {needs_words(self.happiness, 'happy')} and "
                     f"{needs_words(self.fullness, 'full')}!" if NEEDS else "I'm great!", 4)
        elif name in locked and name not in self.learned:
            self.say(f"I'm still learning that one! ({self.play_points}/{locked[name]} "
                     "play points)", 4)
        elif name in TRICK_TIME:
            self.start_anim(name)
        else:
            self.say("I don't know that one yet!", 3)

    def outfit_now(self):
        kind = self.outfit or OUTFIT
        if kind != "auto":
            return kind
        season = seasonal_outfit()
        if season == "party":
            return season
        w = self.weather if WEATHER else None
        fresh = w and time.time() - w.get("at", 0) < 3 * 3600
        if fresh and w["kind"] in ("rain", "storm"):
            return "rainhat"
        if fresh and w["kind"] == "snow":
            return "beanie"
        if season not in ("none", "sunglasses"):
            return season
        if fresh and w["temp_c"] >= 27 and w["kind"] == "clear" and w["is_day"]:
            return "sunglasses"
        return season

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
                self.count("pets", play=1, happy=3)

    # ---------- the ball ----------
    def build_ball(self):
        self.ball_win = None
        b = tk.Toplevel(self.root)
        b.overrideredirect(True)
        b.attributes("-topmost", True)
        cv = smooth_canvas(b, BALL_PX, BALL_PX)
        cv.pack()
        c, r = BALL_PX / 2, BALL_R
        cv.create_oval(c - r, c - r, c + r, c + r, fill="#D4E23A", outline="#8FA11A", width=S)
        cv.create_arc(c - r * 1.6, c - r * 0.9, c + r * 0.2, c + r * 0.9, start=-50, extent=100,
                      style="arc", outline="white", width=1.2 * S)
        cv.create_arc(c - r * 0.2, c - r * 0.9, c + r * 1.6, c + r * 0.9, start=130, extent=100,
                      style="arc", outline="white", width=1.2 * S)
        b.geometry(f"{BALL_PX}x{BALL_PX}+0+0")
        b.update_idletasks()
        hwnd = user32.GetParent(b.winfo_id())
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT
                              | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)
        if HIDE_FROM_SCREENSHOTS:
            hide_from_capture(hwnd)
        b.withdraw()
        self.ball_win = b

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
            self.count("fetches", play=2, happy=5)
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

    def check_timers(self, now):
        due = [r for r in self.reminders if now >= r["at"]]
        if not due:
            return
        for r in due:
            self.reminders.remove(r)
            late = now - r["at"] > 120   # it went off while Buddy was closed
            text = r.get("text", "")
            if r.get("kind") == "timer":
                msg = f"Time's up!{f' ({text})' if text else ''} Awoooo!"
            elif late:
                msg = f"While I was away, you had a reminder: {text} ({nice_time(r['at'])})"
            else:
                msg = f"Reminder: {text}! Awoooo!"
            self.say(msg, 15)
            self.log_add("buddy", "Buddy: ", msg)
        self.play("howl")
        if self.state in ("sleeping", "to_bed"):
            self.wake_request = True
        self.last_move = now
        self.save_reminders()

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

    def remember(self, fact):
        if not fact:
            return
        if fact.lower() not in (f.lower() for f in MEMORY_FACTS):
            MEMORY_FACTS.append(fact)
            del MEMORY_FACTS[:-MAX_MEMORIES]
            self.save_memory()
        self.log_add("note", "", f"I'll remember: {fact}")

    def forget(self, fact):
        words = [w for w in re.findall(r"[a-z0-9']+", fact.lower()) if len(w) > 2]
        if fact.lower() in ("all", "everything"):
            gone = list(MEMORY_FACTS)
        else:
            gone = [f for f in MEMORY_FACTS if fact.lower() in f.lower()
                    or (words and sum(w in f.lower() for w in words) >= max(1, len(words) // 2 + 1))]
        for f in gone:
            MEMORY_FACTS.remove(f)
        self.save_memory()
        self.log_add("note", "", "Forgot: " + "; ".join(gone) if gone
                     else "I couldn't find that in my memory.")

    def save_memory(self):
        data = load_settings()
        data["memory"] = list(MEMORY_FACTS)
        save_settings(data)

    # ---------- the bed ----------
    def build_bed(self):
        self.bed = None
        self.bed_dragging = False
        self.in_bed = False
        if not BED:
            return
        b = tk.Toplevel(self.root)
        b.overrideredirect(True)
        b.attributes("-topmost", True)
        cv = smooth_canvas(b, BED_WIN_W, BED_H, cursor="fleur")
        cv.pack()
        draw_bed(cv, 0, 0, "back")
        draw_bed(cv, 0, 0, "front")
        cv.addtag_all("all_bed")
        self.bed_front_ids = cv.find_all()[-6:]   # the front lip + paw print
        self.bed_canvas = cv

        saved = load_settings()
        vx, vy, vw, vh = virtual_screen()
        if "bed_x" in saved and "bed_y" in saved:
            x, y = int(saved["bed_x"]), int(saved["bed_y"])
        else:   # bottom-right corner, just above the taskbar
            _, _, right, bottom = work_area()
            x, y = int(right - BED_W - 40 * S), int(bottom - BED_H - 16 * S)
        x = min(max(x, vx), vx + vw - BED_WIN_W)
        y = min(max(y, vy), vy + vh - BED_H)
        self.bed_pos = (x, y)
        b.geometry(f"{BED_WIN_W}x{BED_H}+{x}+{y}")
        b.update_idletasks()

        hwnd = user32.GetParent(b.winfo_id())
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)
        if HIDE_FROM_SCREENSHOTS:
            hide_from_capture(hwnd)

        cv.bind("<ButtonPress-1>", self.bed_press)
        cv.bind("<B1-Motion>", self.bed_drag)
        cv.bind("<ButtonRelease-1>", self.bed_release)
        self.c.bind("<ButtonRelease-1>", self.buddy_clicked)
        self.bed = b
        self.root.lift()   # Buddy stays in front of his bed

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
        elif e.x > BED_W:            # clicked the food bowl
            self.fill_bowl()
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

    def set_clickable(self, on):
        """Normally clicks pass straight through him. In bed, he can be clicked."""
        if on == self.clickable:
            return
        self.clickable = on
        hwnd = user32.GetParent(self.root.winfo_id())
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        style = style & ~WS_EX_TRANSPARENT if on else style | WS_EX_TRANSPARENT
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
        self.c.configure(cursor="hand2" if on else "")

    def pointer_on_bed(self, px, py):
        if self.bed is None:
            return False
        x, y = self.bed_pos
        return x <= px <= x + BED_WIN_W and y <= py <= y + BED_H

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

    # ---------- tray menu ----------
    def build_tray(self):
        self.tray = None
        try:
            # Thread-safe: the tray only queues the click; Buddy handles it in his next frame
            self.tray = Tray(self.tray_items, lambda cmd: self.ui.put(("tray", cmd)))
        except Exception as e:
            log_error(f"Tray icon failed: {e}")

    def tray_items(self):
        in_bed = self.state in ("to_bed", "sleeping")
        return [
            (1, "Hide Buddy" if self.visible else "Show Buddy", False),
            (2, "Chat with Buddy\tCtrl+Shift+Space", False),
            (3, "Settings...", False),
            None,
            (4, "Wake up" if in_bed else "Send to bed", False),
            (5, "Throw the ball\tCtrl+Shift+B", False),
            (11, "Give a treat", False),
            (12, "Fill the food bowl", False),
            (13, "How is Buddy?", False),
            None,
            (14, "Stop focus timer" if self.focus else f"Start focus ({FOCUS_MINUTES} min)", False),
            (15, "To-do list...", False),
            (16, "My day", False),
            None,
            (17, f"Update to {self.update_info[0]}" if self.update_info else "Check for updates",
             False),
            None,
            (6, "Start with Windows", starts_with_windows()),
            None,
            (9, "Quit Buddy", False),
        ]

    def tray_command(self, cmd):
        if cmd == 1:
            self.toggle()
        elif cmd == 2:
            if not self.visible:
                self.toggle()
            px, py = self.root.winfo_pointerxy()
            self.open_chat(px - int(420 * S), py - int(460 * S))
        elif cmd == 3:
            self.open_settings()
        elif cmd == 4:
            if self.state in ("to_bed", "sleeping"):
                self.wake_request = True
            else:
                self.go_to_bed()
        elif cmd == 5:
            if not self.visible:
                self.toggle()
            self.throw_ball(from_dog=True)
        elif cmd == 11:
            self.give_treat()
        elif cmd == 12:
            self.fill_bowl()
        elif cmd == 14:
            reply = self.stop_focus() if self.focus else self.start_focus(FOCUS_MINUTES)
            self.log_add("buddy", "Buddy: ", reply)
            self.say(reply, 5)
        elif cmd == 15:
            self.open_todo_window()
        elif cmd == 17:
            self.install_update()
        elif cmd == 16:
            self.briefing()
        elif cmd == 13:
            self.tray_command(2)
            self.do_trick("stats")
        elif cmd == 6:
            on = not starts_with_windows()
            threading.Thread(target=set_start_with_windows, args=(on,), daemon=True).start()
            self.say("I'll start with Windows!" if on else "Okay, I won't start with Windows.", 3)
        elif cmd == 9:
            self.shutdown()

    def check_show_flag(self, now):
        """Opening Buddy while he's already running just brings him back."""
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

    def first_run_setup(self):
        """The first time Buddy runs, put shortcuts on the desktop and in the Start menu."""
        data = load_settings()
        if data.get("shortcuts_made") or FROZEN:   # the installer already made shortcuts
            return

        def work():
            paths = shortcut_paths()
            made = [name for name in ("desktop", "start_menu") if make_shortcut(paths[name])]
            data2 = load_settings()
            data2["shortcuts_made"] = True
            save_settings(data2)
            if made:
                self.ui.put(("note", "I put a \"Pointer Buddy\" shortcut on your desktop and in "
                                     "the Start menu - use it to open me any time. I'm also by "
                                     "the clock (bottom right): right-click my icon for options."))
                self.ui.put(("bubble", "I made you a desktop shortcut! Woof!"))

        threading.Thread(target=work, daemon=True).start()

    # ---------- settings window ----------
    def open_settings(self):
        if getattr(self, "settings_win", None) is not None:
            try:
                self.settings_win.deiconify()
                self.settings_win.lift()
                self.force_focus(self.settings_win)
                return
            except tk.TclError:
                self.settings_win = None
        from tkinter import ttk

        w = tk.Toplevel(self.root)
        self.settings_win = w
        w.title("Buddy settings")
        w.attributes("-topmost", True)
        w.resizable(False, False)
        w.configure(bg=CHAT_BG)
        w.protocol("WM_DELETE_WINDOW", self.close_settings)
        pad = int(10 * S)
        font = ("Segoe UI", -int(13 * S))
        small = ("Segoe UI", -int(11 * S))
        style = ttk.Style(w)
        style.configure("TNotebook.Tab", font=font, padding=(int(10 * S), int(4 * S)))
        style.configure("TLabel", font=font)
        style.configure("TCheckbutton", font=font)
        style.configure("TRadiobutton", font=font)
        style.configure("TButton", font=font)
        style.configure("Note.TLabel", font=small, foreground="#777777")

        g = globals()
        v = {   # one Tk variable per setting
            "OUTFIT": tk.StringVar(value=g["OUTFIT"]),
            "BIRTHDAY": tk.StringVar(value=g["BIRTHDAY"]),
            "SCALE": tk.DoubleVar(value=g["SCALE"]),
            "FOLLOW_SPEED": tk.DoubleVar(value=g["FOLLOW_SPEED"]),
            "SLEEP_SECONDS": tk.IntVar(value=int(g["SLEEP_SECONDS"])),
            "BED": tk.BooleanVar(value=g["BED"]),
            "BED_WHEN_IDLE": tk.BooleanVar(value=g["BED_WHEN_IDLE"]),
            "IDLE_TRICKS": tk.BooleanVar(value=g["IDLE_TRICKS"]),
            "MOODS": tk.BooleanVar(value=g["MOODS"]),
            "TIPS": tk.BooleanVar(value=g["POPUP_EVERY"] < 10 ** 6),
            "BRAIN": tk.StringVar(value=self.brain),
            "MODEL": tk.StringVar(value=g["MODEL"]),
            "SEND_SCREENSHOTS": tk.BooleanVar(value=g["SEND_SCREENSHOTS"]),
            "ASK_BEFORE_ACTING": tk.BooleanVar(value=g["ASK_BEFORE_ACTING"]),
            "SOUND": tk.StringVar(value=self.sound),
            "VOICE_NAME": tk.StringVar(value=g["VOICE_NAME"]),
            "VOICE_RATE": tk.IntVar(value=int(g["VOICE_RATE"])),
            "VOICE_PITCH": tk.StringVar(value=g["VOICE_PITCH"]),
            "STARTUP": tk.BooleanVar(value=starts_with_windows()),
            "WAKE_WORD": tk.BooleanVar(value=g["WAKE_WORD"]),
            "INSTANT_COMMANDS": tk.BooleanVar(value=g["INSTANT_COMMANDS"]),
            "LOOK": tk.StringVar(value=g["LOOK"]),
            "FUR": tk.StringVar(value=g["FUR"]),
            "EAR": tk.StringVar(value=g["EAR"]),
            "CREAM": tk.StringVar(value=g["CREAM"]),
            "COLLAR": tk.StringVar(value=g["COLLAR"]),
            "EYE_IRIS": tk.StringVar(value=g["EYE_IRIS"]),
            "EAR_STYLE": tk.StringVar(value=g["EAR_STYLE"]),
            "SPOTS": tk.BooleanVar(value=g["SPOTS"]),
            "SMOOTH_EDGES": tk.BooleanVar(value=g["SMOOTH_EDGES"]),
            "PERCH": tk.BooleanVar(value=g["PERCH"]),
            "DANCE": tk.BooleanVar(value=g["DANCE"]),
            "NEEDS": tk.BooleanVar(value=g["NEEDS"]),
            "WEATHER": tk.BooleanVar(value=g["WEATHER"]),
            "WEATHER_CITY": tk.StringVar(value=g["WEATHER_CITY"]),
            "TEMP_UNIT": tk.StringVar(value=g["TEMP_UNIT"]),
            "FRIEND": tk.StringVar(value=g["FRIEND"]),
        }
        self.settings_vars = v
        key_var = tk.StringVar()

        nb = ttk.Notebook(w)
        nb.pack(fill="both", expand=True, padx=pad, pady=(pad, 0))

        def tab(title):
            f = tk.Frame(nb, bg=CHAT_BG, padx=pad, pady=pad)
            nb.add(f, text=title)
            f.grid_columnconfigure(1, weight=1)
            return f

        def row(f, r, label, widget, note=None):
            ttk.Label(f, text=label, background=CHAT_BG).grid(row=r, column=0, sticky="w",
                                                              pady=int(4 * S), padx=(0, pad))
            widget.grid(row=r, column=1, sticky="ew", pady=int(4 * S))
            if note:
                ttk.Label(f, text=note, style="Note.TLabel", background=CHAT_BG).grid(
                    row=r, column=2, sticky="w", padx=(pad, 0))

        def check(f, r, text, var):
            ttk.Checkbutton(f, text=text, variable=var).grid(row=r, column=0, columnspan=3,
                                                             sticky="w", pady=int(3 * S))

        def slider(f, var, lo, hi, step):
            return tk.Scale(f, variable=var, from_=lo, to=hi, resolution=step,
                            orient="horizontal", bg=CHAT_BG, highlightthickness=0,
                            length=int(220 * S), font=small)

        # -- Buddy tab --
        t = tab("Buddy")
        row(t, 0, "Outfit", ttk.Combobox(t, textvariable=v["OUTFIT"], state="readonly", font=font,
                                         values=["auto", "none", "santa", "party", "witch",
                                                 "sunglasses", "flowers"]), "auto = by season")
        row(t, 1, "Your birthday", ttk.Entry(t, textvariable=v["BIRTHDAY"], font=font),
            "MM-DD, e.g. 07-14")
        row(t, 2, "Size", slider(t, v["SCALE"], 0.6, 2.0, 0.1), "after restart")
        row(t, 3, "Follow speed", slider(t, v["FOLLOW_SPEED"], 0.05, 1.0, 0.05), "low = floaty")
        row(t, 4, "Nap after (seconds)", slider(t, v["SLEEP_SECONDS"], 10, 600, 10))
        check(t, 5, "He has a bed (after restart)", v["BED"])
        check(t, 6, "Goes to bed by himself when I'm idle", v["BED_WHEN_IDLE"])
        check(t, 7, "Does little tricks on his own", v["IDLE_TRICKS"])
        check(t, 8, "Moods by time of day (sleepy at night, bouncy in the morning)", v["MOODS"])
        check(t, 9, "Shows tips now and then", v["TIPS"])

        # -- Looks tab --
        t = tab("Looks")
        from tkinter import colorchooser
        swatches = {}

        def pick(name):
            chosen = colorchooser.askcolor(color=v[name].get(), parent=w,
                                           title="Pick a colour")[1]
            if chosen:
                v[name].set(chosen)
                v["LOOK"].set("Custom")
                swatches[name].configure(bg=chosen)

        def use_preset(event=None):
            preset = LOOK_PRESETS.get(v["LOOK"].get())
            if not preset:
                return
            for key, val in preset.items():
                v[key].set(val)
                if key in swatches:
                    swatches[key].configure(bg=val)

        preset_box = ttk.Combobox(t, textvariable=v["LOOK"], state="readonly", font=font,
                                  values=list(LOOK_PRESETS) + ["Custom"])
        preset_box.bind("<<ComboboxSelected>>", use_preset)
        row(t, 0, "Breed", preset_box, "pick one, then tweak")
        for i, (name, label) in enumerate((("FUR", "Fur"), ("EAR", "Ears and spots"),
                                           ("CREAM", "Chest and muzzle"), ("COLLAR", "Collar"),
                                           ("EYE_IRIS", "Eyes"))):
            sw = tk.Button(t, bg=v[name].get(), width=8, relief="solid", bd=1,
                           command=lambda n=name: pick(n))
            swatches[name] = sw
            row(t, 1 + i, label, sw, "click to change")
        row(t, 6, "Ears", ttk.Combobox(t, textvariable=v["EAR_STYLE"], state="readonly",
                                       font=font, values=["fold", "floppy", "pointy"]))
        check(t, 7, "Spots", v["SPOTS"])
        check(t, 8, "Smooth edges (takes effect when I restart)", v["SMOOTH_EDGES"])

        # -- Fun tab --
        t = tab("Fun")
        check(t, 0, "Sits on top of the window I'm using when I'm idle", v["PERCH"])
        check(t, 1, "Dances when music is playing", v["DANCE"])
        check(t, 2, "Gets hungry and lonely (food bowl, treats, learns new tricks)", v["NEEDS"])
        check(t, 3, "Dresses for the weather where I am", v["WEATHER"])
        row(t, 4, "Weather city", ttk.Entry(t, textvariable=v["WEATHER_CITY"], font=font),
            "empty = automatic")
        row(t, 5, "Temperature", ttk.Combobox(t, textvariable=v["TEMP_UNIT"], state="readonly",
                                              font=font, values=["auto", "C", "F"]))
        row(t, 6, "His friend", ttk.Combobox(t, textvariable=v["FRIEND"], state="readonly",
                                             font=font, values=["cat", "none"]))
        ttk.Label(t, style="Note.TLabel", background=CHAT_BG, wraplength=int(420 * S),
                  justify="left",
                  text="Click the bowl next to his bed to fill it. Weather comes from "
                       "open-meteo.com; your rough location comes from your internet "
                       "address unless you type a city.").grid(row=7, column=0, columnspan=3,
                                                              sticky="w", pady=(int(8 * S), 0))

        # -- Helpers tab --
        t = tab("Helpers")
        for name in ("FOCUS_MINUTES", "BREAK_MINUTES", "LONG_BREAK_MINUTES", "STRETCH_EVERY",
                     "WATER_EVERY"):
            v[name] = tk.IntVar(value=int(g[name]))
        for name in ("BREAK_REMINDERS", "PC_ALERTS", "MORNING_HELLO"):
            v[name] = tk.BooleanVar(value=g[name])
        row(t, 0, "Focus session (minutes)", slider(t, v["FOCUS_MINUTES"], 5, 90, 5))
        row(t, 1, "Short break (minutes)", slider(t, v["BREAK_MINUTES"], 1, 20, 1))
        row(t, 2, "Long break (minutes)", slider(t, v["LONG_BREAK_MINUTES"], 5, 45, 5),
            "after every 4th")
        check(t, 3, "Remind me to stretch and drink water", v["BREAK_REMINDERS"])
        row(t, 4, "Stretch every (minutes)", slider(t, v["STRETCH_EVERY"], 20, 180, 10))
        row(t, 5, "Water every (minutes)", slider(t, v["WATER_EVERY"], 20, 240, 10))
        check(t, 6, "Warn me about low battery and full drives", v["PC_ALERTS"])
        check(t, 7, "Say good morning with the weather, reminders and my list", v["MORNING_HELLO"])

        # -- Brain tab --
        t = tab("Brain")
        ttk.Radiobutton(t, text="AI on this PC (Qwen via Ollama / LM Studio) - free, private",
                        value="local", variable=v["BRAIN"]).grid(row=0, column=0, columnspan=3,
                                                                  sticky="w", pady=int(3 * S))
        ttk.Radiobutton(t, text="Claude - smarter, needs an API key", value="claude",
                        variable=v["BRAIN"]).grid(row=1, column=0, columnspan=3, sticky="w",
                                                  pady=int(3 * S))
        row(t, 2, "Claude model", ttk.Combobox(t, textvariable=v["MODEL"], font=font,
                                               values=["claude-haiku-5-5", "claude-sonnet-5-5",
                                                       "claude-opus-5-5"]), "Haiku = cheapest")
        key_row = tk.Frame(t, bg=CHAT_BG)
        ttk.Entry(key_row, textvariable=key_var, show="*", font=font).pack(
            side="left", fill="x", expand=True)
        key_status = ttk.Label(key_row, background=CHAT_BG, style="Note.TLabel",
                               text="  key saved" if load_api_key() else "  no key yet")
        key_status.pack(side="left")
        row(t, 3, "Claude API key", key_row)
        check(t, 4, "Let him see my screen (screenshots go to the AI when I ask something)",
              v["SEND_SCREENSHOTS"])
        check(t, 5, "Ask me before he clicks, types or presses keys", v["ASK_BEFORE_ACTING"])
        check(t, 8, "Do simple commands instantly (\"open notepad\", \"volume up\", "
                    "\"remind me at 3pm to...\") without asking the AI", v["INSTANT_COMMANDS"])
        test_label = ttk.Label(t, text="", style="Note.TLabel", background=CHAT_BG,
                               wraplength=int(420 * S), justify="left")

        def test_local():
            test_label.configure(text="Looking for Qwen...")

            def work():
                base, model, kind, report = find_local_model()
                if base:
                    msg = (f"Found {model} in {'Ollama' if kind == 'ollama' else 'LM Studio'} "
                           f"at {base}. All good!")
                else:
                    msg = "Couldn't connect:\n" + "\n".join("- " + r for r in report)
                self.ui.put(("call", lambda: test_label.configure(text=msg)))
            threading.Thread(target=work, daemon=True).start()

        ttk.Button(t, text="Test connection to Qwen", command=test_local).grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(int(8 * S), int(2 * S)))
        test_label.grid(row=7, column=0, columnspan=3, sticky="w")

        # -- Sound tab --
        t = tab("Sound")
        for i, (val, text) in enumerate((("voice", "Talks back when I use Ctrl+Shift+M, plus "
                                                   "dog sounds"),
                                         ("bark", "Dog sounds only, no talking"),
                                         ("off", "Silent"))):
            ttk.Radiobutton(t, text=text, value=val, variable=v["SOUND"]).grid(
                row=i, column=0, columnspan=3, sticky="w", pady=int(3 * S))
        voice_box = ttk.Combobox(t, textvariable=v["VOICE_NAME"], font=font,
                                 values=["(looking for voices...)"])
        row(t, 3, "Voice", voice_box)
        row(t, 4, "Talking speed", slider(t, v["VOICE_RATE"], -5, 6, 1))
        row(t, 5, "Pitch", ttk.Combobox(t, textvariable=v["VOICE_PITCH"], state="readonly",
                                        font=font,
                                        values=["x-low", "low", "medium", "high", "x-high"]))
        ttk.Button(t, text="Test voice", command=self.test_voice).grid(
            row=6, column=1, sticky="w", pady=int(6 * S))
        check(t, 8, "Listen for \"Hey Buddy\" (stays on your PC, nothing is sent anywhere)",
              v["WAKE_WORD"])
        ttk.Label(t, style="Note.TLabel", background=CHAT_BG, wraplength=int(420 * S),
                  justify="left",
                  text="These are the classic Windows voices installed on your PC. Windows "
                       "11's newer 'natural' voices only work inside Narrator, so apps "
                       "like Buddy can't use them.").grid(row=7, column=0, columnspan=3,
                                                          sticky="w", pady=(int(6 * S), 0))

        def fill_voices():
            names = list_voices()
            self.ui.put(("call", lambda: voice_box.configure(values=names or ["(none found)"])))
        threading.Thread(target=fill_voices, daemon=True).start()

        # -- Memory tab --
        t = tab("Memory")
        ttk.Label(t, text="Things Buddy remembers about you", background=CHAT_BG).grid(
            row=0, column=0, columnspan=3, sticky="w")
        mem_list = tk.Listbox(t, font=small, height=6, width=60, activestyle="none")
        mem_list.grid(row=1, column=0, columnspan=3, sticky="ew", pady=int(4 * S))
        rem_list = tk.Listbox(t, font=small, height=5, width=60, activestyle="none")

        def refresh_lists():
            mem_list.delete(0, "end")
            for fact in MEMORY_FACTS:
                mem_list.insert("end", fact)
            rem_list.delete(0, "end")
            for r in self.reminders:
                rem_list.insert("end", f"{nice_time(r['at'])} - {r.get('text') or 'timer'}")

        def remove_fact():
            for i in reversed(mem_list.curselection()):
                del MEMORY_FACTS[i]
            self.save_memory()
            refresh_lists()

        def forget_all():
            MEMORY_FACTS.clear()
            self.save_memory()
            refresh_lists()

        def cancel_reminder():
            for i in reversed(rem_list.curselection()):
                del self.reminders[i]
            self.save_reminders()
            refresh_lists()

        mem_bar = tk.Frame(t, bg=CHAT_BG)
        mem_bar.grid(row=2, column=0, columnspan=3, sticky="w")
        ttk.Button(mem_bar, text="Forget selected", command=remove_fact).pack(side="left")
        ttk.Button(mem_bar, text="Forget everything", command=forget_all).pack(
            side="left", padx=(int(6 * S), 0))
        ttk.Label(t, text="Upcoming reminders and timers", background=CHAT_BG).grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(int(10 * S), 0))
        rem_list.grid(row=4, column=0, columnspan=3, sticky="ew", pady=int(4 * S))
        ttk.Button(t, text="Cancel selected reminder", command=cancel_reminder).grid(
            row=5, column=0, columnspan=3, sticky="w")
        ttk.Label(t, style="Note.TLabel", background=CHAT_BG, wraplength=int(420 * S),
                  justify="left",
                  text="Tell him things like \"my name is Sam\" or \"I prefer short answers\" "
                       "and he'll remember them. Changes here happen right away.").grid(
            row=6, column=0, columnspan=3, sticky="w", pady=(int(8 * S), 0))
        refresh_lists()

        # -- Startup tab --
        t = tab("Startup")
        check(t, 0, "Start Buddy when Windows starts", v["STARTUP"])
        v["UPDATE_CHECK"] = tk.BooleanVar(value=g["UPDATE_CHECK"])
        check(t, 4, f"Check for new versions once a day (you have version {VERSION})",
              v["UPDATE_CHECK"])
        ttk.Button(t, text="Put a Buddy shortcut on my desktop",
                   command=lambda: self.make_shortcut_now("desktop")).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=int(6 * S))
        ttk.Button(t, text="Add Buddy to the Start menu",
                   command=lambda: self.make_shortcut_now("start_menu")).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=int(3 * S))
        ttk.Label(t, style="Note.TLabel", background=CHAT_BG, wraplength=int(420 * S),
                  justify="left",
                  text="Buddy runs quietly in the background - no black window. Find him by "
                       "the clock: left-click his icon to chat, right-click for options and "
                       "Quit.").grid(row=3, column=0, columnspan=3, sticky="w",
                                     pady=(int(10 * S), 0))

        # -- buttons --
        bar = tk.Frame(w, bg=CHAT_BG)
        bar.pack(fill="x", padx=pad, pady=pad)
        self.settings_saved_label = ttk.Label(bar, text="", style="Note.TLabel",
                                              background=CHAT_BG)
        self.settings_saved_label.pack(side="left")
        ttk.Button(bar, text="Close", command=self.close_settings).pack(side="right")
        ttk.Button(bar, text="Save", command=lambda: self.save_settings_window(key_var)).pack(
            side="right", padx=(0, int(6 * S)))

        w.update_idletasks()
        px, py = self.root.winfo_pointerxy()
        vx, vy, vw, vh = virtual_screen()
        x = min(max(px - w.winfo_reqwidth() // 2, vx), vx + vw - w.winfo_reqwidth() - 10)
        y = min(max(py - w.winfo_reqheight() // 2, vy), vy + vh - w.winfo_reqheight() - 60)
        w.geometry(f"+{int(x)}+{int(y)}")
        self.force_focus(w)

    def close_settings(self):
        if getattr(self, "settings_win", None) is not None:
            self.settings_win.destroy()
            self.settings_win = None

    def save_settings_window(self, key_var):
        v = self.settings_vars
        g = globals()
        prefs = {}
        for name in ("OUTFIT", "BIRTHDAY", "SCALE", "FOLLOW_SPEED", "SLEEP_SECONDS", "BED",
                     "BED_WHEN_IDLE", "IDLE_TRICKS", "MOODS", "BRAIN", "MODEL",
                     "SEND_SCREENSHOTS", "ASK_BEFORE_ACTING", "SOUND", "VOICE_NAME",
                     "VOICE_RATE", "VOICE_PITCH", "WAKE_WORD", "INSTANT_COMMANDS", "LOOK", "FUR",
                     "EAR", "CREAM", "COLLAR", "EYE_IRIS", "EAR_STYLE", "SPOTS", "PERCH",
                     "DANCE", "NEEDS", "WEATHER", "WEATHER_CITY", "TEMP_UNIT", "FRIEND",
                     "FOCUS_MINUTES", "BREAK_MINUTES", "LONG_BREAK_MINUTES", "BREAK_REMINDERS",
                     "STRETCH_EVERY", "WATER_EVERY", "PC_ALERTS", "MORNING_HELLO",
                     "UPDATE_CHECK", "SMOOTH_EDGES"):
            value = v[name].get()
            if isinstance(value, float):
                value = round(value, 2)
            prefs[name] = value
        prefs["POPUP_EVERY"] = 60 if v["TIPS"].get() else 10 ** 9
        if prefs["VOICE_NAME"].startswith("("):
            prefs["VOICE_NAME"] = g["VOICE_NAME"]

        voice_changed = any(prefs[k] != g[k] for k in ("VOICE_NAME", "VOICE_RATE", "VOICE_PITCH"))
        if prefs["WAKE_WORD"] and not g["WAKE_WORD"]:
            self.wake.failures = 0
            self.next_wake_check = 0.0
        weather_changed = (prefs["WEATHER_CITY"] != g["WEATHER_CITY"]
                           or (prefs["WEATHER"] and not g["WEATHER"]))
        g.update(prefs)   # most settings take effect straight away
        apply_look()
        self.set_friend()
        if weather_changed:
            self.weather = None
            self.next_weather = 0.0
        self.brain = prefs["BRAIN"]
        self.local = (None, None, None)
        self.sound = prefs["SOUND"]
        self.outfit = None
        self.next_popup = time.time() + POPUP_EVERY
        if voice_changed:
            self.speaker.close()
            self.speaker = Speaker()

        key = key_var.get().strip()
        if key:
            with open(os.path.join(DATA_DIR, API_KEY_FILE), "w", encoding="utf-8") as f:
                f.write(key)
            os.environ.pop("ANTHROPIC_API_KEY", None)
            key_var.set("")

        data = load_settings()
        data["prefs"] = prefs
        save_settings(data)
        startup = v["STARTUP"].get()
        if startup != starts_with_windows():
            threading.Thread(target=set_start_with_windows, args=(startup,), daemon=True).start()
        self.settings_saved_label.configure(text="Saved!")
        self.root.after(2000, lambda: self.settings_win and
                        self.settings_saved_label.configure(text=""))
        self.say("Got it! Woof!", 2)

    def test_voice(self):
        v = self.settings_vars
        g = globals()
        saved = (g["VOICE_NAME"], g["VOICE_RATE"], g["VOICE_PITCH"])
        g["VOICE_NAME"], g["VOICE_RATE"], g["VOICE_PITCH"] = (
            v["VOICE_NAME"].get(), v["VOICE_RATE"].get(), v["VOICE_PITCH"].get())
        tester = Speaker()
        tester.speak("Hi! I'm Buddy, your desktop puppy. Want to play?")
        g["VOICE_NAME"], g["VOICE_RATE"], g["VOICE_PITCH"] = saved
        self.root.after(8000, tester.close)

    def make_shortcut_now(self, where):
        def work():
            ok = make_shortcut(shortcut_paths()[where])
            place = "desktop" if where == "desktop" else "Start menu"
            self.ui.put(("bubble", f"Shortcut added to your {place}!" if ok
                         else "Hmm, I couldn't make that shortcut."))
        threading.Thread(target=work, daemon=True).start()

    # ---------- clipboard helper (Ctrl+Shift+E) ----------
    def clip_start(self):
        if self.clip_busy:
            return
        self.clip_busy = True
        self.clip_prev_hwnd = user32.GetForegroundWindow()
        self.clip_wait_release(0)

    def clip_wait_release(self, tries):
        # Wait until you let go of Ctrl+Shift+E, or our Ctrl+C would turn into Ctrl+Shift+C
        if tries < 75 and any(key_down(k) for k in (VK_SHIFT, VK_CONTROL, VK_E)):
            self.root.after(20, self.clip_wait_release, tries + 1)
            return
        try:
            self.clip_old = self.root.clipboard_get()
        except tk.TclError:
            self.clip_old = ""
        self.root.clipboard_clear()
        self.root.update()
        press_keys("ctrl+c")
        self.root.after(200, self.clip_read, 0)

    def clip_read(self, tries):
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            text = ""
        if not text and tries < 4:
            self.root.after(150, self.clip_read, tries + 1)
            return
        used_clipboard = False
        if not text:   # nothing was highlighted: use whatever was already copied
            text, used_clipboard = self.clip_old, True
            if self.clip_old:
                self.root.clipboard_clear()
                self.root.clipboard_append(self.clip_old)
        if not text.strip():
            self.clip_busy = False
            self.say("Highlight some text first, then press Ctrl+Shift+E!", 4)
            return
        self.clip_text = text[:12000]
        self.clip_menu(used_clipboard)

    def clip_menu(self, used_clipboard):
        w = tk.Toplevel(self.root)
        self.clip_win = w
        w.title("Buddy - what should I do with this?")
        w.attributes("-topmost", True)
        w.configure(bg=CHAT_BG)
        w.resizable(False, False)
        w.protocol("WM_DELETE_WINDOW", self.clip_close)
        w.bind("<Escape>", lambda e: self.clip_close())
        pad = int(10 * S)
        font = ("Segoe UI", -int(13 * S))
        small = ("Segoe UI", -int(11 * S))
        preview = " ".join(self.clip_text.split())
        preview = preview[:110] + ("..." if len(preview) > 110 else "")
        note = "(from your clipboard - nothing was highlighted)\n" if used_clipboard else ""
        tk.Label(w, text=note + f"\"{preview}\"", bg=CHAT_BG, fg="#666666", font=small,
                 wraplength=int(380 * S), justify="left").pack(fill="x", padx=pad, pady=(pad, 6))
        grid = tk.Frame(w, bg=CHAT_BG)
        grid.pack(fill="x", padx=pad)
        btn = dict(font=font, relief="flat", bg="#F1E4CF", fg="#4A3320", cursor="hand2",
                   activebackground="#E6D2B2", activeforeground="#4A3320", pady=int(4 * S))
        for i, (label, job) in enumerate((("Summarize", "summarize"), ("Fix grammar", "fix"),
                                          ("Explain", "explain"), ("Make shorter", "shorter"))):
            tk.Button(grid, text=label, command=lambda j=job: self.clip_go(j), **btn).grid(
                row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=1)

        row = tk.Frame(w, bg=CHAT_BG)
        row.pack(fill="x", padx=pad, pady=(6, 0))
        lang = tk.StringVar(value=TRANSLATE_TO)
        tk.Button(row, text="Translate to", command=lambda: self.clip_go("translate", lang.get()),
                  **btn).pack(side="left")
        lang_entry = tk.Entry(row, textvariable=lang, font=font, width=14, relief="solid", bd=1)
        lang_entry.pack(side="left", padx=(6, 0), ipady=int(3 * S))
        lang_entry.bind("<Return>", lambda e: self.clip_go("translate", lang.get()))

        row2 = tk.Frame(w, bg=CHAT_BG)
        row2.pack(fill="x", padx=pad, pady=(6, pad))
        question = tk.Entry(row2, font=font, relief="solid", bd=1)
        question.insert(0, "Or ask anything about it...")
        question.bind("<FocusIn>", lambda e: question.delete(0, "end")
                      if question.get().startswith("Or ask") else None)
        question.bind("<Return>", lambda e: self.clip_go("ask", question.get()))
        question.pack(side="left", fill="x", expand=True, ipady=int(3 * S))
        tk.Button(row2, text="Ask", command=lambda: self.clip_go("ask", question.get()),
                  **dict(btn, bg=COLLAR, fg="white", activebackground="#2559A0",
                         activeforeground="white")).pack(side="left", padx=(6, 0))
        self.place_near_pointer(w)
        self.force_focus(w)
        self.say("What should I do with it?", 4)

    def place_near_pointer(self, w):
        w.update_idletasks()
        px, py = self.root.winfo_pointerxy()
        (ml, mt, mr, mb), _ = monitor_at(px, py)
        ww, wh = w.winfo_reqwidth(), w.winfo_reqheight()
        x = min(max(px + int(30 * S), ml), mr - ww - 10)
        y = min(max(py + int(30 * S), mt), mb - wh - 60)
        w.geometry(f"+{int(x)}+{int(y)}")

    def clip_close(self):
        if getattr(self, "clip_win", None) is not None:
            try:
                self.clip_win.destroy()
            except tk.TclError:
                pass
            self.clip_win = None
        self.clip_busy = False

    def clip_go(self, job, extra=""):
        extra = extra.strip()
        if job == "ask" and (not extra or extra.startswith("Or ask")):
            return
        if job == "translate":
            extra = extra or "English"
            if extra != TRANSLATE_TO:
                globals()["TRANSLATE_TO"] = extra
                data = load_settings()
                data.setdefault("prefs", {})["TRANSLATE_TO"] = extra
                save_settings(data)
        if self.brain == "claude" and not load_api_key():
            self.say("I need a Claude API key first - add it in Settings.", 5)
            return
        self.clip_close()
        self.clip_busy = True
        self.ui.put(("thinking", True))
        threading.Thread(target=self.clip_worker, args=(job, extra, self.clip_text),
                         daemon=True).start()

    def clip_worker(self, job, extra, text):
        instruction = {
            "summarize": "Summarize the text in 2-4 short sentences or a few bullet points, "
                         "whichever fits it best.",
            "fix": "Fix the spelling, grammar and punctuation of the text. Keep its meaning, "
                   "tone, language and formatting. Output only the corrected text.",
            "explain": "Explain what this text means in simple, plain language.",
            "shorter": "Rewrite the text to be shorter and clearer, keeping the meaning and "
                       "tone. Output only the rewritten text.",
            "translate": f"Translate the text into {extra}. Output only the translation.",
            "ask": f"The user asks this about the text: {extra}\nAnswer helpfully and briefly.",
        }[job]
        system = ("You are a careful writing and reading assistant. " + instruction +
                  " Reply with plain text only, no preamble like 'Here is'.")
        history = [{"role": "user", "text": "TEXT:\n" + text, "image": None}]
        try:
            if self.brain == "claude":
                result = ask_claude(load_api_key(), history, False, system=system)
            else:
                if not self.local[0]:
                    base, model, kind, report = find_local_model()
                    if not base:
                        raise RuntimeError("I can't reach Qwen on this PC right now.")
                    self.local = (base, model, kind)
                result = ask_local(self.local[0], self.local[1], history, False,
                                   self.local[2], system=system)
            result = clean_reply(result) or "(I came up empty, sorry!)"
            self.ui.put(("clip_result", job, result))
        except Exception as e:
            self.ui.put(("thinking", False))
            self.ui.put(("error", friendly_error(e, self.brain) if isinstance(
                e, urllib.error.URLError) else str(e)))
            self.clip_busy = False

    def clip_show(self, job, result):
        self.clip_busy = False
        titles = {"summarize": "Summary", "fix": "Fixed text", "explain": "Explanation",
                  "shorter": "Shorter version", "translate": "Translation", "ask": "Answer"}
        w = tk.Toplevel(self.root)
        self.clip_result_win = w
        w.title(f"Buddy - {titles.get(job, 'Result')}")
        w.attributes("-topmost", True)
        w.configure(bg=CHAT_BG)
        w.bind("<Escape>", lambda e: w.destroy())
        pad = int(10 * S)
        font = ("Segoe UI", -int(13 * S))
        lines = min(16, max(4, len(result) // 55 + result.count("\n") + 1))
        box = tk.Text(w, wrap="word", font=font, width=52, height=lines, bg="white",
                      relief="solid", bd=1, padx=pad, pady=pad)
        box.insert("1.0", result)
        box.pack(fill="both", expand=True, padx=pad, pady=(pad, 6))
        bar = tk.Frame(w, bg=CHAT_BG)
        bar.pack(fill="x", padx=pad, pady=(0, pad))
        btn = dict(font=font, relief="flat", cursor="hand2", padx=int(10 * S), pady=int(3 * S))
        status = tk.Label(bar, text="", bg=CHAT_BG, fg="#2E8B57", font=font)

        def copy():
            self.root.clipboard_clear()
            self.root.clipboard_append(box.get("1.0", "end-1c"))
            status.configure(text="Copied!")

        def replace():
            new = box.get("1.0", "end-1c")
            w.destroy()
            self.root.clipboard_clear()
            self.root.clipboard_append(new)
            self.root.update()
            self.focus_window(self.clip_prev_hwnd)
            self.root.after(250, lambda: press_keys("ctrl+v"))

        tk.Button(bar, text="Copy", command=copy, bg=COLLAR, fg="white",
                  activebackground="#2559A0", activeforeground="white", **btn).pack(side="left")
        if job in ("fix", "shorter", "translate"):
            tk.Button(bar, text="Replace the highlighted text", command=replace, bg="#2E8B57",
                      fg="white", activebackground="#24704A", activeforeground="white",
                      **btn).pack(side="left", padx=(6, 0))
        tk.Button(bar, text="Close", command=w.destroy, bg="#E8E1D4", fg="#4A3320",
                  activebackground="#D9CFBE", **btn).pack(side="right")
        status.pack(side="left", padx=(8, 0))
        self.place_near_pointer(w)
        self.force_focus(w)

    def focus_window(self, hwnd):
        """Give focus back to the window you highlighted the text in."""
        if not hwnd:
            return
        try:
            fg = user32.GetForegroundWindow()
            fg_thread = user32.GetWindowThreadProcessId(fg, None)
            me = ctypes.windll.kernel32.GetCurrentThreadId()
            user32.AttachThreadInput(me, fg_thread, True)
            user32.SetForegroundWindow(hwnd)
            user32.AttachThreadInput(me, fg_thread, False)
        except Exception:
            pass

    # ---------- needs: fullness, happiness, treats, the bowl ----------
    def load_needs(self, now):
        n = load_settings().get("needs", {})
        self.fullness = float(n.get("fullness", 80))
        self.happiness = float(n.get("happiness", 80))
        self.play_points = int(n.get("play_points", 0))
        self.learned = [t for t in n.get("learned", []) if isinstance(t, str)]
        self.bowl_food = int(n.get("bowl", 2))
        self.totals = dict(n.get("totals", {}))
        away_h = max(0.0, (now - float(n.get("updated", now))) / 3600)
        if NEEDS and away_h > 0:
            self.fullness = max(0.0, self.fullness - 3 * away_h)
            self.happiness = max(0.0, self.happiness - 1.5 * away_h)
        self.needs_t = now
        self.next_needs_save = now + 300
        self.missed_you = away_h > 12

    def save_needs(self):
        data = load_settings()
        data["needs"] = {"fullness": round(self.fullness, 1), "happiness": round(self.happiness, 1),
                         "play_points": self.play_points, "learned": self.learned,
                         "bowl": self.bowl_food, "totals": self.totals, "updated": time.time()}
        save_settings(data)

    def tick_needs(self, now):
        dt = max(0.0, min(5.0, now - self.needs_t))
        self.needs_t = now
        if not NEEDS:
            return
        self.fullness = max(0.0, self.fullness - 3 / 3600 * dt)
        self.happiness = max(0.0, self.happiness - 1.5 / 3600 * dt)
        if self.petting:
            self.happiness = min(100.0, self.happiness + 1.2 * dt)
        if now >= self.next_needs_save:
            self.next_needs_save = now + 300
            self.save_needs()

    def count(self, what, play=0, happy=0.0):
        """Keep score of fun things, and learn new tricks as the play points add up."""
        self.totals[what] = self.totals.get(what, 0) + 1
        self.happiness = min(100.0, self.happiness + happy)
        if not play:
            return
        self.play_points += play
        for trick, need in UNLOCKS:
            if self.play_points >= need and trick not in self.learned:
                self.learned.append(trick)
                self.save_needs()
                name = trick.capitalize()
                self.root.after(2500, lambda n=name: (
                    self.say(f"I learned a new trick: {n}! Try it!", 6), self.bark(2),
                    self.log_add("note", "", f"Buddy learned a new trick: {n}! "
                                             f"Type \"{n.lower()}\" or use the button.")))

    def needs_line(self):
        if not NEEDS:
            return None
        if self.fullness < 25:
            return ("My tummy's rumbling... could you fill my bowl? (Click it!)"
                    if self.bowl_food == 0 else "I'm hungry! I'll go eat from my bowl.")
        if self.happiness < 30:
            return "Will you play with me? Throw my ball! (Ctrl+Shift+B)"
        return None

    def give_treat(self):
        if self.fullness > 95:
            self.say("I'm stuffed! Maybe later?", 3)
            return
        self.fullness = min(100.0, self.fullness + 12)
        self.count("treats", play=1, happy=4)
        self.start_anim("eat")
        self.say("A treat! *crunch crunch* Thank you!", 3)
        self.play("pant")

    def fill_bowl(self):
        self.bowl_food = 3
        self.draw_bowl()
        self.save_needs()
        self.say("Dinner! Woof woof!", 2.5)
        self.bark(2)
        if self.state not in ("fetch", "bring"):
            self.anim = None
            if self.state in ("to_bed", "sleeping"):
                self.in_bed = False
            self.state = "follow"
            self.bowl_request = True

    def start_eating(self, now):
        if self.bowl_food <= 0:
            self.state = "follow"
            self.say("Empty... *sad puppy eyes*", 3)
            return
        self.state = "eating"
        self.eat_until = now + 3.2
        self.play("pant")

    def finish_eating(self, now):
        self.bowl_food = max(0, self.bowl_food - 1)
        self.fullness = min(100.0, self.fullness + 35)
        self.count("meals", play=1, happy=4)
        self.draw_bowl()
        self.save_needs()
        self.state, self.state_since = "follow", now
        self.say("Yum! That hit the spot.", 3)

    def stats_text(self):
        lines = [f"I'm feeling {needs_words(self.happiness, 'happy')} and "
                 f"{needs_words(self.fullness, 'full')}." if NEEDS else "I'm feeling great!"]
        learned = ", ".join(t.capitalize() for t in self.learned) or "nothing extra yet"
        lines.append(f"Play points: {self.play_points}. Bonus tricks learned: {learned}.")
        nxt = next(((t, need) for t, need in UNLOCKS if t not in self.learned), None)
        if nxt:
            lines.append(f"Next trick: {nxt[0].capitalize()} at {nxt[1]} play points.")
        t = self.totals
        lines.append(f"Fetches: {t.get('fetches', 0)}, treats: {t.get('treats', 0)}, "
                     f"meals: {t.get('meals', 0)}, tricks: {t.get('tricks', 0)}, "
                     f"pets: {t.get('pets', 0)}.")
        if self.food_line():
            lines.append(self.food_line())
        return "\n".join(lines)

    def food_line(self):
        if self.bed is None:
            return ""
        return ("My bowl is empty - click it to fill it!" if self.bowl_food == 0
                else f"My bowl has {self.bowl_food} meal{'s' if self.bowl_food != 1 else ''} left.")

    def draw_bowl(self):
        if self.bed is None:
            return
        cv = self.bed_canvas
        cv.delete("bowl")
        u, x0 = S, BED_W / S
        def X(v):
            return (x0 + v) * u
        cv.create_oval(X(3), 21 * u, X(27), 31.5 * u, fill="#C0392B", outline="#7E2418",
                       width=u, tags="bowl")
        cv.create_oval(X(3), 18.5 * u, X(27), 25 * u, fill="#E05A4A", outline="#7E2418",
                       width=u, tags="bowl")
        cv.create_oval(X(5.5), 19.6 * u, X(24.5), 23.8 * u, fill="#5A1E16", outline="",
                       tags="bowl")
        rnd = random.Random(4)
        for i in range(self.bowl_food * 5):   # kibble
            kx = rnd.uniform(7, 23)
            ky = rnd.uniform(18.4, 21.6) - (i // 5) * 0.9
            cv.create_oval(X(kx - 1.1), (ky - 0.9) * u, X(kx + 1.1), (ky + 0.9) * u,
                           fill="#9B5B2A", outline="#6B3A16", tags="bowl")

    # ---------- weather ----------
    def refresh_weather(self):
        if not WEATHER:
            return

        def work():
            try:
                self.ui.put(("weather", fetch_weather(WEATHER_CITY)))
            except Exception as e:
                self.ui.put(("weather_error", str(e)))
        threading.Thread(target=work, daemon=True).start()

    def check_weather(self, now):
        if WEATHER and now >= self.next_weather:
            self.next_weather = now + 30 * 60
            self.refresh_weather()

    def got_weather(self, w):
        old = self.weather
        self.weather = w
        if old and old.get("kind") == w["kind"]:
            return
        place = f" in {w['place']}" if w.get("place") else ""
        lines = {"rain": f"It's raining{place} - good thing I've got my rain hat!",
                 "storm": f"Stormy{place}! I'll keep my rain hat on.",
                 "snow": f"It's snowing{place}! Beanie time!",
                 "clear": f"It's {temp_text(w)} and clear{place}.",
                 "cloudy": f"It's {temp_text(w)} and cloudy{place}.",
                 "fog": f"It's foggy{place} today."}
        if w["temp_c"] < 5 and w["kind"] not in ("snow",):
            lines[w["kind"]] = f"Brr, it's {temp_text(w)}{place}! Scarf on."
        if old is not None or self.state == "follow":
            self.say(lines.get(w["kind"], ""), 5)

    def neckwear(self):
        w = self.weather if WEATHER else None
        if (self.outfit or OUTFIT) == "auto" and w and w["temp_c"] < 5:
            return "scarf"
        return None

    def draw_weather(self, c, left, top, now):
        w = self.weather if WEATHER else None
        if not w or w["kind"] not in ("rain", "storm", "snow") or self.state == "sleeping":
            return
        span_x, span_y = 90 * S, 70 * S
        x0, y0 = left - 20 * S, top - 25 * S
        snow = w["kind"] == "snow"
        for i in range(14):
            speed = 25 if snow else 140
            x = x0 + (i * 37.3 * S + (math.sin(now + i) * 6 * S if snow else -now * 20 * S)) % span_x
            y = y0 + (i * 23.7 * S + now * speed * S) % span_y
            if snow:
                r = (1.1 + (i % 3) * 0.35) * S
                c.create_oval(x - r, y - r, x + r, y + r, fill="white", outline="#B8C4D0")
            else:
                c.create_line(x, y, x - 1.6 * S, y + 5 * S, fill="#6FA8DC", width=1.2 * S)

    # ---------- dancing notes ----------
    def draw_notes(self, c, now):
        alive = []
        for x, y, born, col in self.notes:
            age = now - born
            if age > 1.6:
                continue
            alive.append((x, y, born, col))
            xx = x + math.sin(age * 5 + born) * 4 * S
            yy = y - age * 18 * S
            r = 1.8 * S
            c.create_oval(xx - r, yy - r * 0.8, xx + r, yy + r * 0.8, fill=col, outline="")
            c.create_line(xx + r * 0.9, yy, xx + r * 0.9, yy - 6 * S, fill=col, width=1.2 * S)
            c.create_line(xx + r * 0.9, yy - 6 * S, xx + r * 2.4, yy - 4.4 * S, fill=col,
                          width=1.2 * S)
        self.notes = alive

    # ---------- the cat ----------
    def set_friend(self):
        want = FRIEND == "cat"
        if want and self.cat is None:
            try:
                self.cat = Cat(self)
            except Exception as e:
                log_error(f"Cat: {e}")
        elif not want and self.cat is not None:
            self.cat.destroy()
            self.cat = None

    # ---------- batch 2: everyday helpers ----------
    def helper_command(self, text, by_voice=False):
        """Focus timer, to-do list, math, conversions, music, battery, 'my day'.
        Returns True if the message was handled here (no AI needed)."""
        t = text.lower().strip().rstrip("?.!")
        t = re.sub(r"^(hey |ok |okay |hi )?(buddy[,\s]+)", "", t).strip()
        t = re.sub(r"^((please|can you|could you|would you)\s+)+", "", t)
        t = re.sub(r"(\s+(please|for me|thanks|thank you))+$", "", t).strip()

        def answer(reply):
            self.log_add("you", "You (spoken): " if by_voice else "You: ", text)
            self.log_add("buddy", "Buddy: ", reply)
            self.say_reply(reply)
            return True

        # --- music ---
        if t in MEDIA_WORDS:
            key = MEDIA_WORDS[t]
            threading.Thread(target=press_keys, args=(key,), daemon=True).start()
            return answer({"playpause": "Done!", "nexttrack": "Skipping to the next song!",
                           "prevtrack": "Going back a song!", "stopmedia": "Music stopped."}[key])

        # --- focus timer ---
        m = re.fullmatch(r"(?:start (?:a )?|let's |lets |time to |help me |i want to |i need to )?"
                         r"(?:focus|pomodoro|focus mode|focus session)"
                         r"(?: (?:for|mode for) (\d+) ?(?:minutes?|mins?))?", t)
        if m:
            return answer(self.start_focus(int(m.group(1)) if m.group(1) else FOCUS_MINUTES))
        if t in ("stop focus", "end focus", "stop focusing", "cancel focus", "i'm done focusing",
                 "im done focusing", "stop the focus timer", "stop pomodoro", "end the break",
                 "stop break", "skip break"):
            return answer(self.stop_focus())
        if t in ("how long left", "how much time is left", "time left", "how long is left",
                 "focus time left"):
            return answer(self.focus_left_text())

        # --- to-do list ---
        m = re.fullmatch(r"(?:note|to ?do|todo|add|remember to)[:,]?\s+(.+?)"
                         r"(?: to (?:my |the )?(?:to-?do )?list)?", t) or \
            re.fullmatch(r"add (.+?) to (?:my |the )?(?:to-?do |shopping )?list", t) or \
            re.fullmatch(r"put (.+?) on (?:my |the )?(?:to-?do |shopping )?list", t)
        if m and not t.startswith(("add a reminder", "remember that")):
            item = text.strip().rstrip(".!")
            item = re.sub(r"(?i)^(hey |ok |okay )?(buddy[,\s]+)?", "", item)
            item = re.sub(r"(?i)^(note|to ?do|todo|add|remember to|put)[:,]?\s+", "", item)
            item = re.sub(r"(?i)\s+(to|on) (my |the )?(to-?do |shopping )?list$", "", item).strip()
            if item:
                self.todo.append({"text": item, "done": False, "added": time.time()})
                self.save_todo()
                self.refresh_todo_window()
                left = sum(not i["done"] for i in self.todo)
                return answer(f"Added \"{item}\" to your list. ({left} thing{'s' if left != 1 else ''} "
                              "to do)")
        if t in ("what's on my list", "whats on my list", "what is on my list", "show my list",
                 "my list", "my to-do list", "my todo list", "to-do list", "todo list", "/todo",
                 "show my to-do list", "read my list", "what do i have to do", "what's on my to-do list",
                 "whats on my to do list", "show my notes", "my notes"):
            return answer(self.todo_text())
        m = re.fullmatch(r"(?:done|done with|i did|i've done|ive done|finished|i finished|"
                         r"check off|tick off|cross off|mark|completed)\s+(.+?)(?: as done)?", t)
        if m and self.todo:
            return answer(self.todo_done(m.group(1)))
        m = re.fullmatch(r"(?:remove|delete|take off|erase)\s+(.+?)(?: from (?:my |the )?(?:to-?do )?list)?", t)
        if m and self.todo and not m.group(1).startswith(("my reminder", "the reminder")):
            return answer(self.todo_remove(m.group(1)))
        if t in ("clear my list", "clear the list", "clear done", "clear finished items",
                 "clear my to-do list", "clear completed"):
            before = len(self.todo)
            self.todo = [i for i in self.todo if not i["done"]]
            self.save_todo()
            self.refresh_todo_window()
            return answer(f"Cleared {before - len(self.todo)} finished item(s).")

        # --- PC health ---
        if t in ("battery", "how much battery", "how much battery do i have", "battery level",
                 "what's my battery", "whats my battery", "how's my battery", "hows my battery",
                 "check battery", "check the battery"):
            b = battery_status()
            if not b:
                return answer("This PC doesn't seem to have a battery - it's plugged in for good!")
            return answer(f"Your battery is at {b[0]}%" + (" and charging." if b[1] else "."))
        if t in ("disk space", "how much space", "how much disk space", "how much space do i have",
                 "storage", "how much storage", "check disk space", "free space",
                 "how much storage do i have", "how much free space"):
            rep = disk_report()
            return answer("Free space: " + ", ".join(f"{d} {free:.0f} GB of {total:.0f} GB"
                                                     for d, free, total in rep) + "."
                          if rep else "I couldn't check your drives.")

        # --- my day ---
        if t in ("my day", "/today", "what's my day look like", "whats my day like",
                 "what's my day like", "brief me", "morning briefing", "good morning",
                 "daily briefing", "what's today", "whats today look like", "what's happening today"):
            self.log_add("you", "You (spoken): " if by_voice else "You: ", text)
            self.briefing()
            return True

        # --- math and conversions ---
        conv = parse_convert(text, (self.weather or {}).get("country", ""))
        if isinstance(conv, tuple):
            _, amount, frm, to = conv
            self.log_add("you", "You (spoken): " if by_voice else "You: ", text)
            self.say("Checking today's rate...", 3)

            def work():
                try:
                    value, rate = exchange(amount, frm, to)
                    self.ui.put(("say", f"{fmt_num(amount, True)} {frm} = {fmt_num(value, True)} "
                                        f"{to} (1 {frm} = {rate:.4g} {to})"))
                except Exception as e:
                    self.ui.put(("error", f"I couldn't get exchange rates right now ({e})."))
            threading.Thread(target=work, daemon=True).start()
            return True
        if conv:
            return answer(conv)
        result = parse_math(text)
        if result:
            return answer(result)
        return False

    # ---------- focus timer ----------
    def start_focus(self, minutes):
        minutes = max(1, min(180, minutes))
        now = time.time()
        self.focus = {"phase": "work", "end": now + minutes * 60, "minutes": minutes}
        if self.bed is not None:
            self.bed_request = True
        self.bubble_queue = []
        return (f"Focus time! {minutes} minute{'s' if minutes != 1 else ''}. I'll lie quietly and let you work - "
                "I'll tell you when it's break time.")

    def stop_focus(self):
        if not self.focus:
            return "We're not focusing right now. Say \"focus\" to start!"
        was = self.focus["phase"]
        self.focus = None
        if self.state in ("sleeping", "to_bed"):
            self.wake_request = True
        return "Okay, focus stopped." if was == "work" else "Break's over - let's go!"

    def focus_left_text(self):
        if not self.focus:
            return "No timer running. Say \"focus\" to start one!"
        left = max(0, int(self.focus["end"] - time.time()))
        what = "focus time" if self.focus["phase"] == "work" else "break"
        return f"{left // 60}:{left % 60:02d} of {what} left."

    def check_focus(self, now):
        f = self.focus
        if not f or now < f["end"]:
            return
        if f["phase"] == "work":
            today = datetime.now().strftime("%Y-%m-%d")
            if self.focus_day.get("date") != today:
                self.focus_day = {"date": today, "count": 0}
            self.focus_day["count"] += 1
            n = self.focus_day["count"]
            data = load_settings()
            data["focus_day"] = self.focus_day
            save_settings(data)
            long_break = n % 4 == 0
            mins = LONG_BREAK_MINUTES if long_break else BREAK_MINUTES
            self.focus = {"phase": "break", "end": now + mins * 60, "minutes": mins}
            if self.state in ("sleeping", "to_bed"):
                self.wake_request = True
            msg_ = (f"Great work! That's {n} focus session{'s' if n != 1 else ''} today. "
                    f"Take a {mins}-minute {'long ' if long_break else ''}break - stand up, "
                    "stretch and grab some water!")
            self.log_add("buddy", "Buddy: ", msg_)
            self.say(msg_, 10)
            self.bark(2)
            self.root.after(1500, lambda: self.start_anim("bow", kind="idle"))
            self.next_stretch = now + STRETCH_EVERY * 60   # the break counts as a stretch
        else:
            self.focus = None
            msg_ = "Break's over! Say \"focus\" when you're ready for the next one."
            self.log_add("buddy", "Buddy: ", msg_)
            self.say(msg_, 8)
            self.bark(1)

    def focus_badge(self, c, left, top, now):
        f = self.focus
        if not f:
            return
        secs = max(0, int(f["end"] - now))
        text = f"{secs // 60}:{secs % 60:02d}"
        if f["phase"] == "break":
            text = "Break " + text
        x = left + DOG_W / 2
        y = top - 6 * S
        tid = c.create_text(x, y, text=text, font=("Segoe UI", -int(10 * S), "bold"),
                            fill="white")
        x1, y1, x2, y2 = c.bbox(tid)
        rounded_rect(c, x1 - 4 * S, y1 - 1 * S, x2 + 4 * S, y2 + 1 * S, 6 * S,
                     fill="#7B5CD6" if f["phase"] == "work" else "#2EA67A", outline="")
        c.tag_raise(tid)

    # ---------- healthy-habit reminders ----------
    def check_habits(self, now):
        if not BREAK_REMINDERS or now < self.next_habit_check:
            return
        self.next_habit_check = now + 20
        active = now - self.last_move < 120
        if now - self.last_move > 300:       # you stepped away: that's a break
            self.active_since = None
            return
        if active and self.active_since is None:
            self.active_since = now
            self.next_stretch = now + STRETCH_EVERY * 60
        if self.focus and self.focus["phase"] == "work":
            return                            # don't interrupt focus time
        if not active or self.state not in ("follow", "perched"):
            return
        if now >= self.next_stretch:
            self.next_stretch = now + STRETCH_EVERY * 60
            self.say("You've been at it for a while - time to stretch! Stand up and reach "
                     "for the sky, like me!", 8)
            self.start_anim("bow", kind="idle", now=now)
            self.bark(1)
        elif now >= self.next_water:
            self.next_water = now + WATER_EVERY * 60
            self.say("Have you had some water lately? Go grab a glass!", 6)

    # ---------- PC alerts ----------
    def check_pc(self, now):
        if not PC_ALERTS or now < self.next_pc_check:
            return
        self.next_pc_check = now + 60
        b = battery_status()
        if b:
            pct, plugged = b
            if plugged:
                self.battery_warned = 100
            elif pct <= 10 and self.battery_warned > 10:
                self.battery_warned = 10
                self.alert(f"Your battery is at {pct}%! Plug in soon or I'll have to nap.")
            elif pct <= 20 and self.battery_warned > 20:
                self.battery_warned = 20
                self.alert(f"Your battery is at {pct}% - time to find the charger!")
        if now >= self.next_disk_check:
            self.next_disk_check = now + 30 * 60
            today = datetime.now().strftime("%Y-%m-%d")
            for drive, free, total in disk_report():
                if (free < 5 or free / max(total, 1) < 0.05) and self.disk_warned.get(drive) != today:
                    self.disk_warned[drive] = today
                    self.alert(f"Your {drive} drive is almost full - only {free:.1f} GB left. "
                               "Emptying the Recycle Bin or Downloads folder can help.")

    def alert(self, text):
        self.log_add("buddy", "Buddy: ", text)
        self.say(text, 10)
        self.play("yelp")
        if self.state in ("sleeping", "to_bed"):
            self.wake_request = True

    # ---------- morning hello ----------
    def check_hello(self, now):
        if not MORNING_HELLO or self.hello_pending is not None:
            if self.hello_pending is not None and now >= self.hello_pending:
                self.hello_pending = None
                self.briefing(first_of_day=True)
            return
        today = datetime.now()
        if today.hour < 4 or self.last_hello == today.strftime("%Y-%m-%d"):
            return
        if now - self.last_move < 2:        # your first bit of activity today
            self.last_hello = today.strftime("%Y-%m-%d")
            data = load_settings()
            data["last_hello"] = self.last_hello
            save_settings(data)
            if WEATHER and not self.weather:
                self.refresh_weather()
                self.hello_pending = now + 6   # give the weather a moment to arrive
            else:
                self.hello_pending = now + 1.5

    def briefing(self, first_of_day=False):
        now = datetime.now()
        part = "morning" if now.hour < 12 else "afternoon" if now.hour < 18 else "evening"
        lines = [f"Good {part}! It's {now:%A, %B} {now.day}."]
        w = self.weather if WEATHER else None
        if w:
            words = {"rain": "rainy", "storm": "stormy", "snow": "snowy", "clear": "clear",
                     "cloudy": "cloudy", "fog": "foggy"}.get(w["kind"], w["kind"])
            place = f" in {w['place']}" if w.get("place") else ""
            tip = {"rain": " Bring an umbrella!", "storm": " Maybe stay cosy inside!",
                   "snow": " Bundle up!"}.get(w["kind"], "")
            if not tip and w["temp_c"] < 0:
                tip = " Wear a warm coat!"
            elif not tip and w["temp_c"] > 28:
                tip = " Stay cool and drink lots of water!"
            lines.append(f"It's {temp_text(w)} and {words}{place}.{tip}")
        todays = [r for r in self.reminders
                  if datetime.fromtimestamp(r["at"]).date() == now.date()]
        if todays:
            lines.append("Today's reminders: " + "; ".join(
                f"{r['text'] or 'timer'} at {nice_time(r['at'])}" for r in todays[:4]) + ".")
        open_items = [i["text"] for i in self.todo if not i["done"]]
        if open_items:
            more = f" and {len(open_items) - 3} more" if len(open_items) > 3 else ""
            lines.append(f"On your list: {', '.join(open_items[:3])}{more}.")
        if not todays and not open_items:
            lines.append("Nothing on your list yet - a fresh start!")
        if NEEDS and self.bowl_food == 0 and self.bed is not None:
            lines.append("Also... my bowl is empty. Just saying!")
        lines.append("Let's start with a big stretch!" if first_of_day and part == "morning"
                     else "Have a great day!")
        self.log_add("buddy", "Buddy: ", "\n".join(lines))
        if self.state in ("sleeping", "to_bed"):
            self.wake_request = True
        self.bubble_queue = list(lines)
        self.next_bubble_at = 0.0
        self.bark(2)
        if first_of_day and part == "morning":
            self.root.after(int(5000 * (len(lines) - 1)), lambda: self.start_anim("bow"))

    def run_bubble_queue(self, now):
        if self.bubble_queue and now >= self.next_bubble_at and now > self.bubble_end + 0.3:
            line = self.bubble_queue.pop(0)
            secs = min(9, max(4, len(line) * 0.07))
            self.say(line, secs)
            self.next_bubble_at = now + secs + 0.3

    # ---------- to-do list ----------
    def save_todo(self):
        data = load_settings()
        data["todo"] = self.todo
        save_settings(data)

    def todo_text(self):
        if not self.todo:
            return "Your list is empty! Add things with \"note: buy milk\"."
        open_items = [i for i in self.todo if not i["done"]]
        done = [i for i in self.todo if i["done"]]
        lines = [f"{n}. {i['text']}" for n, i in enumerate(open_items, 1)]
        if done:
            lines.append("Done: " + ", ".join(i["text"] for i in done[-5:]))
        return ("Here's your list:\n" if open_items else "All done! ") + "\n".join(lines)

    def _find_item(self, what, include_done=False):
        what = what.strip().lower()
        pool = [i for i in self.todo if include_done or not i["done"]]
        if what.isdigit():
            n = int(what)
            open_items = [i for i in self.todo if not i["done"]]
            return open_items[n - 1] if 1 <= n <= len(open_items) else None
        what = re.sub(r"^(the|my)\s+", "", what)
        for i in pool:
            if i["text"].lower() == what:
                return i
        for i in pool:
            if what in i["text"].lower():
                return i
        words = set(re.findall(r"[a-z0-9']+", what))
        best = max(pool, key=lambda i: len(words & set(re.findall(r"[a-z0-9']+", i["text"].lower()))),
                   default=None)
        if best and words & set(re.findall(r"[a-z0-9']+", best["text"].lower())):
            return best
        return None

    def todo_done(self, what):
        item = self._find_item(what)
        if not item:
            return f"I couldn't find \"{what}\" on your list."
        item["done"] = True
        self.save_todo()
        self.refresh_todo_window()
        self.count("chores", play=1, happy=1)
        left = sum(not i["done"] for i in self.todo)
        self.start_anim("wag", kind="idle")
        return f"Checked off \"{item['text']}\"! " + (f"{left} to go." if left else "All done - good job!")

    def todo_remove(self, what):
        item = self._find_item(what, include_done=True)
        if not item:
            return f"I couldn't find \"{what}\" on your list."
        self.todo.remove(item)
        self.save_todo()
        self.refresh_todo_window()
        return f"Removed \"{item['text']}\" from your list."

    def open_todo_window(self):
        if self.todo_win is not None:
            try:
                self.todo_win.deiconify()
                self.todo_win.lift()
                self.force_focus(self.todo_win)
                return
            except tk.TclError:
                self.todo_win = None
        w = tk.Toplevel(self.root)
        self.todo_win = w
        w.title("Buddy - to-do list")
        w.attributes("-topmost", True)
        w.configure(bg=CHAT_BG)
        w.protocol("WM_DELETE_WINDOW", self.close_todo_window)
        pad = int(10 * S)
        font = ("Segoe UI", -int(13 * S))
        self.todo_box = tk.Listbox(w, font=font, width=40, height=12, activestyle="none",
                                   selectmode="extended", relief="solid", bd=1)
        self.todo_box.pack(fill="both", expand=True, padx=pad, pady=(pad, 6))
        self.todo_box.bind("<Double-Button-1>", lambda e: toggle())
        row = tk.Frame(w, bg=CHAT_BG)
        row.pack(fill="x", padx=pad)
        entry = tk.Entry(row, font=font, relief="solid", bd=1)
        entry.pack(side="left", fill="x", expand=True, ipady=int(3 * S))
        btn = dict(font=font, relief="flat", cursor="hand2", padx=int(8 * S), pady=int(2 * S))

        def add(event=None):
            text = entry.get().strip()
            if text:
                self.todo.append({"text": text, "done": False, "added": time.time()})
                entry.delete(0, "end")
                self.save_todo()
                self.refresh_todo_window()

        def selected():
            return [self.todo_order[i] for i in self.todo_box.curselection()
                    if i < len(self.todo_order)]

        def toggle():
            for item in selected():
                item["done"] = not item["done"]
                if item["done"]:
                    self.count("chores", play=1, happy=1)
            self.save_todo()
            self.refresh_todo_window()

        def delete():
            for item in selected():
                self.todo.remove(item)
            self.save_todo()
            self.refresh_todo_window()

        entry.bind("<Return>", add)
        tk.Button(row, text="Add", command=add, bg=COLLAR, fg="white", activebackground="#2559A0",
                  activeforeground="white", **btn).pack(side="left", padx=(6, 0))
        bar = tk.Frame(w, bg=CHAT_BG)
        bar.pack(fill="x", padx=pad, pady=pad)
        for label, cmd in (("Done / not done", toggle), ("Delete", delete)):
            tk.Button(bar, text=label, command=cmd, bg="#F1E4CF", fg="#4A3320",
                      activebackground="#E6D2B2", **btn).pack(side="left", padx=(0, 6))
        tk.Button(bar, text="Clear finished", bg="#F1E4CF", fg="#4A3320",
                  activebackground="#E6D2B2",
                  command=lambda: (setattr(self, "todo", [i for i in self.todo if not i["done"]]),
                                   self.save_todo(), self.refresh_todo_window()),
                  **btn).pack(side="left")
        tk.Label(w, text="Double-click an item to tick it off.", bg=CHAT_BG, fg="#8A8A8A",
                 font=("Segoe UI", -int(11 * S))).pack(pady=(0, pad))
        self.refresh_todo_window()
        self.place_near_pointer(w)
        self.force_focus(w)
        entry.focus_set()

    def refresh_todo_window(self):
        if self.todo_win is None:
            return
        try:
            box = self.todo_box
            box.delete(0, "end")
            self.todo_order = [i for i in self.todo if not i["done"]] + [i for i in self.todo if i["done"]]
            for i in self.todo_order:
                box.insert("end", ("✓  " if i["done"] else "•  ") + i["text"])
                if i["done"]:
                    box.itemconfigure("end", fg="#9A9A9A")
        except tk.TclError:
            self.todo_win = None

    def close_todo_window(self):
        if self.todo_win is not None:
            self.todo_win.destroy()
            self.todo_win = None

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
            subprocess.Popen([pythonw_exe(), os.path.abspath(__file__), "--here", "--after-update"],
                             cwd=APP_DIR, creationflags=0x00000008 | 0x00000200, close_fds=True)
        except OSError as e:
            self.ui.put(("error", f"Updated to {version}, but I couldn't restart myself ({e}). "
                                  "Please open me again from my shortcut."))
            return
        self.root.after(300, self.shutdown)

    # ---------- chat box ----------
    def build_chat(self):
        w = tk.Toplevel(self.root)
        w.title("Buddy")
        w.attributes("-topmost", True)
        w.configure(bg=CHAT_BG)
        w.resizable(False, False)
        w.protocol("WM_DELETE_WINDOW", self.close_chat)

        font = ("Segoe UI", -int(13 * S))
        bold = ("Segoe UI", -int(13 * S), "bold")
        pad = int(8 * S)

        self.log = tk.Text(w, width=38, height=12, wrap="word", font=font,
                           bg=CHAT_BG, fg=TEXT_COLOR, relief="flat",
                           padx=pad, pady=pad, state="disabled", cursor="arrow")
        self.log.tag_configure("you", foreground=COLLAR, font=bold)
        self.log.tag_configure("buddy", foreground="#9A5A22", font=bold)
        self.log.tag_configure("note", foreground="#8A8A8A")
        self.log.tag_configure("plan", foreground="#5A5A5A", lmargin1=pad, lmargin2=pad)
        self.log.pack(fill="both", expand=True)

        # Approval buttons (only shown when he wants to do something)
        self.approve_row = tk.Frame(w, bg=CHAT_BG)
        btn = dict(font=font, relief="flat", fg="white", activeforeground="white",
                   padx=int(8 * S), pady=int(2 * S))
        tk.Button(self.approve_row, text="Do it", bg="#2E8B57", activebackground="#24704A",
                  command=lambda: self.answer_approval("once"), **btn
                  ).pack(side="left", padx=(0, int(4 * S)))
        tk.Button(self.approve_row, text="Do all steps", bg=COLLAR, activebackground="#2559A0",
                  command=lambda: self.answer_approval("all"), **btn
                  ).pack(side="left", padx=(0, int(4 * S)))
        tk.Button(self.approve_row, text="No", bg="#B04040", activebackground="#8E3333",
                  command=lambda: self.answer_approval("no"), **btn).pack(side="left")

        # Tricks menu: click a button and he does it
        tricks = tk.Frame(w, bg=CHAT_BG)
        tricks.pack(fill="x", padx=pad, pady=(0, int(6 * S)))
        small = ("Segoe UI", -int(11 * S))
        menu = [("Sit", "sit"), ("Spin", "spin"), ("Roll over", "roll"), ("Beg", "beg"),
                ("Paw", "paw"), ("Play dead", "dead"), ("Speak", "speak"), ("Jump", "jump"),
                ("Lie down", "lie"), ("Good boy!", "wag"), ("Fetch", "fetch"), ("Bed", "bed"),
                ("Dance", "dance"), ("Backflip", "backflip"), ("Moonwalk", "moonwalk"),
                ("Wave", "wave"), ("Treat", "treat"), ("Fill bowl", "feed")]
        for i, (label, name) in enumerate(menu):
            tk.Button(tricks, text=label, font=small, relief="flat", bd=0,
                      bg="#F1E4CF", fg="#4A3320", activebackground="#E6D2B2",
                      activeforeground="#4A3320", cursor="hand2", pady=int(2 * S),
                      command=lambda n=name: self.menu_trick(n)
                      ).grid(row=i // 6, column=i % 6, sticky="ew",
                             padx=int(2 * S), pady=int(2 * S))
        for col in range(6):
            tricks.grid_columnconfigure(col, weight=1)
        helpers = tk.Frame(w, bg=CHAT_BG)
        helpers.pack(fill="x", padx=pad, pady=(0, int(6 * S)))
        for label, cmd in ((f"Focus {FOCUS_MINUTES} min", lambda: self.submit("focus")),
                           ("To-do list", self.open_todo_window), ("My day", self.briefing)):
            tk.Button(helpers, text=label, font=small, relief="flat", bd=0, bg="#E3ECF8",
                      fg="#24508C", activebackground="#CFDDF2", cursor="hand2",
                      pady=int(2 * S), command=cmd).pack(side="left", fill="x", expand=True,
                                                          padx=int(2 * S))

        self.entry_row = tk.Frame(w, bg=CHAT_BG)
        self.entry_row.pack(fill="x", padx=pad, pady=(0, int(4 * S)))
        self.entry = tk.Entry(self.entry_row, font=font, relief="solid", bd=1)
        self.entry.pack(side="left", fill="x", expand=True, ipady=int(4 * S))
        tk.Button(self.entry_row, text="Send", command=self.send, font=font, relief="flat",
                  bg=COLLAR, fg="white", activebackground="#2559A0",
                  activeforeground="white", padx=int(10 * S)
                  ).pack(side="left", padx=(int(6 * S), 0))
        tk.Button(self.entry_row, text="Settings", command=self.open_settings, font=font,
                  relief="flat", bg="#E8E1D4", fg="#4A3320", activebackground="#D9CFBE",
                  padx=int(8 * S)).pack(side="left", padx=(int(4 * S), 0))
        tk.Label(w, text="Enter to send  -  Esc to close  -  Ctrl+Shift+M to talk  -  "
                         "Ctrl+Shift+X stops him",
                 bg=CHAT_BG, fg="#8A8A8A", font=("Segoe UI", -int(11 * S))
                 ).pack(pady=(0, int(6 * S)))

        self.entry.bind("<Return>", lambda e: self.send())
        self.entry.bind("<Key>", lambda e: setattr(self, "last_move", time.time()))
        w.bind("<Escape>", lambda e: self.close_chat())

        if self.brain == "claude":
            intro = "Say hi to Buddy! He's Claude in a puppy suit."
            if not load_api_key():
                intro += "\nFirst, paste your API key (starts with sk-ant-) here and press Enter."
        else:
            intro = "Say hi to Buddy! His brain is the AI on this PC (Qwen)."
        intro += ("\nSay \"Hey Buddy\" to talk to him, or highlight text and press "
                  "Ctrl+Shift+E for help with it.")
        intro += ("\nHelpers: \"focus\", \"note: buy milk\", \"what's on my list\", "
                  "\"15% of 80\", \"5 km in miles\", \"100 usd in euros\", \"next song\", "
                  "\"battery\", \"my day\".")
        intro += ("\nAsk him to open apps, sites or folders and he'll just do it. "
                  "Before clicking or typing, he'll ask first.\n"
                  "Press Ctrl+Shift+M to talk to him out loud.\n"
                  "Tricks: sit, spin, roll over, beg, paw, play dead, speak, jump, "
                  "lie down, fetch, good boy.\n"
                  "Type /qwen or /claude to switch brains, /voice, /bark or /quiet for "
                  "his sound, and /outfit santa (or party, witch, sunglasses, flowers, "
                  "none, auto).")
        self.log_add("note", "", intro)

        w.update_idletasks()
        if HIDE_FROM_SCREENSHOTS:
            hide_from_capture(user32.GetParent(w.winfo_id()))
        w.withdraw()
        self.chat = w

    def menu_trick(self, name):
        if name == "bed":
            self.go_to_bed()
        else:
            self.do_trick(name)

    def log_add(self, tag, label, text):
        self.log.configure(state="normal")
        if label:
            self.log.insert("end", label, tag)
        body_tag = tag if tag in ("note", "plan") else ()
        self.log.insert("end", text + "\n\n", body_tag)
        self.log.configure(state="disabled")
        self.log.see("end")

    def open_chat(self, px=None, py=None, focus=True):
        if px is not None:
            self.chat.update_idletasks()
            cw, ch = self.chat.winfo_reqwidth(), self.chat.winfo_reqheight()
            vx, vy, vw, vh = virtual_screen()
            x = min(max(px + int(40 * S), vx), vx + vw - cw - 10)
            y = min(max(py + int(70 * S), vy), vy + vh - ch - 60)
            self.chat.geometry(f"+{int(x)}+{int(y)}")
        self.chat.deiconify()
        self.chat.lift()
        if focus:   # (not when he's working, so he doesn't steal focus from his task)
            self.force_focus(self.chat)
            self.entry.focus_set()
        self.chat_open = True
        self.last_move = time.time()

    def close_chat(self):
        if self.approval_event is not None and self.approve_row.winfo_ismapped():
            self.answer_approval("no")
        self.chat.withdraw()
        self.chat_open = False
        self.chat_hidden_for_task = False
        self.last_move = time.time()

    def force_focus(self, win):
        """Windows normally stops background apps from grabbing focus;
        this politely borrows it so you can type straight away."""
        try:
            win.update_idletasks()
            hwnd = user32.GetParent(win.winfo_id())
            fg = user32.GetForegroundWindow()
            fg_thread = user32.GetWindowThreadProcessId(fg, None)
            me = ctypes.windll.kernel32.GetCurrentThreadId()
            user32.AttachThreadInput(me, fg_thread, True)
            user32.SetForegroundWindow(hwnd)
            user32.BringWindowToTop(hwnd)
            user32.AttachThreadInput(me, fg_thread, False)
        except Exception:
            pass
        win.focus_force()

    def send(self):
        text = self.entry.get().strip()
        if not text:
            return
        if self.busy:
            self.log_add("note", "", "I'm still busy. Press Ctrl+Shift+X to stop me.")
            return
        self.entry.delete(0, "end")
        self.submit(text)

    def submit(self, text, by_voice=False):
        self.last_move = time.time()
        self.panted = False
        self.spoken_request = by_voice
        self.speaker.stop()

        # Pasting an API key into the chat box saves it (it's never sent to the AI)
        if text.startswith("sk-ant-") and " " not in text:
            path = os.path.join(DATA_DIR, API_KEY_FILE)
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
                os.environ.pop("ANTHROPIC_API_KEY", None)
                msg = "Got it, key saved! Woof! Now say hi."
            except OSError as e:
                msg = f"I couldn't save the key ({e})."
            self.log_add("you", "You: ", "sk-ant-" + "*" * 8 + text[-4:])
            self.log_add("buddy", "Buddy: ", msg)
            self.say(msg, 5)
            return

        # Brain switching
        if text.lower() in ("/qwen", "/local", "/claude"):
            self.brain = "claude" if text.lower() == "/claude" else "local"
            self.local = (None, None, None)
            name = "Claude" if self.brain == "claude" else "the AI on this PC"
            self.log_add("note", "", f"Brain switched to {name}.")
            self.say("New brain, who dis? Woof!", 4)
            self.bark(1)
            return

        if text.lower() in ("/settings", "settings"):
            self.open_settings()
            return
        low = text.lower().strip().rstrip("!.?")
        if low in ("update", "/update", "update yourself", "install the update", "install update",
                   "check for updates", "check for update", "are there any updates", "buddy update"):
            self.log_add("you", "You: ", text)
            self.install_update()
            return
        if low in ("/version", "version", "what version are you", "which version are you"):
            self.log_add("you", "You: ", text)
            self.log_add("buddy", "Buddy: ", f"I'm Pointer Buddy version {VERSION}.")
            self.say(f"I'm version {VERSION}!", 3)
            return
        if text.lower() in ("/memory", "what do you remember about me", "what do you remember"):
            self.log_add("you", "You: ", text)
            self.log_add("buddy", "Buddy: ", "Here's what I remember:\n" +
                         "\n".join("- " + f for f in MEMORY_FACTS) if MEMORY_FACTS
                         else "I don't remember anything about you yet. Tell me about yourself!")
            return
        if text.lower() in ("/forget all", "forget everything"):
            self.forget("all")
            self.say("Okay, my memory is clean.", 3)
            return
        if text.lower() in ("/reminders", "what are my reminders", "show my reminders"):
            self.log_add("you", "You: ", text)
            self.log_add("buddy", "Buddy: ", "Coming up:\n" + "\n".join(
                f"- {r['text'] or 'timer'} - {nice_time(r['at'])}" for r in self.reminders)
                if self.reminders else "You have no reminders right now.")
            return
        if text.lower() in ("/reminders clear", "cancel all reminders", "clear my reminders"):
            self.reminders = []
            self.save_reminders()
            self.log_add("note", "", "All reminders cancelled.")
            return

        # Outfits
        if text.lower().startswith("/outfit"):
            choice = text[7:].strip().lower() or "auto"
            options = ("auto", "none", "santa", "party", "witch", "sunglasses", "flowers")
            if choice in options:
                self.outfit = choice
                self.log_add("note", "", f"Outfit: {choice}. (Options: {', '.join(options)})")
                self.start_anim("spin")
            else:
                self.log_add("note", "", f"I don't have that one. Try: {', '.join(options)}")
            return

        # Tricks: instant, no AI needed
        trick = parse_trick(text)
        if trick:
            self.log_add("you", "You (spoken): " if by_voice else "You: ", text)
            self.do_trick(trick)
            return

        # Everyday helpers: focus, to-do, math, conversions, music, battery, my day
        if INSTANT_COMMANDS and self.helper_command(text, by_voice):
            return

        # Simple commands: instant, no AI needed
        instant = parse_instant(text) if INSTANT_COMMANDS else None
        if instant:
            actions, reply = instant
            self.log_add("you", "You (spoken): " if by_voice else "You: ", text)
            self.log_add("buddy", "Buddy: ", reply)
            self.say_reply(reply)
            if actions:
                threading.Thread(target=self.execute, args=(actions,), daemon=True).start()
            return

        # Sound switching
        if text.lower() in ("/voice", "/bark", "/quiet"):
            self.sound = {"/voice": "voice", "/bark": "bark", "/quiet": "off"}[text.lower()]
            self.log_add("note", "", {"voice": "I'll answer out loud when you talk to me (Ctrl+Shift+M).",
                                      "bark": "Barks only from now on.",
                                      "off": "Shh... I'll stay quiet."}[self.sound])
            self.bark(1)
            return

        self.log_add("you", "You (spoken): " if by_voice else "You: ", text)
        key = ""
        if self.brain == "claude":
            key = load_api_key()
            if not key:
                msg = "I need an API key first! Paste it here in the chat box."
                self.log_add("buddy", "Buddy: ", msg)
                self.say(msg, 6)
                return

        self.busy = True
        self.stop.clear()
        threading.Thread(target=self.run_task, args=(text, key), daemon=True).start()

    # ---------- approvals ----------
    def answer_approval(self, choice):
        self.approve_row.pack_forget()
        self.approval = choice
        if choice != "no" and self.chat_open:
            # Get the chat box out of the way while he works
            self.chat.withdraw()
            self.chat_hidden_for_task = True
        self.approval_event.set()

    def stop_task(self):
        self.stop.set()
        self.speaker.stop()
        self.play("yelp")
        if self.approve_row.winfo_ismapped():
            self.answer_approval("no")

    # ---------- messages from the task thread ----------
    def process_ui(self, now):
        while True:
            try:
                kind, *args = self.ui.get_nowait()
            except queue.Empty:
                return
            if kind == "thinking":
                self.thinking = args[0]
                if self.thinking:
                    self.say("Hmm", 3600)
                    if not self.panted:   # a happy pant while he thinks (once per task)
                        self.panted = True
                        self.play("pant")
                else:
                    self.bubble_end = min(self.bubble_end, now)
            elif kind == "error":
                self.log_add("buddy", "Buddy: ", args[0])
                self.say(shorten(args[0], BUBBLE_MAX_CHARS), 8)
                self.play("yelp")
                self.last_move = now
            elif kind == "say":
                self.log_add("buddy", "Buddy: ", args[0])
                self.say_reply(args[0])
                self.last_move = now
            elif kind == "note":
                self.log_add("note", "", args[0])
            elif kind == "bubble":
                self.say(args[0], 4)
            elif kind == "tray":
                self.tray_command(args[0])
            elif kind == "call":   # a background job asking to update a window
                try:
                    args[0]()
                except tk.TclError:
                    pass
            elif kind == "update_available":
                self.update_available(*args)
            elif kind == "update_done":
                self.say(f"Updated to {args[0]}! Restarting...", 3)
                self.restart_after_update(args[0])
            elif kind == "plan":
                self.log_add("plan", "", "\n".join("- " + line for line in args[0]))
            elif kind == "approve":
                self.log_add("plan", "", "Can I do this?\n" +
                             "\n".join("- " + line for line in args[0]))
                if not self.chat_open or self.chat_hidden_for_task:
                    self.open_chat(focus=False)
                    self.chat_hidden_for_task = False
                self.approve_row.pack(fill="x", padx=int(8 * S), pady=(0, int(6 * S)),
                                      before=self.entry_row)
            elif kind == "heard":
                self.listening = False
                self.bubble_end = min(self.bubble_end, now)
                text = args[0]
                if not text:
                    self.say("I didn't hear anything. Press Ctrl+Shift+M and try again.", 4)
                    self.play("yelp")
                elif self.busy:
                    self.say("I'm still busy. Ctrl+Shift+X stops me.", 4)
                else:
                    self.submit(text, by_voice=True)
            elif kind == "wake":
                self.on_wake(args[0])
            elif kind == "wake_error":
                self.wake.failures += 1
                log_error("Wake word: " + args[0])
                if self.wake.failures == 1:
                    self.log_add("note", "", "I can't listen for \"Hey Buddy\": " + args[0] +
                                 " (Ctrl+Shift+M still works.)")
            elif kind == "heard_error":
                self.listening = False
                msg = ("My ears aren't working: " + args[0] +
                       " Check your microphone, and that Windows speech recognition "
                       "is installed for your language.")
                self.log_add("note", "", msg)
                self.say("My ears aren't working - see the chat box.", 5)
            elif kind == "clip_result":
                self.thinking = False
                self.bubble_end = min(self.bubble_end, now)
                self.say("Here you go! Woof!", 3)
                self.clip_show(*args)
            elif kind == "trick":
                self.do_trick(args[0])
            elif kind == "weather":
                self.got_weather(args[0])
            elif kind == "weather_error":
                log_error("Weather: " + args[0])
            elif kind == "fetch":
                self.throw_ball(from_dog=True)
            elif kind == "reminder":
                self.add_reminder(*args)
            elif kind == "remember":
                self.remember(args[0])
            elif kind == "forget":
                self.forget(args[0])
            elif kind == "done":
                self.busy = False
                self.thinking = False
                self.approve_row.pack_forget()
                if self.chat_hidden_for_task:
                    self.chat_hidden_for_task = False
                    self.open_chat(focus=False)
                self.next_popup = now + POPUP_EVERY

    # ---------- the task thread: think, ask, act, look, repeat ----------
    def run_task(self, text, key):
        try:
            self.task_loop(text, key)
        except Exception as e:
            self.ui.put(("error", f"Oops, something broke: {e}"))
        finally:
            self.ui.put(("done",))

    def task_loop(self, text, key):
        self.look_screen = None   # None = the screen the mouse is on
        brain = self.brain
        model = MODEL
        if brain == "local":
            if not self.local[0]:
                base, found, kind, report = find_local_model()
                if not base:
                    self.ui.put(("note", "What I tried:\n" + "\n".join("- " + r for r in report)))
                    self.ui.put(("error", "I can't reach Qwen on this PC. "
                                          "See the chat box for what I tried."))
                    return
                self.local = (base, found, kind)
                self.ui.put(("note", f"Connected to {found} "
                                     f"({'Ollama' if kind == 'ollama' else 'LM Studio'})."))
            model = self.local[1]
            vision = looks_like_vision(model) if LOCAL_VISION == "auto" else bool(LOCAL_VISION)
        else:
            vision = True
        vision = vision and SEND_SCREENSHOTS

        approve_all = not ASK_BEFORE_ACTING
        message = text
        for step in range(MAX_STEPS):
            if self.stop.is_set():
                self.ui.put(("say", "Okay, I stopped."))
                return

            entry = {"role": "user", "text": message, "image": None}
            if vision:
                monitors = all_monitors()
                rect = None
                if self.look_screen and 1 <= self.look_screen <= len(monitors):
                    rect = monitors[self.look_screen - 1]
                png, iw, ih, sw, sh, ox, oy = take_screenshot(rect)
                self.shot = (iw, ih, sw, sh, ox, oy)
                entry["image"] = base64.b64encode(png).decode("ascii")
                number = next((i + 1 for i, m in enumerate(monitors)
                               if m[0] == ox and m[1] == oy), 1)
                entry["text"] += (f"\n[Screenshot of screen {number} of {len(monitors)}: "
                                  f"{iw}x{ih} pixels]")
            self.history.append(entry)
            self.trim_history()

            self.ui.put(("thinking", True))
            try:
                if brain == "claude":
                    raw = ask_claude(key, self.history, vision)
                else:
                    raw = ask_local(self.local[0], model, self.history, vision, self.local[2])
            except Exception as e:
                self.history.pop()
                if brain == "local":
                    self.local = (None, None, None)
                self.ui.put(("thinking", False))
                self.ui.put(("error", friendly_error(e, brain)))
                return
            self.ui.put(("thinking", False))
            self.history.append({"role": "assistant", "text": raw, "image": None})

            say, actions, done = parse_reply(raw)
            if not vision:
                actions = [a for a in actions if a["type"] not in ("click", "scroll", "look")]
            if say or not actions:
                self.ui.put(("say", say or "Woof?"))
            if not actions:
                return
            if self.stop.is_set():
                self.ui.put(("say", "Okay, I stopped."))
                return

            # Ask first (harmless things like timers don't need asking)
            plan = [describe(a) for a in actions]
            if not approve_all and any(a["type"] not in SAFE_ACTIONS for a in actions):
                choice = self.wait_for_approval(plan)
                if choice == "no":
                    self.history.append({"role": "user", "image": None,
                                         "text": "The user said no to those actions. Don't do them."})
                    self.history.append({"role": "assistant", "image": None,
                                         "text": '{"say": "Okay!", "actions": [], "done": true}'})
                    self.ui.put(("say", "Okay, I won't."))
                    return
                approve_all = approve_all or choice == "all"
            else:
                self.ui.put(("plan", plan))

            time.sleep(0.3)   # let the chat box get out of the way
            results = self.execute(actions)
            if self.stop.is_set():
                self.ui.put(("say", "Okay, I stopped."))
                return
            if done and not any(a["type"] == "look" for a in actions):
                return
            time.sleep(1.0)   # let the screen update before looking again
            message = ("Results: " + "; ".join(results) + ". Continue the task. If it's "
                       "finished, reply with \"done\": true and no actions.")

        self.ui.put(("say", "That took a lot of steps, so I paused. Want me to keep going?"))

    def trim_history(self):
        self.history = self.history[-REMEMBER_MESSAGES:]
        while self.history and self.history[0]["role"] != "user":
            self.history.pop(0)

    def wait_for_approval(self, plan):
        self.approval = None
        self.approval_event.clear()
        self.ui.put(("approve", plan))
        while not self.approval_event.wait(0.2):
            if self.stop.is_set():
                return "no"
        return self.approval

    def execute(self, actions):
        results = []
        for a in actions:
            if self.stop.is_set():
                results.append("stopped by the user")
                break
            label = describe(a)
            try:
                self.do_action(a)
                results.append(f"done: {label}")
            except Exception as e:
                results.append(f"FAILED: {label} ({e})")
            time.sleep(0.4)
        return results

    def to_screen(self, x, y):
        iw, ih, sw, sh, ox, oy = getattr(self, "shot", (1, 1, 1, 1, 0, 0))
        if iw <= 1:
            raise ValueError("no screenshot to aim with")
        return ox + float(x) * sw / iw, oy + float(y) * sh / ih

    def do_action(self, a):
        t = a["type"]
        if t == "open_app":
            name = str(a.get("name", "")).strip()
            target = find_app(name) or APPS.get(name.lower())
            if target:
                os.startfile(target)
            else:   # use Start menu search for anything else
                press_keys("win")
                time.sleep(0.9)
                type_text(name)
                time.sleep(1.2)
                press_keys("enter")
            time.sleep(1.0)
        elif t == "open_url":
            url = str(a.get("url", ""))
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            webbrowser.open(url)
            time.sleep(1.0)
        elif t == "search_web":
            webbrowser.open("https://www.google.com/search?q="
                            + urllib.parse.quote_plus(str(a.get("query", ""))))
            time.sleep(1.0)
        elif t == "open_folder":
            os.startfile(folder_path(str(a.get("folder", ""))))
            time.sleep(0.8)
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
        elif t == "remember":
            self.ui.put(("remember", str(a.get("fact", "")).strip()))
        elif t == "forget":
            self.ui.put(("forget", str(a.get("fact", "")).strip()))
        elif t == "volume":
            change = str(a.get("change", "up")).lower()
            if change == "mute":
                press_keys("volumemute")
            else:
                for _ in range(5):
                    press_keys("volumeup" if change == "up" else "volumedown")
        elif t == "lock_pc":
            user32.LockWorkStation()
        elif t == "press_keys":
            press_keys(str(a.get("keys", "")))
        elif t == "type_text":
            type_text(str(a.get("text", "")))
        elif t == "wait":
            time.sleep(min(10.0, max(0.0, float(a.get("seconds", 1)))))
        elif t == "click":
            x, y = self.to_screen(a["x"], a["y"])
            mouse_click(x, y, "right" if a.get("button") == "right" else "left",
                        bool(a.get("double")))
        elif t == "scroll":
            x, y = self.to_screen(a.get("x", 0), a.get("y", 0))
            mouse_scroll(x, y, int(a.get("amount", -3)))
        elif t == "look":
            if a.get("screen"):   # look at a different monitor next time
                self.look_screen = int(a["screen"])
        elif t == "trick":
            name = str(a.get("name", "")).lower()
            self.ui.put(("trick", AI_TRICKS.get(name, name)))
            time.sleep(1.0)
        elif t == "fetch":
            self.ui.put(("fetch",))
        elif t == "media":
            key = str(a.get("key", "playpause")).lower()
            press_keys(key if key in ("playpause", "nexttrack", "prevtrack", "stopmedia")
                       else "playpause")
        else:
            raise ValueError(f"I don't know how to '{t}'")

    # ---------- drawing ----------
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
        if NEEDS and self.happiness < 30:
            lk["eyes"], lk["wag_speed"], lk["wag_amp"] = "sad", 2, 0.05
        if sleepy and self.focus and self.focus["phase"] == "work":
            lk["pose"] = "lie"   # lying quietly, keeping you company while you work
            lk["eyes"] = "closed" if now % 4.5 < 0.15 else "open"
            lk["wag_speed"], lk["wag_amp"] = 2, 0.08
            return lk
        if sleepy:
            lk["pose"] = "sleep"
            return lk
        if self.resting:
            lk["pose"] = "sit"
        if self.focus and self.focus["phase"] == "work" and self.state == "follow" and self.walk < 0.1:
            lk["pose"] = "lie"
        if self.state == "perched":
            lk["pose"] = "perch"
        if self.state == "eating":
            lk["head_dx"], lk["head_dy"] = 2.5, 8 + abs(math.sin(now * 9)) * 1.2
            lk["mouth"] = "open" if math.sin(now * 9) > 0 else "smile"
            lk["eyes"], lk["wag_speed"], lk["wag_amp"] = "happy", 14, 0.35
        if self.dancing or (self.anim and self.anim["name"] == "dance"):
            beat = 0.4 + min(1.0, self.music_level * 3) if self.music_on else 0.9
            lk["hop"] = abs(math.sin(now * 8)) * (2 + 6 * beat)
            lk["head_dx"] = math.sin(now * 4) * 1.5
            lk["flip"] = int(now / 0.9) % 2 == 1 and lk["pose"] != "perch"
            lk["eyes"], lk["mouth"], lk["wag_speed"], lk["wag_amp"] = "happy", "tongue", 18, 0.45
            if lk["pose"] == "perch":
                lk["hop"] *= 0.35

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
            elif name == "backflip":
                if k < 0.2:            # crouch...
                    lk["head_dy"] = 3
                elif k < 0.85:         # ...up and over...
                    air = (k - 0.2) / 0.65
                    lk["hop"] = math.sin(air * math.pi) * 18
                    if 0.3 < air < 0.7:
                        lk["pose"], lk["eyes"], lk["legs_wiggle"] = "belly", "happy", False
                else:                  # ...and stick the landing!
                    lk["eyes"], lk["mouth"] = "happy", "tongue"
            elif name == "moonwalk":
                lk["eyes"], lk["mouth"] = "happy", "smile"
                lk["head_dx"] = math.sin(now * 6) * 0.8
            elif name == "wave":
                lk["pose"], lk["mouth"], lk["wag_speed"], lk["wag_amp"] = "wave", "tongue", 14, 0.35
            elif name == "eat":
                lk["head_dy"] = 3 + abs(math.sin(now * 10)) * 2
                lk["mouth"] = "open" if math.sin(now * 10) > 0 else "smile"
                lk["eyes"], lk["wag_speed"], lk["wag_amp"] = "happy", 16, 0.4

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
        elif pose in ("sit", "beg", "paw", "scratch", "perch", "wave"):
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
        if sleepy and not (self.focus and self.focus["phase"] == "work"):
            self.draw_zzz(c, pen, now)
        self.focus_badge(c, left, top, now)
        if self.petting or (self.anim and self.anim["name"] == "wag"):
            if now >= self.next_heart:
                self.hearts.append((pen.x(head[0]) + random.uniform(-8, 8) * S,
                                    pen.y(head[1] - 9), now))
                self.next_heart = now + 0.28
        self.draw_hearts(c, now)
        if self.dancing or (self.anim and self.anim["name"] == "dance"):
            if now >= self.next_note:
                self.notes.append((pen.x(head[0]) + random.uniform(-10, 10) * S,
                                   pen.y(head[1] - 10), now,
                                   random.choice(("#7B5CD6", "#3C8DDB", "#E0568A", "#2EA67A"))))
                self.next_note = now + 0.45
        self.draw_notes(c, now)
        self.draw_weather(c, left, top, now)
        if t > 0:
            self.draw_bubble(c, left, head_y, t)

    # ----- body parts -----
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

    def draw_outfit(self, p, hx, hy, lk):
        kind = self.outfit_now()
        if kind in ("santa", "party", "rainhat", "beanie", "witch"):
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
        elif kind == "rainhat":   # yellow sou'wester
            p.blob(hx - 13.5, hy - 8, hx - 15, hy - 3.5, hx - 10, hy - 5.5, fill="#F2C230",
                   outline="#B8901A")
            p.oval(hx - 11, hy - 10.5, hx + 10, hy - 6.5, fill="#F2C230", outline="#B8901A")
            p.blob(hx - 7.5, hy - 8.5, hx - 6, hy - 15, hx + 2, hy - 16.5, hx + 6.5, hy - 9,
                   fill="#F2C230", outline="#B8901A")
        elif kind == "beanie":
            p.blob(hx - 9, hy - 7.5, hx - 7, hy - 14.5, hx + 1, hy - 17, hx + 7.5, hy - 10.5,
                   hx + 8, hy - 7.5, fill="#C8323C", outline="#7E1C24")
            p.stroke(hx - 9.3, hy - 7.6, hx + 8.4, hy - 8.2, fill="#F2F2F2", width=3)
            for kx in (-6, -2, 2):
                p.stroke(hx + kx, hy - 10, hx + kx + 1, hy - 14, fill="#A3262F", width=0.8)
            p.circle(hx - 0.5, hy - 17.5, 2.4, fill="#F2F2F2", outline="#BBBBBB")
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


def self_test():
    """Can this copy start? Checks the pieces that packaging sometimes leaves out."""
    report = os.path.join(APP_DIR, "selftest.txt")
    try:
        import ssl  # noqa: F401  (needed for weather, updates and Claude)
        ctypes.sizeof(INPUT)
        root = tk.Tk()
        root.withdraw()
        root.update_idletasks()
        if FROZEN and not HAVE_PIL:
            raise ImportError("Pillow (for smooth edges) wasn't packaged")
        if HAVE_PIL:     # draw a smooth test picture into a real see-through window
            win = tk.Toplevel(root)
            win.overrideredirect(True)
            win.geometry("40x40+-300+-300")
            global SMOOTH
            SMOOTH = True
            cv = smooth_canvas(win, 40, 40)
            cv.pack()
            win.update_idletasks()
            cv.create_oval(5, 5, 35, 35, fill="#D9A066", outline="#6B4022")
            cv.create_text(20, 20, text="ok", font=("Segoe UI", -12))
            LayeredPresenter(cv).show(cv.render())
            win.destroy()
        root.destroy()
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
    # With no console (pythonw), send any stray output to the log instead of nowhere
    if sys.stdout is None or sys.stderr is None:
        try:
            log = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
            sys.stdout = sys.stdout or log
            sys.stderr = sys.stderr or log
        except OSError:
            pass
    try:   # even a hard crash leaves a note in buddy_log.txt
        import faulthandler
        crash_log = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
        crash_log.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}] Buddy {VERSION} starting\n")
        faulthandler.enable(file=crash_log)
    except Exception:
        pass
    if "--selftest" in sys.argv:   # used by build_windows.py to check a packaged copy works
        sys.exit(self_test())
    if relaunch_without_console():
        return          # a quiet copy is starting; this console window can close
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
