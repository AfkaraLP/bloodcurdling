"""Looks into a running program: which line it is on, and where the time goes."""
import bisect, os, re, shutil, subprocess, tempfile
from .places import EXE, HOMES, LINUX, MAC, ROOT, SHARED, WINDOWS, WORK, die
from .sources import source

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
