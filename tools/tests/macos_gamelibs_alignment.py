#!/usr/bin/env python3
"""Static checks for the in-tree game modules' macOS and engine-interface alignment.

Upstream's Phase 8 test also pinned the companion GameLibs pins in its GitHub
workflows, its macOS sign-off provenance tooling and fixture, its plans and
release notes. openD3's game library is in-tree (src/game and src/d3xp) and it
has neither the workflows (roadmap QA-01) nor the macOS sign-off lane
(PLAT-02), so those checks are not kept.
"""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

# Engine-interface headers that openD3-game carries as copies. The engine is
# authoritative: any content drift changes the effective virtual layouts the
# standalone-built game modules are compiled against, which breaks the ABI at
# the engine/game boundary even when GAME_API_VERSION still matches.
ENGINE_INTERFACE_HEADERS = (
    "src/framework/BuildDefines.h",
    "src/framework/BuildVersion.h",
    "src/framework/CVarSystem.h",
    "src/framework/CmdSystem.h",
    "src/framework/Common.h",
    "src/framework/DeclPDA.h",
    "src/framework/DeclPlayerModel.h",
    "src/framework/File.h",
    "src/framework/FileSystem.h",
    "src/framework/UsercmdGen.h",
    "src/framework/async/NetworkSystem.h",
    "src/framework/declAF.h",
    "src/framework/declEntityDef.h",
    "src/framework/declLipSync.h",
    "src/framework/declManager.h",
    "src/framework/declMatType.h",
    "src/framework/declPlayback.h",
    "src/framework/declSkin.h",
    "src/framework/declTable.h",
    "src/framework/licensee.h",
    "src/imagetools/ImageContentIdentity.h",
    "src/renderer/Cinematic.h",
    "src/renderer/ImageOpts.h",
    "src/renderer/Material.h",
    "src/renderer/Model.h",
    "src/renderer/ModelManager.h",
    "src/renderer/RenderSystem.h",
    "src/renderer/RenderWorld.h",
    "src/renderer/RendererCaps.h",
    "src/renderer/RendererConsumedPolicy.h",
    "src/sound/sound.h",
    "src/sys/sys_public.h",
    "src/ui/ListGUI.h",
    "src/ui/UserInterface.h",
)


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def require(haystack: str, needle: str, context: str) -> None:
    if needle not in haystack:
        raise AssertionError(f"Missing {needle!r} in {context}")


def reject(haystack: str, needle: str, context: str) -> None:
    if needle in haystack:
        raise AssertionError(f"Unexpected {needle!r} in {context}")


def validate_engine_interface_header_parity() -> None:
    # There is one engine interface. Games must never acquire stale copies.
    for relative_path in ENGINE_INTERFACE_HEADERS:
        assert (ROOT / relative_path).is_file(), relative_path
    for tree in ('game', 'd3xp'):
        assert not (ROOT / 'src' / tree / 'framework').exists()
    meson=read('meson.build')
    require(meson,"src_include_dir = include_directories('src')",'shared canonical engine interface')
    require(meson,'game_idlib_include_dirs = [root_include_dir, src_include_dir]','game interface includes')
    # one game module, so no second multiplayer-flavoured interface include set
    reject(meson,'game_idlib_mp_include_dirs','retired MP interface includes')


def validate_companion_boundary() -> None:
    meson=read('meson.build')
    for tree in ('game', 'd3xp'):
        assert (ROOT / 'src' / tree / 'Game_local.h').is_file()
    require(meson,'game_libs_repo_root = meson.project_source_root()','in-tree source ownership')
    reject(meson,'stage_gamelibs.py','direct compiler inputs')
    require(meson,"output: 'opend3_game_sources.json'",'canonical source inventory')
    inventory=read('tools/build/game_source_inventory.py')
    for field in ('projectGitCommit','gameLibsGitCommit','projectGitDirty','gameLibsGitDirty','sourceDigest'):
        require(inventory,field,'single-checkout provenance')


