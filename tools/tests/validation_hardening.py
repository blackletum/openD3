#!/usr/bin/env python3
"""Regression checks for validation-runner input and staging hardening."""

from __future__ import annotations

import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from types import ModuleType
from zipfile import ZIP_STORED, ZipFile


ROOT = Path(__file__).resolve().parents[2]
WORK_BASE = ROOT / ".tmp" / "validation-hardening-test"


def make_work_root() -> Path:
    return WORK_BASE / f"{os.getpid()}-{uuid.uuid4().hex}"


WORK = make_work_root()


def load_module(name: str, path: Path) -> ModuleType:
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise AssertionError(f"could not load module from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


VALIDATOR = load_module("opend3_validation_hardening_test", ROOT / "tools" / "validation" / "opend3_validate.py")


def write_file(path: Path, data: bytes = b"x\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def write_pk4(path: Path, entries: tuple[str, ...] = ("manifest.txt",)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w", compression=ZIP_STORED) as archive:
        for entry in entries:
            archive.writestr(entry, b"x\n")


def expect_validation_error(callback, text: str, label: str) -> None:
    try:
        callback()
    except VALIDATOR.ValidationError as exc:
        if text not in str(exc):
            raise AssertionError(f"{label} raised {exc!r}, expected text {text!r}") from exc
        return
    raise AssertionError(f"{label} unexpectedly succeeded")


def expect_argument_error(callback, text: str, label: str) -> None:
    try:
        callback()
    except argparse.ArgumentTypeError as exc:
        if text not in str(exc):
            raise AssertionError(f"{label} raised {exc!r}, expected text {text!r}") from exc
        return
    raise AssertionError(f"{label} unexpectedly succeeded")


def with_host_flags(windows: bool, linux: bool, macos: bool, callback) -> None:
    original_windows = VALIDATOR.host_is_windows
    original_linux = VALIDATOR.host_is_linux
    original_macos = VALIDATOR.host_is_macos
    VALIDATOR.host_is_windows = lambda: windows
    VALIDATOR.host_is_linux = lambda: linux
    VALIDATOR.host_is_macos = lambda: macos
    try:
        callback()
    finally:
        VALIDATOR.host_is_windows = original_windows
        VALIDATOR.host_is_linux = original_linux
        VALIDATOR.host_is_macos = original_macos


def validate_positive_integer_arguments() -> None:
    if VALIDATOR.positive_int("4") != 4:
        raise AssertionError("positive_int returned the wrong value")

    for value in ("0", "-1", "not-a-number"):
        expect_argument_error(
            lambda value=value: VALIDATOR.positive_int(value),
            "positive integer" if value != "not-a-number" else "not an integer",
            f"positive_int({value!r})",
        )

    source = (ROOT / "tools" / "validation" / "opend3_validate.py").read_text(encoding="utf-8")
    for token in (
        'parser.add_argument("--jobs", "-j", type=positive_int',
        'parser.add_argument("--runtime-timeout", type=positive_int',
    ):
        if token not in source:
            raise AssertionError(f"validation runner is missing argument hardening token {token!r}")


def validate_source_and_build_dir_guards() -> None:
    VALIDATOR.validate_source_root(ROOT)

    source_link = WORK / "source-root-link"
    try:
        os.symlink(ROOT, source_link, target_is_directory=True)
    except (OSError, NotImplementedError):
        pass
    else:
        expect_validation_error(
            lambda: VALIDATOR.validate_source_root(source_link),
            "must not be a symlink",
            "symlink source root",
        )

    fake_root = WORK / "not-opend3"
    fake_root.mkdir(parents=True, exist_ok=True)
    expect_validation_error(
        lambda: VALIDATOR.validate_source_root(fake_root),
        "missing required openD3 files",
        "invalid source root",
    )

    expect_validation_error(lambda: VALIDATOR.validate_build_dir(ROOT, ROOT), "source root", "source-root build dir")
    expect_validation_error(
        lambda: VALIDATOR.validate_build_dir(ROOT, ROOT.parent),
        "contain the source root",
        "ancestor build dir",
    )
    expect_validation_error(
        lambda: VALIDATOR.validate_build_dir(ROOT, ROOT / "docs/dev" / "validation-build"),
        "must live under .tmp/ or use a builddir* name",
        "source-controlled build dir",
    )

    file_build_dir = WORK / "build-file"
    write_file(file_build_dir)
    expect_validation_error(
        lambda: VALIDATOR.validate_build_dir(ROOT, file_build_dir),
        "not a directory",
        "file build dir",
    )

    symlink_target = WORK / "build-target"
    symlink_build_dir = WORK / "build-link"
    symlink_target.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(symlink_target, symlink_build_dir)
    except (OSError, NotImplementedError):
        pass
    else:
        expect_validation_error(
            lambda: VALIDATOR.validate_build_dir(ROOT, symlink_build_dir),
            "must not be a symlink",
            "symlink build dir",
        )

    VALIDATOR.validate_build_dir(ROOT, ROOT / "builddir-validation-hardening")
    VALIDATOR.validate_build_dir(ROOT, ROOT / ".tmp" / "validation-hardening" / "build")


def validate_game_libs_repo_guards() -> None:
    game_libs_target = WORK / "openD3-game-real"
    game_libs_link = WORK / "openD3-game-link"
    game_libs_target.mkdir(parents=True, exist_ok=True)

    expect_validation_error(
        lambda: VALIDATOR.ensure_game_libs_repo({"OPEND3_GAMELIBS_REPO": str(game_libs_target)}),
        "game source directory was not found",
        "missing GameLibs source tree",
    )
    # one src/game tree builds the game module for both modes; no src/game is needed
    write_file(game_libs_target / "src" / "game" / "Game_local.cpp")
    VALIDATOR.ensure_game_libs_repo({"OPEND3_GAMELIBS_REPO": str(game_libs_target)})

    try:
        os.symlink(game_libs_target, game_libs_link, target_is_directory=True)
    except (OSError, NotImplementedError):
        return

    expect_validation_error(
        lambda: VALIDATOR.ensure_game_libs_repo({"OPEND3_GAMELIBS_REPO": str(game_libs_link)}),
        "must not be a symlink",
        "symlink GameLibs repository",
    )

    args = argparse.Namespace(game_libs_repo=str(game_libs_link), build_gamelibs=False, skip_icon_sync=False)
    expect_validation_error(
        lambda: VALIDATOR.validation_env(args, ROOT),
        "must not be a symlink",
        "symlink GameLibs CLI argument",
    )

    default_root = WORK / "default-gamelibs" / "openD3"
    default_target = WORK / "default-gamelibs" / "openD3-GameLibs-real"
    default_link = WORK / "default-gamelibs" / "openD3-GameLibs"
    write_file(default_root / "meson.build")
    write_file(default_target / "src" / "game" / "Game_local.cpp")
    try:
        os.symlink(default_target, default_link, target_is_directory=True)
    except (OSError, NotImplementedError):
        return

    default_args = argparse.Namespace(game_libs_repo="", build_gamelibs=False, skip_icon_sync=False)
    original_primary = os.environ.get("OPEND3_GAMELIBS_REPO")
    original_legacy = os.environ.get("OPEND3_GAMELIBS_REPO")
    try:
        os.environ.pop("OPEND3_GAMELIBS_REPO", None)
        os.environ.pop("OPEND3_GAMELIBS_REPO", None)
        env = VALIDATOR.validation_env(default_args, default_root)
        if Path(env["OPEND3_GAMELIBS_REPO"]) != default_root.resolve():
            raise AssertionError("the canonical default must ignore a linked companion checkout")
    finally:
        if original_primary is None:
            os.environ.pop("OPEND3_GAMELIBS_REPO", None)
        else:
            os.environ["OPEND3_GAMELIBS_REPO"] = original_primary
        if original_legacy is None:
            os.environ.pop("OPEND3_GAMELIBS_REPO", None)
        else:
            os.environ["OPEND3_GAMELIBS_REPO"] = original_legacy


def validate_staged_symlink_guard() -> None:
    install_root_link_root = WORK / "symlink-install-root"
    install_root_target = WORK / "symlink-install-target"
    install_root_link_root.mkdir(parents=True, exist_ok=True)
    install_root_target.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(install_root_target, install_root_link_root / ".install", target_is_directory=True)
    except (OSError, NotImplementedError):
        pass
    else:
        expect_validation_error(
            lambda: VALIDATOR.validate_staged_payload(install_root_link_root, dry_run=False),
            "Install root must not be a symlink",
            "symlink install root",
        )

    game_dir_link_root = WORK / "symlink-game-root"
    game_dir_target = WORK / "symlink-game-target"
    (game_dir_link_root / ".install").mkdir(parents=True, exist_ok=True)
    game_dir_target.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(game_dir_target, game_dir_link_root / ".install" / "baseod3", target_is_directory=True)
    except (OSError, NotImplementedError):
        pass
    else:
        expect_validation_error(
            lambda: VALIDATOR.validate_staged_payload(game_dir_link_root, dry_run=False),
            "Staged game directory must not be a symlink",
            "symlink staged game root",
        )

    root = WORK / "symlink-payload"
    install_root = root / ".install"
    target = root / "outside.txt"
    link = install_root / "baseod3" / "linked.txt"
    write_file(target)
    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError):
        return

    expect_validation_error(
        lambda: VALIDATOR.validate_no_staged_symlinks(root, install_root),
        "symlink entries",
        "staged symlink guard",
    )


