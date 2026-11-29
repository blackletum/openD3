#!/usr/bin/env python3
"""Execute production scheduler methods and the SP/MP/network timestamp boundaries of Doom 3's game."""
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def definition(text, name):
    match = re.search(r'\b(?:int|float)\s+' + re.escape(name) + r'\([^;{}]*\)\s*const\s*\{', text)
    if not match:
        raise RuntimeError('Missing production clock definition: ' + name)
    start = text.index('{', match.start())
    depth = 1
    end = start + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[match.start():end]


def main():
    compiler = next((shutil.which(c) for c in ('clang++', 'g++', 'c++') if shutil.which(c)), None)
    if not compiler:
        raise RuntimeError('Executable clock coverage requires a C++ compiler')
    header = (ROOT / 'src/framework/Common.h').read_text(encoding='utf-8')
    common = (ROOT / 'src/framework/Common.cpp').read_text(encoding='utf-8')
    usercmd = (ROOT / 'src/framework/UsercmdGen.h').read_text(encoding='utf-8')
    constants = '\n'.join(re.findall(r'const int USERCMD_(?:HZ|MSEC)\s*=.*?;', usercmd))
    assert len(constants.splitlines()) == 2
    methods = '\n'.join(definition(header, name) for name in (
        'GetUserCmdTime', 'GetUserCmdDeltaMsec', 'GetUserCmdMsecNumerator', 'GetUserCmdMsecDenominator'))
    methods += '\n' + '\n'.join(definition(common, 'idCommonLocal::' + name).replace('idCommonLocal::', '')
                                 for name in ('GetUserCmdHz', 'GetUserCmdMSec'))
    # Doom 3's game ticks the same way in both modes: idGameLocal::RunFrame adds its
    # fixed msec (USERCMD_MSEC, Game_local.h) to the game time once per frame. The
    # async server stamps each frame's gameTime from the engine's tick length, so the
    # two clocks must agree tick for tick. (Upstream's merged game_sp/game_mp frame
    # step, with its slow-motion msec and multiplayer frame resync, is SDK-licensed
    # game code openD3 does not have.)
    game = (ROOT / 'src/game/Game_local.cpp').read_text(encoding='utf-8')
    game_header = (ROOT / 'src/game/Game_local.h').read_text(encoding='utf-8')
    server = (ROOT / 'src/framework/async/AsyncServer.cpp').read_text(encoding='utf-8')
    assert re.search(r'static const int\s+msec = USERCMD_MSEC;', game_header), 'the game tick is no longer USERCMD_MSEC'
    run_frame = game[game.index('gameReturn_t idGameLocal::RunFrame('):]
    run_frame = run_frame[run_frame.index('} else do {'):]
    frame_step = re.match(r'\} else do \{\s*(?://[^\n]*\s*)?(framenum\+\+;\s*previousTime = time;\s*time \+= msec;)', run_frame, re.S).group(1)
    network_step = re.search(r'gameTime = gameFrame \* common->GetUserCmdMSec\(\);', server).group()
    source = r'''
#include <cstdio>
#include <cstdlib>
#include <cstring>
CHECK_CONSTANTS
struct Common { CHECK_METHODS
  int warnings=0; template<class... A> void Warning(const char*, A...) { ++warnings; } };
static Common owner; static Common *common=&owner;
struct Game { static const int msec = USERCMD_MSEC; int time=0, previousTime=0, framenum=0; bool isMultiplayer=false;
  void Frame() { FRAME_STEP } };
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "line %d: %s\n", __LINE__, #x); std::exit(1); } } while(0)
int main() {
  Game sp,mp; mp.isMultiplayer=true;
  CHECK(owner.GetUserCmdTime(-1)==0 && owner.GetUserCmdTime(0)==0);
  CHECK(owner.GetUserCmdMSec()==16 && owner.GetUserCmdHz()==60);
  for(int gameFrame=1;gameFrame<=1000000;++gameFrame) {
    sp.Frame(); mp.Frame();
    int gameTime; NETWORK_STEP
    CHECK(gameTime==sp.time && gameTime==mp.time && gameTime==gameFrame*16);
    CHECK(sp.time-sp.previousTime==16 && mp.time-mp.previousTime==16 && sp.framenum==gameFrame && mp.framenum==gameFrame);
    CHECK(owner.GetUserCmdTime(gameFrame)==static_cast<long long>(gameFrame)*1000/60);
    const int delta=owner.GetUserCmdDeltaMsec(gameFrame); CHECK(delta==16 || delta==17);
  }
  CHECK(owner.warnings==0);
  std::puts("production scheduler/SP/MP/network clocks: one million ticks agree");
}
'''
    for marker, value in [('CHECK_CONSTANTS', constants), ('CHECK_METHODS', methods),
                          ('FRAME_STEP', frame_step), ('NETWORK_STEP', network_step)]:
        source = source.replace(marker, value)
    temporary = ROOT / '.tmp/clock-ownership'
    temporary.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=temporary) as directory:
        path = Path(directory)
        (path / 'clock.cpp').write_text(source, encoding='utf-8')
        executable = path / 'clock.exe'
        subprocess.run([compiler, '-std=c++17', '-O2', str(path / 'clock.cpp'), '-o', str(executable)],
                       cwd=ROOT, check=True)
        subprocess.run([str(executable)], cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
