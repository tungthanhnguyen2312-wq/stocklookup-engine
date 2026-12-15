"""Deterministic AST-guided migration of absolute imports from root names to package owners.

Only import statements are edited, at the exact byte ranges the AST reports; strings,
comments, JSON, identity labels and every other byte stay unchanged. Bindings are
preserved:

* ``from old import a, b``   -> ``from pkg.old import a, b``
* ``import old as alias``    -> ``import pkg.old as alias``
* ``import old``             -> ``from pkg import old``      (same local name ``old``)

Anything else that names a mapped module (``import old.sub``, ``import old, other``)
is refused rather than guessed. Usage::

    python tools/migrate_root_imports.py --map old.py=pkg/old.py [...] FILE...
    python tools/migrate_root_imports.py --map-json mapping.json --check FILE...
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path


class MigrationRefused(ValueError):
    pass


_LINE_BREAK = re.compile(r"\r\n|\r|\n")


def _line_starts(text: str) -> list[int]:
    """Character offset of every physical line, using only the breaks the tokenizer counts.

    ``str.splitlines`` also splits on form feed, U+2028 and similar, which Python source
    does not treat as line ends, so it would shift every later AST position.
    """
    return [0] + [match.end() for match in _LINE_BREAK.finditer(text)]


def _position(text: str, starts: list[int], lineno: int, col_utf8: int) -> int:
    """Convert an AST (line, UTF-8 byte column) pair into a character offset of ``text``."""
    line_start = starts[lineno - 1]
    line_end = starts[lineno] if lineno < len(starts) else len(text)
    prefix = text[line_start:line_end].encode("utf-8")[:col_utf8]
    return line_start + len(prefix.decode("utf-8"))


def migrate_source(text: str, mapping: dict[str, str], *, filename: str = "<source>") -> str:
    """Return ``text`` with mapped absolute imports rewritten; ``mapping`` is old -> new dotted."""
    tree = ast.parse(text, filename=filename)
    starts = _line_starts(text)
    edits: list[tuple[int, int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and not node.level and node.module:
            head, dot, rest = node.module.partition(".")
            if head not in mapping:
                continue
            if dot:
                raise MigrationRefused(f"{filename}:{node.lineno}: submodule import {node.module}")
            begin = _position(text, starts, node.lineno, node.col_offset)
            end = _position(text, starts, node.end_lineno, node.end_col_offset)
            segment = text[begin:end]
            new, count = re.subn(r"^from(\s+)" + re.escape(head) + r"(?=\s)", r"from\g<1>" + mapping[head], segment)
            if count != 1:
                raise MigrationRefused(f"{filename}:{node.lineno}: unexpected from-import layout")
            edits.append((begin, end, new))
        elif isinstance(node, ast.Import):
            hits = [a for a in node.names if a.name.partition(".")[0] in mapping]
            if not hits:
                continue
            if len(node.names) != 1 or "." in hits[0].name:
                raise MigrationRefused(f"{filename}:{node.lineno}: compound or dotted import of a mapped name")
            alias = hits[0]
            target = mapping[alias.name]
            if alias.asname:
                new = f"import {target} as {alias.asname}"
            else:
                package, _, leaf = target.rpartition(".")
                if leaf != alias.name or not package:
                    raise MigrationRefused(f"{filename}:{node.lineno}: bare import would change binding name")
                new = f"from {package} import {leaf}"
            begin = _position(text, starts, node.lineno, node.col_offset)
            end = _position(text, starts, node.end_lineno, node.end_col_offset)
            edits.append((begin, end, new))
    for begin, end, new in sorted(edits, reverse=True):
        text = text[:begin] + new + text[end:]
    if edits:
        ast.parse(text, filename=filename)
    return text


def load_mapping(pairs: list[str], json_path: str | None) -> dict[str, str]:
    mapping: dict[str, str] = {}
    if json_path:
        for old, new in json.loads(Path(json_path).read_text(encoding="utf-8")).items():
            pairs.append(f"{old}={new}")
    for pair in pairs:
        old, _, new = pair.partition("=")
        if "/" in old or not old.endswith(".py") or not new.endswith(".py"):
            raise SystemExit(f"invalid mapping {pair}")
        mapping[old[:-3]] = new[:-3].replace("/", ".")
    return mapping


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--map", action="append", default=[], help="old.py=package/path/old.py")
    parser.add_argument("--map-json")
    parser.add_argument("--check", action="store_true", help="Report files that would change; write nothing.")
    parser.add_argument("files", nargs="+")
    args = parser.parse_args(argv)
    mapping = load_mapping(list(args.map), args.map_json)
    changed = []
    for name in args.files:
        path = Path(name)
        raw = path.read_bytes()
        bom = raw.startswith(b"\xef\xbb\xbf")
        text = raw[3 if bom else 0:].decode("utf-8")
        # Line endings (including mixed ones) are preserved: only the import spans change.
        new = migrate_source(text, mapping, filename=name)
        if new != text:
            changed.append(name)
            if not args.check:
                path.write_bytes((b"\xef\xbb\xbf" if bom else b"") + new.encode("utf-8"))
    print(json.dumps({"changed": changed}, indent=1))
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