def validate_recursive_non_runtime_scan() -> None:
    root = WORK / "non-runtime"
    install_root = root / ".install"
    game_dir = install_root / "baseod3"
    write_file(game_dir / "nested" / "debug.lib")
    expect_validation_error(
        lambda: VALIDATOR.validate_no_non_runtime_artifacts(
            root,
            (install_root, game_dir),
            VALIDATOR.NON_RUNTIME_PATTERNS,
            "Non-runtime artifacts remain staged",
        ),
        "nested/debug.lib",
        "recursive non-runtime artifact scan",
    )


def validate_staged_casefold_collision_guard() -> None:
    collision = VALIDATOR.first_staged_casefold_path_collision(
        ["baseod3/pak0.pk4", "OPEND3.icns", "openD3.icns"]
    )
    if collision != ("OPEND3.icns", "openD3.icns"):
        raise AssertionError(f"unexpected casefold collision result: {collision!r}")

    root = WORK / "casefold-payload"
    install_root = root / ".install"
    write_file(install_root / "openD3.icns")
    if not (install_root / "OPEND3.icns").exists():
        write_file(install_root / "OPEND3.icns")
        expect_validation_error(
            lambda: VALIDATOR.validate_no_staged_casefold_path_collisions(root, install_root),
            "case-insensitive duplicate paths",
            "staged casefold collision guard",
        )


