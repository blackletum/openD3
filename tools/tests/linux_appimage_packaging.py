#!/usr/bin/env python3
"""Focused policy and helper tests for Linux AppImage release packaging."""

from __future__ import annotations

import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
HELPER_PATH = ROOT / "tools" / "build" / "package_linux_appimage.py"


def load_helper():
    if str(HELPER_PATH.parent) not in sys.path:
        sys.path.insert(0, str(HELPER_PATH.parent))
    spec = importlib.util.spec_from_file_location("package_linux_appimage_under_test", HELPER_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError(f"could not load AppImage helper: {HELPER_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


APPIMAGE = load_helper()


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def require(text: str, token: str, label: str) -> None:
    if token not in text:
        raise AssertionError(f"{label} is missing {token!r}")


def expect_appimage_error(callback, token: str, label: str) -> None:
    try:
        callback()
    except APPIMAGE.AppImageError as exc:
        if token not in str(exc):
            raise AssertionError(f"{label} raised {exc!r}, expected {token!r}") from exc
        return
    raise AssertionError(f"{label} did not reject malformed input")


def validate_filename_policy() -> None:
    if APPIMAGE.appimage_filename("0.1.011", "x64") != "opend3-0.1.011-x86_64.AppImage":
        raise AssertionError("x64 AppImage filename does not use the standard architecture spelling")
    if (
        APPIMAGE.appimage_filename("0.1.011", "arm64", "-preview")
        != "opend3-0.1.011-preview-aarch64.AppImage"
    ):
        raise AssertionError("preview ARM64 AppImage filename is not explicit or architecture-standard")
    expect_appimage_error(
        lambda: APPIMAGE.appimage_filename("../escape", "x64"),
        "unsafe AppImage version tag",
        "AppImage version traversal",
    )
    expect_appimage_error(
        lambda: APPIMAGE.appimage_filename("0.1.011", "x64", "../preview"),
        "unsafe AppImage package suffix",
        "AppImage suffix traversal",
    )
    expect_appimage_error(
        lambda: APPIMAGE.appimage_filename("0.1.011", "x86"),
        "unsupported AppImage architecture",
        "unsupported AppImage architecture",
    )


def validate_desktop_and_apprun_generation() -> None:
    desktop = """[Desktop Entry]
Type=Application
Name=openD3
Exec=openD3-client_x64
Icon=opend3
Categories=Game;
"""
    rendered = APPIMAGE.render_appimage_desktop(desktop)
    require(rendered, "Exec=opend3\n", "AppImage desktop entry")
    if "Exec=openD3-client_x64" in rendered:
        raise AssertionError("AppImage desktop entry retained the package-specific client filename")
    expect_appimage_error(
        lambda: APPIMAGE.render_appimage_desktop(desktop + "Exec=duplicate\n"),
        "exactly one Exec key",
        "duplicate AppImage desktop Exec",
    )
    expect_appimage_error(
        lambda: APPIMAGE.render_appimage_desktop(desktop.replace("Icon=opend3", "Icon=other")),
        "Icon=opend3",
        "mismatched AppImage desktop icon",
    )

    for arch in ("x64", "arm64"):
        apprun = APPIMAGE.render_apprun(arch)
        for token in (
            "#!/bin/sh",
            "set -eu",
            "usr/share/opend3",
            f"openD3-client_{arch}",
            "LD_LIBRARY_PATH",
            'exec "./openD3-client_',
            '"$@"',
        ):
            require(apprun, token, f"{arch} AppRun")
        if "+set fs_basepath" in apprun or "+set fs_cdpath" in apprun:
            raise AssertionError("AppRun must preserve user asset discovery and the engine-owned cdpath lock")


def validate_tree_safety() -> None:
    with tempfile.TemporaryDirectory(prefix="opend3-appimage-policy-") as temp_name:
        root = Path(temp_name) / "AppDir"
        root.mkdir()
        (root / "payload").write_text("ok\n", encoding="utf-8")
        APPIMAGE.validate_tree_entries(root, "synthetic AppDir", allow_safe_symlinks=False)

        internal_link = root / "internal-link"
        try:
            os.symlink("payload", internal_link)
        except (OSError, NotImplementedError):
            return
        APPIMAGE.validate_tree_entries(root, "synthetic AppDir", allow_safe_symlinks=True)
        expect_appimage_error(
            lambda: APPIMAGE.validate_tree_entries(
                root, "synthetic AppDir", allow_safe_symlinks=False
            ),
            "contains a symlink",
            "source package symlink",
        )

        external = Path(temp_name) / "outside"
        external.write_text("outside\n", encoding="utf-8")
        internal_link.unlink()
        os.symlink(external, internal_link)
        expect_appimage_error(
            lambda: APPIMAGE.validate_tree_entries(
                root, "synthetic AppDir", allow_safe_symlinks=True
            ),
            "escapes its root",
            "escaping AppDir symlink",
        )


def validate_environment_safety_policy() -> None:
    helper = read("tools/build/package_linux_appimage.py")
    for token in (
        'env.pop("APPIMAGE_EXTRACT_AND_RUN", None)',
        "linux_release.sanitized_loader_environment()",
        "AppImage output must be outside the detached-symbol tree",
        "AppImage work root must be outside the source package tree",
    ):
        require(helper, token, "AppImage environment/path safety policy")


def validate_game_layer_runtime_paths() -> None:
    """User content or obsolete expansion modules never add an AppImage runtime dependency."""
    work = ROOT / ".tmp" / "opend3-appimage-policy" / "layer-paths"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    base = APPIMAGE.core_runtime_relative_paths(work, "arm64")
    if base != APPIMAGE.CORE_RUNTIME_RELATIVE_PATHS["arm64"]:
        raise AssertionError("an AppImage without q4xbase prepares exactly the core runtime")
    (work / "q4xbase").mkdir()
    with_layer = APPIMAGE.core_runtime_relative_paths(work, "arm64")
    if with_layer != base:
        raise AssertionError(f"obsolete q4xbase modules must not enter the AppImage runtime: {with_layer}")


def main() -> None:
    try:
        validate_filename_policy()
        validate_desktop_and_apprun_generation()
        validate_tree_safety()
        validate_game_layer_runtime_paths()
        validate_environment_safety_policy()
        # Upstream also checked its manual-release workflow's AppImage lane and
        # the AppImage user documentation. openD3 has neither: openQ4's GitHub
        # workflows were removed (roadmap QA-01) and no Linux package has been
        # released or documented (PLAT-01, PLAT-04).
    finally:
        shutil.rmtree(ROOT / ".tmp" / "opend3-appimage-policy", ignore_errors=True)
    print("linux_appimage_packaging: ok")


if __name__ == "__main__":
    main()
