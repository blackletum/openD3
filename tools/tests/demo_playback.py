#!/usr/bin/env python3
"""Structural contracts for the unified demo browser and playback controls.

The demo UI spans session dispatch, several playback backends, a large GUI,
and every shipped language table. These checks keep format capabilities honest
and prevent a harmless-looking menu edit from exposing an unsupported action.

openD3 ships no demo library GUI in baseod3 (docs/dev/doom3-rebase.md, "Open
items"): the engine loads guis/demo_menu.gui only when a mod provides one, so
the checks of the GUI document, the main menu's Demos entry and upstream's
demo documentation are gone. Quake 4's retail render and network demos stay
out of openD3 too (".ndmo85", the retail network demo branch and the
"Quake4 RDEMO" wrapper); the render-demo reader instead recognises Doom 3's own
"DOOM 3 RDEMO" recordings, and those checks take their place.
"""

from __future__ import annotations

from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[2]


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8", errors="replace")


def require(text: str, needle: str, context: str) -> None:
    if needle not in text:
        raise AssertionError(f"Missing {needle!r} in {context}")


def reject(text: str, needle: str, context: str) -> None:
    if needle in text:
        raise AssertionError(f"Unexpected {needle!r} in {context}")


def between(text: str, start: str, end: str, context: str) -> str:
    start_at = text.find(start)
    if start_at < 0:
        raise AssertionError(f"Missing start marker {start!r} in {context}")
    end_at = text.find(end, start_at + len(start))
    if end_at < 0:
        raise AssertionError(f"Missing end marker {end!r} in {context}")
    return text[start_at:end_at]


def require_order(text: str, first: str, second: str, context: str) -> None:
    first_at = text.find(first)
    second_at = text.find(second)
    if first_at < 0 or second_at < 0:
        raise AssertionError(
            f"Missing ordered contract in {context}: {first!r}, {second!r}"
        )
    if first_at >= second_at:
        raise AssertionError(f"{first!r} must precede {second!r} in {context}")