def validate_engine_architecture_mismatch() -> None:
    root = WORK / "engine-arch"
    install_root = root / ".install"
    game_dir = install_root / "baseod3"
    client = install_root / "openD3-client_x64.exe"
    dedicated = install_root / "openD3-ded_arm64.exe"
    write_file(client)
    write_file(dedicated)

    with_host_flags(
        True,
        False,
        False,
        lambda: expect_validation_error(
            lambda: VALIDATOR.validate_staged_architecture_set(root, game_dir, [client], [dedicated]),
            "engine binary architecture mismatch",
            "engine architecture mismatch",
        ),
    )


def validate_game_module_suffix_guard() -> None:
    root = WORK / "module-suffix"
    install_root = root / ".install"
    game_dir = install_root / "baseod3"
    client = install_root / "openD3-client_x64.exe"
    dedicated = install_root / "openD3-ded_x64.exe"
    write_file(client)
    write_file(dedicated)
    write_file(game_dir / "game_x64.so")

    with_host_flags(
        True,
        False,
        False,
        lambda: expect_validation_error(
            lambda: VALIDATOR.validate_staged_architecture_set(root, game_dir, [client], [dedicated]),
            "wrong platform suffix",
            "game module suffix mismatch",
        ),
    )


def validate_game_module_architecture_match() -> None:
    root = WORK / "module-arch"
    install_root = root / ".install"
    game_dir = install_root / "baseod3"
    client = install_root / "openD3-client_x64.exe"
    dedicated = install_root / "openD3-ded_x64.exe"
    write_file(client)
    write_file(dedicated)
    write_file(game_dir / "game_arm64.dll")

    with_host_flags(
        True,
        False,
        False,
        lambda: expect_validation_error(
            lambda: VALIDATOR.validate_staged_architecture_set(root, game_dir, [client], [dedicated]),
            "game module architecture mismatch",
            "game module architecture mismatch",
        ),
    )

    (game_dir / "game_arm64.dll").unlink()
    write_file(game_dir / "game_x64.dll")

    def assert_valid_arch_set() -> None:
        arches = VALIDATOR.validate_staged_architecture_set(root, game_dir, [client], [dedicated])
        if arches != {"x64"}:
            raise AssertionError(f"unexpected staged architecture set: {arches!r}")

    with_host_flags(True, False, False, assert_valid_arch_set)


