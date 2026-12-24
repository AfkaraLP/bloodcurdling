"""Everything the tasks in tasks.toml do with a plugin. `mise tasks` lists them.

Every plugin is compiled in a copy with only the framework and itself, so a broken neighbour can't
get in the way: .cache/proof has the real thing, and .cache/draft one where the framework skips the
proofs. The tools that run a plugin natively (why, params, speed, render, listen, look) use that.
They can show what is wrong with a plugin the compiler refuses, and a change takes a few seconds.
"""
import bisect, contextlib, os, re, shutil, subprocess, sys, tempfile, threading, time, tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent                         # The framework.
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

# Building.

FACTS = "PLAYS_IN_STEREO|PLAYS_IN_MONO|SOUND_IS_FINITE|SOUND_STAYS_SANE|BLOCK_SIZE_IS_INAUDIBLE|KNOBS_ROUND_TRIP|PRESETS_CAN_BE_READ"

def explain(name, text, code, found):
    """What the compiler said about a plugin. It can only name a proof that failed. The native run found out why."""
    if cause := missing(text): return f"{name} is refused: {cause}"
    failed = re.findall(rf"_({FACTS})\)", text)
    blocks = re.split(r"\n(?=\[|error:)", text.strip())
    other = [b for b in blocks if not re.search(rf"_(?:{FACTS})\)", b) and not b.startswith("error:")]
    if not failed: return text.strip() + "".join(f"\n\n{h}" for h in hints(text))
    out = "\n".join(other)
    if re.search(r"VM (?:byte|step) cap spent|step_budget_exceeded|materialization limit", text):
        return out + "\n" + too_much(name, re.search("byte cap|materialization", text) is not None, code, found)
    if code: return out + f"\n{name} is refused: one of its proofs fails.\n{found}"
    # The native run is happy, so the compiler's own words are all there is.
    return f"{name} is refused, though it plays without trouble natively. The compiler says:\n{text.strip()}"

def too_much(name, memory, code, found):
    """The compiler gave up on playing it, which says nothing about whether it works. The native run does."""
    heavy = says(name, "heavy")
    what = "playing it takes more memory than the compiler has. It gets 64 MB for everything the plugin makes and copies while it plays, added up: what `new` fills, once for every time it starts the plugin, and what `process` hands around by value" if memory else \
        "playing it, `new` included, takes more steps than the compiler has patience for" + (", even with `heavy: true`" if heavy else "")
    if code: return f"{name} is refused, for two reasons. When played natively:\n{found}\nAnd in the compiler, {what}. Fix the first one before the second."
    out = f"{name} is refused, though nothing went wrong when it was played natively: {what}."
    if not heavy: out += "\nHave the compiler play a third of it:\n    @derive(vst.Prove)\n    @vst.Prove(heavy: true)\nIf that isn't enough, `huge: true` instead"
    else: out += "\nLeave playing it to the native run, which `mise run check`, `build` and `install` always do:\n    @derive(vst.Prove)\n    @vst.Prove(huge: true)\nIt"
    return out + (" leaves all the playing to the native run." if not heavy else " still proves the types and effects.")

def code_of(name): return "\n".join(re.sub(r"//.*", "", f.read_text()) for f in (WORK / home(name) / "src").glob("*.blood") if "_tests" not in f.name)
def says(name, what): return re.search(rf"@vst\.Prove\([^)]*\b{what}:\s*true", code_of(name)) is not None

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

def compiled(name, *args):
    """Runs the compiler on one plugin, and explains what it refuses."""
    at = draft(name, "proof")
    with locked(at): r = blood(*args, cwd=at)
    return None if r.returncode == 0 else r.stderr + r.stdout

def each(names, work):
    bad = False
    with ThreadPoolExecutor(2) as pool:
        for ok, text in pool.map(work, names):
            print(text, file=sys.stdout if ok else sys.stderr, flush=True)
            bad |= not ok
    if bad: sys.exit(1)

def proven(name, *args):
    """The compiler's proofs, and the long native run at the same time."""
    with ThreadPoolExecutor(1) as other:
        native = other.submit(tool, name, ["why"])
        said = compiled(name, *args)
        code, text = native.result()
    if said: return False, explain(name, said, code, text)
    if code: return False, f"{name} is refused: it compiles, but goes wrong when played for longer.\n{text}"
    return True, "\n".join([l for l in text.splitlines() if l != "Every fact holds."] + list(forgotten(name)))

