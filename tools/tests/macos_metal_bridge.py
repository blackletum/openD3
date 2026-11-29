#!/usr/bin/env python3
"""Regression checks for the macOS Metal bridge: its Meson options, the SDL3 backend hints and support windows, and the shell entry points."""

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


def require_before(haystack: str, first: str, second: str, context: str) -> None:
    first_index = haystack.find(first)
    second_index = haystack.find(second)
    if first_index == -1 or second_index == -1 or first_index >= second_index:
        raise AssertionError(f"Expected {first!r} before {second!r} in {context}")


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


def validate_meson_contract() -> None:
    options = read("meson_options.txt")
    meson = read("meson.build")
    baseod3_meson = read("content/baseod3/meson.build")
    setup_sh = read("tools/build/meson_setup.sh")
    setup_ps1 = read("tools/build/meson_setup.ps1")

    require(options, "'macos_graphics_bridge'", "Meson options")
    require(options, "choices: ['opengl', 'metal']", "Meson options")
    require(options, "Metal-ready SDL3/Cocoa integration surface", "Meson option description")
    require(options, "'macos_openal_provider'", "Meson options")
    require(options, "choices: ['apple_framework', 'system']", "Meson options")
    require(options, "OpenAL Soft-style AL/... headers", "Meson option description")

    require(meson, "macos_graphics_bridge = get_option('macos_graphics_bridge')", "Meson bridge option")
    require(meson, "macos_openal_provider = get_option('macos_openal_provider')", "Meson OpenAL provider option")
    require(meson, "macos_graphics_bridge != 'opengl'", "non-macOS bridge guard")
    require(meson, "macos_openal_provider != 'apple_framework'", "non-macOS OpenAL provider guard")
    require(meson, "macos_graphics_bridge == 'metal' and platform_backend_requested != 'sdl3'", "SDL3 bridge guard")
    require(meson, "use_macos_metal_bridge", "Metal bridge build predicate")
    require(meson, "dependency('appleframeworks', modules: ['OpenAL'], required: true)", "macOS Apple OpenAL provider")
    require(meson, "dependency('openal', required: true, method: 'pkg-config')", "macOS system OpenAL provider")
    require(meson, "-DUSE_OPENAL_SOFT_INCLUDES=1", "macOS system OpenAL include mode")
    require(meson, "modules: ['Metal', 'QuartzCore']", "Metal bridge framework dependency")
    require(meson, "macos_framework_modules = ['Cocoa', 'OpenGL', 'ApplicationServices']", "macOS SDL3 framework list")
    require(meson, "if not use_sdl3_backend\n      macos_framework_modules += ['Carbon']", "native macOS Carbon isolation")
    require(meson, "modules: macos_framework_modules", "macOS conditional framework dependency")
    reject(meson, "modules: ['Cocoa', 'OpenGL', 'ApplicationServices', 'Carbon']", "macOS SDL3 Carbon isolation")
    require(meson, "-DOPEND3_MACOS_METAL_BRIDGE=1", "Metal bridge compile define")
    require(meson, "shared_objcpp_args += ['-DOPEND3_MACOS_METAL_BRIDGE=1']", "Metal bridge ObjC++ compile define")
    require(meson, "shared_objc_args += ['-DOPEND3_MACOS_METAL_BRIDGE=1']", "Metal bridge ObjC compile define")
    require(meson, "-fstack-protector-strong", "macOS compile hardening")
    require(meson, "-D_FORTIFY_SOURCE=2", "macOS compile hardening")
    require(meson, "-Wl,-pie", "macOS executable hardening")
    require(meson, "-Wl,-dead_strip", "macOS link hardening")
    require(meson, "'macOS graphics bridge': macos_graphics_bridge", "Meson summary")
    require(meson, "'macOS OpenAL provider': macos_openal_provider", "Meson summary")

    require(baseod3_meson, "elif host_system == 'darwin'", "macOS game module source branch")
    require(baseod3_meson, "shared_library(\n      game_binary_name,", "macOS game module dylib target type")
    require(baseod3_meson, "name_suffix: 'dylib'", "macOS game module dylib suffix")
    require(baseod3_meson, "-Wl,-install_name,@loader_path/", "macOS game module install name")

    sdl3_vendored_meson = read("subprojects/packagefiles/sdl3/meson.build")
    sdl3_audio_meson = read("subprojects/packagefiles/sdl3/src/audio/meson.build")
    require_before(
        sdl3_vendored_meson,
        "elif host_machine.system() == 'darwin'",
        "cdata.set('SDL_VIDEO_RENDER_METAL', 1)",
        "vendored SDL3 Darwin Metal render driver",
    )
    require(sdl3_vendored_meson, "'AudioToolbox'", "vendored SDL3 Darwin AudioQueue framework")
    require_before(
        sdl3_audio_meson,
        "elif host_machine.system() == 'darwin'",
        "cdata.set('SDL_AUDIO_DRIVER_COREAUDIO', 1)",
        "vendored SDL3 Darwin CoreAudio driver",
    )

    require(setup_sh, "macos_graphics_bridge", "Bash Meson wrapper option preservation")
    require(setup_sh, "macos_openal_provider", "Bash Meson wrapper OpenAL provider preservation")
    require(setup_sh, "configure_macos_deployment_target()", "Bash Meson wrapper macOS deployment-target setup")
    require(setup_sh, 'export MACOSX_DEPLOYMENT_TARGET=11.0', "Bash Meson wrapper default macOS deployment target")
    require(setup_sh, 'MACOSX_DEPLOYMENT_TARGET must be a dotted macOS version', "Bash Meson wrapper deployment-target validation")
    require_before(setup_sh, "configure_macos_deployment_target", "resolve_meson_cmd", "Bash Meson wrapper deployment target precedes Meson/subproject execution")
    require(setup_ps1, '"macos_graphics_bridge"', "PowerShell Meson wrapper option preservation")
    require(setup_ps1, '"macos_openal_provider"', "PowerShell Meson wrapper OpenAL provider preservation")


