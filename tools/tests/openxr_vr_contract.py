#!/usr/bin/env python3
"""Source contract for the engine's OpenXR virtual reality.

openD3 keeps upstream's engine-side VR: the OpenXR system, the renderer's stereo
targets and the test runtime. Doom 3's game API has no VR hooks (roadmap
GAME-11), so the game-side checks upstream made (tracked hands, the hand-held
weapon, the body, wrist displays, event haptics, per-eye aim marker and
temporal chain), its VR guide and plan, and its runtime smokes on Quake 4 maps
are not part of this contract. What it pins, without a headset:
- the Khronos loader is pinned, built statically and only into the SDL3 client
  on Windows and Linux, and on Android into the Meta Quest flavor and the
  diagnostic emulator; dedicated servers and the test runtime never install it;
- the renderer ABI grew append-only (render API 41 now) and renderView_t's
  off-axis fields default to a symmetric view;
- on Vulkan the runtime creates the renderer's instance and device
  (XR_KHR_vulkan_enable2), the session binds that device, the renderer copies
  its own targets into the swapchain images and waits for its GPU work before
  the engine destroys a swapchain, and the test runtime speaks it too;
- an OpenGL renderer on EGL (native Wayland) binds through XR_MNDX_egl_enable,
  which the test runtime speaks on Linux;
- on Android (Meta Quest) the loader is upstream's JNI runtime-broker build,
  initialized with the app's Java handles; the GLES module presents through
  XR_KHR_opengl_es_enable with its program and texture caches told of the sRGB
  decode draw, and the test runtime speaks it for the emulator;
- optional runtime services: the refresh rate (XR_FB_display_refresh_rate,
  vr_refreshRate), CPU/GPU levels and thermal reports
  (XR_EXT_performance_settings, vr_performanceLevel) and, on Android, the
  frame thread (XR_KHR_android_thread_settings), all offered by the test
  runtime only on request;
- engines without OpenXR, and dedicated servers, run the null VR system;
- controller input enters through the gamepad key path, never synthesised OS
  input, and every action name the runtime shows is localised;
- a stereo frame shares view-independent work between the eyes and keeps
  eye-dependent work per eye (VR-04), and each eye keeps its own temporal
  history in the renderer (VR-05);
- the shared body solver (VRBody.h) and the renderer's reflected-model
  winding, headset detection (VR-08) and the licence notice.
"""
from __future__ import annotations

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
LANGUAGES = (
    "english", "spanish", "french", "italian", "polish", "russian", "german",
    "brazilian", "czech", "hungarian", "turkish", "ukrainian",
)
ACTION_STRINGS = [f"#str_{n}" for n in range(230100, 230113)]


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8", errors="replace")


def require(text: str, token: str, label: str) -> None:
    if token not in text:
        raise AssertionError(f"{label}: missing {token!r}")


def check_build() -> None:
    wrap = read("subprojects/openxr.wrap")
    require(wrap, "directory = OpenXR-SDK-release-1.1.65", "openxr.wrap pins the SDK release")
    if not re.search(r"source_hash = [0-9a-f]{64}", wrap):
        raise AssertionError("openxr.wrap must pin the tarball hash")
    loader = read("subprojects/packagefiles/openxr/meson.build")
    require(loader, "static_library('openxr_loader'", "the loader builds statically")
    require(loader, "dependency('jsoncpp')", "the loader shares the project's jsoncpp")
    require(loader, "install: false", "the loader is never installed beside the executable")

    options = read("meson_options.txt")
    require(options, "'openxr',\n  type: 'feature',", "meson_options.txt declares the openxr feature")

    meson = read("meson.build")
    require(meson, "openxr_android = host_system == 'android' and (get_option('android_headset') or host_cpu_family == 'x86_64')\n"
                   "build_openxr = build_engine and use_sdl3_backend and not openxr_option.disabled() \\\n"
                   "  and (host_system == 'windows' or host_system == 'linux' or openxr_android)",
            "OpenXR is limited to the SDL3 client on Windows and Linux and Android's Quest flavor and emulator")
    snapshot = meson.index("opend3_dedicated_sources = opend3_engine_sources")
    client_sources = meson.index("opend3_engine_sources += files('src/sys/openxr/OpenXRSystem.cpp', "
                                 "'src/sys/openxr/OpenXRRuntimeProbe.cpp')")
    if client_sources < snapshot:
        raise AssertionError("OpenXR sources must join the client after the dedicated-server snapshot")
    require(meson, "client_engine_cpp_args += ['-DOPEND3_OPENXR=1']", "only the client defines OPEND3_OPENXR")
    require(meson, "client_deps += openxr_loader_dep", "only the client links the loader")
    runtime = meson[meson.index("shared_module(\n    'opend3-xr-test-runtime'"):]
    require(runtime[:600], "install: false", "the OpenXR test runtime is a test fixture")
    require(meson, "test('opend3-vr-math-core', opend3_vr_math_core_test", "the VR math core has a native test")
    if "src/sys/openxr" in read("tools/build/meson_sources.py"):
        raise AssertionError("src/sys/openxr must stay outside the engine source globs")


