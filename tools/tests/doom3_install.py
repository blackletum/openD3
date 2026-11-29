#!/usr/bin/env python3
"""Find the installed Doom 3 that runtime tests read (never write).

Order: an explicit path, then $OPEND3_DOOM3_BASEPATH, then every Steam library
folder Steam lists (Windows and Linux), then the GOG default. A candidate counts
only when it holds the five retail packs base/pak000.pk4 to base/pak004.pk4.

Run directly, it prints the install it found and exits 1 when there is none.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

RETAIL_PAKS = tuple(f"pak00{index}.pk4" for index in range(5))
STEAM_APP_DIR = Path("steamapps") / "common" / "Doom 3"


def is_doom3_install(path: Path) -> bool:
    return all((path / "base" / name).is_file() for name in RETAIL_PAKS)


def _steam_roots() -> list[Path]:
    roots: list[Path] = []
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
                roots.append(Path(winreg.QueryValueEx(key, "SteamPath")[0]))
        except OSError:
            pass
        for variable in ("ProgramFiles(x86)", "ProgramFiles"):
            value = os.environ.get(variable)
            if value:
                roots.append(Path(value) / "Steam")
    else:
        home = Path.home()
        roots += [home / ".steam" / "steam", home / ".local" / "share" / "Steam",
                  home / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam"]
    return roots


def _steam_libraries() -> list[Path]:
    libraries: list[Path] = []
    for root in _steam_roots():
        libraries.append(root)
        manifest = root / "steamapps" / "libraryfolders.vdf"
        try:
            text = manifest.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in re.finditer(r'"path"\s+"([^"]+)"', text):
            libraries.append(Path(match.group(1).replace("\\\\", "\\")))
    return libraries


def candidates(explicit: Path | None = None) -> list[Path]:
    found: list[Path] = []
    if explicit is not None:
        found.append(explicit)
    configured = os.environ.get("OPEND3_DOOM3_BASEPATH", "").strip()
    if configured:
        found.append(Path(configured))
    found += [library / STEAM_APP_DIR for library in _steam_libraries()]
    if os.name == "nt":
        found.append(Path(r"C:\GOG Games\DOOM 3"))
    return found


def find_basepath(explicit: Path | None = None) -> Path | None:
    """The first Doom 3 install among the candidates; an explicit path must be one."""
    if explicit is not None:
        return explicit.resolve() if is_doom3_install(explicit) else None
    seen: set[str] = set()
    for candidate in candidates():
        key = os.path.normcase(str(candidate))
        if key in seen:
            continue
        seen.add(key)
        if is_doom3_install(candidate):
            return candidate.resolve()
    return None


def main() -> int:
    explicit = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    found = find_basepath(explicit)
    if found is None:
        print("no Doom 3 install found; set OPEND3_DOOM3_BASEPATH", file=sys.stderr)
        return 1
    print(found)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
