#!/usr/bin/env python3
# Copyright (C) 2026 DarkMatter Productions. GPL-3.0-or-later.
"""Scripted run of Doom 3's campaign through its level changes (roadmap PLAY-01).

The game runs a config as each map starts (`opend3_mapExec`). This script
writes one config per map into an isolated `fs_savepath` under `.tmp/`, starts
the staged client once for a stretch of the chain, and summarises the log.
Each config reports the player and the AI, wakes and fights the map's own
monsters, takes engine screenshots and leaves through the map's own exit
(`opend3_exit`): the exit panel pressed with the attack button, then, only if
that did not end the level, the panel's own command, then a plain `map`
command. The summary says which of these advanced each level.

The client is windowed, never activated and parked beyond the desktop, with
OpenAL's null device, so it takes no input and makes no sound. It is killed by
its own PID if it stalls. Windows only (the window handling is Win32).

    python tools/tests/campaign_runtime.py --run full
    python tools/tests/campaign_runtime.py --run part --from alphalabs1 --to enpro

See docs/dev/doom3-rebase.md ("Verified") for what a run showed.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = ROOT / ".install" / "openD3-client_x64.exe"

# Kept for tools/tests/campaign_selection_runtime.py, which still imports it
# (inherited from openQ4; tools/tests is being adapted separately).
AWAKENING_MAPS = (
    "m01_stranarus_trench1", "m01_stranarus_trench2", "m02_trianfac",
    "m03_airassault", "m04_prison", "m05_bio", "m06_mcc", "m06_mcc_invasion",
    "m07_race", "m07_race1", "m07_race2", "m08_cryofac", "m09_valkaryne",
)

# Doom 3's campaign, from each map's target_endlevel "nextMap" (hellhole's has
# "endOfGame"). docs/user/campaigns.md lists the same chain.
CHAIN = (
    "mars_city1", "mc_underground", "mars_city2", "admin", "alphalabs1",
    "alphalabs2", "alphalabs3", "alphalabs4", "enpro", "commoutside", "comm1",
    "recycling1", "recycling2", "monorail", "delta1", "delta2a", "delta2b",
    "delta3", "delta4", "hell1", "delta5", "cpu", "cpuboss", "site3",
    "caverns1", "caverns2", "hellhole",
)

ERROR = re.compile(r"(?m)^(?:\^\d)?(?:ERROR|FATAL ERROR|Error)[: ].*$")
WARNING = re.compile(r"(?m)^(?:\^\d)?WARNING: ?(.*)$")


def task_path(path: Path) -> Path:
    absolute = path.resolve()
    if not absolute.is_relative_to(ROOT / ".tmp"):
        raise ValueError(f"runtime output must be inside {ROOT / '.tmp'}")
    for parent in (path, *path.parents):
        if parent == ROOT:
            break
        if parent.is_symlink() or (parent.exists() and
                getattr(parent.stat(follow_symlinks=False), "st_file_attributes", 0) & 0x400):
            raise ValueError(f"runtime output traverses a link: {parent}")
    return absolute


# ---------------------------------------------------------------------------
# Per-map plans
# ---------------------------------------------------------------------------

# What each map's config does beyond the common steps. Keys:
#   cinematic  ms to let an opening cinematic play before it is skipped
#   fight      wake the nearest waiting monsters and fight them
#   wake       how many to wake (default 4) and within what range
#   spawn      monster defs to spawn in front of the player before the fight
#   before     commands after the start, before the fight
#   after      commands after the fight, before the exit
#   kill       opend3_killHostiles arguments after the fight (default "3000")
#   exit       "press" (default), or "wait:<ms>" to let the map end itself first
#   save       (name, map): save after the fight; that later map loads it once
PLANS: dict[str, dict] = {
    "mars_city1": {
        # The opening cinematic plays to its end; the security desk hands the
        # player the PDA in play, here it is triggered.
        "cinematic": 300000, "fight": False, "pda": True,
    },
    # Weapons stay disabled here until the scripted invasion, which the run
    # does not wait for. Saved, and loaded once from the end of mars_city2: a
    # load across a level change. The restored level is then left again.
    "mc_underground": {"fight": False, "save": ("play01_mcu", "mars_city2")},
    "mars_city2": {"fight": True},
    "admin": {"fight": True},
    # Its level-start autosave is loaded once from the end of alphalabs2.
    "alphalabs1": {"fight": True, "save": ("Autosave_game_alphalabs1", "alphalabs2", "auto")},
    "alphalabs2": {"fight": True},
    "alphalabs3": {"fight": True},
    "alphalabs4": {"fight": True},
    "enpro": {"fight": True},
    "commoutside": {"fight": True},
    "comm1": {"fight": True},
    "recycling1": {"fight": True},
    "recycling2": {"fight": True},
    "monorail": {"fight": True},
    "delta1": {"fight": True},
    "delta2a": {"fight": True},
    "delta2b": {"fight": True},
    "delta3": {"fight": True},
    # The two hell knights' deaths count down to the level's end (trigger_count_1).
    "delta4": {"fight": True, "kill": "all", "exit": "wait:30000"},
    # The Guardian's death (trigger_GuardianDeath) switches the teleporter
    # panel on; forced, since it takes no damage from the player's weapons.
    "hell1": {"fight": True, "kill": "all force"},
    # hell1's target_removeweapons took the arsenal; the run skips the
    # pickups that give it back, so it is given.
    "delta5": {"fight": True, "before": ["give weapons"]},
    "cpu": {"fight": True},
    "cpuboss": {"fight": True, "kill": "all force"},
    "site3": {"fight": True},
    "caverns1": {"fight": True},
    "caverns2": {"fight": True},
    # The Cyberdemon's death starts the ending: its death, the ending camera
    # and the credits camera, which waits for the player to skip it; Doom 3
    # then disconnects to the main menu. Forced (in play only the soul cube
    # kills it).
    "hellhole": {"fight": True, "kill": "all force", "ending": True},
}




# Spawned in front of the player (Doom 3's spawn command) on every fight map,
# so each fight has monsters in sight of the player's weapon.
DEFAULT_SPAWN = ("monster_demon_imp", "monster_zombie_fat")


def exit_steps(name: str, nxt: str | None, plan: dict, last: bool) -> list[str]:
    """Leave by the map's own exit: wait for the map to end itself if the plan
    says so, then press the exit panel, then use it, then a plain map command.
    Every step after the first is guarded to this map, and the waits end as
    soon as the map changes, so a later map never runs them."""
    lines = ["opend3_skipCinematic", "waitMsec 1000"]
    exit_mode = plan.get("exit", "press")
    if exit_mode.startswith("wait:"):
        lines += [f"opend3_waitExit {exit_mode[5:]} game/{name}"]
    lines += [f"opend3_onMap game/{name} opend3_exit press", f"opend3_waitExit 12000 game/{name}",
              f"opend3_onMap game/{name} opend3_exit use", f"opend3_waitExit 40000 game/{name}"]
    if nxt:
        lines += [f"opend3_onMap game/{name} echo OPEND3_FALLBACK map game/{nxt}",
                  f"opend3_onMap game/{name} map game/{nxt}"]
    else:
        # The end of the campaign: the game disconnects to the main menu.
        lines += [f"opend3_waitExit 30000 game/{name}", "echo OPEND3_PLAY end", "quit"]
    return lines


def arrival_config(index: int, name: str) -> list[str]:
    """The map after a stretch's last one: show that the level change arrived."""
    tag = f"play01_{index:02d}_{name}"
    return [
        f"echo OPEND3_PLAY arrived {name}", "opend3_status", "opend3_exit info", "opend3_listAI hostile",
        "waitMsec 1500", "opend3_waitCinematic 4000", "opend3_skipCinematic", "waitMsec 3000",
        f"screenshot screenshots/{tag}_arrived.png", "opend3_status", "echo OPEND3_PLAY end", "quit",
    ]