def check_abi() -> None:
    api = read("src/renderer/RenderModuleAPI.h")
    require(api, "#define RENDER_API_VERSION			41", "renderer module ABI v41")
    require(api, "void			( *RendererDeviceEvent )( int event );	// renderDeviceEvent_t",
            "the device lifetime service retains its signature")
    services = api[api.index("typedef struct renderModuleServices_s {"):api.index("} renderModuleServices_t;")]
    slots = re.findall(r"\(\s*\*(\w+)\s*\)", services)
    # the device lifetime service precedes the frame timing services, and the
    # Vulkan VR services close the table in the order they were appended
    if slots.index("RendererDeviceEvent") > slots.index("TakeFrameInputClocks"):
        raise AssertionError("frame timing services must append after the device lifetime service")
    if slots[-3:] != ["CreateVulkanInstanceForVR", "GetVulkanPhysicalDeviceForVR", "CreateVulkanDeviceForVR"]:
        raise AssertionError(f"the Vulkan VR services must close renderModuleServices_t in order, found {slots[-3:]}")

    render_system = read("src/renderer/RenderSystem.h")
    anchor = "virtual void ResetRetainedFontCache() = 0;"
    tail = render_system[render_system.index(anchor) + len(anchor):]
    slots = re.findall(r"virtual \w+\s+(\w+)\(", tail)
    # the VR slots follow the retained font slots in their original order;
    # later ABI versions only append after them
    if slots[:4] != ["GetVRGraphicsBinding", "SetVRFrame", "SetVRRenderTarget", "GetVRFrameResult"] \
            or slots[4:] != ["PresentScaledScene", "BeginGuiRoot", "BeginSavePreview", "PollSavePreview", "CancelSavePreview",
                             "ReloadGeneratedCacheImages", "UploadImageRegion",
                             "RequestVideoFrame", "PollVideoFrame", "ReleaseVideoFrame", "EndVideoCapture",
                             "SetViewDepthOfField"]:
        raise AssertionError(f"the VR slots must retain their order before scaled presentation, GUI roots, checkpoint previews, the pure image-cache reload, region uploads, video capture and the depth-of-field request, found {slots}")

    # game modules call through idVRSystem too: its slots only ever grow at the end
    vr_system = read("src/framework/VRSystem.h")
    interface = vr_system[vr_system.index("class idVRSystem {"):vr_system.index("extern idVRSystem *")]
    vr_slots = re.findall(r"virtual \w+\s+(\w+)\(", interface)
    if vr_slots != ["Init", "Shutdown", "RendererStarted", "RendererStopping", "BeginFrame", "EndFrame",
                    "IsPacing", "IsActive", "GetFrameState", "GetUsercmdInput", "DrawMenuPointer", "Vibrate", "ShiftTrackingOrigin", "TurnBody"]:
        raise AssertionError(f"idVRSystem's slots changed order: {vr_slots}")
    # game modules read the frame state by layout: new members go at the end
    frame = vr_system[vr_system.index("typedef struct vrFrameState_s {"):vr_system.index("} vrFrameState_t;")]
    members = re.findall(r"^\t(?:bool|int|float|idVec3|vrPose_t|vrEyeView_t)\s+(\w+)(?:\[\w+\])?;", frame, re.M)
    if members[:1] != ["frameNumber"] or members[-7:] != ["roomScale", "twoHanded", "body", "menuPointer", "menuPointerHit", "menuPointerEnd", "menuUp"]:
        raise AssertionError(f"vrFrameState_t grows at the end; the menu pointer and menu flag (VR-09) follow body, found {members[-8:]}")

    render_world = read("src/renderer/RenderWorld.h")
    for field in ("bool					asymmetricFov = false;", "float					fovTanLeft = 0.0f;",
                  "float					fovTanRight = 0.0f;", "float					fovTanUp = 0.0f;",
                  "float					fovTanDown = 0.0f;"):
        require(render_world, field, "renderView_t keeps existing views symmetric")

    # openD3's game API is Doom 3's (GAME_API_VERSION 8, src/game/Game.h): it imports
    # no VR system, so upstream's gameImport_t.vrSystem slot and its binding in the
    # game module are not checked (roadmap GAME-11).


def check_vulkan() -> None:
    openxr = read("src/sys/openxr/OpenXRSystem.cpp")
    require(openxr, '#define VR_VULKAN_ENABLE2_EXTENSION_NAME\t"XR_KHR_vulkan_enable2"',
            "the engine asks the runtime for XR_KHR_vulkan_enable2")
    require(openxr, "vulkanBinding.type = XR_TYPE_GRAPHICS_BINDING_VULKAN_KHR;", "a Vulkan session binds the renderer's device")
    require(openxr, "if ( binding.vkDevice == NULL || binding.vkDevice != vulkanDevice || vulkanCreator != instance ) {",
            "only a device the runtime created is bound")
    require(openxr, '\tcmdSystem->BufferCommandText( CMD_EXEC_INSERT, "vid_restart\\n" );',
            "a device made before VR asked restarts the renderer once")
    # OpenXR destroys no swapchain while submitted commands still use its images
    require(openxr, "\tReleaseRendererImages();\n\tDestroySwapchain( screenSwapchain );",
            "a resized virtual screen waits for the renderer before its old swapchain goes")
    require(openxr, "\tReleaseRendererImages();\n\tDestroyActions();", "a closing session waits for the renderer")
    require(read("src/renderer/RenderSystem_vr.cpp"), "\t\tR_VR_BackendReleaseImages();",
            "the renderer honours the release request")

    device = read("src/renderer/Vulkan/VulkanDevice.cpp")
    require(device, "R_RendererModule_CreateVulkanInstanceForVR( (void *)vkGetInstanceProcAddr, &ici, &created, &result )",
            "the Vulkan instance is offered to the VR runtime")
    require(device, "R_RendererModule_CreateVulkanDeviceForVR( (void *)vkGetInstanceProcAddr, (void *)vkCtx.physicalDevice,",
            "the Vulkan device is offered to the VR runtime")
    require(device, "R_RendererModule_GetVulkanPhysicalDeviceForVR( (void *)vkCtx.instance, &physical )",
            "the renderer runs on the GPU the runtime names")

    present = read("src/renderer/Vulkan/vk_VRPresentation.cpp")
    for token in ("binding.kind = RENDER_VR_BINDING_VULKAN;", "vkCmdCopyImage( cmd, target.color, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,",
                  "VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,",
                  "output.premultipliedAlpha = index == 0;", "vkQueueWaitIdle( vkCtx.graphicsQueue );"):
        require(present, token, "the Vulkan backend presents to OpenXR")
    executor = read("src/renderer/Vulkan/vk_GuiExecutor.cpp")
    require(executor, "bool VK_Exec_SetDefaultOutput( const vkExecDefaultOutput_t *output ) {",
            "an eye or the virtual screen stands in for the Vulkan window")
    require(executor, "if ( target.premultipliedAlpha && !( blendBits & GLS_ALPHA_COVERAGE ) ) {",
            "the virtual screen blends like GL's premultiplied default target")

    runtime = read("tools/tests/openxr/OpenXRTestRuntime.cpp")
    for token in ("XR_KHR_VULKAN_ENABLE2_EXTENSION_NAME,", "TR_EXT_ENTRY( xrCreateVulkanDeviceKHR, XR_KHR_VULKAN_ENABLE2_EXTENSION_NAME ),",
                  "#define VK_NO_PROTOTYPES"):
        require(runtime, token, "the test runtime speaks XR_KHR_vulkan_enable2 through the application's loader")