def validate_library_contract() -> None:
    source = read("src/framework/Session_demo.cpp")
    header = read("src/framework/Session_local.h")

    for needle in (
        "DEMO_CAP_PLAY",
        "DEMO_CAP_PAUSE",
        "DEMO_CAP_RATE",
        "DEMO_CAP_SEEK",
        "DEMO_CAP_STEP",
        "DEMO_CAP_FREE_ROAM",
        "DEMO_CAP_FOLLOW",
        "DEMO_CAP_DELETE",
        "DEMO_CAP_FULL_WORLD",
    ):
        require(header, needle, "demo capability model")

    for extension in (".mvd", ".demo", ".cdemo", ".netdemo", ".part", ".ucmd"):
        require(
            source,
            f'DemoCollectExtension( paths, "{extension}" );',
            "demo library discovery",
        )

    for demo_filter in ("all", "mvd", "render", "legacy", "incomplete"):
        require(source, f'"{demo_filter}"', "demo library filters")

    for needle in (
        "multiViewDemo.QueryFileInfo",
        "OQ4MVD %u.%u / %u.%u",
        'AMBIGUOUS_MAGIC[] = "Quake4 RDEMO"',
        "probe.OpenForReading( entry.path.c_str(), false, true )",
        "OPEND3_RENDERDEMO_CURRENT_VERSION",
        "ValidateCmdDemoFile",
        "DEMO_LIBRARY_LEGACY_RENDER",
        "DEMO_LIBRARY_LEGACY_NET",
        "DEMO_LIBRARY_INCOMPLETE",
        "DemoPathIsSafe",
        "RemoveExplicitFile",
    ):
        require(source, needle, "demo probing and safety")

    incomplete = between(
        source,
        'if ( DemoPathEndsWith( entry.path, ".mvd.part" )',
        '} else if ( DemoPathEndsWith( entry.path, ".mvd" ) ) {',
        "incomplete demo branch",
    )
    reject(incomplete, "DEMO_CAP_PLAY", "incomplete demo capabilities")

    filter_match = between(
        source,
        "static bool DemoEntryMatchesFilter",
        "static bool DemoEntryCanDelete",
        "demo filter matching",
    )
    incomplete_filter = between(
        filter_match,
        "if ( !filter.Icmp( DEMO_FILTER_INCOMPLETE ) ) {",
        "return true;",
        "incomplete filter",
    )
    require(
        incomplete_filter,
        "return entry.type == DEMO_LIBRARY_INCOMPLETE;",
        "incomplete-only filter",
    )
    reject(incomplete_filter, "!entry.compatible", "incomplete-only filter")

    mvd_probe = between(
        source,
        '} else if ( DemoPathEndsWith( entry.path, ".mvd" ) ) {',
        '} else if ( DemoPathEndsWith( entry.path, ".demo" ) ) {',
        "MVD browser probe",
    )
    require(mvd_probe, "entry.playable = info.compatible;", "MVD compatibility gate")
    require(mvd_probe, "info.error", "specific MVD incompatibility reason")

    command_demo = between(
        source,
        '} else if ( DemoPathEndsWith( entry.path, ".cdemo" ) ) {',
        '} else if ( DemoPathEndsWith( entry.path, ".netdemo" ) ) {',
        "command demo branch",
    )
    require(command_demo, "ValidateCmdDemoFile", "command demo structural preflight")
    require(command_demo, "entry.capabilities = DEMO_CAP_PLAY;", "command demo capability")
    for unsupported in (
        "DEMO_CAP_PAUSE",
        "DEMO_CAP_RATE",
        "DEMO_CAP_SEEK",
        "DEMO_CAP_STEP",
        "DEMO_CAP_FREE_ROAM",
        "DEMO_CAP_FOLLOW",
    ):
        reject(command_demo, unsupported, "command demo capability")

    # Quake 4's retail network demos stay out of openD3: a .netdemo is listed,
    # named by its NDMO header when it has one, and never offered for playback.
    legacy_net = between(
        source,
        '} else if ( DemoPathEndsWith( entry.path, ".netdemo" ) ) {',
        "if ( DemoEntryCanDelete( entry.path ) ) {",
        "legacy network demo branch",
    )
    require(legacy_net, "entry.type = DEMO_LIBRARY_LEGACY_NET;", "legacy network demo type")
    require(legacy_net, 'entry.status = DemoLocalized( "#str_41547" );', "legacy network demo from another release")
    require(legacy_net, 'memcmp( prefix, "NDMO", 4 ) == 0 && prefixBytes >= 12', "bounded NDMO header label")
    for unsupported in ("DEMO_CAP_PLAY", "entry.playable = true", "multiViewDemo.", "entry.compatible = true"):
        reject(legacy_net, unsupported, "legacy network demo stays unplayable")

    # A demo library GUI is a mod's: baseod3 ships none, and the engine loads
    # guis/demo_menu.gui only when one is present rather than failing on it.
    init_demo = between(
        source,
        "void idSessionLocal::InitDemoSystem() {",
        'cmdSystem->AddCommand( "demoMenu"',
        "demo system initialisation",
    )
    require(init_demo, "#if defined(OPEND3)", "openD3's optional demo library GUI")
    require(
        init_demo,
        'if ( fileSystem->ReadFile( "guis/demo_menu.gui", NULL, NULL ) >= 0 ) {',
        "demo library GUI loaded only when present",
    )
    require(init_demo, "guiDemoMenu = NULL;", "no demo library GUI without the document")

    # The browser's Play and the retained Demos page share one typed player.
    browser_play = between(
        source,
        'if ( !idStr::Icmp( cmd, "demoPlay" ) ) {',
        'if ( !idStr::Icmp( cmd, "demoDelete" ) ) {',
        "browser demo playback",
    )
    require(browser_play, "PlayDemoLibraryEntry( selection )", "browser demo playback")
    dispatch = between(
        source,
        "bool idSessionLocal::PlayDemoLibraryEntry( int index ) {",
        "bool idSessionLocal::DeleteDemoLibraryFile(",
        "typed demo playback dispatch",
    )
    for needle in (
        "idMultiViewDemo::Play_f( play );",
        "StartPlayingRenderDemo( entry.path );",
        "StartPlayingCmdDemo( commandName.c_str() );",
    ):
        require(dispatch, needle, "typed demo playback dispatch")
    reject(dispatch, "commandName.StripFileExtension();", "dotted command demo dispatch")
    # Deletion stays inside the save path's demo directory for both.
    deletion = between(
        source,
        "bool idSessionLocal::DeleteDemoLibraryFile(",
        "bool idSessionLocal::HandleDemoMenuCommand",
        "demo deletion",
    )
    for needle in ("DemoPathIsSafe( entry.path )", "saveDemoRoot", "DemoEntryCanDelete( entry.path )", "RemoveExplicitFile"):
        require(deletion, needle, "demo deletion containment")

    path_check = between(
        source,
        "static bool DemoPathIsSafe",
        "static idStr DemoSanitizeText",
        "demo path containment",
    )
    for needle in ('"demos/"', 'path.Find( ".." ) < 0', 'path.Find( ":" ) < 0'):
        require(path_check, needle, "demo path containment")


