#!/usr/bin/env python3
"""Regression checks for pointer-width safety in the savegame stream.

GitHub issue #78: ``idScriptObject::Restore`` used to declare ``size_t size``
and call ``savefile->ReadInt( (int &)size )``.  ``idFile::ReadInt`` writes
exactly four bytes, so on any LP64 target the upper four bytes of the
``size_t`` kept whatever happened to be in that stack slot.  The subsequent
size comparison and ``Read( data, size )`` then depended on uninitialized
stack, which is why x86-64 usually survived and AArch64 did not - it either
errored out or desynchronized the whole restore stream, leaving the game
spinning on a load screen until the OOM killer took it.

The savegame reader/writer pair must therefore never bind a fixed-width read to
a reference whose width is not that of the reader. Doom 3's game had the same
cast; openD3 reads the size into an int in both game trees (src/game, src/d3xp).
"""

import os
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
GAME_LIBS_ROOT = Path(os.environ.get("OPEND3_GAMELIBS_REPO", ROOT)).resolve()

SCRIPT_PROGRAM_SOURCES = (
    "src/game/script/Script_Program.cpp",
    "src/d3xp/script/Script_Program.cpp",
)

# Directories whose save/restore code the check sweeps: both game trees.
SWEPT_GAME_DIRS = ("src/game", "src/d3xp")

# Casting a fixed-width read onto a reference is only width-safe when the cast
# type is itself that width.  Anything wider (or pointer-sized) silently leaves
# the high bytes untouched.
WIDE_CAST_TYPES = (
    "size_t",
    "long",
    "unsigned long",
    "long long",
    "unsigned long long",
    "ptrdiff_t",
    "intptr_t",
    "uintptr_t",
    "time_t",
    "ID_TIME_T",
)

READ_WRITE_CALL = re.compile(
    r"\b(Read|Write)(Int|Short|Byte|Bool|Float|Signed?Char)\s*\(\s*\(\s*([A-Za-z_][A-Za-z0-9_ ]*?)\s*&\s*\)"
)


def read_game_libs(relative_path: str) -> str:
    return (GAME_LIBS_ROOT / relative_path).read_text(encoding="utf-8", errors="replace")


def require(haystack: str, needle: str, context: str) -> None:
    if needle not in haystack:
        raise AssertionError(f"Missing {needle!r} in {context}")


def reject(haystack: str, needle: str, context: str) -> None:
    if needle in haystack:
        raise AssertionError(f"Unexpected {needle!r} in {context}")


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def function_body(source: str, signature: str, context: str) -> str:
    start = source.find(signature)
    if start < 0:
        raise AssertionError(f"Missing {signature!r} in {context}")
    depth = 0
    for index in range(source.index("{", start), len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]
    raise AssertionError(f"Unterminated {signature!r} in {context}")


def validate_script_object_size_contract() -> None:
    for relative_path in SCRIPT_PROGRAM_SOURCES:
        source = read_game_libs(relative_path)
        context = f"{relative_path} script-object savegame size"

        # the exact shape that produced issue #78
        reject(source, "(int &)size", context)
        reject(source, "(int&)size", context)

        restore = function_body(source, "void idScriptObject::Restore( idRestoreGame *savefile ) {", context)
        # the saved size is read into an int, the width ReadInt writes
        if re.search(r"^\s*int\s+size\s*;", restore, re.MULTILINE) is None:
            raise AssertionError(f"Missing an int size declaration in {context}")
        require(restore, "savefile->ReadInt( size );", context)
        # A size that differs from the type's, a negative one included, is an
        # error before Read() uses it.
        require(
            restore,
            "if ( size != (int)type->Size() ) {",
            f"{context} (the saved size must equal the type size before Read())",
        )
        compare = restore.index("if ( size != (int)type->Size() ) {")
        if restore.index("savefile->Read( data, size );") < compare:
            raise AssertionError(f"{context}: Read() runs before the size check")

        save = function_body(source, "void idScriptObject::Save( idSaveGame *savefile ) const {", context)
        if re.search(r"^\s*int\s+size\s*;", save, re.MULTILINE) is None:
            raise AssertionError(f"Missing an int size declaration in {context} (the writer)")
        require(save, "savefile->WriteInt( size );", f"{context} (the writer stores an int)")


def validate_no_wide_reference_casts() -> None:
    offenders = []

    for game_dir in SWEPT_GAME_DIRS:
        directory = GAME_LIBS_ROOT / game_dir
        if not directory.is_dir():
            raise AssertionError(f"Missing game-library directory {directory}")

        for path in sorted(directory.rglob("*.cpp")):
            text = path.read_text(encoding="utf-8", errors="replace")
            for match in READ_WRITE_CALL.finditer(text):
                cast_type = " ".join(match.group(3).split())
                cast_type = cast_type.replace("const ", "").strip()
                if cast_type in WIDE_CAST_TYPES:
                    line = text.count("\n", 0, match.start()) + 1
                    offenders.append(
                        f"{path.relative_to(GAME_LIBS_ROOT).as_posix()}:{line}: "
                        f"{match.group(1)}{match.group(2)} bound to a ({cast_type} &) reference"
                    )

    if offenders:
        raise AssertionError(
            "Fixed-width savegame accessors bound to wider references "
            "(only the low bytes are written; the rest stay uninitialized):\n  "
            + "\n  ".join(offenders)
        )


def validate_ci_smoke() -> None:
    # openD3 has no CI workflows yet (openQ4's were removed); local validation
    # is the registration that remains.
    runner = read("tools/validation/opend3_validate.py")
    require(runner, "savegame_pointer_width_safety.py", "validation runner")


def main() -> None:
    validate_script_object_size_contract()
    validate_no_wide_reference_casts()
    validate_ci_smoke()
    print("savegame_pointer_width_safety: ok")


if __name__ == "__main__":
    main()
