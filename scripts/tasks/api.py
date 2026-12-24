"""What there is to use: `mise run api`."""
import re
from .places import ROOT, die

# The host layer's side of things, which no plugin touches.
INNER_FILES = {"how_built", "answer", "board", "depot", "engine", "session", "internal", "facts", "prove", "derive_params"}
INNER = {"Board", "Depot", "Stage", "Engine", "Trial", "Call", "Desk", "Described", "Started", "Proven", "Ready", "Slot", "Entry"}
INNER_NAMES = {"PRESET_ID", "stamp", "ready_presets", "wrong_preset", "Preset.values", "prepared", "first_sounds", "derive_choice", "ROUND", "Link.of", "Link.close", "Link.take_edits", "Link.take_unsaved", "Block.new", "Block.hangs"}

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