def map_config(index: int, name: str, nxt: str | None, plan: dict, last: bool) -> list[str]:
    tag = f"play01_{index:02d}_{name}"
    shot = lambda what: f"screenshot screenshots/{tag}_{what}.png"
    lines = [
        f"echo OPEND3_PLAY begin {name}",
        "opend3_status", "opend3_exit info", "opend3_listAI hostile",
        "waitMsec 1500",
    ]
    cinematic = plan.get("cinematic", 4000)
    if cinematic > 20000:
        # A long opening: capture it as it plays, then let it finish.
        lines += ["waitMsec 15000", shot("cinematic1"), "waitMsec 30000", shot("cinematic2")]
    lines += [f"opend3_waitCinematic {cinematic}", "opend3_skipCinematic", "waitMsec 3000",
              "opend3_skipCinematic", "waitMsec 1000", "god", "opend3_status", shot("start")]
    lines += ["give all"] if index == 0 or plan.get("give_all") else ["give ammo"]
    if plan.get("pda"):
        lines += pda_steps(tag)
    lines += plan.get("before", [])
    if plan.get("fight"):
        lines += ["opend3_weapon weapon_chaingun", "opend3_listAI hostile 3000"]
        for monster in plan.get("spawn", DEFAULT_SPAWN):
            lines += [f"spawn {monster}"]
        count, radius = plan.get("wake", (4, 3000))
        lines += [f"opend3_wakeHostiles {count} {radius}", "opend3_autoFight 1", "waitMsec 8000",
                  shot("fight1"), "waitMsec 8000", shot("fight2"), "opend3_autoFight 0",
                  "opend3_listAI hostile 3000",
                  f"opend3_killHostiles {plan.get('kill', '3000')}",
                  "waitMsec 1500", "opend3_status"]
    if plan.get("save") and plan["save"][2:] != ("auto",):
        lines += [f"saveGame {plan['save'][0]}", "waitMsec 1500", "opend3_status"]
    lines += plan.get("after", [])
    # A save of an earlier level loaded once, across the level change; the
    # restored level runs its _load config, and this map's config, run again
    # on the second visit, skips it.
    for earlier, other in PLANS.items():
        if other.get("save") and other["save"][1] == name:
            lines += [f"opend3_once opend3_play01_loaded_{earlier} loadGame {other['save'][0]}",
                      f"opend3_waitExit 8000 game/{name}"]
    if plan.get("ending"):
        # Let the ending play, skip the credits as a player would, then quit
        # once the game has disconnected (the skip appends "disconnect").
        return lines + ["waitMsec 20000", shot("ending1"), "waitMsec 30000", shot("ending2"),
                        "waitMsec 30000", shot("ending3"), "opend3_status", "opend3_skipCinematic",
                        f"opend3_quitAfterExit 60000 game/{name}", "echo OPEND3_PLAY end"]
    return lines + exit_steps(name, nxt, plan, last)


