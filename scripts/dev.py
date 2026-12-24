"""Everything the commands in tasks.toml do. `mise tasks` lists them, and `scripts/tasks/` has the work itself."""
import sys
from tasks.places import die, known, plugins
from tasks.native import listen, tool
from tasks.checks import build, check, install, test, validate, validator
from tasks.api import api
from tasks.start import compare, new, start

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