def check_egl() -> None:
    render_system = read("src/renderer/RenderSystem.h")
    kinds = render_system[render_system.index("RENDER_VR_BINDING_NONE = 0,"):render_system.index("} renderVRBindingKind_t;")]
    if not kinds.rstrip().split("\n")[-1].lstrip().startswith("RENDER_VR_BINDING_EGL"):
        raise AssertionError("renderVRBindingKind_t grows at the end; EGL is its newest kind")
    require(render_system, "void *\t\t\t\t\teglGetProcAddress;", "the binding carries EGL's loader")
    gl = read("src/renderer/OpenGL/gl_VRPresentation.cpp")
    require(gl, "binding.kind = RENDER_VR_BINDING_EGL;", "an OpenGL context on EGL reports an EGL binding")
    require(gl, "return R_VR_QueryEGLBinding( binding );", "a context with no GLX binding falls back to EGL")
    openxr = read("src/sys/openxr/OpenXRSystem.cpp")
    require(openxr, '#define VR_EGL_ENABLE_EXTENSION_NAME\t\t"XR_MNDX_egl_enable"',
            "the engine asks the runtime for XR_MNDX_egl_enable")
    require(openxr, "eglBinding.type = XR_TYPE_GRAPHICS_BINDING_EGL_MNDX;", "an EGL context binds through XR_MNDX_egl_enable")
    require(openxr, "if ( binding.kind == RENDER_VR_BINDING_EGL && !haveEGL && !VR_GL_IS_ES ) {",
            "a runtime without XR_MNDX_egl_enable gets a clear warning, not a failed session")
    runtime = read("tools/tests/openxr/OpenXRTestRuntime.cpp")
    require(runtime, "\tTR_MNDX_EGL_ENABLE_EXTENSION_NAME,", "the test runtime offers XR_MNDX_egl_enable on Linux")
    require(runtime, 'bindingName = "opengl_egl";', "the test runtime reports an EGL session")


def check_android() -> None:
    loader = read("subprojects/packagefiles/openxr/meson.build")
    require(loader, "loader_args += ['-DXR_OS_ANDROID', '-DXR_USE_PLATFORM_ANDROID']",
            "the Android loader is upstream's: XR_OS_ANDROID with the platform defines")
    require(loader, "'src/loader/android_utilities.cpp',", "the Android loader asks the runtime broker")
    require(loader, "'src/external/jnipp/jnipp.cpp'", "the Android loader reaches Java through jnipp")
    openxr = read("src/sys/openxr/OpenXRSystem.cpp")
    for token, label in (
            ("loaderInfo.type = XR_TYPE_LOADER_INIT_INFO_ANDROID_KHR;", "the Android loader is initialized with the app's Java handles"),
            ("properties.type = XR_TYPE_LOADER_INIT_INFO_PROPERTIES_EXT;", "vr_runtimeJson reaches the Android loader as a property"),
            ("androidInfo.type = XR_TYPE_INSTANCE_CREATE_INFO_ANDROID_KHR;", "the Android instance names the Java VM and activity"),
            ("glesBinding.type = XR_TYPE_GRAPHICS_BINDING_OPENGL_ES_ANDROID_KHR;", "the GLES renderer binds through XR_KHR_opengl_es_enable"),
            ("images[i].type = VR_GL_IS_ES ? XR_TYPE_SWAPCHAIN_IMAGE_OPENGL_ES_KHR : XR_TYPE_SWAPCHAIN_IMAGE_OPENGL_KHR;",
             "Android swapchains enumerate OpenGL ES images"),
            ("haveVulkan = !VR_GL_IS_ES;", "Android builds have no Vulkan renderer to bind"),
            ("haveEGLBinding = !VR_GL_IS_ES;", "Android's GLES context binds through the ES extension, not XR_MNDX_egl_enable")):
        require(openxr, token, label)
    require(read("src/sys/android/android_sdl3.cpp"), "activityRef = env->NewGlobalRef( local );",
            "the activity outlives the call that found it")
    gl = read("src/renderer/OpenGL/gl_VRPresentation.cpp")
    require(gl, "#elif defined( OPEND3_RENDERER_GLES_MODULE ) && defined( __ANDROID__ )\n#define OPEND3_VR_GL_PRESENTATION 1",
            "the GLES module presents to OpenXR on Android")
    require(gl, "idStr::Cmp( name, \"GL_EXT_sRGB_write_control\" ) == 0",
            "OpenGL ES turns sRGB writes off before copying gamma-encoded eyes")
    require(gl, "copied = encoding == GL_SRGB && RB_VR_DecodeCopy( source, width, height );",
            "without write control, sRGB images are written through a decoding draw")
    decode = gl[gl.index("static bool RB_VR_DecodeCopy("):]
    decode = decode[:decode.index("\n}\n")]
    for token in ("R_GLESD3_InvalidateProgramState();", "backEnd.glState.tmu[0].current2DMap = -1;",
                  "R_GLStateCache_InvalidateAll( \"VR sRGB decode\" );"):
        require(decode, token, "the decode draw tells the GLES caches what it changed")
    for path in ("src/renderer/GLES_D3/gles_d3_backend.cpp", "src/renderer/GLES_D3/gles_shaderpasses.cpp"):
        require(read(path), "(GLuint)R_DefaultFramebufferHandle()", "the GLES_D3 scene present honours a VR target")
    runtime = read("tools/tests/openxr/OpenXRTestRuntime.cpp")
    for token in ("TR_EXT_ENTRY( xrGetOpenGLESGraphicsRequirementsKHR, XR_KHR_OPENGL_ES_ENABLE_EXTENSION_NAME ),",
                  'bindingName = "opengl_es_android";', "LoadAndroidEnvironmentFile();"):
        require(runtime, token, "the test runtime speaks XR_KHR_opengl_es_enable on Android")
    meson = read("meson.build")
    require(meson, "openxr_test_runtime_prefix = host_system == 'android' ? 'lib' : ''",
            "Android loads the test runtime as a lib*.so")
    gradle = read("mobile/android/app/build.gradle")
    require(gradle, "throw new GradleException('Only the diagnostic x86_64 emulator APK may carry the OpenXR test runtime.')",
            "only the debuggable emulator APK may pack the test runtime")
    # Upstream's activity starts a headset build in VR (vr_enable 1, no touch
    # controls, no mirror). openD3Activity.java has no headset branch, so that
    # check is not made here; see the QA-02 notes (roadmap PLAT-03, GAME-11).


