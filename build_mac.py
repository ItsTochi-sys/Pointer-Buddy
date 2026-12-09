"""
Builds "Pointer Buddy.app" and a .dmg installer for Mac.
Run it with:  bash build_mac.sh   (or python3 build_mac.py)
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)


def step(text):
    print(f"\n=== {text} ===", flush=True)


def fail(text):
    print(f"\nSomething went wrong: {text}")
    sys.exit(1)


def is_good_python(exe):
    """python.org's Python: a modern Tk (needed for see-through windows), not Anaconda,
    not Apple's developer-tools Python (whose Tk is too old)."""
    if not exe or not os.path.isfile(exe) or "conda" in exe.lower():
        return False
    try:
        out = subprocess.run([exe, "-c", "import sys,os,tkinter;"
                              "print(tkinter.TkVersion);"
                              "print(os.path.isdir(os.path.join(sys.prefix,'conda-meta')))"],
                             capture_output=True, text=True, timeout=30).stdout.split()
        return len(out) == 2 and float(out[0]) >= 8.6 and out[1] == "False"
    except Exception:
        return False


def find_good_python():
    candidates = sorted(glob.glob("/Library/Frameworks/Python.framework/Versions/3.*/bin/python3"),
                        reverse=True)
    candidates += [shutil.which("python3") or "", "/opt/homebrew/bin/python3",
                   "/usr/local/bin/python3"]
    for exe in candidates:
        if is_good_python(exe):
            return exe
    return None


if "--here" not in sys.argv and not is_good_python(sys.executable):
    good = find_good_python()
    if good:
        print(f"Using {good} - it packages Buddy reliably.")
        sys.exit(subprocess.call([good, os.path.abspath(__file__), "--here"]))
    fail("this Mac needs the Python from python.org to build Buddy (Anaconda's and Apple's "
         "built-in Python can't make his see-through windows). Download the macOS installer "
         "from https://www.python.org/downloads/ , install it, then run this again.")

version = re.search(r'^VERSION = "([^"]+)"', open("pointer_buddy_mac.py", encoding="utf-8").read(),
                    re.M).group(1)
print(f"Building Pointer Buddy {version} with Python {sys.version.split()[0]} ({sys.executable})")

step("Installing the packaging tool (PyInstaller)")
if subprocess.call([sys.executable, "-m", "pip", "install", "--upgrade", "--quiet",
                    "pyinstaller"]) != 0:
    fail("couldn't install PyInstaller (are you online?)")

step("Packaging Buddy (this takes a minute)")
for folder in ("build", os.path.join("dist", "Pointer Buddy"), os.path.join("dist", "Pointer Buddy.app")):
    shutil.rmtree(folder, ignore_errors=True)
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
       "--name", "Pointer Buddy", "--icon", "buddy.icns",
       "--add-data", "sounds:sounds", "--add-data", "buddy.png:.",
       "--hidden-import", "faulthandler",
       "--osx-bundle-identifier", "com.pointerbuddy.puppy", "pointer_buddy_mac.py"]
if subprocess.call(cmd) != 0:
    fail("PyInstaller couldn't package Buddy (see the messages above)")
app = os.path.join("dist", "Pointer Buddy.app")

step("Testing the packaged app")
exe = os.path.join(app, "Contents", "MacOS", "Pointer Buddy")
try:
    ok = subprocess.run([exe, "--selftest"], timeout=90).returncode == 0
except Exception as e:
    print(e)
    ok = False
if not ok:
    report = os.path.expanduser("~/Library/Application Support/PointerBuddy/selftest.txt")
    if os.path.isfile(report):
        print(open(report, encoding="utf-8", errors="replace").read())
    fail("the packaged Buddy doesn't start. Make sure you're building with the Python "
         "from python.org, then run this again.")
print("The packaged app starts fine.")

step("Making the .dmg installer")
os.makedirs("installer", exist_ok=True)
dmg = os.path.join("installer", f"PointerBuddy-{version}.dmg")
if os.path.exists(dmg):
    os.remove(dmg)
stage = tempfile.mkdtemp()
shutil.copytree(app, os.path.join(stage, "Pointer Buddy.app"), symlinks=True)
os.symlink("/Applications", os.path.join(stage, "Applications"))
if subprocess.call(["hdiutil", "create", "-volname", "Pointer Buddy", "-srcfolder", stage,
                    "-ov", "-format", "UDZO", dmg]) != 0:
    fail("couldn't make the .dmg")
shutil.rmtree(stage, ignore_errors=True)
print(f"\nDone! Your installer is: {dmg}")
print("Friends open it and drag Pointer Buddy into Applications.")
print("It isn't signed by Apple, so the first time: right-click the app > Open > Open.")
subprocess.call(["open", "installer"])
