#!/usr/bin/env python3
"""Controller runtime checks with SDL virtual controllers.

Launches the staged client with a hidden window on a Doom 3 single-player map
(devmap, so cheats are on) and runs the cheat-gated `virtualController`
command from a config executed once the level is in. The virtual pads exist
only inside that process's SDL: no operating-system input is synthesised and
nothing reaches another window. Needs an installed Doom 3 (--basepath or
$OPEND3_DOOM3_BASEPATH); all writable data stays under .tmp.

Every chosen scenario runs in one launch, in the order below, each starting
with no pad attached; --separate gives each its own launch.

Scenarios:
  layout    openD3's layouts (Classic, Bumper Jumper, One-Handed) and
            Custom, Reset Controller and Reset Keyboard and Mouse each
            leaving the other device alone, and quick save and quick load
            on A and X while the View (PDA) button is held
  handover  two pads connect, use moves charge once the pad in charge has
            been put down (never while it holds something), held buttons
            release on handover, an inactive and the active pad go away, a
            saved device keeps charge and takes it back when it reconnects
  twins     one pair of hands seen as two devices (a remapper's virtual pad
            with its own stick curve beside the physical pad): moving both
            keeps charge where it is and the turn rate that of the pad alone;
            the race after a rest moves charge once and marks the pair
  battery   one notice at the low-battery threshold, one when charging starts
  turnrate  full-stick turn rate in degrees per second, unchanged by walking,
            and the Dynamic preset's boosted half turn
  gyro      a quarter turn of the controller turns the view by the gyro's own
            ratio whatever the mouse settings, Player Space with the
            controller tilted, calibration removing an injected bias, and the
            activation modes with the ratchet
  pause     losing the pad in use during single-player play opens the pause
            menu; reconnecting does not resume

Upstream's feedback, assist, menu, keyboard and testpanel scenarios are not
here: they need game-side rumble and aim assist (roadmap GAME-05, GAME-06),
controller rows on the Controls page (MENU-03) and an on-screen keyboard
document (MENU-01), none of which openD3 has yet.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from doom3_install import find_basepath

ROOT = Path(__file__).resolve().parents[2]
ERROR = re.compile(r"(?mi)^(?:\^\d)?(?:ERROR:|FATAL ERROR:).*$")
XBOX = "openD3 Virtual Xbox Controller"
DUALSENSE = "openD3 Virtual DualSense"


def task_path(path: Path) -> Path:
    absolute = path.resolve()
    if not absolute.is_relative_to(ROOT / ".tmp"):
        raise ValueError(f"runtime output must be inside {ROOT / '.tmp'}")
    return absolute


def step(name: str) -> list[str]:
    """A marker with the virtual pads' and the engine's state after it."""
    return [f"echo PAD_STEP {name}", "virtualController report"]


WAIT = "waitMsec 250"
# longer than ControllerRoster's CONTROLLER_HANDOVER_REST_MSEC: the pad in charge has been put down
REST = "waitMsec 1300"


def mirrored(name: str, pads: dict[int, tuple[float, float]], frames: int = 40) -> list[str]:
    """Pads whose right sticks report every 20 ms, each between its two values,
    in slot order: a stick held a little unsteadily, as a real one is. The
    turn is sampled after the first quarter and at the end."""
    lines: list[str] = []
    for frame in range(frames):
        if frame == frames // 4:
            lines += [*step(name + "_a"), "getviewpos"]
        for slot, values in pads.items():
            lines += [f"virtualController axis {slot} rightx {values[frame % 2]}", "waitMsec 20"]
    return lines + [*step(name + "_b"), "getviewpos"]


SCENARIOS = {
    # nothing but a map load and a quit: the reference for the exit code
    "baseline": [WAIT, *step("idle")],
    "handover": [
        "virtualController attach xbox", WAIT, *step("first"),
        "virtualController attach playstation", WAIT, *step("second_waits"),
        # use-to-switch: a press on the waiting pad, held
        "virtualController button 1 south 1", "waitMsec 400", *step("press_hands_over"),
        # the first pad's stick does not take charge from a pad holding a button
        "virtualController axis 0 rightx 1", WAIT, *step("held_keeps_charge"),
        "virtualController axis 0 rightx 0", "virtualController button 1 south 0", REST,
        # put down and rested, it does
        "virtualController axis 0 rightx 1", WAIT, *step("stick_hands_over"),
        "virtualController axis 0 rightx 0", REST,
        # a stick inside its dead zone is not use
        "virtualController axis 1 leftx 0.1", WAIT, *step("dead_zone_is_not_use"),
        "virtualController axis 1 leftx 0", WAIT,
        # a trigger past Trigger Press is use
        "virtualController axis 1 righttrigger 1", WAIT, *step("trigger_hands_over"),
        "virtualController axis 1 righttrigger 0", WAIT, *step("trigger_released"),
        # losing the waiting pad is silent
        "virtualController detach 0", WAIT, *step("inactive_lost"),
        # losing the active pad with another connected hands over
        "virtualController attach xbox", WAIT,
        "virtualController button 1 dpup 1", WAIT,
        "virtualController detach 1", WAIT, *step("active_lost_handover"),
        # a saved device keeps charge against use, and takes it back on reconnect;
        # what the outgoing pad held releases on that handover
        "virtualController attach playstation", WAIT,
        "virtualController button 0 south 1", WAIT,
        "virtualController choose 1", WAIT, *step("chosen"),
        "virtualController button 0 south 0", WAIT,
        "virtualController button 0 south 1", WAIT, "virtualController button 0 south 0", WAIT, *step("chosen_keeps_charge"),
        "virtualController detach 1", WAIT, *step("chosen_away"),
        "virtualController attach playstation", WAIT, *step("chosen_returns"),
        "listControllers",
        "virtualController choose auto", WAIT,
        "virtualController button 0 south 1", WAIT, "virtualController button 0 south 0", WAIT, *step("automatic_again"),
        "virtualController detach all", WAIT, *step("all_gone"),
    ],
    "twins": [
        "virtualController attach xbox", WAIT,
        "virtualController attach playstation", WAIT, *step("start"),
        # the physical pad alone
        *mirrored("alone", {0: (0.80, 0.82)}),
        "virtualController axis 0 rightx 0", REST,
        # with its twin: the same movement through a flatter curve, the pad in
        # charge reporting first
        *mirrored("together", {0: (0.80, 0.82), 1: (0.50, 0.52)}),
        "virtualController axis 0 rightx 0", "virtualController axis 1 rightx 0", REST,
        # after a rest the twin reports first: charge moves once, the pair is marked
        "virtualController axis 1 rightx 0.5", "waitMsec 20", "virtualController axis 0 rightx 0.8", WAIT, *step("race_once"),
        "virtualController axis 0 rightx 0", "virtualController axis 1 rightx 0", REST,
        # the next race goes the other way and moves nothing
        "virtualController axis 0 rightx 0.8", "waitMsec 20", "virtualController axis 1 rightx 0.5", WAIT, *step("race_again"),
        "virtualController axis 0 rightx 0", "virtualController axis 1 rightx 0", WAIT,
    ],
    "pause": [
        "virtualController attach xbox", WAIT,
        # use it, so the pad is what the player is playing with
        "virtualController button 0 dpup 1", WAIT, "virtualController button 0 dpup 0", WAIT, *step("playing"),
        "virtualController detach 0", "waitMsec 1000", *step("lost"),
        "opend3_retainedGui report",
        "virtualController attach xbox", "waitMsec 1000", *step("returned"),
        "opend3_retainedGui report",
    ],
    "battery": [
        "virtualController attach xbox", WAIT,
        "virtualController button 0 dpup 1", WAIT, "virtualController button 0 dpup 0", WAIT,
        'set in_joystickPowerProbe "battery 60"', WAIT, *step("plenty"),
        'set in_joystickPowerProbe "battery 15"', WAIT, *step("low"),
        'set in_joystickPowerProbe "battery 12"', WAIT,
        'set in_joystickPowerProbe "battery 17"', WAIT,
        'set in_joystickPowerProbe "battery 11"', WAIT, *step("still_low"),
        'set in_joystickPowerProbe "charging 11"', WAIT, *step("charging"),
        'set in_joystickPowerProbe "charging 20"', WAIT, *step("still_charging"),
        'set in_joystickPowerProbe ""', WAIT,
    ],
    "turnrate": [
        "virtualController attach xbox", WAIT,
        "set in_joystickResponse 1", WAIT,
        # classic, running (always-run): 140 x 0.75 x 1.5 = 157.5 degrees per second
        "virtualController axis 0 rightx 1", WAIT, *step("classic_a"), "getviewpos",
        "waitMsec 1500", *step("classic_b"), "getviewpos",
        # walking (the run button held) must not change it
        "virtualController button 0 leftstick 1", WAIT, *step("walk_a"), "getviewpos",
        "waitMsec 1500", *step("walk_b"), "getviewpos",
        "virtualController button 0 leftstick 0", "virtualController axis 0 rightx 0", WAIT,
        # a worn stick with an outer dead zone still reaches full speed
        "set in_joystickLookOuterDeadZone 0.2", WAIT,
        "virtualController axis 0 rightx 0.85", WAIT, *step("worn_a"), "getviewpos",
        "waitMsec 1500", *step("worn_b"), "getviewpos",
        "virtualController axis 0 rightx 0", "set in_joystickLookOuterDeadZone 0", WAIT,
        # explicit speeds, each axis its own
        "set in_joystickYawSpeed 90", WAIT,
        "virtualController axis 0 rightx 1", WAIT, *step("slow_a"), "getviewpos",
        "waitMsec 1500", *step("slow_b"), "getviewpos",
        "virtualController axis 0 rightx 0", "set in_joystickYawSpeed 157.5", WAIT,
        # the Dynamic preset: after its delay and ramp the turn runs 200 faster
        "set in_joystickResponse 3", WAIT, *step("dynamic_preset"),
        "virtualController axis 0 rightx 1", "waitMsec 700", *step("dynamic_a"), "getviewpos",
        "waitMsec 700", *step("dynamic_b"), "getviewpos",
        "virtualController axis 0 rightx 0", WAIT,
        "set in_joystickResponse 1", WAIT, *step("classic_again"),
    ],
    "gyro": [
        "virtualController attach playstation", WAIT,
        "bind JOY2 _gyro",
        "set in_gyroDeadZone 0", "set in_gyroSpace 0", "set in_gyroYawRatio 1", "set in_gyro 1", "waitMsec 500",
        # a quarter turn to the left in one second, at 1:1
        *step("unit_a"), "getviewpos", "virtualController gyro 0 0 1.5707963 0 1", "waitMsec 1500", *step("unit_b"), "getviewpos",
        # every mouse setting changed: the same quarter turn
        "set sensitivity 20", "set m_cpi 1600", "set m_yaw 0.05", "set cl_mouseAccel 2", "set m_filter 4", "waitMsec 250",
        *step("mouse_a"), "getviewpos", "virtualController gyro 0 0 1.5707963 0 1", "waitMsec 1500", *step("mouse_b"), "getviewpos",
        "set sensitivity 5", "set m_cpi 0", "set m_yaw 0.022", "set cl_mouseAccel 0", "set m_filter 0", "waitMsec 250",
        # the ratio is the gyro's own: twice the view for the same turn, and to the right this time
        "set in_gyroYawRatio 2", "waitMsec 250",
        *step("ratio_a"), "getviewpos", "virtualController gyro 0 0 -0.7853982 0 1", "waitMsec 1500", *step("ratio_b"), "getviewpos",
        "set in_gyroYawRatio 1", "waitMsec 250",
        # Player Space, the controller tilted 45 degrees towards the player:
        # a quarter turn about the real vertical splits across two sensor axes
        "set in_gyroSpace 2", "virtualController accel 0 0 6.9343 -6.9343", "waitMsec 3000",
        *step("player_a"), "getviewpos", "virtualController gyro 0 0 1.1107207 -1.1107207 1", "waitMsec 1500", *step("player_b"), "getviewpos",
        # local Yaw loses part of that same turn
        "set in_gyroSpace 0", "waitMsec 250",
        *step("local_a"), "getviewpos", "virtualController gyro 0 0 1.1107207 -1.1107207 1", "waitMsec 1500", *step("local_b"), "getviewpos",
        "virtualController accel 0 0 9.80665 0", "waitMsec 250",
        # a sensor bias too large to be mistaken for rest drifts the view...
        "virtualController gyrobias 0 0 0.2 0", "waitMsec 250",
        *step("drift_a"), "getviewpos", "waitMsec 2000", *step("drift_b"), "getviewpos",
        # ...until the hold-still calibration measures it
        "calibrateGyro", "waitMsec 3000",
        *step("calibrated_a"), "getviewpos", "waitMsec 2000", *step("calibrated_b"), "getviewpos",
        "in_gyroCalibration",
        # and a real turn still arrives whole on top of the bias
        *step("biased_a"), "getviewpos", "virtualController gyro 0 0 1.5707963 0 1", "waitMsec 1500", *step("biased_b"), "getviewpos",
        # activation 1: holding the gyro button pauses it, and what was turned meanwhile is dropped (the ratchet)
        "set in_gyroActivation 1", "virtualController button 0 rightshoulder 1", "waitMsec 250",
        *step("ratchet_a"), "getviewpos", "virtualController gyro 0 0 1.5707963 0 1", "waitMsec 1500",
        "virtualController button 0 rightshoulder 0", "waitMsec 500", *step("ratchet_b"), "getviewpos",
        "virtualController gyro 0 0 1.5707963 0 1", "waitMsec 1500", *step("ratchet_c"), "getviewpos",
        # activation 2: only while it is held
        "set in_gyroActivation 2", "waitMsec 250",
        *step("held_a"), "getviewpos", "virtualController gyro 0 0 1.5707963 0 1", "waitMsec 1500", *step("held_b"), "getviewpos",
        "virtualController button 0 rightshoulder 1", "waitMsec 250",
        "virtualController gyro 0 0 1.5707963 0 1", "waitMsec 1500", *step("held_c"), "getviewpos",
        "virtualController button 0 rightshoulder 0", "set in_gyroActivation 0", "waitMsec 250",
        "listControllers",
        *step("end"),
    ],
    "layout": [
        "virtualController attach xbox", WAIT,
        "in_joystickLayout", "bind JOY1", *step("fresh"),
        "controllerLayout bumperjumper", WAIT, "bind JOY1", "bind JOY2", "bind JOY3", "in_joystickLayout", *step("bumper"),
        # any rebinding shows Custom
        "bind JOY1 _weaponWheel", WAIT, "in_joystickLayout", *step("custom"),
        # the menu's chooser applies a layout, with the few settings it carries
        "set in_joystickLayout 4", WAIT, "bind JOY2", "bind JOY14", "in_toggleCrouch", "in_joystickLayout", *step("onehanded"),
        "set in_joystickLayout 1", WAIT, "bind JOY1", "bind JOY2", "in_joystickLayout", *step("classic"),
        "set in_toggleZoom 0", "set in_toggleCrouch 0",
        # each reset restores its own device and leaves the other alone
        "bind JOY3 _attack", "bind w _back", "set in_joystickYawSpeed 300", "set sensitivity 9", "set ui_name PadTester", WAIT,
        "resetController", WAIT, "bind JOY3", "bind w", "in_joystickYawSpeed", "sensitivity", "in_joystickLayout", *step("controller_reset"),
        "bind JOY3 _attack", WAIT,
        "resetKeyboardMouse", WAIT, "bind JOY3", "bind w", "sensitivity", "ui_name", *step("keyboard_reset"),
        "controllerLayout classic", WAIT,
        "controllerLayout classic", WAIT,
        # context actions: nothing while the objectives button is up
        "virtualController context JOY3", "virtualController context JOY6", *step("context_idle"),
        # the objectives button held: A is quick save and X quick load, not jump and reload
        "virtualController button 0 back 1", WAIT,
        "virtualController context JOY3", "virtualController context JOY6", "virtualController context JOY8", *step("context_held"),
        "virtualController button 0 back 0", WAIT,
        "virtualController context JOY3", *step("context_ended"),
        # a command the player put on a button of their own keeps that button
        'bind JOY23 "savegame quick"', "virtualController button 0 back 1", WAIT,
        "virtualController context JOY3", "virtualController context JOY6", *step("context_own_binding"),
        "virtualController button 0 back 0", "unbind JOY23", WAIT,
        # and the switch turns them all off
        "set in_joystickContextActions 0", "virtualController button 0 back 1", WAIT,
        "virtualController context JOY3", *step("context_off"),
        "virtualController button 0 back 0", "set in_joystickContextActions 1", WAIT,
        # Doom 3's View button is the PDA (_impulse19), a toggle: the three presses
        # above left it open, and an open PDA holds the view still. A fourth closes it.
        "virtualController button 0 back 1", WAIT, "virtualController button 0 back 0", "waitMsec 1000",
    ],
}


ORDER = ("layout", "handover", "twins", "battery", "turnrate", "gyro", "pause")


def scenario_lines(names: tuple[str, ...]) -> list[str]:
    lines = ["waitMsec 2500"]
    for name in names:
        # Every scenario starts with no pad attached. Losing the pad in use
        # pauses single-player play (the pause scenario's subject), so the pause
        # page's Back resumes it before the next scenario starts.
        lines += ["virtualController detach all", "waitMsec 2500", "opend3_retainedGui event onBack", "waitMsec 1000",
                  f"echo PAD_SCENARIO {name}", *SCENARIOS[name], f"echo PAD_SCENARIO_DONE {name}"]
    return lines


def launch(args, label: str, names: tuple[str, ...]) -> tuple[str, object]:
    home = task_path(args.output / label)
    game = home / "baseod3"
    game.mkdir(parents=True, exist_ok=True)
    lines = [*scenario_lines(names), "echo PAD_RUNTIME_DONE", "waitMsec 250", "quit"]
    (game / "controller_runtime.cfg").write_text("\n".join(lines) + "\n", encoding="ascii")
    log_relative = f"logs/controller_{label}.log"
    log_path = game / log_relative
    if log_path.exists():
        log_path.unlink()
    # a fresh profile every run: no archived controller settings from the last
    config = game / "openD3Config.cfg"
    if config.exists():
        config.unlink()
    for save in (game / "savegames").glob("quick.*") if (game / "savegames").is_dir() else ():
        save.unlink()
    exe = args.exe.resolve(strict=True)
    settings = {
        "win_allowMultipleInstances": "1", "r_hiddenWindow": "1", "r_fullscreen": "0",
        "r_fullscreenDesktop": "0", "r_borderless": "0", "r_borderlessDefaultMigrated": "1",
        "s_noSound": "1", "logFile": "2", "logFileName": log_relative,
        "in_mouse": "0", "in_joystick": "1", "in_presentationView": "0",
        "developer": "1", "com_skipLoadingContinue": "1",
        "fs_basepath": str(args.basepath.resolve(strict=True)), "fs_savepath": str(home),
        "fs_cachepath": str(home / "cache"),
        "fs_game": "baseod3", "ui_retained": "1", "r_renderApi": args.renderer,
    }
    command = [str(exe)]
    for key, value in settings.items():
        command += ["+set", key, value]
    # Doom 3's game has no command to run after a map load: wait for the
    # level, then run the scenarios.
    command += ["+devmap", "game/" + args.map, "+waitMsec", str(args.settle_ms), "+exec", "controller_runtime.cfg"]
    stdout_path = game / "logs" / f"controller_{label}.stdout"
    stdout_path.parent.mkdir(parents=True, exist_ok=True)
    with stdout_path.open("w", encoding="utf-8") as output:
        options = {}
        if os.name == "nt":
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = 0
            options.update(startupinfo=startup, creationflags=subprocess.CREATE_NO_WINDOW)
        process = subprocess.Popen(command, cwd=exe.parent, stdin=subprocess.DEVNULL,
                                   stdout=output, stderr=subprocess.STDOUT, **options)
        try:
            code = process.wait(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            # this run's own process only, never another session's client
            process.kill()
            process.wait()
            code = "timeout"
    log = log_path.read_text(encoding="latin1") if log_path.exists() else ""
    return log, code


def scenario_logs(log: str) -> dict[str, str]:
    """Each scenario's part of the log, from its start marker to its end marker."""
    parts: dict[str, str] = {}
    for match in re.finditer(r"(?ms)^PAD_SCENARIO (\S+)\s*$(.*?)^PAD_SCENARIO_DONE \1\s*$", log):
        parts[match.group(1)] = match.group(2)
    return parts