def check_runtime_services() -> None:
    openxr = read("src/sys/openxr/OpenXRSystem.cpp")
    for token, label in (
            ('#define VR_REFRESH_RATE_EXTENSION_NAME\t\t\t"XR_FB_display_refresh_rate"', "the refresh rate extension"),
            ('#define VR_PERFORMANCE_SETTINGS_EXTENSION_NAME\t"XR_EXT_performance_settings"', "the performance settings extension"),
            ("VR_ChooseRefreshRate( vr_refreshRate.GetFloat(), rates, static_cast<int>( count ) )",
             "vr_refreshRate picks among the rates the headset offers"),
            ("VR_PerformanceSettingsLevel( vr_performanceLevel.GetInteger() )", "vr_performanceLevel maps to an OpenXR level"),
            ("case XR_TYPE_EVENT_DATA_DISPLAY_REFRESH_RATE_CHANGED_FB:", "the headset's rate change is followed"),
            ("case XR_TYPE_EVENT_DATA_PERF_SETTINGS_EXT:", "thermal reports are logged"),
            ("setAndroidThread( session, VR_ANDROID_THREAD_TYPE_RENDERER_MAIN, thread )", "a standalone headset learns the frame thread")):
        require(openxr, token, label)
    math = read("src/framework/VRMathCore.h")
    require(math, "inline float VR_ChooseRefreshRate(", "the refresh rate choice is testable without a headset")
    require(read("tools/tests/native/VRMathCoreTest.cpp"), "TestHeadsetServices();", "the VR math test covers the choices")
    runtime = read("tools/tests/openxr/OpenXRTestRuntime.cpp")
    for token in ("OPEND3_XR_TEST_REFRESH_RATES", "OPEND3_XR_TEST_PERF_SETTINGS",
                  "TR_EXT_ENTRY( xrRequestDisplayRefreshRateFB, XR_FB_DISPLAY_REFRESH_RATE_EXTENSION_NAME ),",
                  "TR_EXT_ENTRY( xrPerfSettingsSetPerformanceLevelEXT, XR_EXT_PERFORMANCE_SETTINGS_EXTENSION_NAME ),",
                  'command == "thermal"'):
        require(runtime, token, "the test runtime offers the services on request")
    require(runtime, "if ( std::strcmp( name, XR_FB_DISPLAY_REFRESH_RATE_EXTENSION_NAME ) == 0 && !G().refreshRates.empty() ) {",
            "the refresh rate extension is offered only when a harness asks for it")


def check_play_space() -> None:
    openxr = read("src/sys/openxr/OpenXRSystem.cpp")
    require(openxr, "const vrPlaySpaceChoice_t choice = VR_ChoosePlaySpace( vr_playSpace.GetInteger(), haveStage, haveFloor );",
            "the base space follows vr_playSpace and what the runtime offers")
    require(openxr, '#define VR_LOCAL_FLOOR_EXTENSION_NAME\t\t"XR_EXT_local_floor"', "standing play can use LOCAL_FLOOR")
    require(openxr, "recenterPose.position.y = VR_StandingReference( standingPlay, head.pose.position.y, vr_standingHeight.GetFloat(), learned );",
            "a recentre in standing play keeps the floor")
    require(openxr, "if ( vr_playSpace.IsModified() && !CreateBaseSpace() ) {", "a play-space change takes effect between frames")
    require(openxr, '"vr_calibrateHeight"', "the standing height can be measured again")
    require(read("src/framework/VRMathCore.h"), "inline vrPlaySpaceChoice_t VR_ChoosePlaySpace( int mode, bool haveStage, bool haveLocalFloor ) {",
            "the play-space choice is pure, natively tested math")
    require(read("tools/tests/openxr/OpenXRTestRuntime.cpp"), "OPEND3_XR_TEST_SPACES", "the test runtime can withhold floor-level spaces")
    # the headset's own recentre: announced ahead of the frame it applies to
    require(openxr, "if ( spaceChangePending && time >= spaceChangeTime ) {",
            "the VR origin follows a runtime recentre from the frame the space moves, not from its announcement")
    require(openxr, "spaceChangeTime = spaceChangePending ? Max( spaceChangeTime, pending->changeTime ) : pending->changeTime;",
            "several announced moves recentre once, after the last")
    require(read("tools/tests/openxr/OpenXRTestRuntime.cpp"), 'command == "recenter"',
            "the test runtime can recentre its LOCAL spaces ahead of time")


