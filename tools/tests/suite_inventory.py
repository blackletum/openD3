#!/usr/bin/env python3
"""Every test and validation script is run, used by one that is, or pending.

QA-02 left `tools/tests/` and `tools/validation/` holding only checks that pass
against openD3 (docs/dev/testing.md). This check keeps it so: each file there
must be one of

- a check the validation runner runs (`python_checks` or `runtime_checks` in
  `tools/validation/opend3_validate.py`), or the runner and its wrappers;
- a file the native suite in `meson.build` names;
- a module, fixture or data file that one of those imports or reads;
- listed in the runner's `PENDING_TESTS`, with the roadmap item it waits for.

It also fails when the runner names a script that does not exist.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TESTS = ROOT / "tools" / "tests"
VALIDATION = ROOT / "tools" / "validation"
sys.path.insert(0, str(VALIDATION))

import opend3_validate  # noqa: E402

RUNNER_FILES = {
    "tools/validation/opend3_validate.py",
    "tools/validation/validate_push.ps1",
    "tools/validation/validate_push.sh",
    "tools/validation/validate_pr.ps1",
    "tools/validation/validate_pr.sh",
}
# Files that are documentation for a directory, not checks.
DOCUMENT_FILES = {"tools/tests/references/README.md"}


def rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def tracked_files() -> set[str]:
    files = set()
    for base in (TESTS, VALIDATION):
        for path in base.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                files.add(rel(path))
    return files


def meson_references() -> set[str]:
    text = (ROOT / "meson.build").read_text(encoding="utf-8")
    found = set(re.findall(r"'(tools/(?:tests|validation)/[^']+)'", text))
    # files('tools/tests/' + probe + '_probe.cpp') over a foreach list
    for match in re.finditer(r"foreach probe : \[([^\]]*)\]", text):
        for name in re.findall(r"'([^']+)'", match.group(1)):
            found.add(f"tools/tests/{name}_probe.cpp")
    return found


def imported_modules(path: Path) -> set[str]:
    """Modules under tools/tests or tools/validation that a script imports."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (SyntaxError, UnicodeDecodeError):
        return set()
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[-1] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[-1])
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.Call):
            func = node.func
            # importlib.import_module("name") and spec_from_file_location(..., "x.py")
            if getattr(func, "attr", "") in ("import_module",) and node.args and isinstance(node.args[0], ast.Constant):
                names.add(str(node.args[0].value).split(".")[-1])
    found = set()
    for name in names:
        for base in (TESTS, VALIDATION):
            candidate = base / f"{name}.py"
            if candidate.is_file():
                found.add(rel(candidate))
    return found


def referenced_files(path: Path, candidates: set[str]) -> set[str]:
    """Other inventory files a script names by file name (fixtures, data, helpers)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return set()
    found = set()
    for candidate in candidates:
        name = candidate.rsplit("/", 1)[-1]
        stem = name.rsplit(".", 1)[0]
        # a fixture may be named without its extension ('SoundSubtitlesTest' + '.cpp')
        if (name in text or (len(stem) >= 8 and stem in text)) and candidate != rel(path):
            found.add(candidate)
    return found


def main() -> int:
    files = tracked_files()
    failures: list[str] = []

    checks = [script for script, _ in opend3_validate.python_checks(ROOT, every_host=True)]
    checks += [script for script, _ in opend3_validate.runtime_checks(ROOT, None, every_host=True)]
    listed = set()
    for script in checks:
        if not script.is_file():
            failures.append(f"the runner names a missing script: {script}")
            continue
        listed.add(rel(script))

    pending = {f"tools/tests/{name}" if "/" not in name else name for name in opend3_validate.PENDING_TESTS}
    for name, reason in opend3_validate.PENDING_TESTS.items():
        if not reason.strip():
            failures.append(f"pending script without a reason: {name}")
    for name in pending:
        if name not in files:
            failures.append(f"pending script does not exist: {name}")

    roots = listed | meson_references() | RUNNER_FILES | pending | DOCUMENT_FILES
    reached = set()
    queue = [name for name in roots if name in files]
    while queue:
        name = queue.pop()
        if name in reached:
            continue
        reached.add(name)
        path = ROOT / name
        if path.suffix == ".py":
            queue.extend(imported_modules(path) - reached)
        if path.suffix in (".py", ".cpp", ".h", ".inc", ".md"):
            queue.extend(referenced_files(path, files) - reached)

    for name in sorted(files - reached):
        failures.append(f"not run, not used by a check and not pending: {name}")

    if failures:
        print("suite_inventory: FAILED")
        for failure in failures:
            print(f"  {failure}")
        return 1
    print(f"suite_inventory: ok ({len(listed)} checks, {len(pending)} pending, {len(files)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