def validate_retired_game_module_guard() -> None:
    """One game_<arch> module replaced game-sp/game-mp; a stage holding the old pair is stale."""
    root = WORK / "module-retired"
    install_root = root / ".install"
    game_dir = install_root / "baseod3"
    client = install_root / "openD3-client_x64.exe"
    dedicated = install_root / "openD3-ded_x64.exe"
    write_file(client)
    write_file(dedicated)
    write_file(game_dir / "game_x64.dll")
    retired = (game_dir / "game-sp_x64.dll", game_dir / "game-mp_x64.pdb")
    for path in retired:
        write_file(path)

    with_host_flags(
        True,
        False,
        False,
        lambda: expect_validation_error(
            lambda: VALIDATOR.validate_staged_architecture_set(root, game_dir, [client], [dedicated]),
            "retired split game modules",
            "retired game-sp/game-mp modules",
        ),
    )

    for path in retired:
        path.unlink()

    def assert_single_module_stage() -> None:
        arches = VALIDATOR.validate_staged_architecture_set(root, game_dir, [client], [dedicated])
        if arches != {"x64"}:
            raise AssertionError(f"a stage with only game_x64.dll was misread: {arches!r}")

    with_host_flags(True, False, False, assert_single_module_stage)


def validate_linux_runtime_dependency_guards() -> None:
    root = WORK / "linux-dedicated-dependencies"
    client_x64 = root / ".install" / "openD3-client_x64"
    client_arm64 = root / ".install" / "openD3-client_arm64"
    dedicated_x64 = root / ".install" / "openD3-ded_x64"
    dedicated_arm64 = root / ".install" / "openD3-ded_arm64"
    game_x64 = root / ".install" / "baseod3" / "game_x64.so"
    game_arm64 = root / ".install" / "baseod3" / "game_arm64.so"
    original_readelf_output = VALIDATOR.readelf_output
    dynamic_section = ""

    def fake_readelf_output(path: Path, args: list[str], source_root: Path) -> str:
        if args != ["-W", "-d"]:
            raise AssertionError(f"unexpected Linux dependency readelf arguments: {args!r}")
        if path not in (
            client_x64,
            client_arm64,
            dedicated_x64,
            dedicated_arm64,
            game_x64,
            game_arm64,
        ) or source_root != root:
            raise AssertionError(f"unexpected Linux dependency path: {path}")
        return dynamic_section

    try:
        VALIDATOR.readelf_output = fake_readelf_output
        dynamic_section = """
 0x0000000000000001 (NEEDED)             Shared library: [libstdc++.so.6]
 0x0000000000000001 (NEEDED)             Shared library: [libgcc_s.so.1]
 0x0000000000000001 (NEEDED)             Shared library: [libm.so.6]
 0x0000000000000001 (NEEDED)             Shared library: [libc.so.6]
"""
        VALIDATOR.validate_linux_client_runtime_dependencies(
            root,
            [client_x64, client_arm64],
        )
        VALIDATOR.validate_linux_dedicated_runtime_dependencies(
            root,
            [
                (dedicated_x64, "x64"),
                (dedicated_arm64, "arm64"),
                (game_x64, "x64"),
                (game_arm64, "arm64"),
            ],
        )

        dynamic_section = """
 0x0000000000000001 (NEEDED)             Shared library: [ld-linux-x86-64.so.2]
 0x0000000000000001 (NEEDED)             Shared library: [libc++.so.1]
 0x0000000000000001 (NEEDED)             Shared library: [libc++abi.so.1]
 0x0000000000000001 (NEEDED)             Shared library: [libunwind.so.1]
"""
        VALIDATOR.validate_linux_dedicated_runtime_dependencies(
            root,
            [(dedicated_x64, "x64"), (game_x64, "x64")],
        )

        dynamic_section = """
 0x0000000000000001 (NEEDED)             Shared library: [ld-linux-aarch64.so.1]
 0x0000000000000001 (NEEDED)             Shared library: [libatomic.so.1]
 0x0000000000000001 (NEEDED)             Shared library: [libgcc_s.so.1]
"""
        VALIDATOR.validate_linux_dedicated_runtime_dependencies(
            root,
            [(dedicated_arm64, "arm64"), (game_arm64, "arm64")],
        )

        dynamic_section = (
            " 0x0000000000000001 (NEEDED)             "
            "Shared library: [libpipewire-0.3.so.0]\n"
        )
        expect_validation_error(
            lambda: VALIDATOR.validate_linux_client_runtime_dependencies(
                root,
                [client_x64],
            ),
            "libpipewire-0.3.so.0",
            "Linux client direct PipeWire dependency guard",
        )

        for forbidden_library in (
            "libopenal.so.1",
            "libOpenGL.so.0",
            "libGL.so.1",
            "libGLX.so.0",
            "libEGL.so.1",
            "libGLESv2.so.2",
            "libvulkan.so.1",
            "libSDL3.so.0",
            "libpipewire-0.3.so.0",
            "libwayland-client.so.0",
            "libdecor-0.so.0",
            "libX11.so.6",
            "libXext.so.6",
            "libxcb.so.1",
            "libfuture-client-runtime.so.1",
        ):
            dynamic_section = (
                " 0x0000000000000001 (NEEDED)             "
                f"Shared library: [{forbidden_library}]\n"
            )
            expect_validation_error(
                lambda: VALIDATOR.validate_linux_dedicated_runtime_dependencies(
                    root,
                    [(game_x64, "x64")],
                ),
                forbidden_library,
                f"Linux dedicated dependency guard for {forbidden_library}",
            )

        dynamic_section = (
            " 0x0000000000000001 (NEEDED)             "
            "Shared library: [ld-linux-aarch64.so.1]\n"
        )
        expect_validation_error(
            lambda: VALIDATOR.validate_linux_dedicated_runtime_dependencies(
                root,
                [(dedicated_x64, "x64")],
            ),
            "ld-linux-aarch64.so.1",
            "cross-architecture dedicated loader dependency",
        )
        expect_validation_error(
            lambda: VALIDATOR.validate_linux_dedicated_runtime_dependencies(
                root,
                [(dedicated_x64, "riscv64")],
            ),
            "riscv64",
            "unsupported dedicated dependency architecture",
        )
    finally:
        VALIDATOR.readelf_output = original_readelf_output