def check_temporal() -> None:
    # VR-05: each eye keeps its own temporal history
    temporal = read("src/renderer/TemporalPresentation.cpp")
    require(temporal, "identity = TemporalHistoryCore_MixIdentity( identity, 0x56520000u | static_cast<unsigned int>( vrEye ) );",
            "an eye's view mixes its eye into its temporal identity")
    require(temporal, "R_TemporalPresentation_VREye() >= 0 && R_TemporalPresentation_TemporalAAWanted() );",
            "an eye requests temporal AA as asked; the virtual screen never does")
    require(read("src/renderer/RenderSystem_vr.cpp"),
            "cmd->temporalAA = R_TemporalPresentation_GetFrameState().temporalAARequested;",
            "a VR target command carries its target's temporal request to the backend")
    for backend in ("src/renderer/OpenGL/gl_VRPresentation.cpp", "src/renderer/Vulkan/vk_VRPresentation.cpp"):
        require(read(backend), "R_TemporalPresentation_SetVRTargetState( cmd->width, cmd->height, cmd->temporalAA );",
                f"{backend} restores the target's temporal state when the frame reaches it")
    require(read("src/renderer/draw_common.cpp"),
            "RB_SelectTemporalHistorySlot( command.viewDef != NULL ? command.viewDef->temporalHistorySlot : 0 );",
            "OpenGL resolves each eye from its own history images")
    vulkan = read("src/renderer/Vulkan/vk_GuiExecutor.cpp")
    require(vulkan, "VK_TemporalPresentation_SelectDirectHistorySlot( viewDef->temporalHistorySlot );",
            "Vulkan's own temporal scene keeps a history per eye")
    require(vulkan, "const viewDef_t *rootView = VK_PostProcess_PortalSkyMainView( viewDef );",
            "a portal sky belongs to its own eye's main view")
    require(read("src/renderer/Vulkan/vk_PostProcess.cpp"),
            "VK_PostProcess_SelectTemporalMotionSlot( viewDef != NULL ? viewDef->temporalHistorySlot : 0 );",
            "Vulkan keeps motion-vector history per eye")
    # Upstream's game swaps each eye's history into its scene chain (PlayerView.cpp,
    # Game_render.cpp); Doom 3's game draws no eyes of its own (roadmap GAME-11).


def check_stereo_sharing() -> None:
    # VR-04: share what does not depend on the eye, keep what does
    gui = read("src/renderer/tr_guisurf.cpp")
    require(gui, "if ( R_VR_FrontEndEye() != 1 || !R_StereoGuiShareEligible() ) {",
            "only the second eye emits shared GUI quads")
    require(gui, "if ( R_VR_FrontEndEye() != 0 || !R_StereoGuiShareEligible() ) {",
            "only the first eye keeps GUI quads for sharing")
    require(gui, "tr.guiRecursionLevel == 1 && tr.viewDef != NULL && !tr.viewDef->isSubview",
            "subviews and nested GUIs never share")
    require(gui, "slot.frameCount == tr.frameCount && slot.time == tr.viewDef->renderView.time",
            "shared quads belong to this frame and GUI time only")
    require(gui, "if ( tr.viewCount == viewCountBeforeRedraw ) {",
            "a GUI that rendered a view of its own draws again for the second eye")
    require(read("src/renderer/RenderSystem_init.cpp"), "R_ShutdownStereoGuiShare();",
            "the shared GUI models are freed with the renderer")
    subview = read("src/renderer/tr_subview.cpp")
    if subview.count("stage->dynamicFrameCount == R_VR_EyeSubviewFrameKey()") != 4             or subview.count("stage->dynamicFrameCount = R_VR_EyeSubviewFrameKey();") != 4:
        raise AssertionError("mirror, reflection, refraction and x-ray render maps must render per eye")
    remote = subview.partition("static void R_RemoteRender(")[2].partition("void R_MirrorRender(")[0]
    require(remote, "if ( stage->dynamicFrameCount == tr.frameCount ) {",
            "a remote camera renders once per frame for both eyes")
    vr = read("src/renderer/RenderSystem_vr.cpp")
    require(vr, "return (int)( (unsigned int)tr.frameCount * 4u + eye );",
            "the eye subview key separates the frame's targets")
    require(read("src/renderer/TemporalPresentation.cpp"), "return R_VR_FrontEndEye();",
            "temporal presentation and stereo sharing agree on the eye")


