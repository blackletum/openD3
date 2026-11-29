#!/usr/bin/env python3
"""Focused contracts for resilient libvorbisfile sample decoding.

openD3 decodes Ogg samples with stb_vorbis (BeginOggLoad, LoadOgg forwards to
it). A file stb_vorbis decodes short is handed to libvorbisfile
(SoundSample_RecoverOggWithVorbisFile, called from FinishOggDecode on both the
inline and the worker path), which resynchronises past damaged pages and pads a
clean early end of stream with silence to the sample's declared length.
"""

from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SAMPLE_SOURCE = ROOT / "src" / "sound" / "OpenAL" / "AL_SoundSample.cpp"


def cxx_function_body(source: str, signature: str) -> str:
    start = source.find(signature)
    if start == -1:
        raise AssertionError(f"Missing function {signature!r}")
    open_brace = source.index("{", start)
    depth = 0
    for index in range(open_brace, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[open_brace + 1 : index]
    raise AssertionError(f"Unclosed function {signature!r}")


class OpenALOggDecodeContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = SAMPLE_SOURCE.read_text(encoding="utf-8", errors="replace")
        cls.recover = cxx_function_body(cls.source, "static unsigned int SoundSample_RecoverOggWithVorbisFile(")
        cls.finish = cxx_function_body(cls.source, "bool idSoundSample_OpenAL::FinishOggDecode(")
        cls.begin_ogg = cxx_function_body(cls.source, "bool idSoundSample_OpenAL::BeginOggLoad(")
        cls.load_ogg = cxx_function_body(cls.source, "bool idSoundSample_OpenAL::LoadOgg(")

    def test_short_decodes_reach_libvorbisfile(self) -> None:
        self.assertIn("return BeginOggLoad( filename, NULL );", self.load_ogg)
        self.assertIn("return FinishOggDecode( filename, decodedFrames );", self.begin_ogg)
        self.assertEqual(self.source.count("FinishOggDecode( "), 4, "inline, worker and finished decodes plus the definition")
        self.assertIn("decodedFrames < static_cast<unsigned int>( playLength )", self.finish)
        self.assertIn("SoundSample_RecoverOggWithVorbisFile( filename.c_str(),", self.finish)
        self.assertIn("static_cast<unsigned int>( playLength ) );", self.finish)
        # recovery may only lengthen what stb_vorbis decoded
        self.assertIn("if( recovered > decodedFrames )", self.finish)
        self.assertLess(self.finish.index("SoundSample_RecoverOggWithVorbisFile("),
                        self.finish.index("if( decodedFrames == 0 )"))

    def test_holes_are_recoverable_but_bounded(self) -> None:
        self.assertIn("static const int OGG_MAX_HOLE_RETRIES = 16;", self.source)
        self.assertIn("if( chunk == OV_HOLE )", self.recover)
        self.assertIn("++holeRetries > OGG_MAX_HOLE_RETRIES", self.recover)
        self.assertIn("continue;", self.recover)
        self.assertLess(
            self.recover.index("if( chunk == OV_HOLE )"),
            self.recover.index("if( chunk < 0 )"),
        )

    def test_eof_shortfall_is_silence_padded_to_declared_timeline(self) -> None:
        self.assertIn("const uint64 capacityBytes = static_cast<uint64>( capacityFrames ) * bytesPerFrame;", self.recover)
        self.assertIn("if( chunk == 0 )", self.recover)
        self.assertIn("reachedEof = true;", self.recover)
        self.assertIn("reachedEof && offset > 0 && offset < capacityBytes", self.recover)
        self.assertIn(
            "memset( reinterpret_cast<byte*>( pcm ) + offset, 0, static_cast<size_t>( capacityBytes - offset ) );",
            self.recover,
        )
        self.assertIn("offset = capacityBytes;", self.recover)
        self.assertNotIn("offset != capacityBytes", self.recover)

    def test_fatal_negatives_and_invalid_pcm_geometry_fail(self) -> None:
        self.assertIn("if( chunk < 0 )", self.recover)
        self.assertIn("chunkInfo == NULL || chunkInfo->channels != channels || chunkInfo->rate != sampleRate", self.recover)
        self.assertIn("static_cast<uint64>( chunk ) % bytesPerFrame != 0", self.recover)
        self.assertIn("ov_clear( &vorbisFile );", self.recover)
        self.assertIn("fileSystem->FreeFile( fileData );", self.recover)
        # nothing decoded by either decoder: the sample is refused; a short one plays short
        self.assertIn("if( decodedFrames == 0 )", self.finish)
        self.assertIn("failed to decode Ogg Vorbis", self.finish)
        self.assertIn("FreeData();", self.finish)
        self.assertIn("the file is damaged and plays short", self.finish)
        self.assertIn("return FinishOggLoad( NumChannels(), SampleRate(), decodedFrames );", self.finish)


if __name__ == "__main__":
    unittest.main(verbosity=2)
