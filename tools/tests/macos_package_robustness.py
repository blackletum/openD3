#!/usr/bin/env python3
"""Static checks for macOS package robustness without Finder/runtime testing."""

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


def function_body(source: str, signature: str) -> str:
    start = source.find(signature)
    if start == -1:
        raise AssertionError(f"Missing function signature {signature!r}")

    depth = 0
    for index in range(start, len(source)):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]

    raise AssertionError(f"Could not find end of function {signature!r}")


def validate_runtime_startup_error() -> None:
    compat = read("src/sys/macos/macos_compat.mm")

    for token in (
        "Sys_ErrorIfMacOSAppBundleRuntimeIncomplete",
        "Sys_ErrorIfMacOSAppBundlePackageRootIncomplete",
        "Sys_SelectMacOSAppBundleRuntimeRoots",
        "Sys_GetSiblingSelfContainedAppRuntimeRoots",
        "openD3BundleRuntimeMissingTitle",
        "openD3BundleRuntimeMissingBody",
        "Expected self-contained app contract: data in Contents/Resources/baseod3 and a signed game module in Contents/Frameworks",
        'resourceDirectory.AppendPath( "Resources" )',
        'frameworkDirectory.AppendPath( "Frameworks" )',
        "Sys_GetAppBundlePackageRootFromExecutableDirectory",
        "Sys_IsMacOSAppBundleDirectoryName",
        'static const char appBundleSuffix[] = ".app";',
        "idStr::Icmp( suffixStart, appBundleSuffix )",
        "Sys_LocalizedMacOSPackageRootString",
        "localizedStringForKey",
        'table:@"openD3PackageRoot"',
        "openD3PackageRootMissingTitle",
        "openD3PackageRootMissingBody",
        "openD3.app adjacent package root is incomplete",
        "This legacy package layout needs openD3.app, baseod3/, openD3-client_<arch>, and openD3-ded_<arch> together",
        "Current self-contained packages support moving only openD3.app to /Applications",
        "Expected adjacent package-root contract: openD3.app, loose binaries, and baseod3/ together",
        "Package root: %s",
        "App path: %s",
        "Missing or unusable entries: %s",
        "Expected runtime architecture: %s",
        "Existing mismatched runtime entries: %s",
        "none detected",
        "openD3.app",
        "BASE_GAMEDIR",
        "openD3-client_%s",
        "openD3-ded_%s",
        "%s/game_%s.dylib",
        "%s/game_%s.dll",
        "%s/game_%s.so",
        "Sys_AppendMacOSPackageRootIssue",
        "Sys_AppendAlternateMacOSPackageRootEntries",
        "Sys_ExecutableFileExists",
        "Sys_RequireMacOSPackageRootExecutable",
        "Sys_RequireMacOSPackageRootDirectory",
        '"missing"',
        '"not executable"',
        '"not a regular file"',
    ):
        require(compat, token, "macOS adjacent package-root startup diagnostic")
    # a renamed .app bundle must still be recognised, and openD3 ships one game
    # module per game, not upstream's split single-player/multiplayer pair
    reject(compat, 'appName.Icmp( "openD3.app" )', "macOS app-bundle runtime detection should tolerate renamed .app bundles")
    for token in ("game-sp_", "game-mp_"):
        reject(compat, token, "macOS runtime must use the unified game-module contract")


def validate_game_module_package_root_probe() -> None:
    filesystem = read("src/framework/FileSystem.cpp")
    compat = read("src/sys/macos/macos_compat.mm")

    find_dll = function_body(
        filesystem,
        "void idFileSystemLocal::FindDLL( const char *name, char _dllPath[ MAX_OSPATH ], bool updateChecksum ) {",
    )
    for token in (
        "Sys_GetPackageRootDirectory",
        "Sys_GetGameModuleRootDirectory",
        "moduleSearchRoots",
    ):
        require(find_dll, token, "FindDLL trusted macOS game-module probe")

    package_root = function_body(compat, "bool Sys_GetPackageRootDirectory( char *packageRoot, int packageRootSize ) {")
    require(
        package_root,
        "Sys_SelectMacOSAppBundleRuntimeRoots",
        "macOS Sys_GetPackageRootDirectory app-bundle runtime-root selection",
    )
    module_root = function_body(compat, "bool Sys_GetGameModuleRootDirectory( char *moduleRootPath, int moduleRootSize ) {")
    require(module_root, "Sys_SelectMacOSAppBundleRuntimeRoots", "macOS trusted module-root selection")


def validate_app_bundle_cd_path() -> None:
    compat = read("src/sys/macos/macos_compat.mm")
    posix = read("src/sys/posix/posix_main.cpp")

    cd_path = function_body(compat, "const char *Sys_DefaultCDPath( void ) {")
    for token in (
        "Sys_GetPackageRootDirectory",
        "cdpath = packageRoot",
        "return cdpath.c_str()",
        "return Posix_Cwd()",
    ):
        require(cd_path, token, "macOS app-bundle CD-path selection")

    require(
        posix,
        "#if !defined( MACOS_X )\n// Only relevant when specified on the command line.",
        "non-macOS POSIX CD-path implementation guard",
    )
    posix_cd_path = function_body(posix, "const char *Sys_DefaultCDPath( void ) {")
    require(posix_cd_path, "return Posix_Cwd()", "non-macOS POSIX CD-path fallback")


def main() -> None:
    validate_runtime_startup_error()
    validate_game_module_package_root_probe()
    validate_app_bundle_cd_path()
    print("macos_package_robustness: ok")


if __name__ == "__main__":
    main()
