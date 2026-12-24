"""Where everything is: the framework, the plugins, and what they are built into."""
import contextlib, os, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]                         # The framework.
WORK = Path(os.environ.get("MISE_PROJECT_ROOT") or ROOT).resolve()   # The plugins: here, or in a repository that has this one as a submodule.
HERE = Path(os.environ.get("MISE_ORIGINAL_CWD") or os.getcwd())

def die(text): sys.exit(f"\033[31m{text}\033[0m" if sys.stderr.isatty() else text)
HOMES = ("plugins", "examples")
PACKAGES = ("vst", "surface", "panel", "dsp", "studio")
def plugins(): return sorted(p.parent.name for h in HOMES for p in WORK.glob(f"{h}/*/package.blood"))
def home(name): return next((f"{h}/{name}" for h in HOMES if (WORK / h / name).is_dir()), f"plugins/{name}")
def title(name): return "".join(w.capitalize() for w in re.split(r"[_-]", name))
def bundle(name): return WORK / "build" / f"{title(name)}.vst3"

LINUX, MAC, WINDOWS = (sys.platform.startswith(s) for s in ("linux", "darwin", "win"))
# Where the program is in a bundle, and where hosts look for bundles of one user.
INSIDE = "Contents/MacOS/{}" if MAC else "Contents/x86_64-win/{}.vst3" if WINDOWS else "Contents/x86_64-linux/{}.so"
FOLDER = Path.home() / "Library/Audio/Plug-Ins/VST3" if MAC else Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Common/VST3" if WINDOWS else Path.home() / ".vst3"
EXE = ".exe" if WINDOWS else ""
SHARED = ".dylib" if MAC else ".so"
def library(name): return bundle(name) / INSIDE.format(title(name))

@contextlib.contextmanager
def locked(folder):
    """One at a time in a folder, also between two of these scripts."""
    with open(folder / ".lock", "w") as lock:
        if WINDOWS:
            import msvcrt
            while True:
                try: msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1); break
                except OSError: time.sleep(0.1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        try: yield
        finally:
            if WINDOWS: lock.seek(0); msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)

def put(fresh, to):
    """Moves a new file into place. A host may have the old one open, and keeps it."""
    if WINDOWS and to.exists():
        # There an open library can be renamed, but not replaced.
        for old in to.parent.glob("*.old*"):
            with contextlib.suppress(OSError): old.unlink()
        to.rename(to.with_suffix(f".old{time.time_ns()}"))
    fresh.replace(to)

def finish(at):
    """What a bundle on macOS has besides its program."""
    if not MAC: return
    name = at.stem
    import plistlib
    (at / "Contents/Info.plist").write_bytes(plistlib.dumps({
        "CFBundleName": name, "CFBundleExecutable": name, "CFBundleIdentifier": f"blood.vst.{name.lower()}", "CFBundlePackageType": "BNDL",
        "CFBundleInfoDictionaryVersion": "6.0", "CFBundleVersion": "1.0.0", "CFBundleShortVersionString": "1.0.0", "CFBundleSignature": "????", "CSResourcesFileMapped": True}))
    (at / "Contents/PkgInfo").write_text("BNDL????")
    # Signed by nobody in particular, which is enough on the Mac it was built on.
    r = subprocess.run(["codesign", "--force", "--sign", "-", at], capture_output=True, text=True)
    if r.returncode: die(f"codesign refused {at}:\n{r.stderr}")

def known(names):
    for n in names:
        if n not in plugins(): die(f"there is no plugin called {n}. There are: {', '.join(plugins())}. `mise run new {n}` makes one")
    return names or plugins()
