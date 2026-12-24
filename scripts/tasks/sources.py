"""What can be read off a plugin's source without compiling it."""
import re
from .places import ROOT, WORK, home

def code_of(name): return "\n".join(re.sub(r"//.*", "", f.read_text()) for f in (WORK / home(name) / "src").glob("*.blood") if "_tests" not in f.name)
def says(name, what): return re.search(rf"@vst\.Prove\([^)]*\b{what}:\s*true", code_of(name)) is not None
def id_of(name): return m[1] if (m := re.search(r'\bvst\.Info\s*\{[^}]*?\bid:\s*"([^"]+)"', code_of(name))) else None
def source(where):
    f, line = where.rsplit(":", 1)
    return next(p / f for p in (WORK, ROOT) if (p / f).exists()).read_text().splitlines()[int(line) - 1].strip()
def rule(where):
    m = re.search(r"requires (.*?) \{", source(where))
    return m[1] if m else where
