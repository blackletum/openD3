#!/usr/bin/env python3
"""Static contract for the macOS dedicated server's Meson source split."""

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def require(source: str, needle: str, context: str) -> None:
    if needle not in source:
        raise AssertionError(f"Missing {needle!r} in {context}")


def reject(source: str, needle: str, context: str) -> None:
    if needle in source:
        raise AssertionError(f"Unexpected {needle!r} in {context}")


def main() -> None:
    # Upstream also checked its asset-free macOS smoke runner (upstream's
    # game_mp module and g_allowAssetlessStartup, neither in openD3), the GitHub
    # workflows that ran it (roadmap QA-01) and its platform, plan and release
    # documents, none of which openD3 has. The Meson source split remains.
    # The macOS dedicated server shares the SDL client's source list, which
    # drops the callback-free native input facade for the client's driver. It
    # links only if it takes the facade back, and never takes the driver.
    meson = read("meson.build")
    snapshot = meson.index("opend3_dedicated_sources = opend3_engine_sources")
    facade = meson.index("opend3_dedicated_sources += files('src/framework/NativeInputDispatchDisabled.cpp')")
    driver = meson.index("'src/sys/sdl3/NativeInputDriver.cpp')")
    guard = meson.rindex("if dedicated_shares_client_sources", 0, facade)
    if not snapshot < guard < facade < driver:
        raise AssertionError("macOS dedicated server: take back the disabled native input facade after the client snapshot")
    # Sharing is the default every target without its own list inherits.
    require(meson[snapshot:snapshot + 120], "\n  dedicated_shares_client_sources = true\n", "dedicated targets share the client list by default")
    for added in re.finditer(r"opend3_dedicated_sources\s*\+=\s*(files\([^)]*\)|\[[^\]]*\])", meson):
        reject(added.group(1), "NativeInputDriver", "the dedicated server never links the client's native input driver")
    for platform in ("  if windows_gl_free_ded\n", "  if host_system == 'linux'\n"):
        block = meson[meson.index(platform, snapshot):facade]
        require(block[:200], "dedicated_shares_client_sources = false", "dedicated targets with their own source list")
    sources = read("tools/build/meson_sources.py")
    require(sources, 'if args.target_kind == "client" and args.platform_backend == "sdl3":', "client-only facade removal")

    print("macos_dedicated_server_smoke_contract: ok")


if __name__ == "__main__":
    main()
