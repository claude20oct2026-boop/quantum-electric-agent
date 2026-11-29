"""
Guard for the customer-service agent, run before each of its Bash, Read, Write and Edit
calls (see `hooks` in .claude/agents/customer-service.md).

It enforces the agent's limits in configuration, whatever its instructions say:
- Bash:  only the four lookup tools, e.g. `python tools/find_order_by_id.py 304518`,
         with no shell operators, variables or --db.
- Read:  nothing under tests/ (expected answers), complaints/ (test inputs) or data/
         (the raw database; order data comes only from the lookup tools).
- Write: only files under outbox/ (the fallback for drafts).

Exit code 2 blocks the call and tells the agent why. Exit code 0 lets it continue to the
normal permission check. Any unexpected error also blocks, so the guard fails closed.
"""

import json
import os
import shlex
import sys
from pathlib import Path

LOOKUP_TOOLS = {"find_order_by_id.py", "find_orders_by_email.py", "find_orders_by_phone.py", "find_orders_by_name.py"}
PYTHON = {"python", "python3", "py"}
NO_READ_DIRS = {"tests", "complaints", "data"}
WRITE_DIR = "outbox"


def block(reason):
    print(f"Blocked by the customer-service guard: {reason}", file=sys.stderr)
    sys.exit(2)


def project_parts(path_text, root):
    """The path's parts relative to the project root, or None if it's outside the project."""
    path = Path(path_text)
    if not path.is_absolute():
        path = root / path
    try:
        return Path(os.path.normcase(str(path.resolve()))).relative_to(os.path.normcase(str(root))).parts
    except ValueError:
        return None


def check_bash(command):
    if any(ch in command for ch in "$`\r\n"):
        block("variables, command substitution and multi-line commands aren't allowed.")
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    tokens = list(lexer)
    if any(token and set(token) <= set("();<>|&") for token in tokens):
        block("shell operators aren't allowed. Run one lookup command at a time.")
    script = tokens[1].replace("\\", "/") if len(tokens) > 1 else ""
    if script.startswith("./"):
        script = script[2:]
    if tokens[:1] == [] or tokens[0] not in PYTHON or not script.startswith("tools/") or script[6:] not in LOOKUP_TOOLS:
        block("Bash may only run the lookup tools, e.g. `python tools/find_order_by_id.py 304518`.")
    if any(token.startswith("--db") for token in tokens):
        block("the lookup tools must use the store database; --db isn't allowed.")


def main():
    try:
        event = json.load(sys.stdin)
        tool = event.get("tool_name", "")
        args = event.get("tool_input") or {}
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".").resolve()

        if tool == "Bash":
            check_bash(args.get("command", ""))
        elif tool == "Read":
            parts = project_parts(args.get("file_path", ""), root)
            if parts and parts[0].lower() in NO_READ_DIRS:
                block(f"{'/'.join(parts)} is off limits. tests/, complaints/ and data/ hold test material and "
                      "the raw database; use the order-lookup tools for order data.")
        elif tool in ("Write", "Edit"):
            parts = project_parts(args.get("file_path", ""), root)
            if not parts or parts[0].lower() != WRITE_DIR:
                block("files may only be written under outbox/.")
    except SystemExit:
        raise
    except Exception as err:  # fail closed
        block(f"the guard couldn't check this call ({err}).")
    sys.exit(0)


if __name__ == "__main__":
    main()
