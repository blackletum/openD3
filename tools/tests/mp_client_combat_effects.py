#!/usr/bin/env python3
"""Guards the engine agreements a multiplayer client depends on.

A multiplayer client never runs idGameLocal::RunFrame - the engine drives it
through ClientReadSnapshot / ClientProcessReliableMessage / ClientPrediction.
Anything that is only maintained from the server frame is therefore dead on a
client, and the failure is silent. These engine-side agreements are pinned here:

  * The BSE effect rate limiter is a leaky bucket per effect category.  It used
    to drain a fixed step per bse->StartFrame(), which only a server frame calls.
    The drain must be driven by elapsed time and must happen on the way in to
    CanPlayRateLimited, so it cannot depend on any particular frame loop calling
    it.  BSE stays compiled in openD3 for custom content, though Doom 3 itself
    does not drive it.

  * The snapshot clock the engine stamps and the clock Doom 3's idGameLocal
    keeps must climb the same ladder (validate_network_clock).

  * A reliable game message for a client number past the client array is the
    game's demo pseudo client and must not be broadcast.

Upstream's checks of its Quake 4 game library (rvClientEffect's connected-area
test, the BSE receive paths of its idEntity events, rvWeapon's hitscan decls)
are gone: openD3's game is Doom 3's, which has none of them.
"""

from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def require(haystack: str, needle: str, context: str) -> None:
    if needle not in haystack:
        raise AssertionError(f"Missing {needle!r} in {context}")


def body_of(source: str, signature: str, context: str) -> str:
    start = source.find(signature)
    if start == -1:
        raise AssertionError(f"Missing {signature!r} in {context}")
    end = source.find("\n}", start)
    if end == -1:
        raise AssertionError(f"Unterminated {signature!r} in {context}")
    return source[start:end]


def validate_rate_limiter() -> None:
    manager = read(ROOT / "src" / "bse" / "BSE_Manager.cpp")
    header = read(ROOT / "src" / "bse" / "BSE.h")

    # The bucket is drained from a wall-clock stamp, not from a per-call step.
    require(header, "mEffectRateTime", "BSE.h")
    update = body_of(manager, "void rvBSEManagerLocal::UpdateRateTimes(void)", "BSE_Manager.cpp")
    require(update, "Sys_Milliseconds()", "rvBSEManagerLocal::UpdateRateTimes")
    require(update, "mEffectRateTime", "rvBSEManagerLocal::UpdateRateTimes")
    if "elapsed" not in update:
        raise AssertionError(
            "rvBSEManagerLocal::UpdateRateTimes no longer drains by elapsed time; a client "
            "never calls StartFrame, so a per-call drain leaves the bucket latched shut"
        )

    # And it is drained on the way in, so no caller has to remember to pump it.
    can_play = body_of(
        manager,
        "bool rvBSEManagerLocal::CanPlayRateLimited(effectCategory_t category)",
        "BSE_Manager.cpp",
    )
    require(can_play, "UpdateRateTimes();", "rvBSEManagerLocal::CanPlayRateLimited")
    if can_play.index("UpdateRateTimes();") > can_play.index("mEffectRates[category] + cost"):
        raise AssertionError(
            "rvBSEManagerLocal::CanPlayRateLimited must drain before it charges the bucket"
        )


