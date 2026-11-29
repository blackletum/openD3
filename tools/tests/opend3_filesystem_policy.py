#!/usr/bin/env python3
"""Regression checks for Doom 3 retail discovery and PK4 policy."""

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

    brace_start = source.find("{", start)
    depth = 0
    in_string = False
    escaped = False
    for index in range(brace_start, len(source)):
        char = source[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]
    raise AssertionError(f"Could not find end of {signature!r}")


def validate_pk4_policy(source: str) -> None:
    validator = function_body(
        source,
        "bool idFileSystemLocal::ValidateRequiredOfficialPaks(",
    )
    resolver_probe = function_body(source, "static bool FS_HasGameFilesAtGameDirPath(")
    misplaced = function_body(source, "bool idFileSystemLocal::FindMisplacedOfficialPaks(")
    catalog_start = source.index("static officialPk4Info_t officialPk4s[] = {")
    catalog = source[catalog_start : source.index("};", catalog_start)]
    required_start = source.index("static const char *requiredBasePk4s[] = {")
    required = source[required_start : source.index("};", required_start)]

    # the five retail Doom 3 base packs are required, with their checksums
    for name, checksum in (
        ("pak000.pk4", "0x28d208f1"),
        ("pak001.pk4", "0x40244be0"),
        ("pak002.pk4", "0xc51ecdcd"),
        ("pak003.pk4", "0xcd79d028"),
        ("pak004.pk4", "0x765e4f8b"),
    ):
        require(catalog, f'{{ "{name}",\t\t\t\t{checksum},\ttrue,\ttrue }}', f"retail Doom 3 PK4 catalog: {name}")
        require(required, f'"{name}"', "required Doom 3 base packs")
    # the official 1.3.1 patch packs are known but optional
    for name, checksum in (
        ("pak005.pk4", "0x8ffc3621"),
        ("pak006.pk4", "0x095b65ab"),
        ("pak007.pk4", "0x666bdb3c"),
        ("pak008.pk4", "0x23ae5993"),
    ):
        require(catalog, f'{{ "{name}",\t\t\t\t{checksum},\tfalse,\ttrue }}', f"Doom 3 patch PK4 catalog: {name}")
        reject(required, f'"{name}"', "required Doom 3 base packs")
    for stale in ("pak_data.pk4", "pak_sound.pk4", "pak_en_v.pk4", "pak_en_t.pk4", "pak01.pk4"):
        reject(catalog, f'"{stale}"', "retail Doom 3 PK4 catalog")
    for probe in ("pak000.pk4", "pak001.pk4"):
        require(resolver_probe, f'"{probe}"', f"{probe} discovery probe")

    require(validator, "requiredBasePk4s", "required base pack walk")
    require(validator, "FindOfficialPk4Info( *required )", "catalog checksum lookup")
    require(validator, "expectedChecksum != 0", "presence-only zero-checksum policy")
    require(validator, "missing %s (expected 0x%08x)", "missing-pack diagnostic")
    require(misplaced, "info->checksum != 0", "presence-only misplaced-pack diagnostics")


