#!/usr/bin/env python3
"""Regression checks for the weapon wheel's transient slow-motion channel.

openD3's wheel (src/game/WeaponWheel.cpp and src/d3xp/WeaponWheel.cpp,
docs/dev/weapon-wheel.md) slows a single-player world through the engine's
transient time scale, idCommon::SetGameTimeScale, never through the public
timescale CVar, keeps multiplayer at full speed, and hands the world back at
full speed whenever the wheel shuts down. The engine composes the scale with
com_timescale and resets it whenever a game module loads or shuts down.
"""

from __future__ import annotations

import os
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
GAME_ROOT = Path(os.environ.get("OPEND3_GAMELIBS_REPO", ROOT)).resolve()


def read(path: Path) -> str:
    data = path.read_bytes()
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252")


def require(source: str, token: str, context: str) -> None:
    if token not in source:
        raise AssertionError(f"Missing {token!r} in {context}")


def function_body(source: str, signature: str) -> str:
    start = source.find(signature)
    if start == -1:
        raise AssertionError(f"Missing function signature {signature!r}")

    depth = 0
    for index in range(start, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]
    raise AssertionError(f"Could not find the end of {signature!r}")


def main() -> None:
    engine_header = read(ROOT / "src/framework/Common.h")
    require(engine_header, "SetGameTimeScale(float scale)", "idCommon transient time-scale API")
    require(engine_header, "GetGameTimeScale(void) const", "idCommon transient time-scale API")

    common = read(ROOT / "src/framework/Common.cpp")
    setter = function_body(common, "void idCommonLocal::SetGameTimeScale( float scale ) {")
    require(setter, "openD3_gameTimeScale.store", "atomic transient time-scale publication")
    require(setter, "soundWorld->SetSlowmoSpeed( scale );", "transient audio slowdown")
    require(
        common,
        "com_timescale.GetFloat() * openD3_gameTimeScale.load",
        "engine effective time-scale composition",
    )
    # A module that is replaced or shut down mid-slowdown cannot leave the next one slowed.
    for signature in ("void idCommonLocal::LoadGameDLL( void ) {", "void idCommonLocal::ShutdownGame( bool reloading ) {"):
        require(function_body(common, signature), "SetGameTimeScale( 1.0f );", f"{signature} time-scale reset")

    for tree in ("game", "d3xp"):
        wheel = read(GAME_ROOT / f"src/{tree}/WeaponWheel.cpp")
        player = read(GAME_ROOT / f"src/{tree}/Player.cpp")
        context = f"src/{tree} weapon wheel"
        for source, name in ((wheel, "WeaponWheel.cpp"), (player, "Player.cpp")):
            if re.search(r"SetCVar(?:Float|String|Integer)\s*\(\s*\"timescale\"", source):
                raise AssertionError(f"src/{tree}/{name}: the weapon wheel must not write the public timescale CVar")

        apply = function_body(wheel, "void idWeaponWheel::ApplyTimeScale( float scale ) {")
        require(apply, "common->SetGameTimeScale( scale );", f"{context} transient time scale")
        if wheel.count("common->SetGameTimeScale") != 1:
            raise AssertionError(f"{context}: every time-scale change must go through ApplyTimeScale")

        effects = function_body(wheel, "void idWeaponWheel::RequestViewEffects( void ) {")
        multiplayer = effects[effects.index("if ( gameLocal.isMultiplayer ) {"):]
        multiplayer = multiplayer[: multiplayer.index("return;")]
        require(multiplayer, "ApplyTimeScale( 1.0f );", f"{context}: multiplayer never slows")
        require(effects, "g_weaponWheelSlowMo.GetFloat()", f"{context}: single player slows to g_weaponWheelSlowMo")
        if effects.index("if ( gameLocal.isMultiplayer ) {") > effects.index("g_weaponWheelSlowMo.GetFloat()"):
            raise AssertionError(f"{context}: the multiplayer guard must come before the slowdown")

        shutdown = function_body(wheel, "void idWeaponWheel::Shutdown( void ) {")
        require(shutdown, "ApplyTimeScale( 1.0f );", f"{context}: shutting the wheel down restores full speed")
        require(function_body(player, "idPlayer::~idPlayer() {"), "weaponWheel.Shutdown();",
                f"src/{tree} player teardown shuts the wheel down")

    print("weapon wheel time-scale checks passed")


if __name__ == "__main__":
    main()