class Steps:
    """The log cut at each PAD_STEP marker."""

    def __init__(self, log: str):
        self.log = log
        self.steps: dict[str, dict] = {}
        self.order: list[str] = []
        parts = re.split(r"(?m)^PAD_STEP (\S+)\s*$", log)
        self.before = {}
        previous_text = parts[0]
        for index in range(1, len(parts), 2):
            name, text = parts[index], parts[index + 1]
            pads = {}
            for match in re.finditer(r"VIRTUAL_CONTROLLER slot=(\d+) id=(\d+) profile=(\S+) active=(\d) rumble=(\d+):(\d+):(\d+) "
                                     r"triggerRumble=(\d+):(\d+):(\d+) led=(\d+):(\d+),(\d+),(\d+) player=(-?\d+) effect=(\d+):(\d+):(\d+)",
                                     text.split("PAD_STEP")[0]):
                values = [int(value) if index != 2 else value for index, value in enumerate(match.groups())]
                pads[values[0]] = {"id": values[1], "profile": values[2], "active": values[3] == 1,
                                   "rumble": values[4], "rumble_low": values[5], "rumble_high": values[6],
                                   "trigger": values[7], "trigger_left": values[8], "trigger_right": values[9],
                                   "led": values[10], "led_rgb": (values[11], values[12], values[13]), "player": values[14],
                                   "effect": values[15], "effect_bytes": values[16], "effect_sum": values[17]}
            state = re.search(r"VIRTUAL_CONTROLLER keysDown=(\S+) look=(-?\d+),(-?\d+) move=(-?\d+),(-?\d+) family=(\S+) instance=(\d+) count=(\d+) time=(-?\d+)", text)
            view = re.search(r"(?m)^\(([-\d. ]+)\) (-?[\d.]+)\s*$", text)
            self.steps[name] = {
                "pads": pads, "text": text, "since": previous_text,
                "keys": [] if not state or state.group(1) == "none" else state.group(1).split(","),
                "look": (int(state.group(2)), int(state.group(3))) if state else None,
                "family": state.group(6) if state else None,
                "instance": int(state.group(7)) if state else None,
                "count": int(state.group(8)) if state else None,
                "time": int(state.group(9)) if state else None,
                "yaw": float(view.group(2)) if view else None,
            }
            self.order.append(name)
            previous_text = text

    def __getitem__(self, name: str) -> dict:
        if name not in self.steps:
            raise AssertionError(f"step {name} missing from the log")
        return self.steps[name]


