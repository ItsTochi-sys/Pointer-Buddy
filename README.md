# Pointer Buddy 🐶

A tiny puppy who lives next to your mouse pointer. He follows you around, does
tricks, plays fetch, naps in his bed, dances to your music, dresses for the
weather, and helps out with everyday jobs: reminders, a to-do list, a focus
timer, quick math and conversions, music controls, and more.

On Windows he can also have an AI brain (Claude, or a free local model such as
Qwen through Ollama or LM Studio) so you can chat with him, and he can see your
screen and do things for you. He always asks before clicking or typing.

![Buddy's icon](buddy.png)

## Get Buddy

**Easiest:** on the [Pointer-Buddy page](https://github.com/ItsTochi-sys/Pointer-Buddy),
click the green **Code** button → **Download ZIP**, then unzip it. (If a version is
listed under **Releases**, you can download the Windows or Mac zip from there instead.)

### Windows
1. Install Python from [python.org](https://www.python.org/downloads/) and tick
   **"Add python.exe to PATH"**.
2. Download **Pointer Buddy for Windows.zip** from Releases, unzip it somewhere
   permanent (e.g. Documents), and double-click **pointer_buddy.py**.
3. Buddy appears, the black window closes by itself, and he puts a
   **Pointer Buddy** shortcut on your desktop and in the Start menu.
4. For his smooth, soft edges Buddy uses the free **Pillow** library. If it's
   missing he installs it by himself the first time, and looks smooth from the next
   start (or run `py -m pip install pillow` yourself). You can switch smooth edges
   off under Settings → Look.

Prefer a normal installer (no Python needed)? See *Making installers* below,
or grab `PointerBuddySetup-x.y.z.exe` from Releases if one is attached.

### Mac
Mac Buddy has everything except the AI features.
1. Install Python from [python.org](https://www.python.org/downloads/) (the
   macOS installer).
2. Download **Pointer Buddy for Mac.zip**, unzip it somewhere permanent, then in
   Terminal run `python3 ` followed by dragging in `pointer_buddy_mac.py`.
3. He makes a **Pointer Buddy** app in your home folder's Applications folder.
   Open him with that (or Spotlight) from then on.

## Things to try

| Say or type | What happens |
|---|---|
| sit, spin, roll over, play dead, fetch, dance | tricks (he learns backflip, moonwalk and wave as you play) |
| open youtube / open chrome / open my downloads | opens it instantly |
| remind me at 3pm to call mom | a reminder that survives restarts |
| note: buy milk / what's on my list / done with milk | to-do list |
| focus | a 25-minute focus session with breaks |
| 15% of 80 / 5 km in miles / 100 usd in euros | math and conversions |
| next song / pause | music control |
| my day | weather, reminders and your list |

Windows shortcuts: **Ctrl+Shift+Space** chat · **Ctrl+Shift+M** talk ·
**Ctrl+Shift+E** help with highlighted text · **Ctrl+Shift+B** throw the ball ·
**Ctrl+Shift+X** stop him · **Ctrl+Shift+H** hide · or just say **"Hey Buddy"**.

## Updates

Buddy checks this repository once a day. When there's a new release he tells
you. Type **update** and he updates himself (installed copies open the
download page instead). He checks every download is valid Python and keeps a
backup of the old version.

## Making installers

* **Windows:** double-click `build_windows.bat`. It packages Buddy with
  PyInstaller, checks the packaged app really starts, and builds
  `installer\PointerBuddySetup-<version>.exe` with
  [Inno Setup](https://jrsoftware.org/isinfo.php) (installed for you through
  winget if needed). It prefers a python.org Python; with Anaconda it bundles
  the extra DLLs Anaconda keeps in `Library\bin`.
* **Mac:** run `bash build_mac.sh` to make `installer/PointerBuddy-<version>.dmg`.
  It uses the Python from python.org (Anaconda's and Apple's built-in Python can't
  draw Buddy's see-through windows) and checks the packaged app starts first.
  It isn't signed by Apple, so the first time you open it: right-click the app,
  then choose Open.

## Publishing a new version

1. Change `VERSION = "..."` near the top of `pointer_buddy.py` (and
   `pointer_buddy_mac.py`).
2. Commit and push, then create a GitHub release whose tag matches, e.g. `v1.0.1`.
   Running copies will offer the update within a day.

## Privacy

Your API key, settings, memory, reminders and to-do list stay on your computer
(next to the program, or in `%APPDATA%\PointerBuddy` /
`~/Library/Application Support/PointerBuddy` for installed copies) and are
never uploaded here. The weather uses open-meteo.com, and your rough location
comes from your internet address (or the city you type in Settings). Screenshots
only go to the AI you chose, and only while you're asking him something.

## Credits

Sound effects are trimmed from free clips in Pixabay's sound library. See
[sounds/credits.txt](sounds/credits.txt).
