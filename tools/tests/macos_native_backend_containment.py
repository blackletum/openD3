#!/usr/bin/env python3
"""Static containment checks for legacy and future macOS backend paths."""

from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = ROOT / "src"

SDL3_FORBIDDEN_TOKENS = (
    "#import <Carbon",
    "#include <Carbon",
    "Carbon/Carbon.h",
    "Carbon.framework",
    "NSOpenGL",
    "NSOpenGLContext",
    "NSOpenGLPixelFormat",
    "CGLContextObj",
    # CGL context/present call surface; CGLQueryRendererInfo/CGLDescribeRenderer
    # stay allowed for the SDL3-path VRAM probe in macos_compat.mm.
    "CGLCreateContext",
    "CGLSetCurrentContext",
    "CGLGetCurrentContext",
    "CGLFlushDrawable",
    "CGLSetFullScreen",
    "CGLDestroyContext",
    "aglCreateContext",
)

# Headers that are allowed to hold native NSOpenGL/CGL tokens; imported only by
# the native comparison backend (macos_glimp.mm).
NATIVE_ONLY_OSX_HEADERS = (
    "src/sys/macos/macos_native_gl.h",
)

NATIVE_METAL_IMPLEMENTATION_TOKENS = (
    "#import <Metal/",
    "#include <Metal/",
    "#import <MetalKit/",
    "#include <MetalKit/",
    "#import <QuartzCore/CAMetalLayer",
    "#include <QuartzCore/CAMetalLayer",
    "MTLCreateSystemDefaultDevice",
    "id<MTL",
    "CAMetalLayer",
    "MTKView",
    "MTLCommandQueue",
    "MTLRenderPipeline",
    "MTLDevice",
)


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def read_source(relative_path: str) -> str:
    return (SOURCE_ROOT / relative_path).read_text(encoding="utf-8", errors="ignore")


def require(haystack: str, needle: str, context: str) -> None:
    if needle not in haystack:
        raise AssertionError(f"Missing {needle!r} in {context}")


def reject(haystack: str, needle: str, context: str) -> None:
    if needle in haystack:
        raise AssertionError(f"Unexpected {needle!r} in {context}")


def require_before(haystack: str, first: str, second: str, context: str) -> None:
    first_index = haystack.find(first)
    second_index = haystack.find(second)
    if first_index == -1 or second_index == -1 or first_index >= second_index:
        raise AssertionError(f"Expected {first!r} before {second!r} in {context}")