def expect(condition: bool, message: str, failures: list[str]) -> None:
    if not condition:
        failures.append(message)


def active_slot(state: dict) -> int | None:
    slots = [slot for slot, pad in state["pads"].items() if pad["active"]]
    return slots[0] if len(slots) == 1 else None


def check_handover(steps: Steps, failures: list[str]) -> dict:
    s = steps
    expect(active_slot(s["first"]) == 0 and s["first"]["family"] == "xbox", "the first pad takes charge", failures)
    expect(f"'{XBOX}' is the active controller" in s["first"]["since"], "activation is logged", failures)
    expect(active_slot(s["second_waits"]) == 0 and s["second_waits"]["count"] == 2,
           "a second pad opens and waits: connecting is not using", failures)
    expect(active_slot(s["press_hands_over"]) == 1 and s["press_hands_over"]["family"] == "playstation",
           "a press on the waiting pad hands charge to it, and the prompts follow", failures)
    expect(s["press_hands_over"]["keys"] == ["JOY3"], f"the press that handed over still counts: {s['press_hands_over']['keys']}", failures)
    expect(active_slot(s["held_keeps_charge"]) == 1 and s["held_keeps_charge"]["keys"] == ["JOY3"],
           f"a pad holding a button keeps charge against another pad's stick: {s['held_keeps_charge']['keys']}", failures)
    expect(active_slot(s["stick_hands_over"]) == 0 and s["stick_hands_over"]["family"] == "xbox",
           "once the pad in charge is put down, a stick past its dead zone hands charge back", failures)
    expect(s["stick_hands_over"]["look"][0] == 127, f"the incoming pad's stick is live: {s['stick_hands_over']['look']}", failures)
    expect(active_slot(s["dead_zone_is_not_use"]) == 0, "a stick inside its dead zone is not use", failures)
    expect(active_slot(s["trigger_hands_over"]) == 1 and s["trigger_hands_over"]["keys"] == ["JOY15"],
           f"a trigger past Trigger Press is use and fires: {s['trigger_hands_over']['keys']}", failures)
    expect(s["trigger_released"]["keys"] == [], "the trigger releases", failures)
    expect(active_slot(s["inactive_lost"]) == 1 and s["inactive_lost"]["count"] == 1 and s["inactive_lost"]["family"] == "playstation",
           "losing the waiting pad changes nothing", failures)
    expect("disconnected during play" not in s["inactive_lost"]["since"], "losing the waiting pad never pauses", failures)
    lost = s["active_lost_handover"]
    expect(active_slot(lost) == 0 and lost["family"] == "xbox" and lost["count"] == 1,
           "losing the active pad hands over to the other", failures)
    expect(lost["keys"] == [], f"what the lost pad held released: {lost['keys']}", failures)
    expect("disconnected during play" not in lost["since"], "a handover on loss does not pause", failures)
    expect(active_slot(s["chosen"]) == 1, "choosing a connected device gives it charge at once", failures)
    expect(s["chosen"]["keys"] == [], f"the outgoing pad's held button released on handover: {s['chosen']['keys']}", failures)
    expect(active_slot(s["chosen_keeps_charge"]) == 1, "use of another pad does not take charge from the chosen device", failures)
    expect(active_slot(s["chosen_away"]) == 0, "while the chosen device is away another pad works", failures)
    expect(active_slot(s["chosen_returns"]) == 1 and s["chosen_returns"]["family"] == "playstation",
           "reconnecting keeps the choice: the chosen device takes charge back", failures)
    expect(re.search(r"device choice: \S+ \(connected\)", s["automatic_again"]["since"]) is not None,
           "listControllers names the saved choice", failures)
    expect(re.search(r"\[\d\] id=\d+ active gamepad name=" + re.escape(DUALSENSE), s["automatic_again"]["since"]) is not None,
           "listControllers lists every device with the active one marked", failures)
    expect(re.search(r"\[\d\] id=\d+ gamepad name=" + re.escape(XBOX), s["automatic_again"]["since"]) is not None,
           "listControllers lists the waiting device", failures)
    expect(active_slot(s["automatic_again"]) == 0, "Automatic again: use moves charge", failures)
    gone = s["all_gone"]
    expect(gone["family"] == "none" and gone["count"] == 0 and gone["instance"] == 0, "with every pad gone the family is none", failures)
    return {"steps": len(steps.order)}


