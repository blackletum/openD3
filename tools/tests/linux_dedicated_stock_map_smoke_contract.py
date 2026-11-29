#!/usr/bin/env python3
"""Static contract for the dedicated server's presentation and splash exclusions."""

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


def main() -> None:
    # Upstream also checked its stock-map runner (Prey's game/dmroadhouse), the
    # GitHub workflows and validation entries that ran it and openPREY's status
    # ledger. openD3 has none of them (roadmap QA-01, PLAT-01); what is left is
    # the dedicated server's presentation and splash exclusions in the engine.
    session = read("src/framework/Session.cpp")
    linux_main = read("src/sys/linux/main.cpp")
    macos_main = read("src/sys/macos/macos_sdl3_main.cpp")
    posix_console = read("src/sys/posix/posix_syscon.cpp")

    # openD3-ded is always a dedicated server; the client is one with
    # net_serverDedicated 1 and no device, and skips the same presentation.
    require(
        session,
        "bool idSessionLocal::IsDedicatedServer() const {\n#ifdef ID_DEDICATED\n\treturn true;\n#else",
        "dedicated session predicate",
    )
    require(
        session,
        "void idSessionLocal::ShowLoadingGui() {\n\tif ( IsDedicatedServer() ) {\n\t\t// Dedicated servers have no loading GUI",
        "dedicated map-load presentation exclusion",
    )
    require(
        session,
        "#ifdef ID_DEDICATED\n\t// Dedicated map loads have no client presentation path",
        "dedicated map-load pacifier exclusion",
    )
    require(
        session,
        "lastPacifierTime = dedicatedTime;\n\tidAsyncNetwork::server.PacifierUpdate();\n\treturn;\n#endif",
        "dedicated map-load server pacifier preservation",
    )
    require(
        session,
        "void idSessionLocal::LoadLoadingGui( const char *mapName ) {\n\tif ( IsDedicatedServer() ) {\n\t\tguiLoading = NULL;\n\t\treturn;",
        "dedicated loading GUI exclusion",
    )
    require(
        session,
        "void idSessionLocal::UpdateScreen( bool outOfSequence ) {\n\n\tif ( IsDedicatedServer() ) {\n\t\treturn;",
        "dedicated screen-update exclusion",
    )
    require(
        session,
        "void idSessionLocal::StartWipe( const char *_wipeMaterial, bool hold ) {\n\tif ( IsDedicatedServer() ) {\n\t\t// Dedicated servers never own a presentation surface",
        "dedicated wipe-capture exclusion",
    )
    require(
        session,
        "void idSessionLocal::CompleteWipe() {\n\tif ( IsDedicatedServer() ) {\n\t\treturn;",
        "dedicated wipe-completion exclusion",
    )
    require(
        session,
        'mapSpawned = true;\n\tif ( IsDedicatedServer() ) {\n\t\tcommon->Printf( "Dedicated map ready: %s\\n", mapString.c_str() );',
        "dedicated post-load readiness marker",
    )
    reject(linux_main, "Sys_ShowSplash();", "Linux splash deferred until launch settings")
    reject(macos_main, "Sys_ShowSplash();", "macOS splash deferred until launch settings")
    reject(read("src/sys/win32/win_syscon.cpp"), "Sys_ShowSplash();", "Windows splash deferred until launch settings")
    common = read("src/framework/Common.cpp")
    startup = common[common.index("void idCommonLocal::Init( int argc"):]
    settings = startup.index("StartupVariable( NULL, false );")
    splash = startup.index("Sys_ShowSplash();")
    assert settings < splash, "Splash must follow command-line CVar application"
    require(
        startup,
        '#ifndef ID_DEDICATED\n\t\t// The splash must respect launch settings before creating any visible window.\n'
        '\t\tif ( !cvarSystem->GetCVarBool( "r_hiddenWindow" ) && !com_skipRenderer.GetBool() &&\n'
        '\t\t\t!idAsyncNetwork::serverDedicated.GetInteger() && !cvarSystem->GetCVarBool( "win_viewlog" ) ) {\n'
        '\t\t\tSys_ShowSplash();\n\t\t}\n#endif',
        "Shared headless and dedicated splash exclusion",
    )
    require(
        posix_console,
        '"sys_consoleWindow",\n#ifdef ID_DEDICATED\n\t"0",\n#else\n\t"1",',
        "dedicated system-console window default",
    )
    require(
        posix_console,
        "void Posix_ConsoleFatalErrorWait( void ) {\n#ifdef ID_DEDICATED\n\t// Headless servers already preserve fatal diagnostics",
        "dedicated fatal-error window exclusion",
    )
    require(
        posix_console,
        # Android also excludes the splash: its Activity owns the launch screen.
        "#if defined( USE_SDL3 ) && !defined( ID_DEDICATED ) && !defined( __ANDROID__ )\n"
        "\tif ( s_splashWindow.window != NULL || s_splashWindow.createFailed ) {",
        "dedicated splash implementation exclusion",
    )

    print("linux_dedicated_stock_map_smoke_contract: ok")


if __name__ == "__main__":
    main()