def check_engine() -> None:
    system = read("src/framework/VRSystem.cpp")
    require(system, "#if defined( OPEND3_OPENXR )\nidVRSystem *vrSystem = VR_GetOpenXRSystem();",
            "OpenXR builds run the OpenXR system")
    require(system, "static idVRSystemNull vrSystemNull;\nidVRSystem *vrSystem = &vrSystemNull;",
            "other builds run the null system")
    require(system, 'idCVar vr_enable( "vr_enable", "0",', "VR is off by default")
    require(system, 'idCVar vr_aimLaser( "vr_aimLaser", "1",', "the aim dot is on by default")
    require(system, 'idCVar vr_comfortVignette( "vr_comfortVignette", "0.5",', "the comfort vignette is on by default")
    require(system, 'idCVar vr_vehicleStereo( "vr_vehicleStereo", "1",', "vehicles render in stereo by default")
    require(system, 'idCVar vr_pauseOnFocusLoss( "vr_pauseOnFocusLoss", "1",', "single player pauses when the headset loses focus")
    require(read("src/framework/Session.cpp"), "if ( !VR_ConsumeFocusLoss() || !vr_pauseOnFocusLoss.GetBool() ) {",
            "the session consumes every focus loss and pauses only when asked to")
    # The game-side halves (vehicle seats, room-scale steps, the hand's focus trace,
    # the hand-held view weapon, the weapon wheel, the per-eye aim marker, vignette
    # and wrist displays) live in upstream's SDK-licensed game; Doom 3's game API has
    # no VR hooks (roadmap GAME-11), so only the engine's side is pinned here.
    # an eye's off-axis culling planes are unit planes, so the radius test keeps boxes reaching into the eye
    require(read("src/renderer/tr_main.cpp"), "\t\tfor ( i = 0; i < 4; i++ ) {\n\t\t\ttr.viewDef->frustum[i].Normal().Normalize();",
            "the off-axis frustum's side planes are normalized")
    # demos recorded in VR keep the eyes' 2D out and play the left eye
    require(read("src/renderer/GuiModel.cpp"), "tr.guiRecursionLevel != 0 || R_VR_FrontEndEye() >= 0 ) {",
            "a demo records no eye's 2D")
    require(read("src/renderer/RenderWorld.cpp"), "if ( session->writeDemo && !independent && R_VR_FrontEndEye() != 1 ) {",
            "a demo recorded in VR plays the left eye")
    # checkpoint previews in VR read the left eye, not the desktop mirror
    require(read("src/renderer/OpenGL/gl_VRPresentation.cpp"),
            "RB_QueueSavePreviewFromFramebuffer( tr.vrTargets[1]->GetDeviceHandle(), tr.vrFrame.eyeWidth, tr.vrFrame.eyeHeight );\n\t}\n\n\tRB_VR_DrawMirror();",
            "an OpenGL VR frame's preview is read from the left eye before the mirror")
    require(read("src/renderer/Vulkan/vk_VRPresentation.cpp"),
            "VK_QueueSavePreviewFromImage( cmd, left.color, left.format, left.width, left.height );",
            "a Vulkan VR frame's preview is copied from the left eye")
    # OpenGL submits no layer for an image the frame did not write, as Vulkan
    gl_present = read("src/renderer/OpenGL/gl_VRPresentation.cpp")
    require(gl_present, "\tif ( rb_vrTarget == -2 ) {\n\t\t// nothing reached the targets: submit no layers\n"
                        "\t\ttr.vrFrameResult.presented = false;\n"
                        "\t\ttr.vrFrameResult.eyeRendered[0] = tr.vrFrameResult.eyeRendered[1] = false;",
            "an OpenGL VR frame that reached no target submits no layers")
    require(gl_present, "if ( !rb_vrCleared[0] || !RB_VR_BlitToImage( tr.vrTargets[0], tr.vrFrame.screenImage, "
                        "tr.vrFrame.screenWidth, tr.vrFrame.screenHeight ) ) {\n\t\ttr.vrFrameResult.presented = false;",
            "an OpenGL virtual screen the frame did not draw or copy is not presented")
    # the aim's pitch is the tracked hand's own on both ends of the wire
    require(read("src/framework/UsercmdGen.cpp"), "cmd.buttons |= BUTTON_VRAIM;", "a tracked aim marks its usercmds")
    require(read("src/sys/openxr/OpenXRSystem.cpp"),
            'const bool radialOpen = cvarSystem->GetCVarInteger( "ui_radialOwner" ) != 0;',
            "the engine hands the weapon-hand stick to an open radial instead of turning")
    # the menu pointer is a controller: its motion and clicks keep controller prompts
    key_input = read("src/framework/KeyInput.cpp")
    require(key_input, "key_lastInputFamily = VR_HasInputFocus() ? KEY_INPUT_FAMILY_CONTROLLER : KEY_INPUT_FAMILY_DESKTOP;",
            "pointer motion under VR focus keeps controller prompts")
    require(key_input, "const bool vrPointer = Key_IsMouseKey( keynum ) && VR_HasInputFocus();",
            "pointer clicks under VR focus keep controller prompts")
    require(read("src/sys/sdl3/sdl3_backend.cpp"), "\tidKeyInput::PreliminaryJoystickEvent(127);\n\tif (RetainedUI_IsOpen()) {",
            "a retained menu's VR pointer marks the controller")
    # the HUD hangs below the line of sight by default, and an archived old default moves once
    require(read("src/framework/VRSystem.cpp"), 'idCVar vr_hudHeightOffset( "vr_hudHeightOffset", "-0.3",',
            "the HUD hangs below the line of sight")
    require(read("src/framework/Common.cpp"), "\tCommon_MigrateLegacyVRWeaponOffsets();\n\tCommon_MigrateLegacyVRHudHeight();\n",
            "an archived HUD height at the old default moves once")
    require(read("src/framework/UsercmdGen.cpp"), "\tClearAngles();\n\t// openD3 VR: the tracked aim starts again from the zeroed angles\n\tVR_UsercmdAnglesCleared();",
            "a new map takes the body's yaw again, so its start is not turned by the level before")
    # a seat's turret follows the head, so the HUD hangs on the line of sight
    require(read("src/sys/openxr/OpenXRSystem.cpp"),
            "( vr_aimMode.GetInteger() == VR_AIM_HAND && !vr_hudOnSight.GetBool() ) ? vr_hudHeightOffset.GetFloat() : 0.0f;",
            "the HUD hangs on the line of sight while the head aims a vehicle")

    openxr = read("src/sys/openxr/OpenXRSystem.cpp")
    for banned in ("SendInput", "keybd_event", "mouse_event", "XTest"):
        if banned in openxr:
            raise AssertionError(f"OpenXR input must not synthesise OS input ({banned})")
    require(openxr, "Sys_PostVRControllerKey( key, down );", "controller buttons take the gamepad key path")
    require(openxr, "createInfo.applicationInfo.apiVersion = XR_API_VERSION_1_0;", "the instance asks for OpenXR 1.0")
    require(openxr, "XR_KHR_OPENGL_ENABLE_EXTENSION_NAME", "the session binds OpenGL or Vulkan")
    for token in vrActionTokens():
        require(openxr, token, "OpenXR action names are localised")

    session = read("src/framework/Session.cpp")
    begin = session.index("\tvrSystem->BeginFrame();\n\trenderSystem->BeginFrame(")
    end = session.index("\tvrSystem->EndFrame();\n\n\tinsideUpdateScreen = false;")
    if not begin < end:
        raise AssertionError("an XR frame must bracket one UpdateScreen")
    require(read("src/renderer/RenderSystem_init.cpp"), "R_RendererModule_RendererDeviceEvent( RENDER_DEVICE_STOPPING );",
            "the session closes before the renderer destroys its context")
    require(session, "\tDraw();\n\tvrSystem->DrawMenuPointer();\n",
            "the menu pointer draws over every other 2D element of the frame")
    backend = read("src/sys/sdl3/sdl3_backend.cpp")
    require(backend, "#ifndef ID_DEDICATED\nvoid Sys_PostVRControllerKey(int key, bool down) {",
            "only the client posts VR controller keys")
    require(backend, "SDL3_QueueMouseButtonEvent(key, down, eventTime, false);",
            "pointer clicks reach menus like mouse buttons and never the usercmd poll")
    require(backend, "bool Sys_PostVRPointer(bool onScreen, float u, float v) {",
            "the menu pointer takes the mouse's route into menus")


def vrActionTokens() -> list[str]:
    return [f'"{key}"' for key in ACTION_STRINGS]