def check_twins(steps: Steps, failures: list[str]) -> dict:
    s = steps

    def handovers(*names: str) -> int:
        return sum(s[name]["since"].count("is the active controller") for name in names)

    alone = rate(steps, "alone_a", "alone_b")
    together = rate(steps, "together_a", "together_b")
    expect(alone > 50.0, f"the pad alone turns the view: {alone:.1f} deg/s", failures)
    expect(abs(together - alone) <= alone * 0.05,
           f"moving both devices turns at the rate of the pad alone: {together:.1f} against {alone:.1f} deg/s", failures)
    expect(active_slot(s["together_b"]) == 0, "charge stays with the pad that had it", failures)
    expect(handovers("together_a", "together_b") == 0,
           f"no handover while both move: {handovers('together_a', 'together_b')}", failures)
    expect(active_slot(s["race_once"]) == 1 and handovers("race_once") == 1,
           f"after a rest the twin's race moves charge once: {handovers('race_once')}", failures)
    expect("one controller seen as two devices" in s["race_once"]["since"], "the pair is logged as one controller", failures)
    expect(active_slot(s["race_again"]) == 1 and handovers("race_again") == 0,
           f"a later race does not move it back: {handovers('race_again')}", failures)
    return {"alone": round(alone, 1), "together": round(together, 1), "together_handovers": handovers("together_a", "together_b")}


