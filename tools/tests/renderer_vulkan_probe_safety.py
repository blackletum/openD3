#!/usr/bin/env python3
"""rendererVkProbe must not reload the Vulkan module while it is the active renderer.

The console command loads renderer-vk, calls its GetRenderAPI, runs the
bring-up probe, then calls the module's Shutdown and unloads it. While Vulkan is
the active renderer that load returns the live module instance -- LoadLibrary
and dlopen only raise its reference count -- so the sequence would re-run
idLib::Init under the running renderer, then free its SIMD processor and clear
its dict string pools while the renderer still uses both, and let the probe's
throwaway instance and device repoint volk's function pointers away from the
live device. The loader has to refuse before it loads anything.

openD3 keeps only the engine-source contracts here. Upstream's file also
checked the gates of its runtime harnesses (renderer_validation_matrix.py's
Vulkan startup and recovery drills, the stock-map HDR gameplay and highlight
captures) and their GitHub workflow registration; those harnesses need Prey
or Quake 4 data and openD3 has no GitHub workflows, so those checks are gone.
"""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def require(haystack: str, needle: str, context: str) -> None:
    if needle not in haystack:
        raise AssertionError(f"Missing {needle!r} in {context}")


def braced_block(source: str, marker: str) -> str:
    """The marker through the end of the first brace-balanced block after it."""
    start = source.find(marker)
    if start == -1:
        raise AssertionError(f"Missing {marker!r}")

    depth = 0
    for index in range(source.index("{", start), len(source)):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]

    raise AssertionError(f"Could not find the end of the block after {marker!r}")


def validate_probe_refuses_active_vulkan() -> None:
    loader = read("src/renderer/RendererModule.cpp")
    context = "R_RendererModule_RunVulkanProbe"
    probe = braced_block(loader, "bool R_RendererModule_RunVulkanProbe( bool verbose ) {")

    guard = braced_block(
        probe,
        "if ( rm_state.interfacesPublished && rm_state.status.activeApi == RENDER_MODULE_API_VULKAN ) {",
    )
    require(guard, "rendererVkProbe: the Vulkan renderer is active", f"{context} active-Vulkan refusal")
    require(guard, "return false;", f"{context} active-Vulkan refusal")

    # The load itself hands back the live instance, and GetRenderAPI and
    # Shutdown then run against it, so every one of them has to sit behind
    # the refusal.
    guard_end = probe.index(guard) + len(guard)
    for token in (
        "Sys_DLL_Load( modulePath )",
        "GetRenderAPI( &moduleImport )",
        "moduleExport->Shutdown();",
        "RM_UnloadModuleBinary( handle, completions );",
    ):
        position = probe.find(token)
        if position == -1:
            raise AssertionError(f"Missing {token!r} in {context}")
        if position < guard_end:
            raise AssertionError(f"{token!r} runs before the active-Vulkan refusal in {context}")


def validate_probe_admission_wiring() -> None:
    source = read("src/renderer/Vulkan/VulkanBringup.cpp")
    probe = braced_block(source, "static bool VK_Bringup_RunProbeInternal(")
    selection = probe.index("result = VK_SelectProbeDevice(")
    creation = probe.index("result = vkCreateDevice(")
    failure = braced_block(probe[selection:creation], "if ( result != VK_SUCCESS )")
    require(failure, "break;", "failed probe must stop before logical device creation")
    require(probe, "probeApi.getMemoryProperties = vkGetPhysicalDeviceMemoryProperties;", "probe dispatch wiring")
    require(probe, "if ( selected.hasPortabilitySubset )", "probe uses its complete extension inventory")
    require(probe, "const int overrideIndex = VK_CVarGetInteger( \"r_vkDevice\" );", "explicit probe selection")
    for obsolete in ("physicalDevices[ 16 ]", "deviceInfos[ 16 ]", "using automatic selection", "VK_Bringup_DeviceExtensionSupported"):
        if obsolete in source:
            raise AssertionError(f"Obsolete probe enumeration/override path remains: {obsolete}")
    portability = braced_block(source, "static void VK_Bringup_ReportPortability(")
    guard13 = braced_block(portability, "if ( info.props.apiVersion >= VK_API_VERSION_1_3 )")
    guard12 = braced_block(portability, "if ( info.props.apiVersion >= VK_API_VERSION_1_2 )")
    require(guard13, "vkGetPhysicalDeviceFormatProperties2(", "version-aware format diagnostics")
    require(guard12, "vkGetPhysicalDeviceProperties2(", "version-aware resolve diagnostics")
    selector = read("src/renderer/Vulkan/VulkanDeviceSelection.cpp")
    for marker in ("VkResult CheckCandidate(", "VkResult QueryProbeDevice("):
        require(braced_block(selector, marker), "CheckDeviceLimits(", "shared renderer/probe capability floor")


def main() -> None:
    validate_probe_admission_wiring()
    validate_probe_refuses_active_vulkan()
    print("renderer_vulkan_probe_safety: ok")


if __name__ == "__main__":
    main()
