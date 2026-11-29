#!/usr/bin/env python3
"""Execute the engine's production subtitle cue selection and dialogue diagnostics.

The engine collects caption cues (snd_emitter.cpp, GetSubtitles). Drawing and
paginating them is game-side work: upstream's SubtitlePagingTest exercises
src/game/gamesys/SubtitlePaging.h from its SDK-licensed game, which openD3's
Doom 3 game does not have (roadmap GAME-09), so it is not built here.
"""
from pathlib import Path
import os
import subprocess
from sound_settings import body

ROOT = Path(__file__).resolve().parents[2]


def main():
    target = ROOT / '.tmp/audio/subtitle-tests'
    target.mkdir(parents=True, exist_ok=True)
    source = (ROOT / 'src/sound/snd_emitter.cpp').read_text()
    # The transcript lookup the overlay and the s_logSpeech audit share, then the cue selection
    # with authored captions, untranscribed markers and held tails.
    (target / 'SoundSubtitlesUnderTest.inc').write_text('\n'.join(body(source, signature) for signature in (
        'static const rvDeclLipSync* SoundDeclaredLipSync(', 'static bool SoundSubtitleTextUsable(',
        'static const rvDeclLipSync* SoundHelmetLipSync(',
        'static const char* SoundTranscriptText(', 'static bool SoundChannelSubtitle(', 'static void SoundKeepNewestSubtitle(',
        'void idSoundWorldLocal::RememberSubtitleTail(', 'void idSoundWorldLocal::ForgetSubtitleTails(',
        'int idSoundWorldLocal::GetSubtitles(', 'void SoundDialogueVoices_f(')))
    compiler = os.environ.get('CXX', 'clang++')
    for name in ('SoundSubtitlesTest',):
        exe = target / (name + ('.exe' if os.name == 'nt' else ''))
        subprocess.run([compiler, '-std=c++17', '-O2', '-I', str(ROOT), '-I', str(target),
                        str(ROOT / 'tools/tests/native' / (name + '.cpp')), '-o', str(exe)], check=True, cwd=ROOT)
        subprocess.run([str(exe)], check=True, cwd=ROOT)


if __name__ == '__main__':
    main()