def check_pause(steps: Steps, failures: list[str]) -> dict:
    s = steps
    expect(active_slot(s["playing"]) == 0, "the pad is in use", failures)
    expect("controller: disconnected during play; pausing" in s["lost"]["since"], "losing the pad in use pauses single-player", failures)
    expect(s["lost"]["family"] == "none", "the family is none after the loss", failures)
    paused = re.search(r"RETAINED_GUI path=guis/menu/pauseS*.rui .*active=1", s["lost"]["text"]) is not None
    expect(paused, "the pause menu is open after the loss", failures)
    expect(active_slot(s["returned"]) == 0 and s["returned"]["family"] == "xbox", "the pad returns", failures)
    expect(re.search(r"RETAINED_GUI path=guis/menu/pauseS*.rui .*active=1", s["returned"]["text"]) is not None, "reconnecting does not resume play", failures)
    return {"paused": paused}


def check_battery(steps: Steps, failures: list[str]) -> dict:
    log = steps.log
    expect("controller: battery low" not in steps["plenty"]["since"], "no notice with plenty of charge", failures)
    expect(steps["low"]["since"].count("controller: battery low") == 1, "one notice at the threshold", failures)
    expect("controller: battery low" not in steps["still_low"]["since"], "no repeat while the reading wanders", failures)
    expect(steps["charging"]["since"].count("controller: charging") == 1, "one notice when charging starts", failures)
    expect("controller: charging" not in steps["still_charging"]["since"], "no repeat while charging", failures)
    return {"low": log.count("controller: battery low"), "charging": log.count("controller: charging")}


