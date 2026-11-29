#!/usr/bin/env python3
"""Regression checks for the macOS universal2 runtime-module contract."""

from __future__ import annotations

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


def validate_loader_fallback() -> None:
    common = read("src/framework/Common.cpp")
    build_start = common.index("static void openD3_BuildGameModuleCandidateList( idStrList &candidates ) {")
    build_end = common.index("\n}\n", build_start)
    build = common[build_start:build_end]
    load_start = common.index("void idCommonLocal::LoadGameDLL")
    load_end = common.index("void idCommonLocal::UnloadGameDLL", load_start)
    load = common[load_start:load_end]

    # openD3 builds one ordered candidate list: the architecture-tagged thin
    # module, the universal2 module on Apple builds, then the bare family name.
    # The family is game or game-d3xp, so the names do not depend on the mode.
    for token in (
        "OPEND3_MODULE_ARCH_TAG",
        'va( "%s_%s", family, OPEND3_MODULE_ARCH_TAG )',
        "#if defined( MACOS_X ) || defined( __APPLE__ )",
        'va( "%s_universal2", family )',
        "openD3_AddUniqueGameModuleCandidate( candidates, family );",
    ):
        require(build, token, "macOS universal2 game-module candidate list")
    thin = build.index('va( "%s_%s", family, OPEND3_MODULE_ARCH_TAG )')
    apple = build.index("#if defined( MACOS_X ) || defined( __APPLE__ )")
    universal = build.index('va( "%s_universal2", family )')
    bare = build.index("openD3_AddUniqueGameModuleCandidate( candidates, family );")
    if not thin < apple < universal < bare:
        raise AssertionError("universal2 candidate must follow the thin module, be Apple-only and precede the bare family name")

    for token in (
        "openD3_BuildGameModuleCandidateList( gameModuleCandidates );",
        "fileSystem->FindDLL( gameModuleCandidates[i].c_str(), dllPath, true );",
        "selectedModuleBinary = gameModuleCandidates[i];",
        "couldn't find unified game dynamic library (tried: %s)",
    ):
        require(load, token, "macOS universal2 game-module loader")
    lookup = load.index("fileSystem->FindDLL( gameModuleCandidates[i].c_str(), dllPath, true );")
    fatal = load.index("couldn't find unified game dynamic library (tried: %s)")
    if not lookup < fatal:
        raise AssertionError("every module candidate must be tried before the fatal missing-module error")

    # one module serves both logical modules, so the name no longer depends on the mode
    reject(load, "gameModuleBaseName, OPEND3_MODULE_ARCH_TAG", "mode-specific game module name construction")


def validate_bundle_integrity_fallback() -> None:
    compat = read("src/sys/macos/macos_compat.mm")
    start = compat.index("static void Sys_CollectMacOSGameModuleIssues")
    end = compat.index("static bool Sys_MacOSAppBundleHasEmbeddedRuntimeMarker", start)
    contract = compat[start:end]

    for token in (
        "Sys_CollectMacOSGameModuleIssues",
        '"game_%s.dylib", arch',
        "Sys_MacOSPackageRuntimeArchSuffix()",
        'Sys_CollectMacOSGameModuleIssues( frameworkDirectory, "universal2"',
        "architectureModuleIssues.Length() == 0",
        "universalModuleIssues.Length() == 0",
        "architecture-specific game module unavailable",
        "universal2 game module unavailable",
        "Sys_RequireMacOSPackageRootExecutable",
    ):
        require(contract, token, "self-contained app universal2 integrity fallback")

    arch_check = contract.index("Sys_MacOSPackageRuntimeArchSuffix()")
    universal_check = contract.index('frameworkDirectory, "universal2"')
    if arch_check >= universal_check:
        raise AssertionError("self-contained app validation must prefer architecture-specific modules")


def validate_module_search_diagnostics() -> None:
    filesystem = read("src/framework/FileSystem.cpp")
    common = read("src/framework/Common.cpp")
    start = filesystem.index("static idFile *FS_OpenGameModuleFromExeDir")
    end = filesystem.index("void idFileSystemLocal::ClearDirCache", start)
    contract = filesystem[start:end]

    for token in (
        "FS_AppendGameModuleSearchPath",
        "trustedModuleRoots",
        "attemptedModulePaths",
        "Game module search failed:",
        "Sys_GetGameModuleRootDirectory",
        "FS_AppendGameModuleSearchPath( attemptedModulePaths, moduleSearchRoots[i], moduleGameDir, dllName );",
        "FS_AppendGameModuleSearchPath( attemptedModulePaths, moduleSearchRoots[i], OPEND3_GAMEDIR, dllName );",
        "FS_AppendGameModuleSearchPath( attemptedModulePaths, moduleSearchRoots[i], NULL, dllName );",
    ):
        require(contract, token, "trusted game-module search diagnostics")

    diagnostic = contract.index("Game module search failed:")
    flat_lookup = contract.index("FS_AppendGameModuleSearchPath( attemptedModulePaths, moduleSearchRoots[i], NULL, dllName );")
    if diagnostic <= flat_lookup:
        raise AssertionError("missing-module diagnostic must follow all trusted module lookup attempts")

    for token in (
        "Game module load failed:",
        "inspect the preceding platform loader error.",
        "gameDLL = sys->DLL_Load( dllPath );",
        "couldn't load game dynamic library",
    ):
        require(common, token, "game-module dynamic-loader failure diagnostic")

    load_attempt = common.index("gameDLL = sys->DLL_Load( dllPath );")
    load_diagnostic = common.index("Game module load failed:", load_attempt)
    load_fatal = common.index("couldn't load game dynamic library", load_diagnostic)
    if not load_attempt < load_diagnostic < load_fatal:
        raise AssertionError("game-module load diagnostic must precede the generic fatal error")


def main() -> None:
    validate_loader_fallback()
    validate_bundle_integrity_fallback()
    validate_module_search_diagnostics()
    print("macos_universal2_runtime: ok")


if __name__ == "__main__":
    main()
