"""Starting a plugin, or a repository of plugins."""
import re, subprocess, sys, tomllib, uuid
from pathlib import Path
from .places import PACKAGES, ROOT, WORK, die, home, plugins, title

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

ID = str(uuid.uuid4())   # What hosts and songs know a new plugin by.
def fill(f, to, name):
    out = to / f.relative_to(f.parents[1] if f.parent.name == "src" else f.parent)
    if f.stem == "plugin": out = out.with_stem(name)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(newline="\n", data=f.read_text().replace("my_plugin", name).replace("MyPlugin", title(name)).replace("My Plugin", " ".join(w.capitalize() for w in name.split("_"))).replace("NEW_ID", ID))