def check_audit_leads() -> None:
    """The leads the 17 November headset audit left open (VR-02)."""
    openxr = read("src/sys/openxr/OpenXRSystem.cpp")
    # controllers with too few buttons: Index's left pad force, a touchpad pressed by region on Vive and WMR
    require(openxr, '{ VR_ACTION_SECONDARY, VR_HAND_LEFT, "input/trackpad/force" },', "Index: the left pad's force is the flashlight")
    vive = openxr[openxr.index("static const vrBinding_t vrViveBindings[] = {"):openxr.index("static const vrBinding_t vrMotionControllerBindings[] = {")]
    require(vive, 'VR_BOTH_HANDS( VR_ACTION_TRACKPAD_CLICK, "input/trackpad/click" ),', "Vive: the pad pressed by region")
    if "VR_ACTION_THUMBSTICK_CLICK" in vive:
        raise AssertionError("Vive: the pad's centre is the stick click through its regions, not as a whole")
    wmr = openxr[openxr.index("static const vrBinding_t vrMotionControllerBindings[] = {"):openxr.index("static const vrBinding_t vrSimpleBindings[] = {")]
    require(wmr, 'VR_BOTH_HANDS( VR_ACTION_TRACKPAD_CLICK, "input/trackpad/click" ),', "WMR: the pad pressed by region")
    require(openxr, "trackpadRegion[hand] = VR_TrackpadRegion( input.padX, input.padY, padIsStick ? 0.5f : 0.0f );",
            "a pad's region is taken as the press begins")
    # a compositor hitch costs a frame, not the session
    require(openxr, "for ( int attempt = 1; waited == XR_TIMEOUT_EXPIRED && attempt < VR_IMAGE_WAIT_ATTEMPTS; attempt++ ) {",
            "a swapchain wait that times out is made again")
    # optional calls never stop VR
    for call in ("xrApplyHapticFeedback", "xrGetCurrentInteractionProfile", "requestRefreshRate", "setPerformanceLevel"):
        require(openxr, f"CheckOptional( {call}(", f"{call} is optional")
    require(openxr, "void idVRSystemOpenXR::TurnBody( float yawDegrees ) {", "the engine turns the body for a multiplayer facing")
    # The hand-held shot clearances, room-scale catch-up and multiplayer facing are
    # upstream's game code (Weapon.cpp, Player.cpp); Doom 3's game has none (GAME-11).


def check_body() -> None:
    system = read("src/framework/VRSystem.cpp")
    require(system, 'idCVar vr_body( "vr_body", "2",', "the body is drawn, arms included, by default")
    openxr = read("src/sys/openxr/OpenXRSystem.cpp")
    require(openxr, "frame.body = idMath::ClampInt( VR_BODY_OFF, VR_BODY_FULL, vr_body.GetInteger() );",
            "the frame carries the body setting to the game modules")
    require(openxr, "frame.twoHanded = twoHanded;", "the frame says when both hands hold the gun")
    require(read("src/framework/VRSystem.h"), '#include "VRBody.h"', "both game modules see the body solver")
    body = read("src/framework/VRBody.h")
    for function in ("float VRBody_PoseTrunk", "idVec3 VRBody_Elbow", "void VRBody_PoseUpperArm", "void VRBody_PoseHand",
                     "void VRBody_FoldArm", "void VRBody_AimViewArm"):
        require(body, f"ID_INLINE {function}(", "the shared body solver")
    math = read("src/framework/VRMathCore.h")
    native = read("tools/tests/native/VRMathCoreTest.cpp")
    for function in ("VR_SolveTwoBone", "VR_BodyYawFollow", "VR_NeckFromHead", "VR_BodyScale", "VR_HeadingDegrees",
                     "VR_RoomScaleCatchUp", "VR_ModelYawFollow", "VR_TrackpadRegion"):
        require(math, f" {function}( ", "the body's geometry is free of any model")
        require(native, f"{function}( ", "the body's geometry is natively tested")
    # The body itself is posed and drawn by upstream's game (Game_local.cpp, Player.cpp,
    # Weapon.cpp); Doom 3's game has no VR body (roadmap GAME-11). The engine's shared
    # solver and the renderer's reflected winding are pinned.
    body = read("src/framework/VRBody.h")
    require(body, "\tconst idVec3 shifted = origin + ( normal * ( 2.0f * ( point * normal ) ) ) * axis;\n\tmirroredAxis = reflect * axis;",
            "VRBody_MirrorPlacement may write over its own arguments")
    # reflected models wind the other way round in every backend
    require(read("src/renderer/tr_backend.cpp"),
            "R_GLStateCache().SetFrontFace( R_SpaceWindsReflected( space ) ? GL_CW : GL_CCW );",
            "GL legacy passes turn the front face for a reflected space")
    # the shared winding rule: a model matrix of negative determinant turns
    # (a surface GUI turns only for its mirrored host, 966d8ae6f)
    local = read("src/renderer/tr_local.h")
    require(local, "+ m[2] * ( m[4] * m[9] - m[5] * m[8] );\n\treturn determinant < 0.0f;",
            "a mirrored model matrix winds reflected")
    require(local, "\tif ( space->surfaceGuiSpace ) {\n\t\treturn space->surfaceGuiHostReflected;\n\t}\n"
            "\treturn R_ModelMatrixReflects( space->modelMatrix );",
            "every space but a surface GUI winds by its model matrix")
    render = read("src/renderer/tr_render.cpp")
    if render.count("\t\tRB_SetSurfaceWinding( drawSurf->space );\n\t\ttriFunc_( drawSurf );") != 3:
        raise AssertionError("the GL draw-surface loops set the winding before each surface draws")
    require(read("src/renderer/ModernGLExecutor.cpp"), "\tR_GLStateCache().SetFrontFace( GL_CCW );\n",
            "the modern GL executor keeps the default front face")
    require(read("src/renderer/Vulkan/vk_ExecutorHooks.h"), "class vkSurfaceWinding_t {", "Vulkan winds a reflected surface's draws")
    interactions = read("src/renderer/Vulkan/vk_Interactions.cpp")
    for needle in ("\tvkSurfaceWinding_t winding( interPass.cmd, surf, !preparing );",
                   "static void VK_T_BasicFog( const drawSurf_t *surf ) {\n\tconst srfTriangles_t *tri = surf->geo;\n\tvkSurfaceWinding_t winding( interPass.cmd, surf );",
                   "static void VK_T_BlendLight( const drawSurf_t *surf ) {\n\tconst srfTriangles_t *tri = surf->geo;\n\tvkSurfaceWinding_t winding( interPass.cmd, surf );"):
        require(interactions, needle, "Vulkan interactions, fog and blend lights wind reflected surfaces")
    executor = read("src/renderer/Vulkan/vk_GuiExecutor.cpp")
    if executor.count("vkSurfaceWinding_t winding( cmd, drawSurf );") != 2:
        raise AssertionError("Vulkan depth fill and shader passes wind reflected surfaces")


