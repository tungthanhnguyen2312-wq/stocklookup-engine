"""Scoped resolution of retired flat root names for historically executed sources.

Parity harnesses and replays execute immutable accepted sources (``git show <ref>:<path>``
or an archived blob) whose import statements name root modules as they existed at that
ref. Those names may later be relocated into domain packages. This module lets a caller
execute such a source *unchanged* while resolving only the names
``config/repository_layout.json`` records as relocated or retired, and only inside the
executed module's own namespace:

* the executed bytes, their hash and their code filename are untouched;
* resolution happens through that module's private ``__builtins__['__import__']``: no
  ``sys.meta_path`` hook, no ``sys.path`` change and no ``sys.modules`` alias, so the
  current runtime never sees a flat duplicate namespace;
* a resolved name is bound to the *current canonical module object* itself, so object,
  exception and shared-state identity and monkeypatching are those of current code —
  the historical caller deliberately exercises the current implementation;
* a name that still exists at root, or that the layout never relocated, resolves
  exactly as before.

Historical pickles that name a retired module can be loaded with :func:`load_pickle`,
which applies the same mapping to ``find_class`` only for that one load.
"""
from __future__ import annotations

import builtins
import importlib
import importlib.util
import io
import json
import pickle
import sys
import types
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
LAYOUT_PATH = "config/repository_layout.json"


def _module_name(relative: str) -> str:
    if not relative.endswith(".py"):
        raise ValueError(f"HISTORICAL_NAME_NOT_PYTHON:{relative}")
    return relative[:-3].replace("/", ".")


def layout_name_map(layout: Mapping[str, Any]) -> dict[str, str]:
    """Retired root module name -> current canonical dotted module, from the layout record.

    Only root (top-level, no ``/``) Python names are mapped; the map never contains a name
    that the same layout still grandfathers at root.
    """
    mapping: dict[str, str] = {}
    sources = [layout.get("relocations", {})]
    for wave in layout.values():
        if isinstance(wave, dict):
            for key in ("relocations", "retired_historical_interfaces"):
                value = wave.get(key)
                if isinstance(value, dict):
                    sources.append(value)
    for table in sources:
        for old, new in table.items():
            if "/" in old or not old.endswith(".py") or not isinstance(new, str) or not new.endswith(".py"):
                continue
            mapping[old[:-3]] = _module_name(new)
    for name in layout.get("grandfathered_root_python", []):
        mapping.pop(name[:-3], None)
    return mapping


@lru_cache(maxsize=4)
def _cached_map(root: str, mtime_ns: int) -> tuple[tuple[str, str], ...]:
    layout = json.loads((Path(root) / LAYOUT_PATH).read_text(encoding="utf-8"))
    return tuple(sorted(layout_name_map(layout).items()))


def historical_name_map(root: Path | str = ROOT) -> dict[str, str]:
    path = Path(root) / LAYOUT_PATH
    return dict(_cached_map(str(Path(root)), path.stat().st_mtime_ns))


def resolve(name: str, root: Path | str = ROOT) -> str:
    """The module a historical absolute import of ``name`` binds; unmapped names are unchanged."""
    head, dot, rest = name.partition(".")
    target = historical_name_map(root).get(head)
    if target is None:
        return name
    if dot:
        raise ImportError(f"HISTORICAL_SUBMODULE_OF_RETIRED_ROOT_NAME:{name}", name=name)
    return target


def scoped_builtins(root: Path | str = ROOT, *, base_import=None, isolated_names=()) -> dict:
    """A private builtins mapping whose ``__import__`` resolves retired root names."""
    mapping = historical_name_map(root)
    # An isolated replay may provide the original implementations of a
    # closed source set. Only those explicit names precede relocation.
    isolated = frozenset(isolated_names)
    if isolated and base_import is None:
        raise ValueError("HISTORICAL_ISOLATED_IMPORT_REQUIRED")
    real_import = base_import or builtins.__import__

    def historical_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level == 0 and name not in isolated:
            head, dot, _ = name.partition(".")
            target = mapping.get(head)
            if target is not None:
                if dot:
                    raise ImportError(f"HISTORICAL_SUBMODULE_OF_RETIRED_ROOT_NAME:{name}", name=name)
                # ``import X`` and ``from X import y`` both bind the canonical leaf module.
                real_import(target, globals, locals, ("__name__",), 0)
                return sys.modules[target]
        return real_import(name, globals, locals, fromlist, level)

    scoped = dict(vars(builtins))
    scoped["__import__"] = historical_import
    return scoped


def prepare_module(module: types.ModuleType, root: Path | str = ROOT, *, base_import=None, isolated_names=()) -> types.ModuleType:
    """Install scoped resolution on a module namespace before its historical code runs."""
    module.__dict__["__builtins__"] = scoped_builtins(root, base_import=base_import, isolated_names=isolated_names)
    return module


def execute_source(source: bytes | str, filename: str, module: types.ModuleType | None = None, *,
                   name: str = "_historical_source", root: Path | str = ROOT, base_import=None, isolated_names=()) -> types.ModuleType:
    """Execute exact historical ``source`` in ``module`` with scoped retired-name resolution."""
    if module is None:
        module = types.ModuleType(name)
    prepare_module(module, root, base_import=base_import, isolated_names=isolated_names)
    exec(compile(source, filename, "exec"), module.__dict__)
    return module


def git_source(ref: str, relative: str, root: Path | str = ROOT) -> bytes:
    import subprocess
    return subprocess.check_output(["git", "show", f"{ref}:{relative}"], cwd=str(root))


class _HistoricalUnpickler(pickle.Unpickler):
    def __init__(self, data: bytes, mapping: Mapping[str, str]):
        super().__init__(io.BytesIO(data))
        self._mapping = mapping

    def find_class(self, module, name):
        target = self._mapping.get(module, module) if "." not in module else module
        if target != module:
            importlib.import_module(target)
        return super().find_class(target, name)


def load_pickle(data: bytes, root: Path | str = ROOT):
    """Load one historical pickle whose class references name retired root modules."""
    return _HistoricalUnpickler(data, historical_name_map(root)).load()