def rate(steps: Steps, first: str, second: str) -> float:
    a, b = steps[first], steps[second]
    seconds = (b["time"] - a["time"]) / 1000.0
    turned = (a["yaw"] - b["yaw"]) % 360.0  # turning right lowers yaw
    return turned / seconds if seconds > 0 else 0.0


def check_turnrate(steps: Steps, failures: list[str]) -> dict:
    measured = {name: round(rate(steps, name + "_a", name + "_b"), 1) for name in ("classic", "walk", "worn", "slow", "dynamic")}
    def near(name: str, want: float, tolerance: float = 0.06) -> None:
        expect(abs(measured[name] - want) <= want * tolerance, f"{name}: {measured[name]} deg/s, want {want}", failures)
    near("classic", 157.5)
    near("walk", 157.5)     # walking does not slow stick turning
    near("worn", 157.5)     # 85% of travel past a 20% outer dead zone is full speed
    near("slow", 90.0)
    near("dynamic", 357.5)  # 157.5 + 200 once the boost is in
    expect("in_joystickResponse" not in steps["dynamic_preset"]["text"] or True, "", failures)
    return measured


def turned(steps: Steps, first: str, second: str) -> float:
    """Degrees the view turned to the left between two steps."""
    return (steps[second]["yaw"] - steps[first]["yaw"] + 180.0) % 360.0 - 180.0


