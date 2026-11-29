#!/usr/bin/env python3
"""Regression checks for Linux sanitizer validation coverage."""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def require(haystack: str, needle: str, context: str) -> None:
    if needle not in haystack:
        raise AssertionError(f"Missing {needle!r} in {context}")


def reject(haystack: str, needle: str, context: str) -> None:
    if needle in haystack:
        raise AssertionError(f"Unexpected {needle!r} in {context}")


def validate_validation_runner() -> None:
    source = read("tools/validation/opend3_validate.py")

    require(source, "linux_sanitizer_ci.py", "validation runner sanitizer guard")
    require(source, "--extra-setup-arg", "validation runner sanitizer Meson passthrough")
    require(source, "args.extra_setup_arg", "validation runner sanitizer Meson passthrough")
    require(source, "--no-install", "validation runner compile-only support")

    # Upstream also pinned the renderer validation matrix's assetless Wayland
    # case (another inherited, unadapted script), its BUILDING.md sanitizer
    # section, which promised "no stock Quake 4 assets", and its release note.


def validate_bse_without_pch() -> None:
    meson = read("meson.build")
    require(meson, "common_header_cpp_args = ['-include', common_header_path]", "non-PCH common-header fallback")
    require(meson, "engine_cpp_args = shared_cpp_args + common_header_cpp_args", "engine non-PCH common header")
    require(meson, "game_common_cpp_args = shared_cpp_args + common_header_cpp_args", "game non-PCH common header")

    bse_sources = sorted((ROOT / "src" / "bse").glob("*.cpp"))
    if not bse_sources:
        raise AssertionError("No in-tree BSE sources found")
    for path in bse_sources:
        source = path.read_text(encoding="utf-8")
        require(source, '#include "../idlib/precompiled.h"', f"{path.name} explicit engine declarations")
        require(source, "#pragma hdrstop", f"{path.name} precompiled-header compatibility")


def validate_cross_dso_sanitizer_boundary() -> None:
    meson = read("meson.build")
    require(
        meson,
        "linux_cross_dso_sanitizer_cpp_args += ['-fno-sanitize=vptr']",
        "Linux engine/game cross-DSO sanitizer boundary",
    )
    require(
        meson,
        "engine_cpp_args = shared_cpp_args + common_header_cpp_args + ['-D__DOOM_DLL__'] + linux_cross_dso_sanitizer_cpp_args",
        "Linux engine sanitizer scope",
    )
    require(
        meson,
        "game_common_cpp_args = shared_cpp_args + common_header_cpp_args + ['-DGAME_DLL'] + linux_cross_dso_sanitizer_cpp_args",
        "Linux game sanitizer scope",
    )
    require(
        meson,
        "bse_cpp_args = shared_cpp_args + common_header_cpp_args + linux_cross_dso_sanitizer_cpp_args",
        "BSE cross-DSO sanitizer scope",
    )
    require(
        meson,
        "renderer_gl_module_args = engine_cpp_args + [",
        "OpenGL renderer cross-DSO sanitizer scope",
    )
    require(
        meson,
        "renderer_vk_module_args = engine_cpp_args + [",
        "Vulkan renderer cross-DSO sanitizer scope",
    )
    reject(meson, "shared_cpp_args += ['-fno-sanitize=vptr']", "over-broad UBSan vptr exclusion")
    reject(meson, "-fno-sanitize=pointer-overflow", "masked renderer file-ownership defect")
    require(meson, "dedicated_engine_cpp_args = engine_cpp_args", "dedicated sanitizer inheritance")
    require(
        meson,
        "Keep AddressSanitizer and every other requested UBSan check enabled.",
        "Linux game-module sanitizer scope",
    )


def main() -> None:
    # openQ4's GitHub workflows, which ran the sanitizer lane, are not in
    # openD3 (roadmap QA-01); the Meson sanitizer scope and the local runner's
    # pass-through remain.
    validate_validation_runner()
    validate_bse_without_pch()
    validate_cross_dso_sanitizer_boundary()
    print("linux_sanitizer_ci: ok")


if __name__ == "__main__":
    main()