def validate_windows_pdb_architecture_match() -> None:
    root = WORK / "windows-pdb"
    install_root = root / ".install"
    game_dir = install_root / "baseod3"
    write_file(install_root / "OpenAL32.dll")
    write_file(install_root / "openD3-client_arm64.pdb")

    with_host_flags(
        True,
        False,
        False,
        lambda: expect_validation_error(
            lambda: VALIDATOR.validate_windows_symbols(root, install_root, game_dir, {"x64"}),
            "missing architecture-matched diagnostic PDB",
            "missing exact PDB architecture",
        ),
    )

    for path in (
        install_root / "openD3-client_x64.pdb",
        install_root / "openD3-ded_x64.pdb",
        install_root / "openD3-updater_x64.pdb",
        install_root / "renderer-gl_x64.pdb",
        game_dir / "game_x64.pdb",
    ):
        write_file(path)

    # The renderer modules' and the updater's symbols are required too: a crash
    # in a renderer module is symbolized from the release's symbols archive.
    with_host_flags(
        True,
        False,
        False,
        lambda: expect_validation_error(
            lambda: VALIDATOR.validate_windows_symbols(root, install_root, game_dir, {"x64"}),
            "renderer-vk_x64.pdb",
            "missing renderer module PDB",
        ),
    )
    write_file(install_root / "renderer-vk_x64.pdb")

    with_host_flags(
        True,
        False,
        False,
        lambda: expect_validation_error(
            lambda: VALIDATOR.validate_windows_symbols(root, install_root, game_dir, {"x64"}),
            "stale or architecture-mismatched PDB",
            "stale PDB architecture",
        ),
    )

    (install_root / "openD3-client_arm64.pdb").unlink()
    with_host_flags(True, False, False, lambda: VALIDATOR.validate_windows_symbols(root, install_root, game_dir, {"x64"}))


