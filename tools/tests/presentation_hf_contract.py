#!/usr/bin/env python3
"""Static contract for the engine's HF-03 to HF-08 presentation owners.

These checks pin the read-only engine late-look sampler (in_presentationView)
and its cheat-gated probes, HF-07's declared frame-rate policy (hidden-window,
loading-screen and preset caps, the limiter and its statistics), presented-frame
timing on Vulkan and HF-08's latency flash. Behaviour of the look policy itself
is executed by opend3-presentation-look (tools/tests/native/PresentationLookTest.cpp).

Upstream's contract also pinned the game-side owners (late look applied to the
player's view, weapon view lights, client debris, ragdoll blending, alternate
views and the HF-06 gameplay guards) in its SDK-licensed game. Doom 3's game has
none of them (roadmap GAME-01), so they are not checked here.
Run with --mutations to prove a representative check of each owner fails when
its production body regresses.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8", errors="surrogateescape").replace("\r\n", "\n")


def function(source: str, signature: str, context: str) -> str:
    start = source.find(signature)
    if start < 0:
        raise AssertionError(f"Missing function {signature!r} in {context}")
    opening = source.find("{", start + len(signature))
    depth = 0
    for index in range(opening, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[opening + 1:index]
    raise AssertionError(f"Unterminated {signature!r} in {context}")


def require(haystack: str, needle: str, context: str) -> None:
    if needle not in haystack:
        raise AssertionError(f"Missing {needle!r} in {context}")


def reject(haystack: str, needle: str, context: str) -> None:
    if needle in haystack:
        raise AssertionError(f"Unexpected {needle!r} in {context}")


def reject_pattern(haystack: str, pattern: str, context: str) -> None:
    match = re.search(pattern, haystack)
    if match:
        raise AssertionError(f"Unexpected write {match.group(0)!r} in {context}")


def require_before(haystack: str, first: str, second: str, context: str) -> None:
    a, b = haystack.find(first), haystack.find(second)
    if a < 0 or b < 0 or a >= b:
        raise AssertionError(f"Expected {first!r} before {second!r} in {context}")


def normalized(body: str) -> str:
    return " ".join(body.split())


def check_engine(usercmd_h: str, usercmd_cpp: str, game_h: str, common_cpp: str) -> None:
    context = "engine late-look sampler"
    require(usercmd_h, "virtual bool\t\tGetPresentationViewAngles( float &yaw, float &pitch ) = 0;", context)
    reject(usercmd_h + usercmd_cpp, "GetPresentationViewDelta", f"{context}: the pending-delta API could double-count buffered usercmds")

    sampler = function(usercmd_cpp, "bool idUsercmdGenLocal::GetPresentationViewAngles( float &yaw, float &pitch )", context)
    for token in (
        "in_presentationView.GetBool()",
        "Inhibited()",
        "m_smooth.GetInteger() > 1 || GetMouseFilterSamples() > 0",
        "sessLocal.cmdDemoFile != NULL || sessLocal.readDemo != NULL",
        "vrSystem->IsActive()",
        "BUTTON_WEAPONWHEEL | BUTTON_QUICKCHAT",
        "Sys_EnterCriticalSection();",
        "Mouse();",
        "const idVec3 builtAngles = viewangles;",
        "Sys_LeaveCriticalSection();",
        "NormalizeMouseDeltasForCpi( mx, my, strafeMx, strafeMy )",
        "CalculateMouseSensitivity( mx, my, NULL, NULL ) * GetZoomLookSensitivityScale()",
        "opend3::PresentationRateShare( yawRate, elapsedSeconds, tickSeconds )",
        # PAD-04: gyro aim not yet in a usercmd, looked at and never taken
        "GyroLookActive() && Sys_GetGyroLook( gyroYaw, gyroPitch, false )",
        "yaw += gyroYaw * gyroScale;",
    ):
        require(sampler, token, context)
    reject(sampler, "Sys_GetGyroLook( gyroYaw, gyroPitch, true )", f"{context} must not take gyro motion from the next usercmd")
    require_before(sampler, "Sys_EnterCriticalSection();", "Mouse();", f"{context}: drained under the async lock")
    require_before(sampler, "Mouse();", "Sys_LeaveCriticalSection();", f"{context}: drained under the async lock")
    # Read-only: the next usercmd must still receive all of the input.
    for pattern, what in (
        (r"\bviewangles\s*\[[^\]]+\]\s*[-+*/]?=(?!=)", "generator view angles"),
        (r"\bviewangles\s*=(?!=)", "generator view angles"),
        (r"\bmouseD[xy]\s*[-+*/]?=(?!=)", "pending mouse motion"),
        (r"\bcmd\.\w+(\[[^\]]+\])?\s*[-+*/|&]?=(?!=)", "the usercmd being built"),
        (r"\bbuffered\s*\[", "buffered usercmds"),
        (r"\blastBuildMsec\s*=(?!=)", "the build stamp"),
    ):
        reject_pattern(sampler, pattern, f"{context} must not write {what}")

    rate = function(usercmd_cpp, "bool idUsercmdGenLocal::PresentationLookRate( float &yawRate, float &pitchRate )", context)
    for token in ("in_yawSpeed.GetFloat()", "in_pitchSpeed.GetFloat()", "in_angleSpeedKey.GetFloat()",
                  "Sys_GetJoystickAxisState( axis, value )", "retainedAxisBlocked[axis]",
                  # PAD-02: the stick through the usercmd's own transform, the boost from a copy
                  "opend3::TurnBoostState boostPreview = turnBoost;",
                  "StickLookRate( axes, false, boostPreview, stickYawRate, stickPitchRate )"):
        require(rate, token, f"{context} held-rate mirror")
    reject_pattern(rate, r"\b(viewangles|joystickAxis|scoreboardStick\w*|turnBoost)\s*(\[[^\]]+\])?\s*[-+*/]?=(?!=)", f"{context} held-rate read-only")
    reject(rate, "ScrollScoreboard", f"{context} held-rate read-only")

    # PAD-02: one stick-look transform for the usercmd and the drawn view.
    stick = function(usercmd_cpp, "bool idUsercmdGenLocal::StickLookRate( const int axes[MAX_JOYSTICK_AXIS], bool radial, opend3::TurnBoostState &boost, float &yawRate, float &pitchRate )", context)
    for token in ("in_joystickInvertLook", "ScoreboardScrolls()", "in_joystickLookSensitivity",
                  "in_joystickYawSpeed", "in_joystickPitchSpeed", "in_joystickTurnBoost",
                  "GetZoomLookSensitivityScale()", "zoomScale >= 1.0f",
                  "opend3::AdvanceTurnBoost( boost, lookAxisX, common->GetUserCmdSec(), boostAllowed, boostSettings )",
                  "opend3::ComputeStickLookRate( lookAxisX, lookAxisY, settings, share )"):
        require(stick, token, f"{context} shared stick transform")
    reject_pattern(stick, r"\b(viewangles|joystickAxis|scoreboardStick\w*|turnBoost|cmd\.\w+)\s*(\[[^\]]+\])?\s*[-+*/|&]?=(?!=)", f"{context} shared stick transform writes only its results")
    reject(stick, "ScrollScoreboard", f"{context} shared stick transform never scrolls")
    reject(stick, "IsRunButtonActive", f"{context}: stick turning is independent of walking and running")
    joystick_move = function(usercmd_cpp, "void idUsercmdGenLocal::JoystickMove( void )", context)
    require(joystick_move, "StickLookRate( joystickAxis, radial, turnBoost, yawRate, pitchRate )", f"{context}: the usercmd uses the shared stick transform")
    reject(joystick_move, "in_joystickLookSensitivity", f"{context}: the usercmd repeats no look arithmetic")
    reject(joystick_move, "IsRunButtonActive", f"{context}: stick turning is independent of walking and running")

    make_current = function(usercmd_cpp, "void idUsercmdGenLocal::MakeCurrent( void )", context)
    require(make_current, "lastBuildMsec = Sys_GetClockTicks() * 1000.0 / Sys_ClockTicksPerSecond();", f"{context} build stamp")

    probe = function(usercmd_cpp, "void idUsercmdGenLocal::MouseProbe( void )", "mouse probe")
    require(probe, "mouseDx += counts;", "mouse probe enters the ordinary mouse path")
    # openD3 (da47d2242): the probe also advances the running counts a real
    # mouse advances, which the weapon wheel's cursor reads; only there
    opend3_site = probe[probe.index("#if defined( OPEND3 )"):probe.index("#endif")] if "#if defined( OPEND3 )" in probe else ""
    require(opend3_site, "continuousMouseX += counts;", "mouse probe feeds the weapon wheel's cursor under OPEND3")
    if probe.count("continuousMouseX") != 1:
        raise AssertionError("mouse probe touches the GUI cursor counts outside its OPEND3 site")
    require(usercmd_cpp, 'in_presentationViewProbe( "in_presentationViewProbe", "0", CVAR_SYSTEM | CVAR_CHEAT | CVAR_FLOAT', "mouse probe is a cheat-gated dev cvar")
    require(usercmd_cpp, 'in_presentationViewProbeZoom( "in_presentationViewProbeZoom", "0", CVAR_SYSTEM | CVAR_CHEAT | CVAR_BOOL', "zoom probe is a cheat-gated dev cvar")
    buttons = function(usercmd_cpp, "void idUsercmdGenLocal::CmdButtons( void )", "zoom probe")
    require(normalized(buttons), "if ( in_presentationViewProbeZoom.GetBool() ) { cmd.buttons |= BUTTON_ZOOM; }", "zoom probe only holds the zoom button")
    # HF-08 review: firing under late look without input
    require(usercmd_cpp, 'in_presentationViewProbeAttack( "in_presentationViewProbeAttack", "0", CVAR_SYSTEM | CVAR_CHEAT | CVAR_BOOL', "fire probe is a cheat-gated dev cvar")
    require(normalized(buttons), "if ( in_presentationViewProbeAttack.GetBool() ) { cmd.buttons |= BUTTON_ATTACK; }", "fire probe only holds the attack button")
    require(usercmd_cpp, 'in_presentationView( "in_presentationView", "0", CVAR_SYSTEM | CVAR_ARCHIVE | CVAR_BOOL', "late look stays opt-in")

    check_frame_rate_policy()
    check_present_timing()

    # HF-08 physical latency: the attack press, as the event arrives, flashes the
    # next drawn frame; the overlay takes it every frame so no press goes stale.
    set_button = function(usercmd_cpp, "void idUsercmdGenLocal::SetButtonAction( int action, bool down )", "latency flash")
    require_before(set_button, "if ( action == UB_ATTACK && buttonState[ action ] == 0 ) {", "buttonState[ action ]++;", "latency flash arms on the press edge")
    console = read("src/framework/Console.cpp")
    require(console, 'com_latencyFlash( "com_latencyFlash", "0", CVAR_SYSTEM | CVAR_BOOL | CVAR_NOCHEAT', "latency flash is opt-in")
    require(console, "if ( Usercmd_ConsumeLatencyFlash() && com_latencyFlash.GetBool() ) {", "latency flash consumed every frame, drawn when enabled")
    require(console, '"latencyFlashTest", Con_LatencyFlashTest_f, CMD_FL_SYSTEM | CMD_FL_CHEAT', "latency flash test is cheat-gated")

    # Doom 3's game API (GAME_API_VERSION 8) does not import the generator, and no game
    # tree calls GetPresentationViewAngles yet (roadmap GAME-01), so the sampler has no
    # game-side caller to check here.


def check_frame_rate_policy(common: str | None = None) -> None:
    """HF-07's declared frame-rate policy (upstream's presentation-owners contract)."""
    common = read("src/framework/Common.cpp") if common is None else common
    context = "HF-07 frame-rate policy"
    cap = function(common, "static int Common_GetRequestedPresentationCap( void )", context)
    require(cap, "vrSystem->IsPacing()", f"{context}: a headset paces itself")
    # com_hiddenWindowCap 0 lifts the cap for a headless measurement (upstream FPS-10)
    require(cap, "opend3::PresentationCapForWindow( com_maxfps.GetInteger(), Common_IsGameWindowShown() || !com_hiddenWindowCap.GetBool() )", f"{context}: hidden and minimized windows capped at 60")
    pacing = read("src/framework/PresentationPacing.h")
    require(pacing, "constexpr int HIDDEN_WINDOW_PRESENTATION_CAP = 60;", f"{context}: the hidden-window cap is 60")
    require(common, 'com_presentationStallProbe( "com_presentationStallProbe", "0", CVAR_INTEGER | CVAR_SYSTEM | CVAR_CHEAT,', f"{context}: the hitch probe is cheat-gated")
    throttle = function(common, "static void Common_ThrottlePresentationFrame( void )", context)
    require(throttle, "commonThrottleLatenessMsec[ commonThrottleLatenessNext ] =", f"{context}: each wait records how late it woke")
    require_before(throttle, "if ( waited ) {", "commonThrottleLatenessMsec[ commonThrottleLatenessNext ] =",
                   f"{context}: only frames that waited count as late wakes (an overrun is not the limiter's lateness)")
    # The bulk of a wait sleeps on SDL's high-resolution timer and the spin covers the
    # measured oversleep (PresentationPacing.h); com_preciseFrameWait 0 is the rollback.
    require(common, 'com_preciseFrameWait( "com_preciseFrameWait", "1", CVAR_BOOL | CVAR_SYSTEM | CVAR_NOCHEAT,', f"{context}: the precise wait has a rollback")
    require(throttle, "opend3::LimiterSpinMsec( commonLimiterOversleep )", f"{context}: the spin covers the measured oversleep")
    require(throttle, "opend3::LegacyLimiterSpinMsec( frameMsec )", f"{context}: the legacy wait keeps its fixed spin")
    require(throttle, "commonLimiterOversleep.Add( sleptMsec - sleepMsec );", f"{context}: every precise sleep is measured")
    require(throttle, "spinNowClock >= waitDeadlineClock", f"{context}: the spin keeps its deadline")
    sleep = function(common, "static void Common_PreciseSleep( double msec )", context)
    require(sleep, "SDL_DelayNS(", f"{context}: precise sleeps use SDL's high-resolution delay")
    shown = function(common, "static bool Common_IsGameWindowShown( void )", context)
    require(shown, "return Sys_SDL_IsGameWindowShown();", f"{context}: the window state comes from SDL on every platform")
    backend = read("src/sys/sdl3/sdl3_backend.cpp")
    shown_sdl = function(backend, "bool Sys_SDL_IsGameWindowShown(void)", context)
    require(shown_sdl, "SDL_WINDOW_HIDDEN | SDL_WINDOW_MINIMIZED", f"{context}: hidden and minimized windows show nothing")
    require(backend, '"windowMinimizeTest", SDL3_WindowMinimizeTest_f, CMD_FL_SYSTEM | CMD_FL_CHEAT,', f"{context}: the minimize test is cheat-gated")
    win = read("src/sys/win32/win_main.cpp")
    init = function(win, "void Sys_Init(void)", context)
    require_before(init, "timeBeginPeriod(1);", "Sys_KeepTimerResolutionWhenOccluded();", f"{context}: the 1 ms timer survives occlusion")
    keep = function(win, "static void Sys_KeepTimerResolutionWhenOccluded(void)", context)
    require(keep, "state.ControlMask = ignoreTimerResolution;", f"{context}: the opt-out names timer resolution")
    require(keep, "state.StateMask = 0;", f"{context}: timer resolution is never ignored")
    require(keep, "win_keepTimerResolution.SetBool(true);", f"{context}: the result outlives the pre-log Sys_Init")
    # pacing statistics at 50 us on the limiter's own frame-start stamp
    require(pacing, "constexpr int FRAME_PACING_BIN_USEC = 50;", f"{context}: 50 us interval bins")
    update = function(read("src/framework/Session.cpp"), "void idSessionLocal::UpdateFramePacingStats( int requestedWaitMsec, int actualWaitMsec, int gameTicsToRun )", context)
    require(update, "openD3_GetPresentationFrameStartMsec()", f"{context}: intervals use the limiter's high-resolution stamp")
    require(update, "frameIntervalBins[ opend3::FramePacingBin( frameDeltaMsec ) ]", f"{context}: intervals are binned finely")
    begin = function(common, "static void Common_BeginPresentationFrame( bool throttle )", context)
    require_before(begin, "Common_ThrottlePresentationFrame();", "commonPresentationFrameStartClock = Common_GetPresentationClockNow();", f"{context}: the stamp follows the wait")
    require(function(common, "void openD3_BeginPresentationFrame( void )", context), "Common_BeginPresentationFrame( true );", f"{context}: ordinary frames wait for the limiter")
    # a frame the loading pacer admitted starts the clock without the limiter's sleep
    require(function(common, "void openD3_BeginPacedPresentationFrame( void )", context), "Common_BeginPresentationFrame( false );", f"{context}: paced loading frames skip the limiter")
    # the engine's declared 240 Hz budget (upstream's runtime harness judged against the
    # same numbers; it ran Quake 4 maps through upstream's game and is not kept)
    require(pacing, "constexpr float SUPPORTED_CAP_P95_BUDGET_MSEC = 4.6f;", f"{context}: p95 budget")
    require(pacing, "constexpr float SUPPORTED_CAP_P99_BUDGET_MSEC = 6.3f;", f"{context}: p99 budget")
    session = read("src/framework/Session.cpp")
    require(session, "openD3_PrintPresentationThrottleStats(", f"{context}: framePacingSnapshot reports the limiter's lateness")
    require(common, "late p50=%.3f p95=%.3f p99=%.3f max=%.3f ms, spin mean=%.3f ms", f"{context}: and how long it busy-waits")
    require(session, "openD3_PrintPresentationLatencyStats(", f"{context}: framePacingSnapshot reports input to swap (HF-08)")
    require(session, "openD3_ResetPresentationLatencyStats();", f"{context}: framePacingReset clears it")
    renderer = read("src/renderer/RenderSystem.cpp")
    end = function(renderer, "void idRenderSystemLocal::EndFrame(", context)
    require_before(end, "Usercmd_TakeFrameInputClocks(", "R_IssueRenderCommandsOnRenderThread()", f"{context}: freeze input clocks before handoff")
    require_before(end, "if ( r_hiddenWindow.GetBool() )", "frameLookSampleClock = frameFlashPressClock = 0.0;", f"{context}: hidden-window receipts are not latency evidence")
    complete = function(renderer, "void idRenderSystemLocal::CompleteBackEndFrame(", context)
    require(complete, "Common_RecordFrameInputToSwap( frameLookSampleClock, frameFlashPressClock, frameSwapClock );", f"{context}: latency uses the completed frame's swap receipt")
    swap = function(renderer, "void R_SwapBuffersWithInputTiming(", context)
    require_before(swap, "GLimp_SwapBuffers();", "sys->GetClockTicks()", f"{context}: stamp after swap, not at handoff")
    require(swap, "afterSwap.presentedSequence > beforeSwap.presentedSequence", f"{context}: failed/withheld frames are not latency samples")
    require(session, "openD3_ResetPresentationThrottleStats();", f"{context}: framePacingReset clears it")
    frame = function(common, "void idCommonLocal::Frame( void )", context)
    require_before(frame, "Common_PresentationStallProbe();", "Sys_GenerateEvents();", f"{context}: the hitch lands in an ordinary frame")
    require(common, 'com_maxfps( "com_maxfps", "240"', f"{context}: 240 default cap")
    session = read("src/framework/Session.cpp")
    # Client loading and startup screens: the shared pacer, at the display's
    # refresh or a whole divisor of it, never above 90 Hz or a lower cap.
    pacer = read("src/framework/LoadingFramePacer.h")
    require(pacer, "static constexpr double MaxRateHz = 90.0;", f"{context}: loading redraw ceiling")
    require(pacer, "while ( value < capInterval - Epsilon ) {", f"{context}: loading honours a lower cap only")
    require(pacer, "static constexpr double MaxPresentationShare = 0.4;", f"{context}: loading backs off by its presentation share")
    pacifier = function(session, "void idSessionLocal::PacifierUpdate()", context)
    require(pacifier, "loadingFramePacer.Due( offerMsec )", f"{context}: level loads use the shared pacer")
    common_init = read("src/framework/Common.cpp")
    require(common_init, "initializationPacing.Due( InitializationMilliseconds() )", f"{context}: startup uses the shared pacer")
    # The dedicated server's pacifier keeps its floored 60 Hz interval.
    require(session, "static const float SESSION_MAX_BLOCKING_LOAD_REDRAW_HZ = 60.0f;", f"{context}: dedicated pacifier ceiling")
    load = function(session, "static float Session_GetBlockingLoadFrameIntervalMsec( void )", context)
    require(load, "return Max( ceilingMsec, 1000.0f / static_cast<float>( presentationCap ) );", f"{context}: dedicated pacifier honours a lower cap only")
    require(load, "return Max( ceilingMsec, common->GetUserCmdMsecFloat() );", f"{context}: uncapped dedicated pacifier at most once per tick")
    presets = read("src/framework/PerformancePreset.cpp")
    caps = {}
    # A preset row: name, machine spec, renderer class, then MSAA, post AA and the cap.
    for name, fps in re.findall(r'\{ "(\w+)", \d+, "[\w-]+",\s*\d+, \d+, (\d+),', presets):
        caps[name] = int(fps)
    expected = {"minimum": 30, "lowpower": 30, "low": 60, "performance": 60, "balanced": 120, "enhanced": 144, "quality": 144, "ultra": 240, "maximum": 240}
    if caps != expected:
        raise AssertionError(f"{context}: preset caps {caps} differ from the declared {expected}")
    require(presets, 'if(signals.steamDeck&&tier>Performance){tier=Performance;', f"{context}: Steam Deck is capped at performance without raising a lower tier")
    require(presets, 'if(!powerLimited||signals.displayRefreshHz<result.maxFps)result.maxFps=signals.displayRefreshHz;',
            f"{context}: a detected start follows the display, and a power-limited device never above its tier's cap")


def check_present_timing(device: str | None = None) -> None:
    """HF-07 presented-frame timing (VK_KHR_present_wait): opt-in, and the waiter never
    touches a retired or destroyed swapchain."""
    device = read("src/renderer/Vulkan/VulkanDevice.cpp") if device is None else device
    context = "HF-07 presented-frame timing"
    require(device, 'r_vkPresentTiming( "r_vkPresentTiming", "0", CVAR_RENDERER | CVAR_BOOL,', f"{context}: off by default")
    # VK_Device_CreateSwapchain retries once; each attempt is VK_Device_CreateSwapchainOnce,
    # whose definition follows a forward declaration
    once = "static bool VK_Device_CreateSwapchainOnce( void )"
    definition = device.find(once + " {")
    if definition < 0:
        raise AssertionError(f"Missing {once!r} definition in {context}")
    create = function(device[definition:], once, context)
    require_before(create, "VK_PresentTiming_Quiesce();", "vkCreateSwapchainKHR(", f"{context}: the waiter lets go before oldSwapchain retires")
    require_before(create, "vkCtx.swapchain = newSwapchain;", "VK_PresentTiming_Resume( newSwapchain );", f"{context}: it resumes on the new swapchain")
    destroy = function(device, "static void VK_Device_DestroySwapchainObjects( void )", context)
    if destroy.strip().splitlines()[0].strip() != "VK_PresentTiming_Quiesce();":
        raise AssertionError(f"{context}: destroying the swapchain must quiesce the waiter first")
    shutdown = function(device, "void VK_Device_Shutdown( void )", context)
    require_before(shutdown, "VK_PresentTiming_Stop();", "vkDeviceWaitIdle( vkCtx.device );", f"{context}: the waiter stops before the device goes")
    waiter = function(device, "static void VK_PresentTiming_Waiter( void )", context)
    require(waiter, "vkWaitForPresentKHR( device, swapchain, pending.id, VK_PRESENT_TIMING_WAIT_NS )", f"{context}: bounded waits")
    require_before(waiter, "lock.unlock();", "vkWaitForPresentKHR(", f"{context}: the wait runs outside the lock")
    present = read("src/renderer/Vulkan/vk_GuiExecutor.cpp")
    require(present, "const uint64_t presentId = VK_PresentTiming_NextId();", f"{context}: each present takes an id")
    require(present, "pi.pNext = &presentIds;", f"{context}: the id is chained on the present")
    require(present, "VK_PresentTiming_Presented( presentId );", f"{context}: a queued present is handed to the waiter")
    init = read("src/renderer/RenderSystem_init.cpp")
    require(init, 'cmdSystem->AddCommand( "rendererPresentTiming", R_RendererVulkanPresentTiming_f,', f"{context}: the report command")


def run() -> None:
    check_engine(read("src/framework/UsercmdGen.h"), read("src/framework/UsercmdGen.cpp"),
                 read("src/game/Game.h"), read("src/framework/Common.cpp"))


def mutations() -> None:
    """Each mutation must make the contract fail."""
    usercmd_cpp = read("src/framework/UsercmdGen.cpp")
    cases = {
        "sampler consumes mouse motion": usercmd_cpp.replace(
            "\tconst idVec3 builtAngles = viewangles;\n", "\tconst idVec3 builtAngles = viewangles;\n\tmouseDx = 0;\n", 1),
        "sampler skips the filter guard": usercmd_cpp.replace(
            "m_smooth.GetInteger() > 1 || GetMouseFilterSamples() > 0", "false", 1),
        "held rates scroll the scoreboard": usercmd_cpp.replace(
            "\t\tlookAxisY = 0.0f;\n\t}\n\tif ( !hasDedicatedLookAxis && ButtonState( UB_STRAFE ) ) {",
            "\t\tScrollScoreboard( 1 );\n\t}\n\tif ( !hasDedicatedLookAxis && ButtonState( UB_STRAFE ) ) {", 1),
        "late look takes the gyro motion": usercmd_cpp.replace(
            "GyroLookActive() && Sys_GetGyroLook( gyroYaw, gyroPitch, false )",
            "GyroLookActive() && Sys_GetGyroLook( gyroYaw, gyroPitch, true )", 1),
        "late look advances the turn boost": usercmd_cpp.replace(
            "StickLookRate( axes, false, boostPreview, stickYawRate, stickPitchRate )",
            "StickLookRate( axes, false, turnBoost, stickYawRate, stickPitchRate )", 1),
        "stick turning slows while walking": usercmd_cpp.replace(
            "\t\tconst float zoomScale = GetZoomLookSensitivityScale();\n",
            "\t\tconst float zoomScale = GetZoomLookSensitivityScale() * ( IsRunButtonActive() ? 1.0f : 0.66f );\n", 1),
    }
    for name, mutated in cases.items():
        if mutated == usercmd_cpp:
            raise AssertionError(f"mutation did not apply: {name}")
        try:
            check_engine(read("src/framework/UsercmdGen.h"), mutated, read("src/game/Game.h"), read("src/framework/Common.cpp"))
        except AssertionError:
            continue
        raise AssertionError(f"mutation survived: {name}")
    common = read("src/framework/Common.cpp")
    for name, mutated in {
        "minimized windows present uncapped": common.replace(
            "opend3::PresentationCapForWindow( com_maxfps.GetInteger(), Common_IsGameWindowShown() || !com_hiddenWindowCap.GetBool() )",
            "opend3::PresentationCapForWindow( com_maxfps.GetInteger(), true )", 1),
        "the limiter spins a fixed slice": common.replace(
            "? opend3::LimiterSpinMsec( commonLimiterOversleep )", "? opend3::LegacyLimiterSpinMsec( frameMsec )", 1),
    }.items():
        if mutated == common:
            raise AssertionError(f"mutation did not apply: {name}")
        try:
            check_frame_rate_policy(mutated)
        except AssertionError:
            continue
        raise AssertionError(f"mutation survived: {name}")
    device = read("src/renderer/Vulkan/VulkanDevice.cpp")
    mutated = device.replace("\tVK_PresentTiming_Quiesce();\n\tconst VkResult res = vkCreateSwapchainKHR(",
                             "\tconst VkResult res = vkCreateSwapchainKHR(", 1)
    if mutated == device:
        raise AssertionError("mutation did not apply: the waiter keeps a retiring swapchain")
    try:
        check_present_timing(mutated)
    except AssertionError:
        pass
    else:
        raise AssertionError("mutation survived: the waiter keeps a retiring swapchain")
    print("presentation_hf_contract mutations: 9 rejected")


def main() -> None:
    run()
    if "--mutations" in sys.argv[1:]:
        mutations()
    print("presentation_hf_contract: ok")


if __name__ == "__main__":
    main()