def forgotten(name):
    """Things that compile and stay silent."""
    code = code_of(name)
    for used, wanted, say, what in [(r"\bio\.side\(", r"sidechain:\s*true", "sidechain: true", "`io.side` is always silent"), (r"\bio\.(?:send|play)\(", r"sends_notes:\s*true", "sends_notes: true", "the notes it sends with `io.play` or `io.send` reach nobody"),
                               (r"\bis \.NoteOn\b|\.NoteOn\s*\{[^{}]*\}\s*(?:if [^=]*)?=>|\bvst\.Voices\b", r"takes_notes:\s*true|role:\s*\.Instrument", "takes_notes: true", "it listens for notes and gets none"),
                               (r"\.NoteBend\b|\bfn bend\(mut \w+: Self", r"bends_notes:\s*true", "bends_notes: true", "hosts won't offer to bend its notes one by one"),
                               (r"\bio\.(?:sound|prepare)\(|\bfn prepare\(|\bui\.file\(", r"sounds:\s*\w+", "sounds: 1", "there is no slot for a sound")]:
        if re.search(used, code) and not re.search(wanted, code): yield f"Worth a look: {what} unless `info` says `{say}`"

def check(names):
    def one(name):
        ok, text = proven(name, "check", home(name))
        who = "the long native run found nothing wrong. The compiler proved its types and effects, and didn't play it (`huge: true`)" if says(name, "huge") else "neither the compiler nor the long native run found anything wrong"
        return ok, f"{name}: {who}.\n{text}".rstrip() if ok else text
    each(names or plugins(), one)

def once(text):
    """The compiler repeats what's wrong for every test that needs it."""
    seen, out = set(), []
    for part in re.split(r"\n(?=refused |\[check\]|\[load\]|\[access\])", text):
        at = re.search(r"at (\S+\.blood:\d+:\d+)", part)
        what = (at[1], re.sub(r"^refused .*?: (?=incomplete reach|\[)|incomplete reach: ", "", part.splitlines()[0])[:60]) if at else None
        if what and what in seen: continue
        seen.add(what)
        out.append(part)
    return "\n".join(out)

def test(names):
    """A plugin's own tests, in the copy without proofs so that they start sooner."""
    def one(name):
        if not any(re.search(r'^test "', f.read_text(), re.M) for f in (WORK / home(name) / "src").glob("*.blood")): return True, f"{name}: has no tests"
        at = draft(name)
        with locked(at): r = blood("test", home(name), cwd=at)   # A bare name could also mean a function, such as `gain`.
        text = once((r.stdout + r.stderr).strip())
        # The framework's own test in the same program isn't theirs.
        own = sum(len(re.findall(r'^test "', f.read_text(), re.M)) for f in (WORK / home(name) / "src").glob("*.blood"))
        if r.returncode == 0 and int(re.search(r'passed=(\d+)', text)[1]) < own: return False, f"{name}: not every test ran\n{text}"
        return r.returncode == 0, f"{name}: {own} test{'s' * (own != 1)} pass{'es' * (own == 1)}" if r.returncode == 0 else f"{name}:\n{text}"
    if not names or names == ["framework"]: framework()
    if names != ["framework"]: each(names or plugins(), one)

def framework():
    """The framework's own tests and facts, in a copy without any plugins."""
    at = draft("framework", "proof")
    with locked(at): r = blood("test", *PACKAGES, cwd=at)
    text = once((r.stdout + r.stderr).strip())
    if r.returncode: die(f"the framework:\n{text}")
    print(f"the framework: {re.search(r'passed=(\d+)', text)[1]} tests pass", flush=True)

def build(names):
    def one(name):
        out = library(name)
        out.parent.mkdir(parents=True, exist_ok=True)
        fresh = out.with_suffix(".new")
        ok, text = proven(name, "build", name, "--emit", "cdylib", "-o", str(fresh))
        if not ok: return ok, text
        put(fresh, out)
        finish(bundle(name))
        return True, f"{bundle(name).relative_to(WORK).as_posix()}  {out.stat().st_size // 1024} KB\n{text}".rstrip()
    each(names, one)

def validate(names):
    """Steinberg's validator and our own host, side by side."""
    build(names)
    if not VALIDATOR.exists(): die("Steinberg's validator isn't built yet: `mise run validator` (once, a few minutes)")
    def one(job):
        name, command = job
        r = subprocess.run(command, capture_output=True, text=True, timeout=300)
        return name, r.returncode, r.stdout + r.stderr
    jobs = [j for n in names for j in ((n, [VALIDATOR, bundle(n)]), (n, [sys.executable, ROOT / "scripts/host.py", bundle(n), "--window", bundle(n).with_suffix(".png")]))]
    failed = False
    with ThreadPoolExecutor(3) as pool:
        for name, code, text in pool.map(one, jobs):
            if m := re.search(r"Result: .*", text):
                print(f"{name}: Steinberg's validator: {m[0][8:]}")
                if code:
                    print("\n".join(l for l in text.splitlines() if re.search(r"\[Failed\]|\berror\b", l, re.I) and not l.startswith("Result")))
                    if "0 tests failed" in m[0]: print(f"{name}: but the validator then stopped with {code & 0xFFFFFFFF:#x}, so something went wrong as it let go of the plugin")
            else: print(text.rstrip())
            if "A plugin hit a bug" in text:
                print(f"{name}: it stopped with a trap while the host was playing:\n" + "\n".join(l for l in text.splitlines() if "trap" in l or "hit a bug" in l))
                code = 1
            failed |= code != 0
    if failed: die("not everything passed")