def validate_windows_unified_staged_payload() -> None:
    root = WORK / "windows-unified-payload"
    install_root = root / ".install"
    game_dir = install_root / "baseod3"
    for path in (
        install_root / "OpenAL32.dll",
        install_root / "openD3-client_x64.exe",
        install_root / "openD3-client_x64.pdb",
        install_root / "openD3-ded_x64.exe",
        install_root / "openD3-ded_x64.pdb",
        # the renderer modules and the updater are staged with their symbols
        install_root / "renderer-gl_x64.dll",
        install_root / "renderer-gl_x64.pdb",
        install_root / "renderer-vk_x64.dll",
        install_root / "renderer-vk_x64.pdb",
        install_root / "openD3-updater_x64.exe",
        install_root / "openD3-updater_x64.pdb",
        game_dir / "game_x64.dll",
        game_dir / "game_x64.pdb",
        game_dir / "mod.json",
    ):
        write_file(path)
    write_pk4(game_dir / "pak0.pk4")
    write_pk4(game_dir / "pak2.pk4")

    with_host_flags(True, False, False, lambda: VALIDATOR.validate_staged_payload(root, dry_run=False))

    split_module = game_dir / "game-mp_x64.dll"
    write_file(split_module)
    with_host_flags(
        True,
        False,
        False,
        lambda: expect_validation_error(
            lambda: VALIDATOR.validate_staged_payload(root, dry_run=False),
            "retired split game modules",
            "split module in unified Windows payload",
        ),
    )
    split_module.unlink()

    legacy_game_alias = game_dir / "gamex64.dll"
    write_file(legacy_game_alias)
    with_host_flags(
        True,
        False,
        False,
        lambda: expect_validation_error(
            lambda: VALIDATOR.validate_staged_payload(root, dry_run=False),
            "retail Doom 3 data or game modules",
            "retail game-module alias in unified Windows payload",
        ),
    )
    legacy_game_alias.unlink()

    import_library = game_dir / "game_x64.lib"
    write_file(import_library)
    with_host_flags(
        True,
        False,
        False,
        lambda: expect_validation_error(
            lambda: VALIDATOR.validate_staged_payload(root, dry_run=False),
            "Non-runtime artifacts remain staged",
            "import library in unified Windows payload",
        ),
    )


def validate_python_test_failure_aggregation() -> None:
    original_run_command = VALIDATOR.run_command
    observed: list[str] = []
    simulated_failures = {"docs_link_integrity.py", "vscode_fast_build.py"}

    def fake_run_command(command, *, cwd, env, title, dry_run) -> None:
        test_name = Path(command[1]).name
        observed.append(test_name)
        if test_name in simulated_failures:
            raise VALIDATOR.ValidationError(f"simulated failure: {test_name}")

    VALIDATOR.run_command = fake_run_command
    try:
        expect_validation_error(
            lambda: VALIDATOR.run_python_tests(
                argparse.Namespace(dry_run=False, python_jobs=1),
                ROOT,
                {},
            ),
            "2 Python validation check(s) failed",
            "aggregated Python validation failures",
        )
    finally:
        VALIDATOR.run_command = original_run_command

    # The parallel runner must aggregate the same failures from both ends.
    original_captured = VALIDATOR.run_python_check_captured
    parallel_observed: list[str] = []

    def fake_captured(test_script, test_args, root, env):
        parallel_observed.append(Path(test_script).name)
        failed = Path(test_script).name in simulated_failures
        return (1 if failed else 0), f"simulated {'failure' if failed else 'pass'}\n", 0.0

    VALIDATOR.run_python_check_captured = fake_captured
    try:
        expect_validation_error(
            lambda: VALIDATOR.run_python_tests(
                argparse.Namespace(dry_run=False, python_jobs=4),
                ROOT,
                {},
            ),
            "2 Python validation check(s) failed",
            "aggregated parallel Python validation failures",
        )
    finally:
        VALIDATOR.run_python_check_captured = original_captured
    # Checks create their temporary directories under .tmp without making it, so
    # the parallel runner must create it before any check can start.
    with tempfile.TemporaryDirectory(prefix="validation-hardening-tmp-", dir=ROOT / ".tmp") as fresh:
        fresh_root = Path(fresh)
        VALIDATOR.run_python_check_captured = lambda *args: (0, "", 0.0)
        try:
            VALIDATOR.run_python_checks_parallel([(fresh_root / "probe.py", [])], fresh_root, {}, 2)
        finally:
            VALIDATOR.run_python_check_captured = original_captured
        if not (fresh_root / ".tmp").is_dir():
            raise AssertionError("the parallel Python runner must create .tmp before starting checks")

    if sorted(parallel_observed) != sorted(observed):
        raise AssertionError("the parallel Python runner did not run the same checks as the sequential one")

    if not simulated_failures.issubset(observed):
        raise AssertionError(
            "Python validation stopped before reporting failures from both ends of the suite"
        )