def validate_playback_controls() -> None:
    source = read("src/framework/Session_demo.cpp")
    session = read("src/framework/Session.cpp")
    session_menu = read("src/framework/Session_menu.cpp")
    demo_file = read("src/framework/DemoFile.cpp")
    render_demo = read("src/renderer/RenderWorld_demo.cpp")
    sound_demo = read("src/sound/snd_world.cpp")
    sound_api = read("src/sound/sound.h")

    for command in (
        "demoMenu",
        "demoPause",
        "demoSpeed",
        "demoSeek",
        "demoSkip",
        "demoStep",
        "demoFollow",
        "demoFreeRoam",
        "demoStop",
    ):
        require(source, f'AddCommand( "{command}"', "unified demo commands")

    for needle in (
        "multiViewDemo.SetPaused",
        "renderDemoPaused = paused",
        "multiViewDemo.SetPlaybackScale",
        "renderDemoPlaybackRate = clamped",
        "multiViewDemo.SeekToMS",
        "multiViewDemo.SeekByMS",
        "multiViewDemo.StepFrames",
        "multiViewDemo.FollowNext",
        "multiViewDemo.FreeRoam",
    ):
        require(source, needle, "backend-gated playback controls")

    render_seek = between(
        source,
        "bool idSessionLocal::SeekDemoMS",
        "bool idSessionLocal::SkipDemoMS",
        "render-demo seeking",
    )
    require(
        render_seek,
        "target < DemoCurrentRenderTimeMS( *this ) ||",
        "render-demo rewind detection",
    )
    require(
        render_seek,
        "renderDemoSeekJumpEntry = targetEntry;",
        "a v14 rewind opens the file at the level start or keyframe before its target instead of "
        "replaying from the first frame",
    )
    require(
        render_seek,
        "renderDemoSeekRestartPending = true;",
        "deferred render-demo rewind reset",
    )
    require(render_seek, "renderDemoSeekTargetMS = target;", "render-demo seek target")
    require(render_seek, "renderDemoSeekMuteOwned = true;", "render-demo mute ownership")
    reject(render_seek, "StartPlayingRenderDemo", "synchronous render-demo restart")
    reject(render_seek, "while ( readDemo != NULL", "synchronous render-demo seeking")

    seek_processor = between(
        source,
        "void idSessionLocal::ProcessRenderDemoSeekBudget",
        "bool idSessionLocal::SeekDemoMS",
        "render-demo seek processor",
    )
    for needle in (
        "demo_renderSeekBudgetMS",
        "ProcessRenderDemoSeekBudget",
        "frames < 512",
        "AdvanceRenderDemo( true );",
        "FinishRenderDemoSeek",
        "renderDemoSeekRestoreMute",
        "if ( renderDemoSeeking )",
    ):
        require(source, needle, "cooperative render-demo seeking")
    for needle in (
        "if ( renderDemoSeekRestartPending )",
        "renderDemoSeekRestartPresentationPending",
        "StartPlayingRenderDemo( demoName );",
        "renderDemoSeekDeadlineMS = deadline;",
        "renderDemoSeekWorkDeferred",
    ):
        require(seek_processor, needle, "deferred/cooperative render-demo seeking")
    require(session, "if ( renderDemoSeeking && !singleFrameOnly ) {", "seeks run on their budget, not the playback clock")
    require(session, "renderDemoDurationName = activeRenderDemoName;", "render-demo duration cache")
    require(session, "elapsedUS * idMath::ClampFloat( 0.05f, 16.0f, renderDemoPlaybackRate )",
            "elapsed-time render-demo rate")
    require(session, "if ( sw->IsPaused() )", "render-demo sound-world resume")
    require(session, "soundSystem->SetMute( restoreMuteOnFailure );", "render-demo failure mute restore")
    require(
        session,
        "const bool restoreMuteOnFailure = soundSystem->IsMuted();",
        "timedemo failure mute restore",
    )
    require(session, "renderDemoSeekDeadlineMS > 0", "command-granular seek deadline")
    require(session, "numDemoFrames = 0;", "clean render-demo initial frame state")
    require(session, "numDemoFrames != 1", "complete render-demo initial frame")
    require(session, "!= sizeof( logCmd )", "exact command-demo frame reads")
    require(session, "Session_ParseCmdDemoHeader", "nonfatal command-demo parser")
    require(session, "SESSION_MAX_CMD_DEMO_HEADER_BYTES", "bounded command-demo header")
    require(
        session,
        'idStr::Icmp( fullDemoName.c_str() + fullDemoName.Length() - 6, ".cdemo" )',
        "dotted command-demo extension handling",
    )
    require(
        session,
        "if ( guiActive == guiDemoMenu && readDemo != NULL )",
        "live render-demo frame behind playback controls",
    )
    require(source, "if ( !timeDemo && !aviCaptureMode )", "capture-safe render capabilities")

    require(session, "if ( IsDemoPlaybackActive() )", "Escape demo overlay")
    require(session, "OpenDemoMenu( false );", "Escape demo overlay")
    require(session_menu, 'if ( gui == guiDemoMenu )', "demo GUI command dispatch")
    require(session_menu, 'if ( !idStr::Icmp( cmd, "demoOpen" ) )', "main-menu demo dispatch")

    # openD3 reads Doom 3's own recordings: 1.2 and later wrap them in their
    # own magic and one of compression schemes 0 to 3 (1.0 and 1.1 wrote none,
    # which the unwrapped fallback reads); their streams are versions 1 and 2.
    open_for_reading = between(
        demo_file,
        "bool idDemoFile::OpenForReading(",
        "void idDemoFile::SetLog(",
        "render-demo reader",
    )
    for needle in (
        'static const char DOOM3_DEMO_MAGIC[] = "DOOM 3 RDEMO";',
        "sizeof( DOOM3_DEMO_MAGIC ) == DEMO_MAGIC_LENGTH",
    ):
        require(demo_file, needle, "Doom 3 render-demo magic")
    for needle in (
        "memcmp( magicBuffer, DEMO_MAGIC, DEMO_MAGIC_LENGTH ) == 0",
        "memcmp( magicBuffer, DOOM3_DEMO_MAGIC, DEMO_MAGIC_LENGTH ) == 0",
        "compression < DEMO_SCHEME_NONE || compression > DEMO_SCHEME_HUFFMAN",
        "f->Rewind();",
        "allowPreload && com_preloadDemos.GetBool()",
    ):
        require(open_for_reading, needle, "Doom 3 render-demo discrimination")
    require_order(
        open_for_reading,
        "memcmp( magicBuffer, DEMO_MAGIC, DEMO_MAGIC_LENGTH ) == 0",
        "memcmp( magicBuffer, DOOM3_DEMO_MAGIC, DEMO_MAGIC_LENGTH ) == 0",
        "openD3's own magic is tried before Doom 3's",
    )
    require(
        read("src/framework/Session.h"),
        "static const int\tOPEND3_RENDERDEMO_DOOM3_LAST_VERSION = 2;",
        "Doom 3 render-demo stream versions 1 and 2",
    )

    hash_reader = between(
        demo_file,
        "const char *idDemoFile::ReadHashString",
        "void idDemoFile::WriteHashString",
        "render-demo hash-string reader",
    )
    for needle in (
        "ReadInt( index ) != sizeof( index )",
        "MAX_DEMO_HASH_STRINGS",
        "length < 0 || length >= MAX_STRING_CHARS",
        "Read( &data[0], length ) != length",
        "index < -1 || index >= demoStrings.Num()",
        "Close();",
        "playback stopped safely",
    ):
        require(hash_reader, needle, "bounded render-demo hash strings")

    render_dispatch = between(
        render_demo,
        "idRenderWorldLocal::ProcessDemoCommand",
        "idRenderWorldLocal::WriteVisibleDefs",
        "render-demo command decoder",
    )
    for needle in (
        "bool R_RejectRenderDemo",
        "demo->Close();",
        "R_DemoReadInt",
        "R_DemoReadFloat",
        "R_DemoReadVec3",
        "R_DemoReadMat3",
        "invalid render command",
        "playback stopped safely",
    ):
        require(render_demo, needle, "nonfatal render-demo decoding")
    reject(render_dispatch, "common->Error(", "render-demo command decoder")

    sound_dispatch = between(
        sound_demo,
        "bool idSoundWorldLocal::ProcessDemoCommand",
        "idSoundWorldLocal::AVIOpen",
        "sound-demo command decoder",
    )
    for needle in (
        "virtual bool",
        "ProcessDemoCommand",
        "returns false when malformed or truncated input",
    ):
        require(sound_api, needle, "recoverable sound-demo API")
    for needle in (
        "StopMalformedSoundDemo",
        "ReadSoundState( readDemo, readDemo )",
        "ReadDemoShaderParms",
        "truncated command identifier",
    ):
        require(sound_dispatch, needle, "nonfatal sound-demo decoding")
    reject(sound_dispatch, "common->Error(", "sound-demo command decoder")
    require(
        sound_demo,
        "ReadSoundState( savefile, NULL );",
        "shared save/demo sound-state decoder",
    )
    require(
        session,
        "if ( !sw->ProcessDemoCommand( readDemo ) )",
        "session propagation of malformed sound demos",
    )
    for needle in (
        "tokenBytes != 0 && tokenBytes != sizeof( ds )",
        "ended before DC_END_FRAME; playback stopped safely",
        "contains invalid token %d; playback stopped safely",
        "streamVersion > OPEND3_RENDERDEMO_CURRENT_VERSION",
    ):
        require(session, needle, "nonfatal top-level render-demo decoding")