def validate_network_clock() -> None:
    """The engine's snapshot clock and idGameLocal's clock must be the same ladder.

    The snapshot header carries gameTime, idGameLocal::ClientReadSnapshot assigns it
    straight to gameLocal.time, and the game then compares that against timestamps the
    SERVER's gameLocal.time produced - a projectile's launch time, the time stamped into
    every entity event.  If the two advance at different rates the gap grows without
    bound and replicated events age out of idEntity::ClientReceiveEvent's window.
    Doom 3's game steps its clock by a fixed USERCMD_MSEC per frame, so the engine must
    stamp gameFrame * GetUserCmdMSec(), and GetUserCmdMSec() must be USERCMD_MSEC.
    """
    server = read(ROOT / "src" / "framework" / "async" / "AsyncServer.cpp")
    client = read(ROOT / "src" / "framework" / "async" / "AsyncClient.cpp")
    common = read(ROOT / "src" / "framework" / "Common.cpp")

    engine_exact = "gameTime = common->GetUserCmdTime( gameFrame );" in server
    engine_tic = "gameTime = gameFrame * common->GetUserCmdMSec();" in server
    if engine_exact == engine_tic:
        raise AssertionError(
            "idAsyncServer::RunFrame no longer stamps gameTime in a recognised way; the "
            "snapshot clock has to stay in step with idGameLocal's clock"
        )
    if not engine_tic:
        raise AssertionError(
            "idAsyncServer::RunFrame stamps snapshots from GetUserCmdTime()'s exact ladder, "
            "but Doom 3's idGameLocal advances by a fixed USERCMD_MSEC per frame"
        )
    require(client, "snapshotGameTime = snapshotGameFrame * common->GetUserCmdMSec();",
            "idAsyncClient's snapshot clock on idAsyncServer's ladder")
    require(client, "gameTime = gameFrame * common->GetUserCmdMSec();", "idAsyncClient's game clock")
    user_cmd_msec = body_of(common, "int idCommonLocal::GetUserCmdMSec( void ) const {", "Common.cpp")
    require(user_cmd_msec, "return USERCMD_MSEC;", "idCommonLocal::GetUserCmdMSec")

    # Doom 3's game: a fixed USERCMD_MSEC step per frame, and the snapshot's
    # gameTime taken as is on a client. Both trees share the network code.
    header = read(ROOT / "src" / "game" / "Game_local.h")
    if not re.search(r"static const int\s+msec = USERCMD_MSEC;", header):
        raise AssertionError("src/game's idGameLocal::msec is no longer the fixed USERCMD_MSEC step")
    run_frame = body_of(read(ROOT / "src" / "game" / "Game_local.cpp"),
                        "gameReturn_t idGameLocal::RunFrame(", "src/game Game_local.cpp")
    require(run_frame, "time += msec;", "src/game idGameLocal::RunFrame clock step")
    for tree in ("game", "d3xp"):
        network = read(ROOT / "src" / tree / "Game_network.cpp")
        snapshot = body_of(network, "void idGameLocal::ClientReadSnapshot(", f"src/{tree} Game_network.cpp")
        require(snapshot, "time = gameTime;", f"src/{tree} idGameLocal::ClientReadSnapshot")


def validate_reliable_routing() -> None:
    server = read(ROOT / "src" / "framework" / "async" / "AsyncServer.cpp")
    send = body_of(
        server,
        "void idAsyncServer::SendReliableGameMessage( int clientNum, const idBitMsg &msg, bool captureDemo )",
        "AsyncServer.cpp",
    )
    # The game passes MAX_CLIENTS for its server-demo pseudo client. Only a negative
    # clientNum may mean "everyone", or every instance-scoped event is delivered twice
    # and the exclusion the caller asked for is ignored.
    if "if ( clientNum >= 0 && clientNum < MAX_ASYNC_CLIENTS )" in send:
        raise AssertionError(
            "idAsyncServer::SendReliableGameMessage treats an out-of-range clientNum as a "
            "broadcast; the game's MAX_CLIENTS demo pseudo client then doubles every event"
        )
    require(send, "if ( clientNum >= 0 ) {", "idAsyncServer::SendReliableGameMessage")
    capture = "if ( captureDemo && idAsyncNetwork::multiViewDemo.IsRecording() )"
    require(send, capture, "idAsyncServer::SendReliableGameMessage MVD capture guard")
    # Multi-view demos need game calls Doom 3's API lacks (gate D9): the capture
    # is compiled only with OPEND3_ENABLE_MVD, which defaults to 0.
    gate = send.find("#if OPEND3_ENABLE_MVD")
    if gate < 0 or gate > send.find(capture):
        raise AssertionError(
            "idAsyncServer::SendReliableGameMessage's MVD capture is no longer behind OPEND3_ENABLE_MVD (gate D9)"
        )
    for header in ("MultiViewDemo.h", "NetworkSystem.h"):
        text = read(ROOT / "src" / "framework" / "async" / header)
        if not re.search(r"#ifndef OPEND3_ENABLE_MVD\s+#define OPEND3_ENABLE_MVD 0", text):
            raise AssertionError(f"{header} no longer defaults OPEND3_ENABLE_MVD to 0 (gate D9)")


def main() -> int:
    try:
        validate_rate_limiter()
        validate_network_clock()
        validate_reliable_routing()
    except AssertionError as error:
        print(f"mp_client_combat_effects: FAILED - {error}")
        return 1

    print("mp_client_combat_effects: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
