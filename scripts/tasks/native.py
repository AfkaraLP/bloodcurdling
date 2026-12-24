"""Runs a plugin's own tools, and says in words what the long run found."""
import re, shutil, subprocess, tempfile, time
from .places import HERE, LINUX, MAC, WINDOWS, die, known, locked
from .sources import rule, source
from .compiler import compile_tool, draft, hints, missing
from .inside import AT, FIXED, plugin_line, profile, watched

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
