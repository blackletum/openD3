#!/usr/bin/env python3
"""Contract checks for restarting the single-player level at a new difficulty.

The engine's restartLevel (console command and menu command) respawns the
current level fresh at the chosen g_skill, with the loadout read from the
level's start autosave header, and refuses multiplayer and demo playback.
The label the menus give it (#str_229983) ships in every language.

Upstream also patched Quake 4's stock mainmenu.gui with a DIFFICULTY row that
opens its New Game page in a restart mode; openD3 ships no mainmenu.gui (the
Doom 3 main menu is the retail one), so those menu checks are not made here.
"""

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SESSION = "src/framework/Session.cpp"
SESSION_MENU = "src/framework/Session_menu.cpp"
SESSION_LOCAL = "src/framework/Session_local.h"
RESTART_LEVEL_STRING = "#str_229983"
LANGUAGES = ("english", "german", "french", "italian", "polish", "russian", "spanish",
             "brazilian", "czech", "hungarian", "turkish", "ukrainian")
START_LABEL_MAX_CHARS = 16  # the label upstream sized for a 198px button at textscale .33


def read(relative_path: str) -> str:
    data = (ROOT / relative_path).read_bytes()
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252")


def require(haystack: str, needle: str, context: str) -> None:
    if needle not in haystack:
        raise AssertionError(f"Missing {needle!r} in {context}")


def block(source: str, opener: str) -> str:
    """The brace block starting at the first occurrence of opener.

    A "windowDef NAME" opener must match the whole name, so main_b_return does
    not find main_b_returnmp.
    """
    if opener.startswith("windowDef "):
        match = re.search(re.escape(opener) + r"[ \t]*\r?\n", source)
        start = match.start() if match else -1
    else:
        start = source.find(opener)
    if start == -1:
        raise AssertionError(f"Missing {opener!r}")
    depth = 0
    for index in range(start, len(source)):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]
    raise AssertionError(f"Unterminated block {opener!r}")


def validate_engine() -> None:
    session = read(SESSION)
    restart = block(session, "bool idSessionLocal::RestartLevelAtSkill( int skill ) {")
    for needle, why in (
        ("IsMultiplayer()", "multiplayer is refused"),
        ("IsDemoPlaybackActive()", "demo playback is refused"),
        ("GetAutoSaveName( mapName.c_str() )", "the loadout comes from the level's start autosave"),
        ("Session_ReadSaveGameLoadout(", "only the header is read, not the saved world"),
        ('cvarSystem->SetCVarInteger( "g_skill", skill );', "the new difficulty is applied"),
        ("lastCheckPoint = -1;", "a death does not reload an old-difficulty checkpoint"),
        ("MoveToNewMap( mapName.c_str() );", "the map respawns fresh at the new difficulty"),
    ):
        require(restart, needle, f"RestartLevelAtSkill ({why})")
    if restart.index("SetCVarInteger") > restart.index("MoveToNewMap"):
        raise AssertionError("RestartLevelAtSkill must set g_skill before the map respawns")

    loadout = block(session, "static bool Session_ReadSaveGameLoadout(")
    require(loadout, "Session_ReadSaveGameDict( file, loadout[i]", "Session_ReadSaveGameLoadout")
    require(loadout, "normalizedSaveMap.Icmp( normalizedExpectedMap ) == 0",
            "Session_ReadSaveGameLoadout (a save for another map is never used)")
    require(session, 'AddCommand( "restartLevel", Session_RestartLevel_f, CMD_FL_SYSTEM,', "session commands")
    require(read(SESSION_LOCAL), "bool				RestartLevelAtSkill( int skill );", "idSessionLocal")

    menu = read(SESSION_MENU)
    command = block(menu, 'if ( !idStr::Icmp( cmd, "restartLevel" ) ) {')
    require(command, '"desktop::skill"', "restartLevel menu command (the page's choice)")
    require(command, "RestartLevelAtSkill( skill );", "restartLevel menu command")
    require(menu, 'guiMainMenu->SetStateInt( "currentSkill",', "SetMainMenuGuiVars (the page opens on the current skill)")


def validate_strings() -> None:
    for language in LANGUAGES:
        path = f"content/baseod3/pak0/strings/{language}_opend3.lang"
        match = re.search(rf'"{RESTART_LEVEL_STRING}"\s+"([^"]*)"', read(path))
        if match is None:
            raise AssertionError(f"Missing {RESTART_LEVEL_STRING} in {path}")
        if not match.group(1) or len(match.group(1)) > START_LABEL_MAX_CHARS:
            raise AssertionError(f"{path}: {match.group(1)!r} does not fit the {START_LABEL_MAX_CHARS}-character Start label")


def main() -> None:
    validate_engine()
    validate_strings()
    print("in-game difficulty restart: ok")


if __name__ == "__main__":
    main()