def validate_companion_macos_contract() -> None:
    meson=read('meson.build')
    modules=read('content/baseod3/meson.build')
    for token in ("binary_arch = 'arm64'", "binary_arch = 'x64'",
                  "game_binary_name = 'game_' + binary_arch"):
        require(meson,token,'in-tree macOS module architecture')
    for token in ("name_suffix: 'dylib'",
                  "'-Wl,-install_name,@loader_path/' + game_binary_name + '.dylib'"):
        require(modules,token,'in-tree macOS module install name')
    validator=read('tools/validation/opend3_validate.py')
    require(validator,'lipo','staged Mach-O architecture validation')
    require(read('tools/build/package_nightly.py'),'macos_otool_install_name','packaged Mach-O install name validation')
    require(read('tools/build/package_nightly.py'),'macos_otool_dependencies','packaged Mach-O dependency validation')


def validate_game_module_symbol_discipline() -> None:
    """Issue #90: darwin was the only host that let a game module export its
    whole symbol table, and the split SP/MP modules once shared one
    single-player-flavoured idlib archive even though GAME_MPAPI changed which
    Game_local.h every idlib translation unit compiled against. One game module
    now links the one game idlib archive, so no second flavour may return."""

    engine_meson = read("meson.build")
    module_meson = read("content/baseod3/meson.build")
    engine_exports = read("tools/build/darwin_game_module.exp")

    allowed_exports = {"_GetGameAPI", "_openD3_Mem_GetModuleStats"}
    actual_exports = set()
    for line in engine_exports.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            actual_exports.add(stripped)
    if actual_exports != allowed_exports:
        raise AssertionError(f"darwin game module must export only its API and per-module memory counters: {actual_exports}")
    require(read("src/framework/Common.cpp"), "Sys_DLL_GetProcAddress( gameDLL, MEM_MODULE_STATS_ENTRY_POINT )", "game memory counter lookup is scoped to its module handle")

    for token in (
        "game_idlib_library = static_library(",
        "'opend3_game_idlib',",
        "darwin_game_module_export_list = files('tools/build/darwin_game_module.exp')",
        "'-Wl,-exported_symbols_list,' + darwin_game_module_export_list[0].full_path()",
    ):
        require(engine_meson, token, "engine game idlib and darwin export list")
    for token in ("game_idlib_library_mp", "'opend3_game_idlib_mp',", "game_idlib_mp_include_dirs"):
        reject(engine_meson, token, "retired multiplayer-flavoured game idlib")

    reject(module_meson, "game_idlib_library_mp", "retired multiplayer-flavoured game idlib")
    # openD3 has two game modules, game and game-d3xp; each links its own game
    # idlib archive, built with its tree's defines.
    if module_meson.count("link_with: game_idlib_library,") != 3:
        raise AssertionError("every game module target (Windows, darwin, other) must link the game idlib archive")
    if module_meson.count("link_with: game_idlib_library_d3xp,") != 3:
        raise AssertionError("every game-d3xp module target (Windows, darwin, other) must link the d3xp game idlib archive")
    if module_meson.count("gnu_symbol_visibility: 'hidden',") != 4:
        raise AssertionError("darwin and linux game modules must both hide non-exported symbols")

    # The engine and the game module share compiler flags and support code.
    reject(engine_meson,"common_defines += ['_DEBUG']",'Clang game/engine layout parity')
    require(engine_meson,'game_common_cpp_args = shared_cpp_args +','shared game/engine flags')

    lib_header = read("src/idlib/Lib.h")
    require(
        lib_header,
        "#if defined( _DEBUG ) || defined( OPEND3_ENABLE_IDLIB_ASSERTS )",
        "idlib assert gate reachable on Clang",
    )
    require(read("meson_options.txt"), "'idlib_asserts',", "idlib assert build option")


def validate_build_string_contract() -> None:
    sys_public = read("src/sys/sys_public.h")
    reject(sys_public, "MacOSX-universal", "macOS build string contract")
    for token in (
        '"macos-ppc"',
        '"macos-x86"',
        '"macos-x64"',
        '"macos-arm64"',
        '"macos-unknown"',
    ):
        require(sys_public, token, "macOS architecture-specific build string contract")


def validate_wiring() -> None:
    validator = read("tools/validation/opend3_validate.py")
    require(validator, "macos_gamelibs_alignment.py", "local openD3 validation wiring")


def main() -> None:
    validate_engine_interface_header_parity()
    validate_companion_boundary()
    validate_companion_macos_contract()
    validate_game_module_symbol_discipline()
    validate_build_string_contract()
    validate_wiring()
    print("macos_gamelibs_alignment: ok")


if __name__ == "__main__":
    main()
