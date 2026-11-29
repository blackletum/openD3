#!/usr/bin/env python3
"""Pin openD3 identity in active release and developer-facing helpers."""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def require(text: str, token: str, label: str) -> None:
    if token not in text:
        raise AssertionError(f"{label} is missing {token!r}")


def reject(text: str, token: str, label: str) -> None:
    if token in text:
        raise AssertionError(f"{label} still contains {token!r}")


# Upstream's name, spelled so that tools/build/rebrand_upstream.py leaves it
# alone: the rejected strings are the upstream wording these sites replaced.
UPSTREAM = "open" + "Q4"
UPSTREAM_LOWER = UPSTREAM.lower()
UPSTREAM_GAMEDIR = "base" + "oq4"
# Other games' identities that must not survive in openD3's helpers.
FOREIGN_TOKENS = ("q4base", "Quake 4", "quake4", "Prey", "prey", "dmroadhouse")


def validate_common_runtime_copy() -> None:
    common = read("src/framework/Common.cpp")
    require(common, 'fileName = "logs/opend3_%Y%m%d_%H%M%S.log";', "automatic log naming")
    require(common, '"openD3 Warning"', "runtime warning title")
    require(common, '"applies the selected openD3 performance preset"', "console help")
    reject(common, f'"logs/{UPSTREAM_LOWER}_%Y%m%d_%H%M%S.log"', "automatic log naming")
    reject(common, f'"{UPSTREAM} Warning"', "runtime warning title")
    reject(common, f'"applies the selected {UPSTREAM} performance preset"', "console help")


def validate_listen_server_helper() -> None:
    helper = read("tools/debug/start_listen_server_client.ps1")
    for token in (
        '[string]$Map = "game/mp/',  # a Doom 3 multiplayer map
        '[string]$BasePath = ""',
        "function New-openD3CommonArgs",
        '"openD3-client_x64.exe"',
        '"r_fullscreen", "0"',
        '"fs_game", "baseod3"',
        '"si_gameType", "deathmatch"',
        '"baseod3\\logs\\listen-server.log"',
    ):
        require(helper, token, "listen-server helper")

    for token in (f"{UPSTREAM}-client", UPSTREAM_GAMEDIR, "Steam\\steamapps", "[switch]$Fullscreen", *FOREIGN_TOKENS):
        reject(helper, token, "listen-server helper")


def validate_renderdoc_helper() -> None:
    helper = read("tools/debug/renderdoc_capture.ps1")
    for token in (
        '[string]$BasePath = ""',
        '"openD3-client_x64.exe"',
        '".home\\baseod3\\renderdoc\\opend3"',
        '"logs/opend3.log"',
        '"fs_game", "baseod3"',
        '"si_gameType", "deathmatch"',
        '-Filter "opend3*.rdc"',
    ):
        require(helper, token, "RenderDoc helper")

    for token in (f"{UPSTREAM}-client", UPSTREAM_GAMEDIR, f"logs/{UPSTREAM_LOWER}.log", "Steam\\steamapps", *FOREIGN_TOKENS):
        reject(helper, token, "RenderDoc helper")


def validate_linux_desktop_helper() -> None:
    helper = read("tools/linux/install_desktop_launcher.sh")
    for token in (
        'OPEND3_INSTALL_ROOT:-',
        'OPEND3_BASEPATH:-',
        "openD3-client_${arch}",
        "opend3.svg",
        "assets/icons/doom3.svg",
        "Name=openD3",
        "Doom 3",
    ):
        require(helper, token, "Linux desktop helper")

    for token in (
        f"{UPSTREAM}-client_",
        f"Name={UPSTREAM}",
        "replacement for Quake 4",
        "q4base/",
        "assets/icons/quake4",
        "Prey (2006)",
        "Keywords=prey;",
        "Prey basepath",
    ):
        reject(helper, token, "Linux desktop helper")


def main() -> None:
    validate_common_runtime_copy()
    validate_listen_server_helper()
    validate_renderdoc_helper()
    validate_linux_desktop_helper()
    print("openD3 active-tool branding checks passed")


if __name__ == "__main__":
    main()