def install(names):
    build(names)
    for name in names:
        to = FOLDER / bundle(name).name
        lib = to / library(name).relative_to(bundle(name))
        lib.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(library(name), lib.with_suffix(".new"))
        put(lib.with_suffix(".new"), lib)
        finish(to)
        print(to)

SDK = ROOT / ".cache/vst3sdk"
SDK_COMMIT = (ROOT / "scripts/vst3sdk.version").read_text().strip()
VALIDATOR = ROOT / ".cache/validator/bin/Release" / f"validator{EXE}"

def validator():
    """Builds Steinberg's validator. The SDK is only used for this: the framework itself contains none of it."""
    if VALIDATOR.exists(): return
    def run(*command): subprocess.run(command, check=True)
    git = lambda *args: run("git", "-C", SDK, *args)
    if not (SDK / ".git").exists():
        run("git", "init", "-q", SDK)
        git("remote", "add", "origin", "https://github.com/steinbergmedia/vst3sdk.git")
    git("fetch", "-q", "--depth", "1", "origin", SDK_COMMIT)
    git("checkout", "-q", "FETCH_HEAD")
    git("submodule", "update", "-q", "--init", "--depth", "1", "base", "cmake", "pluginterfaces", "public.sdk")
    # The other host samples want gtkmm and JACK, or a window toolkit. The validator only reads a
    # header of theirs, so they stay but aren't built.
    hosts = SDK / "public.sdk/samples/vst-hosting"
    subprocess.run(["git", "-C", SDK / "public.sdk", "checkout", "-q", "--", "samples/vst-hosting"], check=True)
    for sample in ("audiohost", "editorhost", "inspectorapp"): (hosts / sample / "CMakeLists.txt").unlink(missing_ok=True)
    at = VALIDATOR.parents[2]
    # Everywhere it's the system's own compiler: the one in mise.toml is Blood's linker.
    how = [] if WINDOWS else ["-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_C_COMPILER=/usr/bin/" + ("clang" if MAC else "gcc"), "-DCMAKE_CXX_COMPILER=/usr/bin/" + ("clang++" if MAC else "g++")]
    run("cmake", *how, "-S", SDK, "-B", at, "-DSMTG_ENABLE_VSTGUI_SUPPORT=OFF", "-DSMTG_ENABLE_VST3_PLUGIN_EXAMPLES=OFF", "-DSMTG_ENABLE_VST3_HOSTING_EXAMPLES=ON", "-DSMTG_CREATE_PLUGIN_LINK=OFF")
    run("cmake", "--build", at, "--config", "Release", "--target", "validator", "--parallel", "3")
    if not VALIDATOR.exists(): die(f"it was built, but isn't at {VALIDATOR}")

# Running natively.

def copy_tree(src, dst, play):
    """Copies what changed, and removes what's gone, so the compiler only redoes what it has to."""
    keep = set()
    for f in src.rglob("*"):
        if not f.is_file() or ".blood/" in f.as_posix(): continue
        to = dst / f.relative_to(src)
        keep.add(to)
        text = f.read_bytes()
        if not play and f == ROOT / "vst/src/prove.blood":
            assert text.count(b"const PLAY: bool = true") == 1
            text = text.replace(b"const PLAY: bool = true", b"const PLAY: bool = false")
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

