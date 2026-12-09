"""
Builds Pointer Buddy.exe and the PointerBuddySetup installer.
Run it with build_windows.bat (double-click), or:  python build_windows.py
"""
import glob
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)


def step(text):
    print(f"\n=== {text} ===", flush=True)


def fail(text):
    print(f"\nSomething went wrong: {text}")
    input("Press Enter to close...")
    sys.exit(1)


def find_plain_python():
    """A python.org Python, if one is installed (Anaconda's needs extra care)."""
    found = []
    try:
        out = subprocess.run(["py", "-0p"], capture_output=True, text=True, timeout=20).stdout
        found += re.findall(r"([A-Za-z]:\\[^\r\n]*python\.exe)", out)
    except Exception:
        pass
    for pattern in (os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Python",
                                 "Python3*", "python.exe"),
                    os.path.join(os.environ.get("ProgramFiles", ""), "Python3*", "python.exe")):
        found += sorted(glob.glob(pattern), reverse=True)
    for exe in found:
        exe = exe.strip()
        if os.path.isfile(exe) and "conda" not in exe.lower() and \
                not os.path.isdir(os.path.join(os.path.dirname(exe), "conda-meta")):
            return exe
    return None


if os.path.isdir(os.path.join(sys.prefix, "conda-meta")) and "--here" not in sys.argv:
    # Anaconda's Python keeps some of its pieces where the packaging tool can't find them,
    # so the packaged Buddy wouldn't start. Use the standard python.org Python instead.
    plain = find_plain_python()
    if not plain:
        print("This PC only has Anaconda's Python, which doesn't package apps reliably.")
        print("Installing the standard Python from python.org for you (just for your user)...")
        subprocess.call(["winget", "install", "-e", "--id", "Python.Python.3.12", "--scope", "user",
                         "--accept-package-agreements", "--accept-source-agreements"])
        plain = find_plain_python()
    if plain:
        print(f"Using {plain} - it packages more reliably than Anaconda's Python.")
        sys.exit(subprocess.call([plain, os.path.abspath(__file__), "--here"]))
    print("Couldn't install the standard Python, so trying with Anaconda's anyway.")

version = re.search(r'^VERSION = "([^"]+)"', open("pointer_buddy.py", encoding="utf-8").read(),
                    re.M).group(1)
print(f"Building Pointer Buddy {version} with Python {sys.version.split()[0]} ({sys.executable})")

# --- 1. PyInstaller -------------------------------------------------------
step("Installing the packaging tool (PyInstaller) and Pillow (for Buddy's smooth edges)")
if subprocess.call([sys.executable, "-m", "pip", "install", "--upgrade", "--quiet",
                    "pyinstaller", "pillow"]) != 0:
    fail("couldn't install PyInstaller and Pillow (are you online?)")

# --- 2. Anaconda / Miniconda keep some DLLs where PyInstaller doesn't look ----
extra = []
is_conda = os.path.isdir(os.path.join(sys.prefix, "conda-meta"))
if is_conda:
    step("Anaconda Python found - collecting the DLLs it keeps in Library\\bin")
    lib_bin = os.path.join(sys.prefix, "Library", "bin")
    patterns = ["ffi*.dll", "libffi*.dll", "libcrypto*.dll", "libssl*.dll", "liblzma*.dll",
                "libbz2*.dll", "zlib*.dll", "libexpat*.dll", "sqlite3*.dll", "libmpdec*.dll",
                "tcl8*.dll", "tk8*.dll", "libz*.dll"]
    for pattern in patterns:
        for dll in glob.glob(os.path.join(lib_bin, pattern)):
            print("  +", os.path.basename(dll))
            extra += ["--add-binary", f"{dll};."]
    if not any("ffi" in x.lower() for x in extra):
        print("  (no libffi DLL found - if the test below fails, install Python from python.org)")

# --- 3. Package -------------------------------------------------------------
env = dict(os.environ)
if is_conda:   # like "conda activate": lets PyInstaller find Anaconda's DLLs by itself
    env["PATH"] = os.pathsep.join([os.path.join(sys.prefix, "Library", "bin"),
                                   os.path.join(sys.prefix, "DLLs"), sys.prefix, env.get("PATH", "")])
step("Packaging Buddy (this takes a minute)")
for folder in ("build", os.path.join("dist", "Pointer Buddy")):
    shutil.rmtree(folder, ignore_errors=True)
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
       "--name", "Pointer Buddy", "--icon", "buddy.ico",
       "--add-data", "sounds;sounds", "--add-data", "buddy.ico;.",
       "--hidden-import", "faulthandler", "--hidden-import", "PIL.Image",
       "--hidden-import", "PIL.ImageDraw", "--hidden-import", "PIL.ImageFont",
       "--hidden-import", "PIL.ImageColor"] + extra + ["pointer_buddy.py"]
if subprocess.call(cmd, env=env) != 0:
    fail("PyInstaller couldn't package Buddy (see the messages above)")
exe = os.path.join("dist", "Pointer Buddy", "Pointer Buddy.exe")

# --- 4. Make sure the packaged app actually starts --------------------------
step("Testing the packaged app (if an error box pops up, click Close)")
proc = subprocess.Popen([exe, "--selftest"])
try:
    ok = proc.wait(timeout=60) == 0
except subprocess.TimeoutExpired:   # stuck on an error box
    proc.kill()
    ok = False
if not ok:
    report = os.path.join("dist", "Pointer Buddy", "selftest.txt")
    if os.path.isfile(report):
        print(open(report, encoding="utf-8", errors="replace").read())
    fail("the packaged Buddy doesn't start. Install Python from "
         "https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then run "
         "build_windows.bat again - it will use that Python automatically.")
print("The packaged app starts fine.")

# --- 5. Installer (Inno Setup) ---------------------------------------------
def find_iscc():
    for base in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
        path = os.path.join(base, "Inno Setup 6", "ISCC.exe")
        if base and os.path.isfile(path):
            return path
    return shutil.which("ISCC")


step("Making the installer")
iscc = find_iscc()
if not iscc:
    print("Inno Setup makes the installer. Installing it with winget...")
    subprocess.call(["winget", "install", "-e", "--id", "JRSoftware.InnoSetup",
                     "--accept-package-agreements", "--accept-source-agreements"])
    iscc = find_iscc()
if not iscc:
    print("\nCouldn't find Inno Setup, so there's no setup.exe this time.")
    print(r"The finished app is in:  dist\Pointer Buddy  (zip that folder to share it).")
    input("Press Enter to close...")
    sys.exit(0)
if subprocess.call([iscc, "/Qp", f"/DMyAppVersion={version}", "installer.iss"]) != 0:
    fail("Inno Setup couldn't build the installer")
setup = os.path.join("installer", f"PointerBuddySetup-{version}.exe")
print(f"\nDone! Your installer is:  {setup}")
print("Send that file to friends - they double-click it to install Buddy.")
if os.name == "nt":
    os.startfile("installer")
input("Press Enter to close...")