def validate_check_shards_and_suites() -> None:
    # Shards of the Python checks are disjoint and together run every check.
    original_captured = VALIDATOR.run_python_check_captured
    runs: dict[int, list[str]] = {}

    def recorder(index: int):
        def fake_captured(test_script, test_args, root, env):
            runs[index].append(f"{Path(test_script).name} {' '.join(test_args)}")
            return 0, "", 0.0
        return fake_captured

    try:
        everything: list[str] = []
        runs[0] = everything
        VALIDATOR.run_python_check_captured = recorder(0)
        VALIDATOR.run_python_tests(argparse.Namespace(dry_run=False, python_jobs=2), ROOT, {})
        for index in (1, 2, 3):
            runs[index] = []
            VALIDATOR.run_python_check_captured = recorder(index)
            VALIDATOR.run_python_tests(
                argparse.Namespace(dry_run=False, python_jobs=2, python_shard=(index, 3)), ROOT, {}
            )
    finally:
        VALIDATOR.run_python_check_captured = original_captured
    repeated = sorted({check for check in everything if everything.count(check) > 1})
    if repeated:
        raise AssertionError(f"the validator lists Python checks more than once: {repeated}")
    sharded = runs[1] + runs[2] + runs[3]
    if sorted(sharded) != sorted(everything) or len(set(sharded)) != len(sharded):
        raise AssertionError("Python check shards must be disjoint and cover every check")
    if min(len(runs[i]) for i in (1, 2, 3)) < len(everything) // 3:
        raise AssertionError("Python check shards are unbalanced")

    for bad in ("0/2", "3/2", "2", "a/b"):
        try:
            VALIDATOR.shard_spec(bad)
        except argparse.ArgumentTypeError:
            continue
        raise AssertionError(f"shard specification {bad!r} was accepted")

    parsed = VALIDATOR.parse_args(["push", "--skip-test-suite", "locales", "--skip-test-suite", "slow"])
    if VALIDATOR.suite_filter_args(parsed) != ["--no-suite", "locales", "--no-suite", "slow"]:
        raise AssertionError("--skip-test-suite must reach meson test as --no-suite")
    if VALIDATOR.suite_filter_args(argparse.Namespace()) != []:
        raise AssertionError("native tests must run every suite by default")

    # The script-smoke runner shards its command list the same way.
    runner = ROOT / "tools" / "validation" / "run_parallel_commands.py"
    lines = "".join(f"python -c \"print('shard-check-{n}')\"\n" for n in range(5))
    seen: list[str] = []
    for shard in ("1/2", "2/2"):
        completed = subprocess.run(
            [sys.executable, str(runner), "--jobs", "2", "--shard", shard],
            input=lines, capture_output=True, text=True, check=False,
        )
        if completed.returncode != 0:
            raise AssertionError(f"run_parallel_commands.py --shard {shard} failed: {completed.stdout}{completed.stderr}")
        seen += re.findall(r"^shard-check-(\d)$", completed.stdout, re.MULTILINE)
    if sorted(seen) != [str(n) for n in range(5)]:
        raise AssertionError(f"run_parallel_commands.py shards ran {seen}, not each command once")

def main() -> None:
    shutil.rmtree(WORK, ignore_errors=True)
    try:
        validate_positive_integer_arguments()
        validate_source_and_build_dir_guards()
        validate_game_libs_repo_guards()
        validate_staged_symlink_guard()
        validate_recursive_non_runtime_scan()
        validate_staged_casefold_collision_guard()
        validate_engine_architecture_mismatch()
        validate_game_module_suffix_guard()
        validate_game_module_architecture_match()
        validate_retired_game_module_guard()
        validate_linux_runtime_dependency_guards()
        validate_windows_pdb_architecture_match()
        validate_windows_unified_staged_payload()
        validate_python_test_failure_aggregation()
        validate_check_shards_and_suites()
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
    print("validation_hardening: ok")


if __name__ == "__main__":
    main()