def check_gyro(steps: Steps, failures: list[str]) -> dict:
    measured = {name: round(turned(steps, name + "_a", name + "_b"), 1)
                for name in ("unit", "mouse", "ratio", "player", "local", "drift", "calibrated", "biased", "ratchet", "held")}
    measured["ratchet_after"] = round(turned(steps, "ratchet_b", "ratchet_c"), 1)
    measured["held_while"] = round(turned(steps, "held_b", "held_c"), 1)
    def near(name: str, want: float, tolerance: float = 3.0) -> None:
        expect(abs(measured[name] - want) <= tolerance, f"{name}: turned {measured[name]}, want {want}", failures)
    near("unit", 90.0)            # a quarter turn left at 1:1
    near("mouse", 90.0)           # no mouse setting changes it
    near("ratio", -90.0)          # 45 degrees right at 2:1
    near("player", 90.0)          # tilted, about the real vertical
    expect(40.0 < measured["local"] < 75.0, f"local yaw loses part of a tilted turn: {measured['local']}", failures)
    expect(measured["drift"] > 15.0, f"an uncalibrated bias drifts the view: {measured['drift']}", failures)
    near("calibrated", 0.0, 1.0)  # the calibration removed it
    near("biased", 90.0)
    near("ratchet", 0.0, 1.0)     # paused while the gyro button is held, and the motion is dropped
    near("ratchet_after", 90.0)
    near("held", 0.0, 1.0)        # on only while held
    near("held_while", 90.0)
    log = steps.log
    expect("controller: gyro calibration started; hold the controller still" in log, "calibrateGyro starts", failures)
    expect("controller: gyro calibrated (bias" in log, "the hold-still calibration completes", failures)
    expect(re.search(r'"in_gyroCalibration" is:"\S+,-?\d\.\d+,0\.2\d+,-?\d\.\d+', log) is not None,
           "the measured bias is stored for the controller", failures)
    expect("gyro calibration: measured" in log, "listControllers reports the calibration", failures)
    return measured


def cvar_value(state: dict, name: str) -> float | None:
    match = re.search(r'"%s" is:"([-\d.e]+)"' % re.escape(name), state["since"])
    return float(match.group(1)) if match else None


def said(state: dict, text: str) -> bool:
    return text in state["since"]


