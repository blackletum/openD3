#!/usr/bin/env python3
"""Static checks for the macOS OpenAL provider switch, the pinned OpenAL Soft builder and OpenAL allocation-failure handling."""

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


def validate_meson_provider_switch() -> None:
    options = read("meson_options.txt")
    meson = read("meson.build")
    for token in (
        "'macos_openal_provider'",
        "choices: ['apple_framework', 'system']",
        "value: 'apple_framework'",
        "Release workflows use system with the pinned, bundled OpenAL Soft runtime",
        "OpenAL Soft-style AL/... headers",
    ):
        require(options, token, "macOS OpenAL provider Meson option")

    for token in (
        "dependency('appleframeworks', modules: ['OpenAL'], required: true)",
        "dependency('openal', required: true, method: 'pkg-config')",
        "if macos_openal_provider == 'system'",
        "-DUSE_OPENAL_SOFT_INCLUDES=1",
        "@loader_path/Frameworks:@loader_path/../Frameworks:@loader_path/openD3.app/Contents/Frameworks",
        "install_rpath: macos_openal_install_rpath",
        "'macOS OpenAL provider': macos_openal_provider",
    ):
        require(meson, token, "macOS OpenAL provider Meson wiring")


def validate_pinned_builder_and_licensing() -> None:
    script = read("tools/build/prepare_macos_openal_soft.sh")
    source_notice = read("src/external/openal-soft/SOURCE.md")
    copying = read("src/external/openal-soft/COPYING")
    for token in (
        'OPENAL_SOFT_VERSION="1.25.2"',
        'OPENAL_SOFT_ARCHIVE_SHA256="fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894"',
        '[[ ! "${OPENAL_SOFT_ARCHIVE_SHA256}" =~ ^[0-9a-f]{64}$ ]]',
        "https://github.com/kcat/openal-soft/archive/refs/tags/",
        "-DCMAKE_OSX_DEPLOYMENT_TARGET=",
        "-DLIBTYPE=SHARED",
        "-DALSOFT_BACKEND_COREAUDIO=ON",
        "-DALSOFT_REQUIRE_COREAUDIO=ON",
        "-DALSOFT_OSX_FRAMEWORK=OFF",
        'OPENAL_SOFT_INSTALL_NAME="@rpath/${OPENAL_SOFT_DYLIB_NAME}"',
        'prefix=${pcfiledir}/../..',
        'exec_prefix=${prefix}',
        'libdir=${exec_prefix}/lib',
        'includedir=${prefix}/include',
        'chmod 0755 "${installed_runtime}"',
        '"${stage_install_dir}/Frameworks"',
        '"${stage_install_dir}/licenses/openal-soft"',
        "openal-soft-${OPENAL_SOFT_VERSION}.tar.gz",
        "src/external/openal-soft/COPYING",
        "src/external/openal-soft/SOURCE.md",
        '"${source_root}/LICENSE-pffft"',
        '"${source_root}/fmt-11.2.0/LICENSE"',
        '"${source_root}/gsl/LICENSE"',
    ):
        require(script, token, "pinned macOS OpenAL Soft builder")
    for token in (
        "[OpenAL Soft](https://openal-soft.org/)",
        "version 1.25.2",
        "openal-soft-1.25.2.tar.gz",
        "fb27e5839aa11f0e5b9d33756965291fad5d6909ab928ea1f796f4a1a6877894",
        "prepare_macos_openal_soft.sh",
        "LICENSE-pffft",
        "LICENSE-fmt",
        "LICENSE-gsl",
    ):
        require(source_notice, token, "OpenAL Soft source notice")
    require(copying, "GNU LIBRARY GENERAL PUBLIC LICENSE", "OpenAL Soft license")


def validate_nonfatal_allocation_policy() -> None:
    sample_header = read("src/sound/OpenAL/AL_SoundSample.h")
    sample_source = read("src/sound/OpenAL/AL_SoundSample.cpp")
    voice_source = read("src/sound/OpenAL/AL_SoundVoice.cpp")
    require(sample_header, "openalBufferUploadFailed", "OpenAL sample state")
    for token in (
        "openD3_openALBufferAllocationWarningIssued",
        "continuing with streaming fallback where resources permit",
        "Further allocation failures are suppressed",
        "openalBufferUploadFailed = true",
        "CreateOpenALBuffer();",
    ):
        require(sample_source, token, "non-fatal OpenAL sample upload")
    reject(
        sample_source,
        'common->Error( "idSoundSample_OpenAL::CreateOpenALBuffer: error generating OpenAL hardware buffer"',
        "OpenAL allocation failure policy",
    )
    reject(
        sample_source,
        'common->Error( "idSoundSample_OpenAL::MakeDefault: error generating OpenAL hardware buffer"',
        "default-sample allocation failure policy",
    )
    require(voice_source, "EnsureStreamingBuffers()", "OpenAL voice streaming fallback")


def main() -> None:
    validate_meson_provider_switch()
    validate_pinned_builder_and_licensing()
    validate_nonfatal_allocation_policy()
    print("macos_openal_provider_policy: ok")


if __name__ == "__main__":
    main()