def load_meson_sources_module():
    module_path = ROOT / "tools" / "build" / "meson_sources.py"
    spec = importlib.util.spec_from_file_location("opend3_meson_sources", module_path)
    if spec is None or spec.loader is None:
        raise AssertionError(f"Could not load Meson source manifest module: {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def active_darwin_sources() -> tuple[set[str], set[str]]:
    module = load_meson_sources_module()
    return set(module.SDL3_DARWIN_SOURCES), set(module.DARWIN_PLATFORM_SOURCES)


def active_sources_containing(token: str, sources: set[str]) -> list[str]:
    hits: list[str] = []
    for relative_path in sorted(sources):
        if token in read_source(relative_path):
            hits.append(relative_path)
    return hits


def implementation_sources() -> list[Path]:
    paths: set[Path] = set()
    for root in (
        SOURCE_ROOT / "renderer",
        SOURCE_ROOT / "sys" / "macos",
        SOURCE_ROOT / "sys" / "posix",
        SOURCE_ROOT / "sys" / "sdl3",
    ):
        for path in root.rglob("*"):
            if path.suffix in {".c", ".cpp", ".h", ".m", ".mm"}:
                paths.add(path)
    return sorted(paths)


def validate_source_manifest_boundary() -> None:
    sdl3, native = active_darwin_sources()

    for required in (
        "sys/macos/macos_sdl3.cpp",
        "sys/macos/macos_sdl3_main.cpp",
        "sys/macos/macos_compat.mm",
        "sys/macos/macos_misc.mm",
    ):
        if required not in sdl3:
            raise AssertionError(f"Missing {required!r} from SDL3_DARWIN_SOURCES")

    for native_only in ("sys/macos/macos_event.mm", "sys/macos/macos_glimp.mm"):
        if native_only not in native:
            raise AssertionError(f"Missing {native_only!r} from DARWIN_PLATFORM_SOURCES")
        if native_only in sdl3:
            raise AssertionError(f"{native_only!r} leaked into SDL3_DARWIN_SOURCES")

    active = sdl3 | native
    carbon_hits = active_sources_containing("Carbon", active)
    if carbon_hits != ["sys/macos/macos_event.mm"]:
        raise AssertionError(f"Carbon escaped the native event boundary: {carbon_hits!r}")

    nsopengl_hits = active_sources_containing("NSOpenGL", active)
    if nsopengl_hits != ["sys/macos/macos_glimp.mm"]:
        raise AssertionError(f"NSOpenGL escaped the native GL boundary: {nsopengl_hits!r}")

    cgl_hits = active_sources_containing("CGLContextObj", active)
    if cgl_hits != ["sys/macos/macos_glimp.mm"]:
        raise AssertionError(f"CGL context APIs escaped the native GL boundary: {cgl_hits!r}")


def validate_sdl3_sources_are_carbon_free() -> None:
    sdl3, _native = active_darwin_sources()
    for relative_path in sorted(sdl3):
        source = read_source(relative_path)
        for token in SDL3_FORBIDDEN_TOKENS:
            if token in source:
                raise AssertionError(
                    f"SDL3 Darwin source {relative_path} contains forbidden native token {token!r}"
                )


def validate_osx_headers_are_native_token_free() -> None:
    for allowed in NATIVE_ONLY_OSX_HEADERS:
        if not (ROOT / allowed).is_file():
            raise AssertionError(f"Missing allowlisted native-only header {allowed!r}")
    for path in sorted((SOURCE_ROOT / "sys" / "macos").rglob("*.h")):
        relative = path.relative_to(ROOT).as_posix()
        if relative in NATIVE_ONLY_OSX_HEADERS:
            continue
        source = path.read_text(encoding="utf-8", errors="ignore")
        for token in SDL3_FORBIDDEN_TOKENS:
            if token in source:
                raise AssertionError(
                    f"macOS header {relative} contains forbidden native token {token!r}"
                )


def validate_meson_framework_boundary() -> None:
    meson = read("meson.build")

    require(
        meson,
        "macos_framework_modules = ['Cocoa', 'OpenGL', 'ApplicationServices']",
        "macOS SDL3 framework list",
    )
    require(
        meson,
        "if not use_sdl3_backend\n      macos_framework_modules += ['Carbon']",
        "macOS native-only Carbon framework gate",
    )
    reject(
        meson,
        "macos_framework_modules = ['Cocoa', 'OpenGL', 'ApplicationServices', 'Carbon']",
        "macOS unconditional Carbon framework list",
    )
    require_before(
        meson,
        "if use_macos_metal_bridge",
        "modules: ['Metal', 'QuartzCore']",
        "macOS Metal bridge framework gate",
    )
    require(
        meson,
        "macos_graphics_bridge=metal requires platform_backend=sdl3 so the bridge stays on the shared SDL3 path",
        "macOS Metal bridge SDL3 guard",
    )


def validate_native_metal_not_implemented() -> None:
    for path in implementation_sources():
        source = path.read_text(encoding="utf-8", errors="ignore")
        for token in NATIVE_METAL_IMPLEMENTATION_TOKENS:
            if token in source:
                relative = path.relative_to(ROOT).as_posix()
                raise AssertionError(f"Native Metal implementation token {token!r} found in {relative}")


def main() -> None:
    validate_source_manifest_boundary()
    validate_sdl3_sources_are_carbon_free()
    validate_osx_headers_are_native_token_free()
    validate_meson_framework_boundary()
    validate_native_metal_not_implemented()
    print("macos_native_backend_containment: ok")


if __name__ == "__main__":
    main()
