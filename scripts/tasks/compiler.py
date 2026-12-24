"""Runs the compiler, on a copy with only the framework and one plugin, so a broken neighbour can't get in the way:
.cache/proof has the real thing, and .cache/draft one where the framework skips the proofs. The tools that run a plugin
natively (why, params, speed, render, listen, look) use that. They can show what is wrong with a plugin the compiler
refuses, and a change takes a few seconds."""
import os, re, shutil, subprocess, threading
from pathlib import Path
from .places import EXE, LINUX, ROOT, WORK, home

def missing(text):
    """A forgotten derive breaks everything that relies on it, so only the cause is worth reading."""
    for pattern, hint in [
        (r"unbound_name: (\w+)_PROVEN", "`{}` needs `@derive(vst.Prove)` above it: that's what has the compiler prove it."),
        (r"no impl of `vst\.Params` for `([\w.]+)`", "`{}` needs `@derive(Copy, vst.Params)` above it."),
        (r"no impl of `vst\.Choice` for `([\w.]+)`", "`{}` needs `@derive(Copy, vst.Choice)` above it, as every enum does that is a parameter or a list of meters."),
        (r"no impl of `vst\.Plugin<[^`]*>` for `([\w.]+)`", "`{}` needs an `impl vst.Plugin<Params> for` it."),
    ]:
        if m := re.search(pattern, text): return hint.format(m[1].split(".")[-1])

def hints(text):
    """What a message means for the plugin, when the compiler can't know."""
    if "vst_Plugin" in text and re.search(r"std\.sys\.\w+|std\.os\.\w+|callee_needs", text):
        yield "Hint: whatever the compiler advises, a plugin's functions can't take `needs`. `new`, `event` and `process` can't print, open files or read the clock, because the host is waiting for sound. To look at a value, send it to a meter and use `mise run look`, or `assert` it in a test. For files, see `sounds` in the GUIDE.md."
    if m := re.search(r"`mut` parameter `(\w+)` is left moved-out", text):
        yield f"Hint: a `let` took a buffer out of `{m[1]}` and something then changed it, as in `let past = {m[1]}.past; past[i] = x`. Change it where it is, `{m[1]}.past[i] = x`, or hand it to a function as `mut {m[1]}.past`."

COMPILER = threading.Semaphore(2)   # It takes over a gigabyte for a large plugin.
if LINUX and (clang := shutil.which("clang")):
    # The clang in mise.toml brings its own C library to link with, but forgets where that is once it's
    # told what system to build for, as Blood does. Then only systems with a /lib64/libm.so.6 would do.
    own = Path(clang).resolve().parents[1] / "x86_64-conda-linux-gnu/sysroot"
    if own.is_dir(): os.environ.setdefault("CCC_OVERRIDE_OPTIONS", f"# +--sysroot={own}")

def blood(*args, cwd):
    with COMPILER: return subprocess.run(["blood", *args], cwd=cwd, capture_output=True, text=True)

def how_built(proof):
    """The framework's `how_built.blood` for a copy. `proven` keeps what is built in the one with proofs until the long run is done."""
    says = str(proof).lower()
    return f"/// Written by scripts/dev.py.\nnamespace vst\n\npub const PLAY: bool = {says}\npub const LONG_RUN: bool = {says}\n".encode()

def copy_tree(src, dst, play):
    """Copies what changed, and removes what's gone, so the compiler only redoes what it has to."""
    keep = set()
    for f in src.rglob("*"):
        if not f.is_file() or ".blood/" in f.as_posix(): continue
        to = dst / f.relative_to(src)
        keep.add(to)
        text = f.read_bytes()
        if f == ROOT / "vst/src/how_built.blood": text = how_built(play)
        if not to.exists() or to.read_bytes() != text:
            to.parent.mkdir(parents=True, exist_ok=True)
            to.write_bytes(text)
    for f in dst.rglob("*"):
        if f.is_file() and f not in keep: f.unlink()

def draft(name, kind="draft"):
    at = WORK / ".cache" / kind / name
    at.mkdir(parents=True, exist_ok=True)
    manifest = (ROOT / "workspace.blood").read_text()
    copy = {m: ROOT / m for m in re.findall(r'"([\w-]+)"', manifest.split("members")[1].split("]")[0])}
    want = [name]
    while want:
        n = want.pop()
        if home(n) in copy or not (WORK / home(n)).is_dir(): continue
        copy[home(n)] = WORK / home(n)
        want += re.findall(r'Dep \{ name: "([\w.-]+)"', (WORK / home(n) / "package.blood").read_text())
    for m, src in copy.items(): copy_tree(src, at / m, kind == "proof")
    if not (at / "workspace.blood").exists() or (at / "workspace.blood").read_text() != manifest: (at / "workspace.blood").write_text(manifest)
    return at

def compile_tool(at, name, *how):
    out = at / ".blood" / (("slow" if how else "tool") + EXE)
    return out, blood("build", "--symbols", *how, f"{name}.main", "-o", str(out), cwd=at)