def pda_steps(tag: str) -> list[str]:
    """The PDA on mars_city1: the welcome video disc, the personal PDA, its
    first-use tip, the video disks page, a video played, and the email page.
    Coordinates are the PDA's 640x480 canvas after its opening transitions."""
    shot = lambda what: f"screenshot screenshots/{tag}_{what}.png"
    return [
        "teleport item_videocd_18", "waitMsec 1500", "opend3_pda report",
        "trigger player_pda", "waitMsec 2000", "opend3_pda report", shot("pda_tip"),
        "waitMsec 10000", "opend3_pda click 320 240", "waitMsec 1000",
        "opend3_pda click 68 95", "waitMsec 1500",
        "opend3_pda get PDVideo::visible", shot("pda_videos"),
        "opend3_pda click 250 76", "waitMsec 1000", "opend3_pda report",
        "opend3_pda click 427 384", "waitMsec 3000", shot("pda_video1"),
        "waitMsec 4000", shot("pda_video2"), "opend3_pda get PDAUB2Video::visible",
        "opend3_pda click 68 73", "waitMsec 1500", shot("pda_email"),
        "opend3_pda report", "opend3_pda close", "waitMsec 1000",
    ]


def load_config(index: int, name: str, nxt: str | None, last: bool) -> list[str]:
    """After a savegame of this map is restored: report it, then leave again."""
    tag = f"play01_{index:02d}_{name}"
    lines = [
        f"echo OPEND3_PLAY loaded {name}", "opend3_status", "opend3_listAI hostile 3000",
        "waitMsec 3000", f"screenshot screenshots/{tag}_loaded.png", "opend3_status",
    ]
    return lines + exit_steps(name, nxt, PLANS.get(name, {}), last)


# ---------------------------------------------------------------------------
# Window handling (Win32): never activated, parked beyond the desktop
# ---------------------------------------------------------------------------

user32 = ctypes.windll.user32 if os.name == "nt" else None
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM) if os.name == "nt" else None


def park(pid: int) -> None:
    """Move the process's windows beyond the desktop (they still draw), and
    restore one that something minimized, without activating it."""
    x = user32.GetSystemMetrics(76) + user32.GetSystemMetrics(78) + 200

    def cb(hwnd, _):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            if rect.left < x - 100:
                user32.SetWindowPos(hwnd, 0, x, 0, 0, 0, 0x1 | 0x4 | 0x10)  # NOSIZE|NOZORDER|NOACTIVATE
        return True

    user32.EnumWindows(EnumProc(cb), 0)


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