def tool(name, args):
    """Runs one of the plugin's tools. `why` returns whether something is wrong, and what."""
    at = draft(name)
    # The tool runs in the copy, so files need their whole path.
    def whole(a):
        key, eq, value = a.partition("=")
        if eq: return f"{key}={(HERE / value).resolve().as_posix()}" if key in ("midi", "sent", "side") or re.fullmatch(r"load\d*", key) or (key == "keep" and (HERE / value).is_file()) else a
        return (HERE / a).resolve().as_posix()
    window = args[0] == "profile" and "window" in args
    args = [args[0], *map(whole, [a for a in args[1:] if a != "window"])]
    with locked(at):
        out, r = compile_tool(at, name)
        if r.returncode:
            text = (r.stderr + r.stdout).strip()
            if cause := missing(text): text = cause
            text += "".join(f"\n\n{h}" for h in hints(text))
            if args[0] == "why": return 1, text
            die(text)
        profiled, samples = args[0] == "profile", at / ".blood" / "samples"
        if profiled: args = ["draw" if window else "speed", *args[1:]]
        command, env = watched("samples", at, out, args) if profiled else ([*FIXED, out, *args], None)
        r = subprocess.run(command, cwd=at, env=env, stdout=subprocess.PIPE if args[0] == "why" else None, stderr=subprocess.PIPE, text=True)
        if args[0] == "why" and "blood trap:" in r.stderr:
            # Optimizing merges the places a program can stop at. So once more without.
            out, slow = compile_tool(at, name, "--dev")
            command, env = ([*FIXED, out, "why"], None) if LINUX else watched("nan", at, out, ["why"])
            if not slow.returncode: r = subprocess.run(command, cwd=at, env=env, capture_output=True, text=True)
        if args[0] == "why" and (m := re.search(r"^SOUND_IS_FINITE: frame (\d+).*\n  in (stereo|mono)", r.stdout or "", re.M)):
            # Optimizing moves lines into each other.
            exact, slow = compile_tool(at, name, "--dev")
            if slow.returncode: exact = out
            command, env = watched("nan", at, exact, ["why", "1" if m[2] == "mono" else "0", str(int(m[1]) // 4800)])
            h = subprocess.run(command, cwd=at, env=env, capture_output=True, text=True)
            if line := plugin_line(h.stderr, exact):
                r.stdout = r.stdout.replace(m[0], f"{m[0].splitlines()[0]}\n  the first thing in there that makes no number is {AT} {line}:  {source(line)}\n  in {m[2]}")
    if args[0] == "why": return why(r, out)
    if profiled and not r.returncode:
        # Once is a few hundred samples, which is too few to compare lines by.
        seen, until = samples.read_text(), time.monotonic() + 8
        while seen.count("\n") < 3000 and time.monotonic() < until:
            subprocess.run(command, cwd=at, env=env, capture_output=True)
            seen += samples.read_text()
        samples.write_text(seen)
        profile(samples, out, "panel.frame" if window else "Engine.run")
    if r.returncode: die(r.stderr.strip())

# Without address randomization, a trap's backtrace says where in the file each call is.
FIXED = ["setarch", "-R"] if LINUX and shutil.which("setarch") else []
PIE_BASE = 0x555555554000   # where Linux puts a program without it

# On Windows Blood notes which functions a program has, but not which line is where.
AT = "in what begins at" if WINDOWS else "at"

def helper(name, folder):
    """Compiles one of the C files beside this one, for the tools that look into a running program."""
    source, out = ROOT / "scripts" / f"{name}.c", folder / ".blood" / (name + (EXE or SHARED))
    how = ["-ldbghelp", "-lwinmm", "-D_CRT_SECURE_NO_WARNINGS"] if WINDOWS else ["-shared", "-fPIC"]
    if not out.exists() or out.stat().st_mtime < max(f.stat().st_mtime for f in (ROOT / "scripts").glob("*.[ch]")): subprocess.run(["clang", "-O2", "-o", out, source, *how], check=True)
    return out

def watched(what, folder, binary, args):
    """The command that runs a tool and notes where it is, for `samples`, or where it first makes `nan`."""
    samples = folder / ".blood" / "samples"
    if WINDOWS: return [helper("watch", folder), what, *([samples] if what == "samples" else []), binary, *args], None
    load = helper({"samples": "sampler", "nan": "first_nan"}[what], folder)
    if MAC: return [binary, *args], {**os.environ, "SAMPLES": str(samples), "DYLD_INSERT_LIBRARIES": str(load)}
    # Through `env`, so that `setarch` isn't watched too.
    return [*FIXED, "env", f"LD_PRELOAD={load}", binary, *args], {**os.environ, "SAMPLES": str(samples)}

def in_file(address, slide=0):
    """Where in the program's file an address is, or `None` for what is in a library. Elsewhere than
    on Linux a helper says how far off the program is."""
    if LINUX: return address - PIE_BASE if address > PIE_BASE and address >> 44 == 5 else None
    start = 0x100000000 if MAC else 0x140000000
    return address - slide if start <= address - slide < start + (1 << 28) else None

def names(binary):
    """Every function in a Windows program and where it starts, from the `.pdb` beside it."""
    exe, pdb = binary.read_bytes(), binary.with_suffix(".pdb").read_bytes()
    u16, u32 = lambda b, at: int.from_bytes(b[at:at + 2], "little"), lambda b, at: int.from_bytes(b[at:at + 4], "little")
    pe = u32(exe, 60); table = pe + 24 + u16(exe, pe + 20); base = int.from_bytes(exe[pe + 48:pe + 56], "little")
    sections = [base + u32(exe, table + 40 * k + 12) for k in range(u16(exe, pe + 6))]
    # The file is a set of streams, cut into blocks. A directory says which blocks make up each.
    size = u32(pdb, 32)
    def gather(at, length): return b"".join(pdb[size * u32(at, 4 * k):][:size] for k in range(-(-length // size)))[:length]
    count = u32(pdb, 44); directory = gather(pdb[size * u32(pdb, 52):], count)
    streams, at = [], 4 + 4 * u32(directory, 0)
    for k in range(u32(directory, 0)):
        length = u32(directory, 4 + 4 * k); length = 0 if length == 0xFFFFFFFF else length
        streams.append((at, length)); at += 4 * -(-length // size)
    stream = lambda k: gather(directory[streams[k][0]:], streams[k][1])
    records, out, at = stream(u16(stream(3), 20)), [], 0
    while at + 4 <= len(records):
        length = u16(records, at)
        if u16(records, at + 2) == 0x110E and u32(records, at + 4) & 2 and 0 < u16(records, at + 12) <= len(sections):
            end = records.index(b"\0", at + 14)
            out.append((sections[u16(records, at + 12) - 1] + u32(records, at + 8), records[at + 14:end].decode(errors="replace")))
        at += length + 2
    return sorted(out)

def begins_at(name):
    """Where a function of a plugin's own begins, going by its name in the program."""
    if not (m := re.match(r"blood\$(\w+?)_\1\.(.+?)(?:_[0-9a-f]{16,})?(?:\$|$)", name)): return None
    folder = next((WORK / k / m[1] for k in HOMES if (WORK / k / m[1]).is_dir()), None)
    if not folder: return None
    part = re.fullmatch(r"(?:\w+?_)?([A-Z]\w*?)(?:_\w+)?_for_(\w+)", m[2])
    looks = rf"\s*impl\b.*\b{part[1]}\b.*\bfor {part[2]}\b" if part else rf".*\bfn {re.escape(m[2])}\b"
    for f in sorted((folder / "src").glob("*.blood")):
        for k, l in enumerate(f.read_text().splitlines(), 1):
            if re.match(looks, l): return f"{f.relative_to(WORK).as_posix()}:{k}"
    return None

def symbols(binary, addresses):
    """The function and line of each address. With what was inlined there, the innermost first."""
    addresses, at = sorted(addresses), {}
    if MAC:
        with tempfile.NamedTemporaryFile("w", suffix=".txt") as f:
            f.write("\n".join(map(hex, addresses))); f.flush()
            r = subprocess.run(["atos", "-i", "-fullPath", "-o", binary, "-f", f.name], capture_output=True, text=True)
        for a, block in zip(addresses, re.split(r"\n\n", r.stdout.strip("\n"))):
            at[a] = [(m[1], m[2]) if (m := re.match(r"(.*) \(in [^)]*\)(?: \((.*:\d+)\))?", l)) else (l, "??:0") for l in block.splitlines()]
            at[a] = [(f, w or "??:0") for f, w in at[a]]
        return at
    if WINDOWS:
        # Blood doesn't write down the lines there, only the functions.
        known = names(binary); starts = [a for a, _ in known]
        return {a: [(known[k - 1][1], begins_at(known[k - 1][1]) or "??:0")] for a in addresses if (k := bisect.bisect(starts, a))}
    if not shutil.which("addr2line"): return at
    r = subprocess.run(["addr2line", "-a", "-f", "-i", "-e", binary], input="\n".join(map(hex, addresses)), capture_output=True, text=True)
    lines = iter(r.stdout.splitlines())
    for l in lines:
        if l.startswith("0x"): now = at.setdefault(int(l, 16), [])
        else: now.append((l, next(lines).split(" (")[0]))
    return at

def plugin_line(stderr, binary):
    """The line of the plugin's own source that was running, however deep in the framework it broke."""
    if m := re.search(r"^blood trap: .* at ((?:plugins|examples)/\S+?:\d+)", stderr, re.M): return m[1]
    slide = re.search(r"^slide (-?\d+)", stderr, re.M)
    if not LINUX and not slide: return None
    at = [a - 1 for x in re.findall(r"#\d+ .*?\(?(0x[0-9a-f]+)\)?$", stderr, re.M) if (a := in_file(int(x, 16), int(slide[1]) if slide else 0))]
    known = symbols(binary, set(at)) if at else {}
    return next((m[1] for a in at for _, w in known.get(a, []) if (m := re.search(r"((?:plugins|examples)/\S+:\d+)", w)) and "/entry.blood" not in m[1]), None)

def why(r, binary):
    """What went wrong: the last settings tried, and where it stopped."""
    lines = (r.stdout or "").splitlines()
    if trap := re.search(r"^blood trap: (\w+)(.*)$", r.stderr, re.M):
        kind, rest = trap.groups()
        place = re.match(r"(?: in \S+)?(?: at (\S+:\d+))?(?: \(expr \d+\))?(?:: (.*))?$", rest)
        where, detail = place.groups() if place else (None, rest.strip())
        cases = [l.strip() for l in lines if l.startswith("  from frame")]
        case = cases[-1] if cases else ""
        words = [c.split(": ", 1)[-1] for c in cases]
        # Something that started under the settings before can be what fails.
        before = words[-2] if len(words) > 1 and words[-2] != words[-1] and "from frame 0:" not in case else None
        setup = next((l for l in reversed(lines) if l.endswith(":") and not l.startswith(" ")), "")
        fact = "PLAYS_IN_MONO" if setup.startswith("mono") else "PLAYS_IN_STEREO"
        told = {"heap_budget_exceeded": "it copies a buffer while playing, which allocates memory" if "buf_copy_val" in r.stderr else "it allocates memory while playing",
                "requires_violation": f"it breaks a rule of the function it calls, `{rule(where)}`" if where else "it breaks a rule of a function it calls",
                "buffer_copy_budget_exceeded": "it copies a buffer while playing"}.get(kind, kind.replace("_", " "))
        out = [f"{fact}: {told}" + (f": {detail}" if detail else "")]
        line = plugin_line(r.stderr, binary)
        if line or where: out.append(f"  {AT if line and line != where else 'at'} {line or where}")
        if "buf_copy_val" in r.stderr:
            out.append("     This copies a whole buffer. A `let` that is changed afterwards is a copy: change the original in place, or pass it to a function as `mut`")
        out.append(f"  in {setup.rstrip(':')}, {case}")
        if before: out.append(f"     and until then, {before}")
        return 1, "\n".join(out)
    if r.returncode > 1 or r.returncode < 0: return 1, re.sub(r"^slide .*\n", "", r.stderr).strip() or f"it was stopped by signal {-r.returncode}"
    return r.returncode, "\n".join(l for l in lines if not l.startswith("  from frame") and not l.endswith("kHz:"))

def profile(samples, binary, below):
    """Which of the plugin's own lines the time goes to, and which functions it is spent in."""
    chains = [[int(a, 16) for a in l.split()] for l in samples.read_text().splitlines()]
    # A return address is just past its call. The first one is where the program really was.
    chains = [[x - (k > 0) for k, a in enumerate(c) if (x := in_file(a))] for c in chains]
    at = symbols(binary, {a for c in chains for a in c})
    mine, inside, total = {}, {}, 0
    for c in chains:
        frames = [f for a in c for f in at.get(a, [])]
        if not any(below in name for name, _ in frames): continue
        total += 1
        name = next((n for n, w in frames if "/" in w), frames[0][0])
        if m := re.match(r"blood\$(?:\w+?_)?((?:\w+\.)+\w+)", name): name = m[1]
        name = re.sub(r"_[0-9a-f]{16,}.*", "", re.sub(r"vst_(Plugin|Voice)_.*for_", "", name))
        inside[name] = inside.get(name, 0) + 1
        own = next((m[1] for _, w in frames if (m := re.search(r"((?:plugins|examples)/[^/]+/\S+:[1-9]\d*)", w)) and "/entry.blood" not in w), None)
        if own: mine[own] = mine.get(own, 0) + 1
    if not total: die("no samples landed in the plugin")
    top = lambda d, n: sorted(d.items(), key=lambda x: -x[1])[:n]
    print("\nYour functions, by where they begin, with everything they call:" if WINDOWS else "\nYour lines, with everything they call:")
    for where, n in top(mine, 14):
        if n / total >= 0.01: print(f"{n / total:6.1%}  {where.split('/')[-1]:24} {source(where)[:100]}")
    print("\nWhere it ends up:")
    for name, n in top(inside, 8):
        if n / total >= 0.01: print(f"{n / total:6.1%}  {name}")

def source(where):
    f, line = where.rsplit(":", 1)
    return next(p / f for p in (WORK, ROOT) if (p / f).exists()).read_text().splitlines()[int(line) - 1].strip()
def rule(where):
    m = re.search(r"requires (.*?) \{", source(where))
    return m[1] if m else where

def listen(name, args):
    with tempfile.TemporaryDirectory() as d:
        out = f"{d}/out.wav"
        files = [a for a in args if "=" not in a]
        rest = [a for a in args if "=" in a]
        name = known([name])[0]
        tool(name, ["render", *files, out, *rest])
        play(out)

def play(file):
    if WINDOWS:
        import winsound
        return winsound.PlaySound(file, winsound.SND_FILENAME)
    player = next((p for p in (["afplay"] if MAC else ["pw-play", "paplay", "aplay"]) if shutil.which(p)), None)
    if not player: die("there's nothing here to play it with: install PipeWire's `pw-play`. `mise run render` makes a file instead")
    subprocess.run([player, file], check=True)

# What there is to use.

# The host layer's side of things, which no plugin touches.
INNER_FILES = {"answer", "board", "depot", "engine", "session", "internal", "facts", "prove", "derive_params"}
INNER = {"Board", "Depot", "Stage", "Engine", "Trial", "Call", "Desk", "Described", "Started", "Proven", "Ready", "Slot", "Entry"}
INNER_NAMES = {"PRESET_ID", "ready_presets", "wrong_preset", "Preset.values", "prepared", "first_sounds", "derive_choice", "ROUND", "Link.of", "Link.close", "Link.take_edits", "Link.take_unsaved", "Block.new", "Block.hangs"}

def public(package):
    """Every public item a plugin can use: its file, name, whole text and documentation."""
    for f in sorted((ROOT / package / "src").glob("*.blood")):
        if f.stem in INNER_FILES or (package == "surface" and f.stem != "surface"): continue
        lines, doc = f.read_text().splitlines(), []
        space = next(l.split()[1] for l in lines if l.startswith("namespace "))
        for i, l in enumerate(lines):
            if l.startswith("///"): doc.append(l[4:]); continue
            if l.startswith("    ") or re.match(r"@(?!.*\) pub |inline(?:\(\w+\))? pub )", l): continue
            l = re.sub(r"^@\w+(?:\([^)]*\))? (?=pub )", "", l)
            if m := re.match(r"pub (?:linear )?(fn|struct|enum|trait|const|type) ([\w.]+)", l):
                kind, name = m.groups()
                text = [l]
                if kind == "fn": text = [re.sub(r" (?:\{.*|= @.*)$", "", l)]
                elif kind != "const" and l.count("{") > l.count("}"):
                    for n in lines[i + 1:]:
                        text.append(n)
                        if n.startswith("}"): break
                hidden = name.split(".")[0] in INNER or name in INNER_NAMES or any(d.startswith(("For a format", "For [[Engine]]")) for d in doc) or re.match(r"Ui\.(sync|take|wants|draw_|begin_frame|beat|resize)", name)
                if not hidden: yield f.stem, f"{space}.{name}" if "." not in name or space != package else f"{package}.{name}", kind, [t for t in text if not t.strip().startswith("priv ")], doc
            doc = []

def api(args):
    """`api` lists everything by name. `api Note` shows whatever has that in its name, with its fields and documentation."""
    items = [(p, *x) for p in ("vst", "dsp", "panel", "surface") for x in public(p)]
    if not args:
        last = None
        for package, file, name, kind, text, doc in items:
            if (package, file) != last: print(f"\n{package}/src/{file}.blood"); last = package, file
            first = re.split(r"(?<=[.:])\s", " ".join(doc).strip() + " ")[0].rstrip(":")
            print(f"  {name:32} {first[:110]}")
        print("\n`mise run api Note` shows the fields, signature and documentation of everything with Note in its name.")
        return
    word = args[0].lower()
    found = [x for x in items if word in x[2].lower()]
    # The very thing first, and then what else has it in its name.
    found.sort(key=lambda x: x[2].lower().split(".")[-1] != word.split(".")[-1])
    for _, _, name, kind, text, doc in found: print("".join(f"/// {d}\n" for d in doc) + f"// {name}\n" + "\n".join(text) + "\n")
    # Fields, variants and a trait's functions.
    inside = 0
    for _, _, name, kind, text, _ in items:
        doc = []
        if any(name == x[2] for x in found): continue
        for l in text[1:]:
            t = l.strip()
            if t.startswith("///"): doc.append("    " + t); continue
            if (m := re.match(r"(?:pub |fn |@vst\.Choice\([^)]*\) )*(\w+)", t)) and word in m[1].lower():
                print(f"// in {name}\n" + "".join(f"{d}\n" for d in doc) + "    " + re.sub(r" \{.*\}$", "", t) + "\n"); inside += 1
            doc = []
    if not found and not inside: die(f"nothing public has `{args[0]}` in its name. `mise run api` lists everything")

# Starting a plugin.

def new(args):
    if not args or len(args) > 2 or args[1:] not in ([], ["effect"], ["instrument"]): die("usage: mise run new NAME [effect|instrument]")
    name, kind = args[0], (args[1:] or ["effect"])[0]
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name): die("a plugin's name is lower case: letters, digits and _, such as tape_echo")
    if name in (*PACKAGES, "std", "framework"): die(f"{name} is taken by the framework")
    to = WORK / "plugins" / name
    if name in plugins() or to.exists(): die(f"{home(name)} already exists")
    for f in (ROOT / "scripts/template" / kind).rglob("*.blood"): fill(f, to, name)
    for f in (ROOT / "scripts/template/common").rglob("*.blood"): fill(f, to, name)
    print(f"plugins/{name}/src/{name}.blood is where to start. Then:\n  mise run check {name}\n  mise run {'listen ' + name if kind == 'instrument' else 'listen ' + name + ' song.wav'}\n  mise run install {name}")

def start():
    """Sets up a repository that has this one as a submodule. What is there already stays as it is."""
    r = subprocess.run(["git", "-C", ROOT, "rev-parse", "--show-superproject-working-tree"], capture_output=True, text=True)
    if not r.stdout.strip(): die("`start` sets up a repository of your own, and this one isn't a submodule of any. In yours:\n  git submodule add https://github.com/AfkaraLP/bloodcurdling\n  mise trust bloodcurdling && mise -C bloodcurdling run start")
    to = Path(r.stdout.strip()).resolve()
    at = ROOT.relative_to(to).as_posix()
    needs = (ROOT / "mise.toml").read_text().split("[tools]")[1].split("[vars]")[0].rstrip()
    members = ", ".join(f'"{at}/{p}"' for p in PACKAGES)
    files = {
        "mise.toml": f'# The commands are the framework\'s own: `mise tasks` lists them.\n[tools]{needs}\n\n[vars]\nframework = "{at}"\n\n[task_config]\nincludes = ["{at}/tasks.toml"]\n',
        "workspace.blood": f'Workspace {{ members: [{members}, "plugins/*"], toolchain: "{toolchain(ROOT)}" }}\n',
        ".gitignore": ".blood/\n.cache/\nbuild/\n",
    }
    for name, text in files.items():
        if not (to / name).exists(): (to / name).write_text(text, newline="\n"); print(f"{name}: written")
        elif (to / name).read_text() != text: print(f"{name}: yours stays as it is. It needs this:\n\n{text}")
    print("Now: mise trust && mise run new my_plugin")

def toolchain(at): return m[1] if (at / "workspace.blood").exists() and (m := re.search(r'toolchain: "([^"]+)"', (at / "workspace.blood").read_text())) else None

def compare():
    """Says so when the framework was updated and wants other tools than the repository around it has."""
    if WORK == ROOT: return
    has, wants = (tomllib.loads((at / "mise.toml").read_text()).get("tools", {}) for at in (WORK, ROOT))
    if other := [t for t in wants if has.get(t) != wants[t]]: print(f"Worth a look: the framework has another {' and '.join(other)} in its mise.toml than you have in yours. Copy its [tools]", file=sys.stderr)
    if toolchain(WORK) != toolchain(ROOT): print(f"Worth a look: the framework is made for Blood {toolchain(ROOT)}, and your workspace.blood says {toolchain(WORK)}", file=sys.stderr)

def fill(f, to, name):
    out = to / f.relative_to(f.parents[1] if f.parent.name == "src" else f.parent)
    if f.stem == "plugin": out = out.with_stem(name)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(newline="\n", data=f.read_text().replace("my_plugin", name).replace("MyPlugin", title(name)).replace("My Plugin", " ".join(w.capitalize() for w in name.split("_"))))

def main():
    command, args = sys.argv[1], sys.argv[2:]
    if command == "start": return start()
    compare()
    if command == "new": new(args)
    elif command == "api": api(args)
    elif command == "validator": validator()
    elif command == "check": check(known(args) if args else [])
    elif command == "test": test(args if args == ["framework"] else known(args) if args else [])
    elif command in ("build", "validate", "install"): {"build": build, "validate": validate, "install": install}[command](known(args))
    elif not args: die(f"usage: mise run {command} PLUGIN. There are: {', '.join(plugins())}")
    elif command == "listen": listen(args[0], args[1:])
    elif command == "why":
        code, text = tool(known(args[:1])[0], ["why"])
        print(text)
        sys.exit(code)
    else: tool(known(args[:1])[0], [command, *args[1:]])

main()