def validate_install_discovery(source: str) -> None:
    resolver = function_body(source, "static bool FS_TryResolveBasePathCandidate(")
    registry = function_body(source, "static void FS_BuildRegistryInstallCandidates(")
    uninstall = function_body(
        source,
        "static void FS_AppendDoom3PathsFromRegistryUninstallBranch(",
    )
    known = function_body(source, "static void FS_BuildKnownInstallCandidates(")
    steam = function_body(source, "static void FS_BuildSteamInstallCandidates(")
    gog = function_body(source, "static void FS_BuildGogInstallCandidates(")
    auto = function_body(source, "static bool FS_AutoDiscoverBasePath(")

    require(resolver, "FS_HasGameFilesAtGameDirPath", "shared install resolver")
    for key in (r'"SOFTWARE\\id\\Doom 3"', r'"SOFTWARE\\Activision\\Doom 3"'):
        require(registry, key, f"{key} registry install key")
    require(registry, r"App Paths\\Doom3.exe", "Doom 3 App Paths lookup")
    require(known, '"C:/Program Files (x86)/Doom 3"', "known Doom 3 install root")
    for value in ("DisplayName", "InstallLocation", "DisplayIcon", "UninstallString"):
        require(uninstall, f'"{value}"', f"uninstall {value} lookup")
    require(uninstall, 'displayName.Find( "doom 3", false ) < 0', "Doom 3 uninstall-name filter")
    require(uninstall, 'displayName.Find( "bfg", false ) >= 0', "BFG Edition excluded from discovery")

    require(steam, '"OPEND3_STEAM_ROOT"', "primary Steam override")
    require(steam, 'path.AppendPath( "Doom 3" )', "Steam Doom 3 folder")
    require(gog, '"C:/GOG Games/Doom 3"', "GOG Doom 3 folder")
    for other in ("Quake 4", "Prey"):
        for owner, body in (("Steam", steam), ("GOG", gog), ("known-path", known), ("registry", registry)):
            reject(body, f'"{other}"', f"{owner} {other} folder")
        reject(gog, f'"C:/GOG Games/{other}"', f"GOG {other} folder")
    require(auto, "FS_BuildRegistryInstallCandidates", "registry discovery source")
    require(auto, "FS_BuildKnownInstallCandidates", "known-path discovery source")
    require(auto, "FS_BuildSteamInstallCandidates", "Steam discovery source")
    require(auto, "FS_BuildGogInstallCandidates", "GOG discovery source")


def validate_platform_residuals() -> None:
    sys_header = read("src/sys/sys_public.h")
    win_main = read("src/sys/win32/win_main.cpp")

    require(sys_header, "#if defined( _WIN64 )", "Win64 event ABI branch")
    require(sys_header, "#define CPU_EASYARGS", "event callback ABI setting")
    require(win_main, "!win32.activeApp || win32.hWnd == NULL", "native focus guard")


def validate_filesystem_api(source: str) -> None:
    header = read("src/framework/FileSystem.h")
    require(header, "OpenExplicitFileAppend", "explicit append interface")
    append = function_body(source, "idFile *idFileSystemLocal::OpenExplicitFileAppend(")
    require(append, 'OpenOSFile( OSPath, "ab" )', "explicit append mode")
    require(append, "f->handleSync = sync", "explicit append sync policy")

    require(source, 'fs_devpath( "fs_devpath"', "registered development path cvar")
    init = function_body(source, "void idFileSystemLocal::Init(")
    require(init, 'StartupVariable( "fs_devpath", false )', "early development path override")
    setup = function_body(source, "void idFileSystemLocal::SetupGameDirectories(")
    require(setup, "AddGameDirectory( fs_devpath.GetString(), gameName )", "development overlay search root")
    if setup.find("AddGameDirectory( fs_devpath.GetString(), gameName )") < setup.find("AddGameDirectory( fs_cdpath.GetString(), gameName )"):
        raise AssertionError("fs_devpath must be inserted last so it has highest loose-file priority")
    require(header, "optional development overlay root, read & write", "documented development overlay")


def validate_user_diagnostics(source: str) -> None:
    for stale in (
        '"Retail Quake 4',
        '"Required official Quake 4',
        '"Retail Prey',
        '"Required official Prey',
    ):
        reject(source, stale, "active FileSystem diagnostics")
    require(source, "Required official Doom 3 media pk4 files", "Doom 3 retail validation diagnostic")
    require(source, "Retail Doom 3 media pk4 files must be installed in", "misplaced retail pack diagnostic")
    require(source, "openD3 runtime content packs", "openD3 runtime-pack diagnostic")


def main() -> None:
    source = read("src/framework/FileSystem.cpp")
    validate_pk4_policy(source)
    validate_install_discovery(source)
    validate_platform_residuals()
    validate_filesystem_api(source)
    validate_user_diagnostics(source)
    print("opend3_filesystem_policy: ok")


if __name__ == "__main__":
    main()
