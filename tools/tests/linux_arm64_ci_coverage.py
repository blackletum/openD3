#!/usr/bin/env python3
"""Linux build hardening and renderer start-up checks from upstream's Linux ARM64 CI test.

Upstream's test also pinned its GitHub workflows, its Linux ARM64 release-claim
and evidence documents, its release-completion note, its renderer validation
matrix cases and its game's assetless AAS start-up. openD3 has none of the
workflows or documents (roadmap QA-01, PLAT-02) and Doom 3's game has no
assetless start-up, so only the engine and build checks are kept here.
"""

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


def validate_linux_hardening_contract() -> None:
    meson = read("meson.build")
    validator = read("tools/validation/opend3_validate.py")

    require(meson, "linux_compile_hardening_args", "Linux compile hardening")
    require(meson, "-fstack-protector-strong", "Linux compile hardening")
    require(meson, "-D_FORTIFY_SOURCE=2", "Linux compile hardening")
    require(meson, "linux_link_hardening_args", "Linux link hardening")
    require(meson, "-Wl,-z,relro", "Linux link hardening")
    require(meson, "-Wl,-z,now", "Linux link hardening")
    require(meson, "-Wl,-z,noexecstack", "Linux link hardening")
    require(meson, "linux_executable_pie", "Linux executable PIE")
    require(meson, "pie: linux_executable_pie", "Linux executable PIE")
    require(meson, "'Linux executable PIE': linux_executable_pie", "Meson hardening summary")

    require(validator, "validate_linux_binary_hardening", "Linux staged hardening validation")
    require(validator, "readelf", "Linux staged hardening validation")
    require(validator, "GNU_RELRO", "Linux staged hardening validation")
    require(validator, "GNU_STACK", "Linux staged hardening validation")
    require(validator, "BIND_NOW", "Linux staged hardening validation")
    require(validator, "Linux binary is not PIE/ET_DYN", "Linux staged hardening validation")
    require(validator, '"arm64": ("ELF64", "AArch64")', "Linux staged ARM64 ELF validation")
    require(validator, '["--wide", "--dyn-syms"]', "Linux dynamic module export validation")
    require(validator, 'fields[4] in {"GLOBAL", "WEAK", "UNIQUE"}', "Linux public symbol binding validation")
    require(validator, 'fields[5] in {"DEFAULT", "PROTECTED"}', "Linux public symbol visibility validation")
    require(validator, 'expected_game_exports = {"GetGameAPI", "openD3_Mem_GetModuleStats"}', "Linux exact game module export set")
    require(validator, "len(public_symbols) == len(expected_game_exports)", "no extra public Linux module export")
    require(validator, 'symbol[:3] == ("FUNC", "GLOBAL", "DEFAULT")', "Linux game module export binding validation")
    require(validator, "Linux game module must expose exactly the GLOBAL/DEFAULT/FUNC GetGameAPI", "Linux game module export validation")


def validate_renderer_selftest_object_lifetime() -> None:
    planner = read("src/renderer/ModernShadowPlanner.cpp")
    executor = read("src/renderer/ModernGLExecutor.cpp")

    for source, context in (
        (planner, "modern shadow planner self-tests"),
        (executor, "modern GL executor self-tests"),
    ):
        reject(source, "memset( lightDefs, 0, sizeof( lightDefs ) );", context)
    reject(planner, "memset( &lightDef, 0, sizeof( lightDef ) );", "projected shadow diagnostic self-test")


def validate_assetless_renderer_bootstrap() -> None:
    source = read("src/renderer/RenderSystem_init.cpp")

    require(source, 'FindMaterial( "_default", false )', "renderer default material stock lookup")
    require(source, "using generated internal fallback", "renderer default material assetless fallback")
    require(source, 'FindMaterial( "_default" )', "renderer default material generated fallback lookup")
    require(source, "_default material fallback not available", "renderer default material fallback fatal guard")


def main() -> None:
    validate_linux_hardening_contract()
    validate_renderer_selftest_object_lifetime()
    validate_assetless_renderer_bootstrap()
    print("linux_arm64_ci_coverage: ok")


if __name__ == "__main__":
    main()