def write_configs(game_dir: Path, maps: list[str], first_index: int) -> None:
    cfg_dir = game_dir / "play01"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    for stale in cfg_dir.glob("*.cfg"):
        stale.unlink()
    for i, name in enumerate(maps):
        index = first_index + i
        nxt = CHAIN[index + 1] if index + 1 < len(CHAIN) else None
        last = i == len(maps) - 1
        lines = map_config(index, name, nxt, PLANS.get(name, {}), last)
        (cfg_dir / f"{name}.cfg").write_text("\n".join(lines) + "\n", encoding="ascii")
        (cfg_dir / f"{name}_load.cfg").write_text("\n".join(load_config(index, name, nxt, last)) + "\n", encoding="ascii")
        if last and nxt:
            (cfg_dir / f"{nxt}.cfg").write_text("\n".join(arrival_config(index + 1, nxt)) + "\n", encoding="ascii")


def launch(args, home: Path, first: str, sets: dict[str, str]) -> subprocess.Popen:
    settings = {
        "fs_savepath": str(home), "win_allowMultipleInstances": "1",
        "r_fullscreen": "0", "r_borderlessDefaultMigrated": "1", "r_borderless": "0",
        "r_windowWidth": str(args.width), "r_windowHeight": str(args.height),
        "r_renderApi": args.renderer, "ui_retained": "1", "com_skipLoadingContinue": "1",
        "com_skipLogoVideos": "1", "com_maxfps": "60", "in_mouse": "0",
        "s_muteUnfocused": "0", "logFile": "2", "logFileName": "logs/opend3.log",
        "opend3_mapExec": "play01/", "opend3_logCombat": "1",
    }
    settings.update(sets)
    command = [str(args.exe)]
    for key, value in settings.items():
        command += ["+set", key, value]
    command += ["+map", f"game/{first}"]
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = 4  # SW_SHOWNOACTIVATE
    env = dict(os.environ, ALSOFT_DRIVERS="null")
    return subprocess.Popen(command, cwd=str(args.exe.parent), env=env, startupinfo=startup,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def watch(proc: subprocess.Popen, log: Path, map_timeout: float, total_timeout: float) -> str:
    started = time.monotonic()
    last_progress = started
    seen = 0
    while proc.poll() is None:
        park(proc.pid)
        now = time.monotonic()
        if log.exists():
            text = log.read_text(encoding="latin-1", errors="replace")
            starts = text.count("OPEND3_MAP_START")
            if starts != seen:
                for line in re.findall(r"OPEND3_MAP_START [^\n]*", text)[seen:]:
                    print(f"[{now - started:7.1f}s] {line}", flush=True)
                seen = starts
                last_progress = now
        if now - last_progress > map_timeout:
            proc.kill()
            proc.wait(60)
            return "stalled"
        if now - started > total_timeout:
            proc.kill()
            proc.wait(60)
            return "timeout"
        time.sleep(1.0)
    return f"exit {proc.returncode}"


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def summarise(text: str) -> dict:
    """Per map visit: how it was entered and left, combat counts, saves."""
    visits = []
    current = None
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r"OPEND3_MAP_START map=(\S+) restored=(\d)", line)
        if m:
            current = {"map": m.group(1), "restored": m.group(2) == "1", "left": None, "lines": []}
            visits.append(current)
            continue
        if current is None:
            continue
        if line.startswith(("OPEND3_", "Game saved", "Saving", "loading", "Loading")) or ERROR.match(line) or "WARNING" in line:
            current["lines"].append(line)
    out = []
    for i, visit in enumerate(visits):
        lines = visit["lines"]
        nxt = visits[i + 1] if i + 1 < len(visits) else None
        left = "end of run"
        if nxt is None and any(l.startswith("OPEND3_WAIT quit after the map ended") for l in lines):
            left = "end of game: disconnected"
        if nxt is not None:
            if nxt["restored"]:
                left = "savegame loaded"
            elif any(l.startswith("OPEND3_FALLBACK") for l in lines):
                left = "map command (fallback)"
            elif any(l.startswith("OPEND3_EXIT_USE") for l in lines):
                use = next(l for l in lines if l.startswith("OPEND3_EXIT_USE"))
                left = "exit used: " + re.search(r"via=(\S+)", use).group(1)
            elif any(l.startswith("OPEND3_EXIT_GO") for l in lines):
                left = "exit panel pressed" if any("kind=gui" in l for l in lines if l.startswith("OPEND3_EXIT_GO")) else "walked into exit trigger"
            else:
                left = "level ended by the map"
        count = lambda prefix: sum(1 for l in lines if l.startswith(prefix))
        # A death that opend3_killHostiles did not cause came from play: the
        # player's fire, another monster or the map itself.
        commanded = {l.split()[1] for l in lines if l.startswith("OPEND3_AI_KILL ")
                     and not ("survived" in l or "takes_no_damage" in l)}
        by_command = len(commanded)
        died_in_play = [l for l in lines if l.startswith("OPEND3_AI died") and l.split()[2] not in commanded]
        out.append({
            "map": visit["map"], "restored": visit["restored"], "left": left,
            "next": nxt["map"] if nxt else None,
            "ai_shown": count("OPEND3_AI shown"), "ai_spawned": count("OPEND3_AI spawned"),
            "ai_woken": count("OPEND3_AI_WAKE ") - count("OPEND3_AI_WAKE none"),
            "ai_moves": count("OPEND3_AI move"), "ai_enemy": count("OPEND3_AI enemy"),
            "player_hits": count("OPEND3_HIT"),
            "ai_died": count("OPEND3_AI died"),
            "ai_died_in_play": len(died_in_play),
            "ai_died_in_play_by_player": sum(1 for l in died_in_play if re.search(r" by player\d", l)),
            "killed_by_command": by_command,
            "errors": [l for l in lines if ERROR.match(l)],
            "warnings": sorted({l for l in lines if "WARNING" in l}),
            "exit": next((l for l in lines if l.startswith("OPEND3_EXIT_GO") or l.startswith("OPEND3_EXIT_USE")), None),
        })
    return {"visits": out}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", default="play01", help="run name; output under .tmp/play01/<run>")
    parser.add_argument("--from", dest="first", default=CHAIN[0], choices=CHAIN)
    parser.add_argument("--to", dest="last", default=CHAIN[-1], choices=CHAIN)
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--renderer", choices=("opengl", "vulkan"), default="opengl")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--map-timeout", type=float, default=420.0, help="seconds without a new map start before the client is killed")
    parser.add_argument("--set", nargs=2, action="append", default=[], metavar=("CVAR", "VALUE"))
    parser.add_argument("--report-only", action="store_true", help="summarise an earlier run's log")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("the window handling is Win32 only")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run):
        parser.error("run must be a filename-safe identifier")
    i0, i1 = CHAIN.index(args.first), CHAIN.index(args.last)
    if i1 < i0:
        parser.error("--to comes before --from in the chain")
    maps = list(CHAIN[i0:i1 + 1])
    home = task_path(ROOT / ".tmp" / "play01" / args.run)
    game_dir = home / "baseod3"
    log = game_dir / "logs" / "opend3.log"
    if not args.report_only:
        args.exe = args.exe.resolve(strict=True)
        game_dir.mkdir(parents=True, exist_ok=True)
        write_configs(game_dir, maps, i0)
        sets = {k: v for k, v in args.set}
        if log.exists():
            log.unlink()
        started = time.monotonic()
        proc = launch(args, home, maps[0], sets)
        print(f"client pid {proc.pid}: {' > '.join(maps)}", flush=True)
        outcome = watch(proc, log, args.map_timeout, args.map_timeout * (len(maps) + 2))
        print(f"client {outcome} after {time.monotonic() - started:.0f}s", flush=True)
    text = log.read_text(encoding="latin-1", errors="replace") if log.exists() else ""
    report = summarise(text)
    report["all_warnings"] = sorted({m.strip() for m in WARNING.findall(text)})
    report["all_errors"] = sorted({m.strip() for m in ERROR.findall(text)})
    (home / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for visit in report["visits"]:
        print(f"{visit['map']:<22} {'(restored) ' if visit['restored'] else ''}-> {visit['next'] or '-':<22} "
              f"{visit['left']:<26} woken={visit['ai_woken']} moves={visit['ai_moves']} hits={visit['player_hits']} "
              f"died={visit['ai_died']} (play {visit['ai_died_in_play']}, cmd {visit['killed_by_command']}) "
              f"errors={len(visit['errors'])}")
    print(f"distinct warnings {len(report['all_warnings'])}, errors {len(report['all_errors'])}; report {home / 'report.json'}")
    return 0 if report["visits"] and not report["all_errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