def check_strings() -> None:
    for language in LANGUAGES:
        table = read(f"content/baseod3/pak0/strings/{language}_opend3.lang")
        for key in ACTION_STRINGS:
            if not re.search(rf'"{key}"\t"[^"]+"', table):
                raise AssertionError(f"{language}_opend3.lang lacks {key}")


def check_detection() -> None:
    """VR Mode and headset detection (VR-08): stage one loads no runtime, stage
    two asks only when the player allowed it, and the choice is made before
    the renderer is."""
    probe = read("src/sys/openxr/OpenXRRuntimeProbe.cpp") + read("src/sys/openxr/OpenXRRuntimeProbe.h")
    for call in ("xrCreateInstance", "xrGetSystem", "xrEnumerate", "LoadLibrary", "dlopen", "openxr/openxr.h"):
        if call in probe:
            raise AssertionError(f"stage one must read, never load: the probe names {call}")
    for source in ('getenv( "XR_RUNTIME_JSON" )', '"SOFTWARE\\\\Khronos\\\\OpenXR\\\\1"', '"ActiveRuntime"', "AvailableRuntimes",
                   '"XDG_CONFIG_HOME"', '"XDG_CONFIG_DIRS"', "RuntimeSource::AndroidHeadset"):
        require(probe, source, "stage one reads what the loader reads")
    system = read("src/framework/VRSystem.cpp")
    require(system, '"1 = on (plays in VR whenever a headset is there), 2 = automatic', "VR Mode is Off, On or Automatic")
    require(system, "0, 2, idCmdSystem::ArgCompletion_Integer<0,2> );", "vr_enable takes 0, 1 and 2")
    require(system, 'idCVar vr_offerAnswered( "vr_offerAnswered", "0", CVAR_SYSTEM | CVAR_ARCHIVE | CVAR_BOOL,',
            "the one-time question is remembered")
    xr = read("src/sys/openxr/OpenXRSystem.cpp")
    start = xr[xr.index("void idVRSystemOpenXR::StartIfRequested( void ) {"):xr.index("bool idVRSystemOpenXR::SessionWanted( void ) const {")]
    if start.index("!InstanceWanted()") > start.index("if ( !CreateInstance() ) {"):
        raise AssertionError("StartIfRequested must check InstanceWanted before it creates an instance")
    wanted = xr[xr.index("bool idVRSystemOpenXR::InstanceWanted( void ) const {"):xr.index("void idVRSystemOpenXR::ProbeRuntime( void ) {")]
    require(wanted, "return detectRequested || mode == VR_MODE_ON", "VR Mode off asks no runtime unless vr_detect does")
    require(xr, "if ( !SessionWanted() || runtimeStopped ) {\n\t\treturn false;\n\t}",
            "the Vulkan renderer takes the runtime's device only when VR wants a session")
    boot = read("src/renderer/RendererModule.cpp")
    early = boot[boot.index("void R_RendererModule_BootEarly( void ) {"):]
    if not early.index('StartupVariable( "vr_enable"') < early.index("VR_BootDecide();") < early.index("R_RendererModule_Boot();"):
        raise AssertionError("VR Mode decides after vr_enable is read and before the renderer is chosen")
    require(boot, "requestedApi = RM_AutomaticApi(VR_WantsRenderer());", "the automatic renderer follows what VR wants")
    session = read("src/framework/Session_vr.cpp")
    require(session, 'MessageBox( MSG_YESNO, message.c_str(), strings->GetString( "#str_230120" ), false, OFFER_YES, OFFER_NO );',
            "the title asks in the session's message box")
    require(session, "vr_offerAnswered.SetBool( true );", "either answer is kept")
    require(read("src/framework/Session_menu.cpp"), "if ( !Session_VROfferAnswer( msgFireBack[ 0 ].c_str() ) ) {",
            "the question's answers apply in the session, not as menu commands")
    runtime = read("tools/tests/openxr/OpenXRTestRuntime.cpp")
    require(runtime, '"OPEND3_XR_TEST_HEADSET"', "the test runtime can have no headset, or one that connects later")
    require(runtime, "return XR_ERROR_FORM_FACTOR_UNAVAILABLE;", "a runtime without a headset answers as real ones do")


def check_haptics() -> None:
    """Event haptics (VR-02). The pulses themselves (hits, landings, reloads, blasts) are
    raised by upstream's game; Doom 3's game raises none (roadmap GAME-11). The engine
    keeps the setting and the vibration slot the game would call."""
    require(read("src/framework/VRSystem.cpp"), 'idCVar vr_hapticEvents( "vr_hapticEvents", "1"',
            "vr_hapticEvents defaults on")
    require(read("src/framework/VRSystem.h"), "virtual void			Vibrate(", "the VR system offers vibration")


def check_documents() -> None:
    # openQ4's VR guide and plan describe Quake 4 and were not kept (docs/dev/doom3-rebase.md,
    # open item 8); the runtime smokes ran Quake 4 maps through upstream's game.
    for relative in ("LICENSES/openxr-sdk.txt", "src/framework/VRTouchCore.h",
                     "tools/tests/openxr/OpenXRTestRuntime.cpp",
                     "tools/tests/native/VRMathCoreTest.cpp"):
        if not (ROOT / relative).is_file():
            raise AssertionError(f"missing {relative}")
    # fingertip presses: the hysteresis is natively tested
    require(read("tools/tests/native/VRMathCoreTest.cpp"), "TestFingertipTouch();", "the fingertip's one-poke-one-click is natively tested")


def main() -> int:
    check_build()
    check_abi()
    check_vulkan()
    check_egl()
    check_android()
    check_runtime_services()
    check_play_space()
    check_temporal()
    check_stereo_sharing()
    check_engine()
    check_body()
    check_detection()
    check_haptics()
    check_audit_leads()
    check_strings()
    check_documents()
    print("openxr_vr_contract: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
