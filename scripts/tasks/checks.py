"""What has to be true before a plugin is built: the proofs, the long run, the tests and the validator."""
import re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from .places import EXE, FOLDER, MAC, PACKAGES, ROOT, WINDOWS, WORK, bundle, die, finish, home, library, locked, plugins, put
from .sources import code_of, id_of, says
from .compiler import blood, draft, hints, missing
from .native import tool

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
                               (r"\.Controller\b", r"controllers:\s*true", "controllers: true", "`.Controller` never arrives"),
                               (r"\bio\.(?:sound|prepare)\(|\bfn prepare\(|\bui\.file\(", r"sounds:\s*\w+", "sounds: 1", "there is no slot for a sound")]:
        if re.search(used, code) and not re.search(wanted, code): yield f"Worth a look: {what} unless `info` says `{say}`"
    if (own := id_of(name)) and (same := [n for n in plugins() if n != name and id_of(n) == own]): yield f"Worth a look: {', '.join(same)} has the same `id`, so hosts take them for one plugin. If this one is a copy, give it another"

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
    jobs = [j for n in names for j in ((n, [VALIDATOR, bundle(n)]), (n, [sys.executable, ROOT / "scripts/host.py", bundle(n), "--window", bundle(n).with_suffix(".png"), *(["--block-size-matters"] if says(n, "block_size_matters") else [])]))]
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