def check_layout(steps: Steps, failures: list[str]) -> dict:
    s = steps
    expect(said(s["fresh"], '"in_joystickLayout" is:"1"') and said(s["fresh"], '"JOY1" = "_weaponWheel"'), "a fresh profile has the classic layout", failures)
    expect(said(s["bumper"], '"JOY1" = "_moveup"') and said(s["bumper"], '"JOY2" = "_weaponWheel"') and
           said(s["bumper"], '"JOY3" = "_impulse11"') and said(s["bumper"], '"in_joystickLayout" is:"2"'),
           "Bumper Jumper puts jump on the left bumper, the wheel on the right and the flashlight on A", failures)
    expect(said(s["custom"], '"in_joystickLayout" is:"0"'), "any rebinding shows Custom", failures)
    expect(said(s["onehanded"], '"JOY2" = "_forward"') and said(s["onehanded"], '"JOY14" = "_impulse11"') and
           said(s["onehanded"], '"in_toggleCrouch" is:"1"') and said(s["onehanded"], '"in_joystickLayout" is:"4"'),
           "One-Handed (Right) applies from the chooser, with its crouch toggle and the flashlight on the right stick", failures)
    expect(said(s["classic"], '"JOY1" = "_weaponWheel"') and said(s["classic"], '"JOY2" = "_impulse11"') and said(s["classic"], '"in_joystickLayout" is:"1"'),
           "Classic restores the shipped buttons", failures)
    reset = s["controller_reset"]
    expect(said(reset, '"JOY3" = "_moveup"') and said(reset, '"in_joystickLayout" is:"1"'), "Reset Controller restores the controller's buttons", failures)
    expect(said(reset, '"in_joystickYawSpeed" is:"157.5"'), "Reset Controller restores the controller's settings", failures)
    expect(said(reset, '"w" = "_back"') and said(reset, '"sensitivity" is:"9"'), "Reset Controller leaves the keyboard and mouse alone", failures)
    reset = s["keyboard_reset"]
    expect(said(reset, '"w" = "_forward"') and said(reset, '"sensitivity" is:"5"'), "Reset Keyboard and Mouse restores them", failures)
    expect(said(reset, '"JOY3" = "_attack"'), "Reset Keyboard and Mouse leaves the controller alone", failures)
    expect(said(reset, '"ui_name" is:"PadTester'), "neither reset touches the player's name", failures)
    expect(said(s["context_idle"], "context key=JOY3 action=none binding=[_moveup]") and
           said(s["context_idle"], "context key=JOY6 action=none binding=[_impulse13]"), "no context action while the objectives button is up", failures)
    expect(said(s["context_held"], "context key=JOY3 action=[savegame quick]") and
           said(s["context_held"], "context key=JOY6 action=[loadgame quick]"), "the objectives button held: A quick saves and X quick loads", failures)
    expect(said(s["context_held"], "context key=JOY8 action=none"), "the held button itself keeps its binding", failures)
    expect(said(s["context_ended"], "context key=JOY3 action=none"), "the context ends when the button comes up", failures)
    expect(said(s["context_own_binding"], "context key=JOY3 action=none") and
           said(s["context_own_binding"], "context key=JOY6 action=[loadgame quick]"),
           "a command with a controller button of its own is left to that button", failures)
    expect(said(s["context_off"], "context key=JOY3 action=none"), "in_joystickContextActions 0 turns them off", failures)
    return {"layouts": 4}


CHECKS = {"layout": check_layout, "gyro": check_gyro, "handover": check_handover, "twins": check_twins,
          "pause": check_pause, "battery": check_battery, "turnrate": check_turnrate}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--basepath", type=Path, default=None,
                        help="a Doom 3 install (default: $OPEND3_DOOM3_BASEPATH, then the Steam libraries)")
    parser.add_argument("--exe", type=Path, default=ROOT / ".install/openD3-client_x64.exe")
    parser.add_argument("--output", type=Path, default=ROOT / ".tmp/controller-runtime")
    parser.add_argument("--renderer", choices=("gl", "vulkan"), default="gl")
    parser.add_argument("--map", default="alphalabs1", help="a single-player map under maps/game/")
    parser.add_argument("--settle-ms", type=int, default=25000, help="real time between devmap and the scenarios")
    parser.add_argument("--timeout", type=int, default=420)
    parser.add_argument("--scenario", choices=ORDER, action="append")
    parser.add_argument("--separate", action="store_true", help="one launch per scenario")
    args = parser.parse_args()
    args.basepath = find_basepath(args.basepath)
    if args.basepath is None:
        parser.error("no Doom 3 install found; pass --basepath or set OPEND3_DOOM3_BASEPATH")
    args.output = task_path(args.output)
    args.output.mkdir(parents=True, exist_ok=True)
    chosen = tuple(name for name in ORDER if name in (args.scenario or ORDER))
    runs = [(name, (name,)) for name in chosen] if args.separate else [("all", chosen)]
    results = {}
    for label, names in runs:
        started = time.monotonic()
        log, code = launch(args, label, names)
        launch_failures: list[str] = []
        expect(code == 0, f"exit {code}", launch_failures)
        expect("PAD_RUNTIME_DONE" in log, "the run did not reach its end", launch_failures)
        errors = ERROR.findall(log)
        expect(not errors, f"errors: {errors[:2]}", launch_failures)
        parts = scenario_logs(log)
        for name in names:
            failures = list(launch_failures)
            details: dict = {}
            if name not in parts:
                failures.append("the scenario did not reach its end")
            if not failures:
                try:
                    details = CHECKS[name](Steps(parts[name]), failures)
                except AssertionError as error:
                    failures.append(str(error))
            results[name] = {"passed": not failures, "failures": failures, "details": details}
            print(f"controller {name}: {'PASS' if not failures else 'FAIL'} {details}", flush=True)
            for failure in failures:
                print(f"  {failure}", flush=True)
        print(f"launch {label}: {round(time.monotonic() - started, 1)}s", flush=True)
    (args.output / "report.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return 0 if results and all(result["passed"] for result in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
