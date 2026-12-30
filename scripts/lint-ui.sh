#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python=python3
command -v python3 >/dev/null 2>&1 || python=python
exec "$python" - "$@" <<'PY'
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
import re
import sys

# Match calls, including ones split across lines, without counting examples in
# comments, quoted text or raw strings. Keep line numbers for diagnostics.
tokens = re.compile(r'''//[^\n]*|/\*|r(?P<hash>\#*)".*?"(?P=hash)|"(?:\\.|[^"\\])*"|'(?:[{}"]|\\")' ''', re.S | re.X)
block_edges = re.compile(r"/\*|\*/")


def mask_tokens(source, path, *, comments_only=False):
    parts = []
    pos = 0
    while match := tokens.search(source, pos):
        parts.append(source[pos:match.start()])
        pos = match.end()
        if comments_only and not match[0].startswith("/"):
            parts.append(match[0])
            continue
        if match[0] == "/*":
            # Rust block comments nest. Quotes inside them have no special meaning.
            depth = 1
            for edge in block_edges.finditer(source, pos):
                depth += 1 if edge[0] == "/*" else -1
                if not depth:
                    pos = edge.end()
                    break
            else:
                sys.exit(f"{path}: unterminated block comment")
        parts.append(re.sub(r"[^\n]", " ", source[match.start():pos]))
    parts.append(source[pos:])
    return "".join(parts)


calls = re.compile(r"""
    \bmod\s+(?:motion|platform|macos|windows)\s*\{|[{}]
  | \bpx\s*\(\s*(?P<number>-?\s*\d[\d_]*(?:\.[\d_]*)?(?:[eE][+-]?[\d_]+)?)(?:f32|f64)?\s*,?\s*\)
  | \b(?:hex|rgb|rgba|hsla|Duration\s*::\s*from_millis)\s*\([^()]*\)
  | \b(?:hex|rgb|rgba|hsla|Duration\s*::\s*from_millis)\s*\(
""", re.X)
skip_dirs = {"motion", "movement", "platform", "macos", "windows"}
files = [f for root in ("crates/zephium-shell/src/shell", "crates/zephium-ui/src")
         for f in Path(root).rglob("*.rs")
         if f.name not in ("look.rs", "tokens.rs") and f.stem not in skip_dirs
         and not skip_dirs.intersection(f.relative_to(root).parts[:-1])]
found = defaultdict(list)
for path in sorted(files):
    source = path.read_text(encoding="utf-8")
    code = mask_tokens(source, path)
    skip = 0
    for m in calls.finditer(code):
        if m[0].endswith("{"):
            if skip or m[0] != "{":
                skip += 1
        elif m[0] == "}":
            skip = max(0, skip - 1)
        elif not skip:
            if m["number"] and Decimal(re.sub(r"[\s_]", "", m["number"])) in (0, 1):
                continue
            # Comments are not part of a baseline key, but quoted colours are.
            raw = mask_tokens(source[m.start():m.end()], path, comments_only=True)
            literal = re.sub(r"\s+", "", raw)
            found[path.as_posix(), literal].append(code.count("\n", 0, m.start()) + 1)

# Multisets per file and literal. Removing a size cannot pay for a new one.
if sys.argv[1:] == ["--baseline"]:
    for (path, literal), lines in sorted(found.items()):
        print(len(lines), path, literal)
    sys.exit()
if sys.argv[1:]:
    sys.exit("usage: scripts/lint-ui.sh [--baseline]")
baseline = {}
for row in Path("scripts/lint-ui.baseline").read_text(encoding="utf-8").splitlines():
    count, path, literal = row.split()
    baseline[path, literal] = int(count)
current, previous = Counter(), Counter()
added = 0
for (path, _), n in baseline.items():
    previous[path] += n
for (path, literal), lines in found.items():
    current[path] += len(lines)
    for line in lines[baseline.get((path, literal), 0):]:
        print(f"{path}:{line}: new raw value {literal}", file=sys.stderr)
        added += 1
for path in sorted(current.keys() | previous.keys()):
    print(f"{current[path]:3} / {previous[path]:3}  {path}")
print(f"{sum(current.values())} raw values / {sum(previous.values())} baseline, {added} new")
sys.exit(int(bool(added)))
PY