def validate_menu_state_and_localization() -> None:
    # baseod3 ships no guis/demo_menu.gui or Demos entry in a main menu, so a
    # mod's demo library GUI is the only consumer of this state; the engine
    # side that feeds it, and the strings the library itself shows, are checked.
    source = read("src/framework/Session_demo.cpp")
    for path in ("content/baseod3/pak0/guis/demo_menu.gui", "content/baseod3/pak0/guis/mainmenu.gui"):
        if (ROOT / path).exists():
            raise AssertionError(f"{path} is shipped again: restore this test's GUI checks from upstream")

    for state in (
        "demo_canPlay",
        "demo_canDelete",
        "demo_canPause",
        "demo_canRate",
        "demo_canSeek",
        "demo_canStep",
        "demo_canFreeRoam",
        "demo_canFollow",
        "demo_paused",
        "demo_seeking",
        "demo_browserMode",
        "demo_interactive",
        "demo_filter",
        "demo_filterIndex",
    ):
        require(source, f'"{state}"', "demo menu state producer")

    require(source, "DemoEllipsizeText", "bounded demo-browser text")
    command_handler = between(
        source,
        "bool idSessionLocal::HandleDemoMenuCommand",
        "return handled;",
        "demo menu compound command handler",
    )
    for needle in (
        "for ( int icmd = 0; icmd < args.Argc(); )",
        '"play"',
        "PlayShaderDirectly",
    ):
        require(command_handler, needle, "demo menu sound/action sequencing")

    open_menu = between(
        source,
        "void idSessionLocal::OpenDemoMenu",
        "void idSessionLocal::CloseDemoMenu",
        "demo browser activation",
    )
    state_update = open_menu.find("UpdateDemoMenuGui();")
    activation = open_menu.find("SetGUI( guiDemoMenu, NULL );")
    if not 0 <= state_update < activation:
        raise AssertionError(
            "Demo browser state must be published before the synchronous GUI activation"
        )

    # Every library string the engine shows is in every openD3 language table.
    used_ids = set(re.findall(r'"(#str_415\d{2})"', source))
    if len(used_ids) < 30:
        raise AssertionError(f"Only {len(used_ids)} demo library strings found in Session_demo.cpp")
    lang_paths = sorted(
        (ROOT / "content/baseod3/pak0/strings").glob("*_opend3.lang")
    )
    if not lang_paths:
        raise AssertionError("No openD3 localization tables found")
    for path in lang_paths:
        text = path.read_text(encoding="utf-8", errors="replace")
        values = {
            key: value
            for key, value in re.findall(
                r'^\s*"(#str_\d+)"\s+"((?:\.|[^"])*)"', text, re.MULTILINE
            )
        }
        for string_id in sorted(used_ids):
            if string_id not in values:
                raise AssertionError(f"Missing {string_id} in {path.name}")
            if not values[string_id].strip():
                raise AssertionError(f"Empty {string_id} in {path.name}")


def main() -> int:
    validate_library_contract()
    validate_playback_controls()
    validate_menu_state_and_localization()
    print("demo_playback: library, controls, capability, and localization checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
