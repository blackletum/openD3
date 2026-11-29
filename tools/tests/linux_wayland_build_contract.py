#!/usr/bin/env python3
"""Static regression checks for native Wayland and Linux ELF build contracts."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def require(source: str, token: str, context: str) -> None:
    if token not in source:
        raise AssertionError(f"Missing {token!r} in {context}")


def reject(source: str, token: str, context: str) -> None:
    if token in source:
        raise AssertionError(f"Unexpected {token!r} in {context}")


def require_order(source: str, first: str, second: str, context: str) -> None:
    first_index = source.find(first)
    second_index = source.find(second)
    if first_index == -1 or second_index == -1:
        raise AssertionError(f"Missing ordered tokens {first!r} and/or {second!r} in {context}")
    if first_index >= second_index:
        raise AssertionError(f"Expected {first!r} before {second!r} in {context}")


def validate_build_machine_tools() -> None:
    meson = read("meson.build")
    sdl_meson = read("subprojects/packagefiles/sdl3/meson.build")

    require(meson, "meson_version: '>=1.6.0'", "root Meson feature floor")
    require(meson, "py = find_program('python', 'python3', native: true", "Windows build-machine Python")
    require(meson, "py = find_program('python3', 'python', native: true", "Unix build-machine Python")
    reject(meson, "find_installation('python3'", "target-machine Python lookup")
    require(sdl_meson, "find_program('wayland-scanner', native: true)", "build-machine Wayland scanner")


def validate_cross_platform_sdl_config_defaults() -> None:
    source = read("subprojects/packagefiles/sdl3/meson.build")
    wrap = read("subprojects/sdl3.wrap")
    first_host_branch = source.find("if host_machine.system() == 'darwin'")
    if first_host_branch == -1:
        raise AssertionError("SDL Meson overlay is missing its first host-system branch")
    unconditional_config = source[:first_host_branch]

    require(wrap, "patch_directory = sdl3", "SDL Meson packagefile overlay")
    for variable in (
        "SDL_LIBDECOR_VERSION_MAJOR",
        "SDL_LIBDECOR_VERSION_MINOR",
        "SDL_LIBDECOR_VERSION_PATCH",
    ):
        require(
            unconditional_config,
            f"cdata.set('{variable}', 0)",
            "cross-platform SDL config defaults",
        )


def validate_wayland_dynamic_loading() -> None:
    source = read("subprojects/packagefiles/sdl3/meson.build")

    for token in (
        "pipewire_dep = dependency('libpipewire-0.3')",
        "sdl_deps += pipewire_dep.partial_dependency(",
        "cdata.set_quoted('SDL_AUDIO_DRIVER_PIPEWIRE_DYNAMIC', 'libpipewire-0.3.so.0')",
        "dependency('wayland-client', version: '>=1.18')",
        "dependency('xkbcommon', version: '>=0.5.0')",
        "dependency('egl')",
        "partial_dependency(",
        "cdata.set('HAVE_LIBDECOR_H', 1)",
        "libdecor_dep.version().split('.')",
        "cdata.set_quoted('SDL_VIDEO_DRIVER_WAYLAND_DYNAMIC', 'libwayland-client.so.0')",
        "cdata.set_quoted('SDL_VIDEO_DRIVER_WAYLAND_DYNAMIC_EGL', 'libwayland-egl.so.1')",
        "cdata.set_quoted('SDL_VIDEO_DRIVER_WAYLAND_DYNAMIC_CURSOR', 'libwayland-cursor.so.0')",
        "cdata.set_quoted('SDL_VIDEO_DRIVER_WAYLAND_DYNAMIC_XKBCOMMON', 'libxkbcommon.so.0')",
        "cdata.set_quoted('SDL_VIDEO_DRIVER_WAYLAND_DYNAMIC_LIBDECOR', 'libdecor-0.so.0')",
    ):
        require(source, token, "SDL native Wayland/libdecor configuration")

    reject(source, "SDL_LIBDECOR_VERSION_MAJOR', 99", "fake libdecor version")
    reject(source, "sdl_deps += dependency('libpipewire-0.3')", "hard-linked PipeWire client")
    reject(source, "sdl_deps += dependency('wayland-client')", "hard-linked Wayland client")


def validate_linux_ime_support() -> None:
    source = read("subprojects/packagefiles/sdl3/meson.build")
    backend = read("src/sys/sdl3/sdl3_backend.cpp")
    syscon = read("src/sys/posix/posix_syscon.cpp")
    edit_window = read("src/ui/EditWindow.cpp")
    legacy_gui = read("src/ui/UserInterface.cpp")
    for token in (
        "cdata.set('HAVE_FCITX', 1)",
        "cdata.set('SDL_USE_IME', 1)",
        "dependency('ibus-1.0', required: false)",
        "cdata.set('HAVE_IBUS_IBUS_H', 1)",
    ):
        require(source, token, "SDL Linux IBus/Fcitx support")

    for token in (
        'SDL_HINT_IME_IMPLEMENTED_UI, "none"',
        "consoleAcceptsText || guiAcceptsText",
        "SDL_StartTextInput(s_sdlWindow)",
        "SDL_ClearComposition(s_sdlWindow)",
        "SDL_StopTextInput(s_sdlWindow)",
        "SDL_SetTextInputArea(s_sdlWindow",
        "SDL_EVENT_TEXT_EDITING_CANDIDATES",
        "SDL_StepUTF8(&text, &remaining)",
        "codepoint == SDL_INVALID_UNICODE_CODEPOINT || codepoint > 0xff",
        "idStr::CharIsPrintable(static_cast<byte>(codepoint))",
    ):
        require(backend, token, "SDL native IME lifecycle")

    require(backend, "activeGui->GetTextInputState(area, cursorOffset)", "active GUI text-input interface")
    require(legacy_gui, "dynamic_cast<idEditWindow *>( desktop->GetFocusedChild() )", "legacy focused GUI edit-field IME gate")
    require(edit_window, "idEditWindow::GetTextInputState", "GUI edit-field IME geometry")
    require(edit_window, "cursorPixels - paintOffset", "GUI edit-field caret placement")

    for token in (
        "Posix_ConsoleAppendUTF8",
        "SDL_StepUTF8( &text, &remaining )",
        "codepoint == SDL_INVALID_UNICODE_CODEPOINT || codepoint > 0xff",
        "idStr::CharIsPrintable( static_cast<byte>( codepoint ) )",
        "Posix_ConsoleAppendUTF8( clipboardText, true )",
        "Posix_ConsoleAppendUTF8( text, false )",
    ):
        require(syscon, token, "SDL POSIX system-console UTF-8 input")


def validate_openal_device_event_threading() -> None:
    source = read("src/sound/OpenAL/AL_SoundHardware.cpp")
    precompiled = read("src/idlib/precompiled.h")

    require(precompiled, "#include <atomic>", "precompiled standard-library atomics")
    for token in (
        "static std::atomic<int> openD3_PendingOpenALDeviceEvents( 0 );",
        "openD3_PendingOpenALDeviceEvents.fetch_or( flag, std::memory_order_relaxed )",
        "openD3_PendingOpenALDeviceEvents.exchange( 0, std::memory_order_relaxed )",
    ):
        require(source, token, "OpenAL asynchronous device-event handoff")
    reject(source, "static volatile int openD3_PendingOpenALDeviceEvents", "OpenAL racy device-event handoff")


def validate_wayland_only_mode() -> None:
    options = read("meson_options.txt")
    meson = read("meson.build")
    sdl_options = read("subprojects/packagefiles/sdl3/meson_options.txt")
    sdl_video = read("subprojects/packagefiles/sdl3/src/video/meson.build")
    glew = read("subprojects/glew/src/glew.c")
    shell_wrapper = read("tools/build/meson_setup.sh")
    powershell_wrapper = read("tools/build/meson_setup.ps1")

    require(options, "'linux_x11'", "root native Wayland-only option")
    require(meson, "linux_x11_option.disabled()", "root X11 dependency gating")
    require(meson, "cc.find_library('OpenGL', required: true)", "Wayland EGL OpenGL dispatch library")
    require(meson, "sdl3_default_options += ['x11=disabled']", "SDL X11 option propagation")
    require(meson, "not linux_x11_option.auto()", "explicit Linux SDL feature ownership")
    require(meson, "sdl3_subproject = subproject('sdl3'", "explicit Linux bundled SDL selection")
    require(sdl_options, "'x11'", "SDL X11 feature option")
    require(sdl_video, "if not x11_option.disabled()", "SDL X11 source gating")
    require(shell_wrapper, "platform_backend linux_x11 macos_graphics_bridge", "shell builddir migration preserves Linux X11 mode")
    require(powershell_wrapper, '"linux_x11"', "PowerShell builddir migration preserves Linux X11 mode")
    # Upstream also checked BUILDING.md's Linux SDL recovery guidance and its
    # v0.8.1 release note; openD3 documents no Linux build yet (PLAT-01).
    if glew.count("!defined(OPEND3_GLEW_SDL3_LOADER)") < 2:
        raise AssertionError("GLEW SDL loader must exclude both GLX header and implementation branches")


def validate_elf_contract() -> None:
    meson = read("meson.build")
    module_meson = read("content/baseod3/meson.build")
    export_map = read("tools/build/linux_game_module.map")
    validator = read("tools/validation/opend3_validate.py")
    require(meson, "'-Wl,-z,defs'", "Linux game-module defined-import policy")
    require(meson, "'-Wl,--version-script=' + linux_game_module_export_map[0].full_path()", "Linux game-module export map")
    require(module_meson, "link_depends: game_module_link_depends", "Linux game-module export-map relink dependency")
    require(export_map, "GetGameAPI;", "Linux game-module public API")
    require(export_map, "openD3_Mem_GetModuleStats;", "Linux game-module memory counter export")
    require(export_map, "local:", "Linux game-module local symbol policy")
    require(export_map, "*;", "Linux game-module default-local symbol policy")
    for token in (
        '"arm64": ("ELF64", "AArch64")',
        '"x64": ("ELF64", "Advanced Micro Devices X86-64")',
        "Linux ELF architecture does not match its staged name",
        '["--wide", "--dyn-syms"]',
        'fields[4] in {"GLOBAL", "WEAK", "UNIQUE"}',
        'fields[5] in {"DEFAULT", "PROTECTED"}',
        'expected_game_exports = {"GetGameAPI", "openD3_Mem_GetModuleStats"}',
        "len(public_symbols) == len(expected_game_exports)",
        'symbol[:3] == ("FUNC", "GLOBAL", "DEFAULT")',
        'readelf_env["LC_ALL"] = "C"',
        "Linux game module must expose exactly the GLOBAL/DEFAULT/FUNC GetGameAPI",
        "linux_binary_specs",
    ):
        require(validator, token, "Linux staged ELF validation")


def validate_alignment_contract() -> None:
    sys_public = read("src/sys/sys_public.h")
    require(sys_public, "__attribute__((aligned(16))) x", "Linux ALIGN16 declaration")


def validate_multiple_instance_benchmark() -> None:
    # Upstream also pinned how renderer_gameplay_benchmark.py, an inherited
    # runtime script still unadapted for openD3, sets the cvar; the engine side stays.
    common = read("src/framework/Common.cpp")
    posix = read("src/sys/posix/posix_main.cpp")

    require(posix, 'idCVar sys_allowMultipleInstances( "sys_allowMultipleInstances", "0"', "POSIX multi-instance cvar")
    require(posix, "if ( sys_allowMultipleInstances.GetBool() || posix_instanceLockFd != -1 )", "POSIX instance-lock bypass")
    require_order(common, "StartupVariable( NULL, false );", "Sys_AlreadyRunning()", "command-line cvars before instance lock")


def main() -> None:
    validate_build_machine_tools()
    validate_cross_platform_sdl_config_defaults()
    validate_wayland_dynamic_loading()
    validate_linux_ime_support()
    validate_openal_device_event_threading()
    validate_wayland_only_mode()
    # Upstream also checked its native-Wayland ARM64 CI matrix; openQ4's GitHub
    # workflows are not in openD3 (roadmap QA-01).
    validate_elf_contract()
    validate_alignment_contract()
    validate_multiple_instance_benchmark()
    print("linux_wayland_build_contract: ok")


if __name__ == "__main__":
    main()