def validate_sdl3_runtime_contract() -> None:
    source = read("src/sys/sdl3/sdl3_backend.cpp")
    # Phase B5b: GLimp_Init lives in the renderer-owned context seam TU and
    # reaches the window layer through renderWindowServices_t
    context_source = read("src/renderer/OpenGL/gl_ContextSDL3.cpp")
    syscon = read("src/sys/posix/posix_syscon.cpp")
    hints = function_body(source, "static void SDL3_SetVideoHintDefaults(void) {")
    summary = function_body(source, "static void SDL3_PrintGraphicsBridgeSummary(void) {")
    prepare = function_body(source, "static bool SDL3_WindowServices_PrepareWindowSystem(void) {")
    init = function_body(context_source, "bool GLimp_Init(glimpParms_t parms) {")
    hint_wrapper = function_body(source, "void Sys_SDL_ApplyVideoHintDefaults(void) {")
    support_renderer = function_body(syscon, "static SDL_Renderer *Posix_CreateSupportRenderer( SDL_Window *window, const char *purpose ) {")
    console_create = function_body(syscon, "static bool Posix_ConsoleCreateWindow( void ) {")
    console_presentation = function_body(syscon, "static void Posix_ConsoleApplyLogicalPresentation( int width, int height ) {")
    console_coordinates = function_body(syscon, "static void Posix_ConsoleWindowToRenderCoordinates( float &x, float &y ) {")
    console_click = function_body(syscon, "static void Posix_ConsoleClickButton( float x, float y ) {")
    splash_create = function_body(syscon, "void Sys_ShowSplash( void ) {")
    splash_drain = function_body(syscon, "static void Posix_SplashDrainEvents( SDL_WindowID windowID ) {")
    splash_ensure = function_body(syscon, "static bool Posix_SplashEnsureVideo( void ) {")
    console_ensure = function_body(syscon, "static bool Posix_ConsoleEnsureVideo( void ) {")

    require(source, "OPEND3_MACOS_METAL_BRIDGE", "SDL3 Metal bridge compile guard")
    require(source, "SDL3_IsMacOSMetalBridge", "SDL3 Metal bridge predicate")
    require(source, "macOS Metal bridge (SDL3/Cocoa host, OpenGL renderer compatibility path)", "SDL3 bridge description")
    require(source, "static void SDL3_SetHintDefaultLogged", "SDL3 Metal bridge logged hint helper")
    require(source, "failed to set %s hint", "SDL3 Metal bridge logged hint failure")

    require(hints, "SDL3_SetHintDefaultLogged(SDL_HINT_VIDEO_DRIVER", "macOS Metal bridge SDL video driver hint")
    require(hints, '"cocoa"', "macOS Metal bridge SDL video driver hint")
    require(hints, "SDL3_SetHintDefaultLogged(SDL_HINT_RENDER_DRIVER", "macOS Metal bridge render hint")
    require(hints, '"metal,gpu,software"', "macOS Metal bridge render-driver fallback list")
    require(hints, "SDL3_SetHintDefaultLogged(SDL_HINT_GPU_DRIVER", "macOS Metal bridge GPU hint")
    require(hints, "SDL3_SetHintDefaultLogged(SDL_HINT_VIDEO_METAL_AUTO_RESIZE_DRAWABLE", "macOS Metal bridge drawable hint")

    require(summary, "no native Metal renderer rewrite is selected", "SDL3 Metal bridge log")
    require(summary, "SDL_VIDEO_METAL_AUTO_RESIZE_DRAWABLE", "SDL3 Metal bridge hint log")
    require(init, "PrepareWindowSystem()", "SDL3 GL initialization window bring-up")
    require(prepare, "SDL3_PrintGraphicsBridgeSummary();", "SDL3 GL initialization bridge summary")

    require(hint_wrapper, "SDL3_SetVideoHintDefaults();", "early-startup SDL video hint wrapper")
    require_before(splash_ensure, "Sys_SDL_ApplyVideoHintDefaults();", "SDL_InitSubSystem( SDL_INIT_VIDEO )", "splash hint defaults before SDL video init")
    require_before(console_ensure, "Sys_SDL_ApplyVideoHintDefaults();", "SDL_InitSubSystem( SDL_INIT_VIDEO )", "console hint defaults before SDL video init")

    require(support_renderer, "OPEND3_MACOS_METAL_BRIDGE", "Metal bridge support-window renderer path")
    require(support_renderer, "SDL_CreateRenderer( window, NULL )", "Metal bridge support-window default renderer")
    require(support_renderer, "SDL_GetRendererName( renderer )", "Metal bridge support-window created-driver probe")
    require(support_renderer, "macOS Metal bridge created '%s' driver", "Metal bridge support-window created-driver log")
    require(support_renderer, "falling back to software", "Metal bridge support-window renderer fallback")
    require(support_renderer, 'SDL_CreateRenderer( window, "software" )', "Metal bridge support-window software fallback")
    require(console_create, 'Posix_CreateSupportRenderer( s_consoleWindow.window, "system console" )', "Metal bridge system console renderer")
    require(console_create, "Posix_ConsoleUpdateLayout();", "Metal bridge system console initial HiDPI layout")
    require(console_presentation, "SDL_SetRenderLogicalPresentation(", "Retina system console logical presentation")
    require(console_presentation, "SDL_LOGICAL_PRESENTATION_STRETCH", "Retina system console full-window presentation")
    require(console_presentation, "s_consoleWindow.logicalWidth = width;", "Retina system console presentation cache")
    require(console_coordinates, "SDL_RenderCoordinatesFromWindow(", "Retina system console pointer conversion")
    require(console_click, "Posix_ConsoleWindowToRenderCoordinates( x, y );", "Retina system console clickable controls")
    require(splash_create, 'Posix_CreateSupportRenderer( s_splashWindow.window, "splash" )', "Metal bridge splash renderer")
    require_before(console_create, "if ( s_consoleWindow.windowID == 0 )", 'Posix_CreateSupportRenderer( s_consoleWindow.window, "system console" )', "Metal bridge system console window-id guard")
    require_before(splash_create, "if ( s_splashWindow.windowID == 0 )", 'Posix_CreateSupportRenderer( s_splashWindow.window, "splash" )', "Metal bridge splash window-id guard")
    require(splash_drain, "if ( !SDL_PushEvent( &event ) ) {", "Metal bridge splash event requeue failure guard")
    require(splash_drain, "failed to requeue non-splash event", "Metal bridge splash event requeue failure guard")
    reject(console_create, 'SDL_CreateRenderer( s_consoleWindow.window, "software" )', "Metal bridge system console hard-coded software renderer")
    reject(splash_create, 'SDL_CreateRenderer( s_splashWindow.window, "software" )', "Metal bridge splash hard-coded software renderer")


def validate_macos_shell_entrypoints() -> None:
    for relative_path in (
        "tools/build/meson_setup.sh",
        "tools/validation/validate_pr.sh",
        "tools/validation/validate_push.sh",
    ):
        source = read(relative_path)
        reject(source, "dirname --", relative_path)
        require(source, 'case "${BASH_SOURCE[0]}" in', relative_path)
        require(source, 'script_dir="$(CDPATH= cd "${script_dir}" && pwd)"', relative_path)

    collector = read("tools/macos/collect_macos_support_info.sh")
    reject(collector, "dirname --", "macOS support collector BSD dirname compatibility")
    require(collector, 'case "$0" in', "macOS support collector script directory resolution")
    require(collector, 'SCRIPT_DIR=$(CDPATH= cd "${script_dir}" && pwd -P)', "macOS support collector script directory resolution")


def main() -> None:
    validate_meson_contract()
    validate_sdl3_runtime_contract()
    validate_macos_shell_entrypoints()
    print("macos_metal_bridge: ok")


if __name__ == "__main__":
    main()
