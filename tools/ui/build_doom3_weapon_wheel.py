#!/usr/bin/env python3
# Copyright (C) 2026 DarkMatter Productions. GPL-3.0-or-later.
"""Writes openD3's weapon wheel: its GUI, materials, sound shaders and textures.

The wheel (docs/dev/weapon-wheel.md) is an inverted pentagram drawn over the
game while _weaponWheel is held. Its ten points sit 36 degrees apart,
clockwise from the top: even points on the corners of the inner pentagon, odd
points on the star's tips. src/game/WeaponWheel.cpp (and its src/d3xp twin)
feeds the GUI every animated value as gui:: state and draws it with the real
clock; this script places every window and must agree with that file on the
geometry.

Written here, all under content/baseod3/pak0/:

    guis/weaponwheel.gui                 the stock GUI
    materials/weaponwheel_opend3.mtr     its materials
    sound/weaponwheel_opend3.sndshd      its sound shaders
    guis/assets/opend3/wheel/*.tga       five small textures of its own: a soft
                                         stroke, a soft disc, a wide ember glow,
                                         a ring and a 36 degree arc of the circle

Everything else is retail Doom 3, referenced by name from the installed packs
and never copied: the Baphomet sigil of the death screen
(guis/assets/common/pentagramfx2), the drifting faces of the Hell monitors
(gui/faces1, gui/faces2), the HUD's weapon icons (guis/assets/hud/icons/*w,
named by the game), the soul cube's halo, Hell's whispers and choir, and the
death screen's hover pings.

GUI expression trap (Doom 3 groups operators of one priority to the right):
every expression here is a constant plus or minus one product.

Usage: build_doom3_weapon_wheel.py [--check]
"""

from __future__ import annotations

import math
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAK = ROOT / "content" / "baseod3" / "pak0"
GUI = PAK / "guis" / "weaponwheel.gui"
MTR = PAK / "materials" / "weaponwheel_opend3.mtr"
SND = PAK / "sound" / "weaponwheel_opend3.sndshd"
TEX = PAK / "guis" / "assets" / "opend3" / "wheel"

# geometry, canvas units (must match WeaponWheel.cpp)
CX, CY = 320.0, 240.0
POINTS = 10
R_RING = 150.0                                           # the circle; the tips lie on it
R_INNER = R_RING * math.cos(math.radians(72)) / math.cos(math.radians(36))   # 57.3
R_ICON_INNER = 103.0                                     # icons of the inner points, in the valleys
R_ICON_TIP = 192.0                                       # icons of the tips, beyond the circle
ICON_H = 38.0                                            # 64 px tiles at 0.6; wide tiles are twice as wide
STROKE_H = 12.0
ARC_RING_FRACTION = 0.90                                 # the arc texture's ring radius / half its size
ARC_SIZE = 2.0 * R_RING / ARC_RING_FRACTION
# GUI rotation (idWindow::SetupTransforms): positive degrees turn a window counter-clockwise on screen
ROTATE_SIGN = -1.0

# the star is traced from the bottom tip, point to point, as one stroke
TIP_ORDER = (2, 4, 1, 3, 0)                              # tips counted clockwise from the right horn

FONT_NAME = "fonts/an"
FONT_LABEL = "fonts/bank"


def num(value: float) -> str:
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def clock(degrees: float, radius: float) -> tuple[float, float]:
    """A point at a clock angle (degrees clockwise from the top) and radius."""
    rad = math.radians(degrees)
    return CX + radius * math.sin(rad), CY - radius * math.cos(rad)


def tip(j: int) -> tuple[float, float]:
    return clock(36.0 + 72.0 * j, R_RING)


def plus(constant: float, var: str, factor: float) -> str:
    """constant + var * factor, as one sum the GUI parser cannot regroup."""
    if abs(factor) < 1e-6:
        return num(constant)
    op = "+" if factor > 0 else "-"
    return f'{num(constant)} {op} "{var}" * {num(abs(factor))}'


def window(name: str, props: list[str], indent: int = 1) -> str:
    pad = "\t" * indent
    lines = [f"{pad}windowDef {name} {{"]
    lines += [f"{pad}\t{p}" for p in props]
    lines.append(f"{pad}}}")
    return "\n".join(lines)


def color(key: str) -> str:
    return f'"gui::{key}_r", "gui::{key}_g", "gui::{key}_b", "gui::{key}_a"'


def build_gui() -> str:
    parts: list[str] = []
    stretch = ["screenstretchx fill", "screenstretchy fill"]

    # the veil: black, and the faces of the Hell monitors drifting in it
    parts.append(window("Veil", ["rect 0, 0, 640, 480", 'backcolor 0, 0, 0, "gui::veil"', "noevents 1", *stretch]))
    parts.append(window("Faces", ["rect 0, 0, 640, 480", 'background "gui/faces1"',
                                  'matcolor "gui::faces" * 0.55, "gui::faces" * 0.08, "gui::faces" * 0.03, 1',
                                  "noevents 1", *stretch]))
    parts.append(window("Faces2", ["rect 0, 0, 640, 480", 'background "gui/faces2"',
                                   'matcolor 0.35, 0.06, 0.03, "gui::faces" * 0.5', "noevents 1", *stretch]))

    # the death screen's Baphomet sigil, turning slowly behind the star
    size = 440.0
    parts.append(window("Sigil", [f"rect {num(CX - size / 2)}, {num(CY - size / 2)}, {num(size)}, {num(size)}",
                                  'background "guis/opend3/wheel/sigil"', 'matcolor 0.75, 0.14, 0.04, "gui::sigil"',
                                  'rotate "gui::sigil_rot"', "noevents 1"]))

    # a dark well at the heart, under the name
    well = 150.0
    parts.append(window("Shade", [f"rect {num(CX - well / 2)}, {num(CY - well / 2)}, {num(well)}, {num(well)}",
                                  'background "guis/opend3/wheel/shade"', 'matcolor 0, 0, 0, "gui::shade"', "noevents 1"]))

    # the circle, in ten pieces that burn round
    for k in range(POINTS):
        parts.append(window(f"Arc{k}", [
            f"rect {num(CX - ARC_SIZE / 2)}, {num(CY - ARC_SIZE / 2)}, {num(ARC_SIZE)}, {num(ARC_SIZE)}",
            'background "guis/opend3/wheel/arc"', f'matcolor 1, 0.42, 0.1, "gui::arc{k}"',
            f"rotate {num(ROTATE_SIGN * (18.0 + 36.0 * k))}", "noevents 1"]))

    # the five strokes of the star, each burning from tip to tip
    for k in range(5):
        ax, ay = tip(TIP_ORDER[k])
        bx, by = tip(TIP_ORDER[(k + 1) % 5])
        length = math.hypot(bx - ax, by - ay)
        dx, dy = (bx - ax) / length, (by - ay) / length
        mx, my = (ax + bx) / 2, (ay + by) / 2
        angle = math.degrees(math.atan2(dy, dx))
        var = f"gui::l{k}"
        rect = ", ".join([plus(ax, var, (mx - ax) - length / 2), plus(ay - STROKE_H / 2, var, my - ay),
                          f'"{var}" * {num(length)}', num(STROKE_H)])
        parts.append(window(f"Line{k}", [f"rect {rect}", 'background "guis/opend3/wheel/stroke"',
                                         f'matcolor "gui::line_r", "gui::line_g", "gui::line_b", "gui::l{k}_a"',
                                         f"rotate {num(ROTATE_SIGN * angle)}", "noevents 1"]))
        spark = 20.0
        srect = ", ".join([plus(ax - spark / 2, var, length * dx), plus(ay - spark / 2, var, length * dy),
                           num(spark), num(spark)])
        parts.append(window(f"Spark{k}", [f"rect {srect}", 'background "guis/opend3/wheel/disc"',
                                          f'matcolor 1, 0.85, 0.5, "gui::l{k}_spark"', "noevents 1"]))

    # the points
    for p in range(POINTS):
        tip_point = p % 2 == 1
        degrees = 36.0 * p
        nx, ny = clock(degrees, R_RING if tip_point else R_INNER)
        ix, iy = clock(degrees, R_ICON_TIP if tip_point else R_ICON_INNER)
        node = 22.0 if tip_point else 17.0
        brand = node + 16.0
        key = f"p{p}"
        parts.append(window(f"Brand{p}", [f"rect {num(nx - brand / 2)}, {num(ny - brand / 2)}, {num(brand)}, {num(brand)}",
                                          'background "guis/opend3/wheel/brand"', f'matcolor 1, 0.62, 0.22, "gui::{key}_brand"',
                                          "noevents 1"]))
        parts.append(window(f"Node{p}", [f"rect {num(nx - node / 2)}, {num(ny - node / 2)}, {num(node)}, {num(node)}",
                                         'background "guis/opend3/wheel/disc"', f"matcolor {color(key + '_n')}", "noevents 1"]))
        if p == 9:
            halo = ICON_H * 1.6
            parts.append(window(f"Halo{p}", [f"rect {num(ix - halo / 2)}, {num(iy - halo / 2)}, {num(halo)}, {num(halo)}",
                                             'background "guis/assets/hud/icons/scube2w"',
                                             f'matcolor 1, 0.65, 0.2, "gui::{key}_halo"', "noevents 1"]))
        wide = f"gui::{key}_wide"
        # an ember glow behind the lit point's icon
        glow_w, glow_h = ICON_H * 3.6, ICON_H * 2.6
        parts.append(window(f"Glow{p}", [
            f"rect {num(ix - glow_w / 2)}, {num(iy - glow_h / 2)}, {num(glow_w)}, {num(glow_h)}",
            'background "guis/opend3/wheel/glow"', f'matcolor 1, 0.32, 0.06, "gui::{key}_glow"', "noevents 1"]))
        parts.append(window(f"Icon{p}", [
            f"rect {plus(ix - ICON_H / 2, wide, -ICON_H / 2)}, {num(iy - ICON_H / 2)}, {plus(ICON_H, wide, ICON_H)}, {num(ICON_H)}",
            f'background "gui::{key}_icon"', f"matcolor {color(key + '_i')}", "noevents 1"]))
        parts.append(window(f"Label{p}", [
            f"rect {num(ix - 50)}, {num(iy - 8)}, 100, 16", f'text "gui::{key}_label"', f'font "{FONT_LABEL}"',
            "textscale 0.17", "textalign 1", f"forecolor {color(key + '_i')}", "noevents 1"]))
        small = ICON_H * 0.45
        altwide = f"gui::{key}_altwide"
        ax = ix + ICON_H * 0.55
        parts.append(window(f"Alt{p}", [
            f"rect {num(ax)}, {num(iy - ICON_H * 0.5 - small * 0.6)}, {plus(small, altwide, small)}, {num(small)}",
            f'background "gui::{key}_alt"', f'matcolor 1, 0.55, 0.25, "gui::{key}_alt_a"', "noevents 1"]))
        parts.append(window(f"Ammo{p}", [
            f"rect {num(ix - 40)}, {num(iy + ICON_H / 2 - 1)}, 80, 14", f'text "gui::{key}_ammo"', f'font "{FONT_NAME}"',
            "textscale 0.2", "textalign 1", f"forecolor {color(key + '_t')}", "noevents 1"]))

    # the heart names the lit point
    parts.append(window("Name", [f"rect {num(CX - 120)}, {num(CY + 2)}, 240, 20", 'text "gui::name"', f'font "{FONT_NAME}"',
                                 "textscale 0.3", "textalign 1", f"forecolor {color('name')}", "noevents 1"]))
    parts.append(window("AmmoLine", [f"rect {num(CX - 120)}, {num(CY + 22)}, 240, 18", 'text "gui::ammo"', f'font "{FONT_NAME}"',
                                     "textscale 0.26", "textalign 1", f"forecolor {color('name')}", "noevents 1"]))
    parts.append(window("Note", [f"rect {num(CX - 120)}, {num(CY + 40)}, 240, 14", 'text "gui::note"', f'font "{FONT_LABEL}"',
                                 "textscale 0.17", "textalign 1", f"forecolor {color('name')}", "noevents 1"]))

    # the mouse's ember
    cursor = 26.0
    parts.append(window("Cursor", [f'rect "gui::cx" - {num(cursor / 2)}, "gui::cy" - {num(cursor / 2)}, {num(cursor)}, {num(cursor)}',
                                   'background "guis/opend3/wheel/disc"', 'matcolor 1, 0.75, 0.4, "gui::cur_a"', "noevents 1"]))

    header = (
        "// openD3 weapon wheel. Generated by tools/ui/build_doom3_weapon_wheel.py; do not edit.\n"
        "// docs/dev/weapon-wheel.md describes it; src/game/WeaponWheel.cpp feeds every gui:: value.\n\n"
    )
    body = "\n".join(parts)
    return header + "windowDef Desktop {\n\trect 0, 0, 640, 480\n\tbackcolor 0, 0, 0, 0\n\tnocursor 1\n\n" + body + "\n}\n"


def build_mtr() -> str:
    add = "blend gl_src_alpha, gl_one"
    entries = [
        ("guis/opend3/wheel/sigil", add, "guis/assets/common/pentagramfx2.tga", "the death screen's Baphomet sigil (retail)"),
        ("guis/opend3/wheel/stroke", add, "guis/assets/opend3/wheel/stroke.tga", "a stroke of the star"),
        ("guis/opend3/wheel/disc", add, "guis/assets/opend3/wheel/disc.tga", "nodes, sparks and the cursor"),
        ("guis/opend3/wheel/glow", add, "guis/assets/opend3/wheel/glow.tga", "the ember glow behind the lit point"),
        ("guis/opend3/wheel/brand", add, "guis/assets/opend3/wheel/brand.tga", "the ring round the weapon in hand"),
        ("guis/opend3/wheel/arc", add, "guis/assets/opend3/wheel/arc.tga", "a tenth of the circle"),
        ("guis/opend3/wheel/shade", "blend blend", "guis/assets/opend3/wheel/disc.tga", "the dark well at the heart"),
    ]
    out = ["// openD3 weapon wheel materials. Generated by tools/ui/build_doom3_weapon_wheel.py; do not edit.", ""]
    for name, blend, image, note in entries:
        out += [f"// {note}", name, "{", "\t{",f"\t\t{blend}", f"\t\tmap\t{image}", "\t\tcolored", "\t\tclamp", "\t}", "}", ""]
    return "\n".join(out)


def build_snd() -> str:
    shaders = [
        ("opend3_wheel_open", "the wheel opens: Hell's horror choir", -9,
         ["sound/ed/hell/choir_cluster_loop3_horror.wav"]),
        ("opend3_wheel_whisper", "the wheel opens: a whisper from Hell", -4,
         ["sound/vo/hell/whisper_death.wav", "sound/vo/hell/whisper_life.wav",
          "sound/xian/unsettling/1shot_clutter_02.wav", "sound/xian/unsettling/1shot_clutter_04.wav"]),
        ("opend3_wheel_tick", "a new point lights: the death screen's hover ping", -8,
         ["sound/ed/gui/ping.wav"]),
        ("opend3_wheel_take", "a weapon is taken: the death screen's chosen ping", -5,
         ["sound/ed/gui/ping2.wav"]),
    ]
    out = ["// openD3 weapon wheel sounds. Generated by tools/ui/build_doom3_weapon_wheel.py; do not edit.",
           "// Every sample is retail Doom 3's, played by name from the installed packs.", ""]
    for name, note, volume, files in shaders:
        out += [f"// {note}", name, "{", "\tminDistance\t1", "\tmaxDistance\t10", f"\tvolume\t{volume}", "\tno_occlusion"]
        if len(files) > 1:
            out.append("\tno_dups")
        out.append("")
        out += [f"\t{f}" for f in files]
        out += ["}", ""]
    return "\n".join(out)


# --- textures: white, intensity in alpha; written as run-length TGA -----------------------------

def tga(width: int, height: int, alpha) -> bytes:
    """32-bit run-length TGA, white with the given alpha (rows top to bottom)."""
    header = struct.pack("<BBBHHBHHHHBB", 0, 0, 10, 0, 0, 0, 0, 0, width, height, 32, 0x28)
    out = bytearray(header)
    for y in range(height):
        row = [max(0, min(255, int(round(alpha(x, y) * 255.0)))) for x in range(width)]
        x = 0
        while x < width:
            run = 1
            while x + run < width and run < 128 and row[x + run] == row[x]:
                run += 1
            if run > 1:
                v = row[x]
                out += bytes([0x80 | (run - 1), v, v, v, v])
                x += run
                continue
            start = x
            x += 1
            while x < width and x - start < 128 and (x + 1 >= width or row[x + 1] != row[x]):
                x += 1
            out.append(x - start - 1)
            for v in row[start:x]:
                out += bytes([v, v, v, v])
    out += b"\x00\x00\x00\x00\x00\x00\x00\x00TRUEVISION-XFILE.\x00"
    return bytes(out)


def gauss(d: float, sigma: float) -> float:
    return math.exp(-0.5 * (d / sigma) ** 2)


def tex_stroke() -> bytes:
    w, h = 128, 16

    def a(x, y):
        d = abs(y + 0.5 - h / 2)
        along = min(x + 0.5, w - x - 0.5) / 6.0
        return min(1.0, 0.95 * gauss(d, 1.1) + 0.35 * gauss(d, 3.5)) * min(1.0, along)
    return tga(w, h, a)


def tex_disc() -> bytes:
    n = 64

    def a(x, y):
        r = math.hypot(x + 0.5 - n / 2, y + 0.5 - n / 2) / (n / 2)
        return min(1.0, 0.9 * gauss(r, 0.16) + 0.35 * gauss(r, 0.42)) * max(0.0, min(1.0, (1.0 - r) * 8))
    return tga(n, n, a)


def tex_glow() -> bytes:
    n = 64

    def a(x, y):
        r = math.hypot(x + 0.5 - n / 2, y + 0.5 - n / 2) / (n / 2)
        return 0.8 * gauss(r, 0.38) * max(0.0, min(1.0, (1.0 - r) * 4))
    return tga(n, n, a)


def tex_brand() -> bytes:
    n = 64

    def a(x, y):
        r = math.hypot(x + 0.5 - n / 2, y + 0.5 - n / 2) / (n / 2)
        return min(1.0, 0.9 * gauss(r - 0.72, 0.035) + 0.25 * gauss(r - 0.72, 0.12)) * max(0.0, min(1.0, (1.0 - r) * 8))
    return tga(n, n, a)


def tex_arc() -> bytes:
    n = 512
    half = n / 2

    def a(x, y):
        dx, dy = x + 0.5 - half, y + 0.5 - half
        r = math.hypot(dx, dy) / half
        if r < 0.8:
            return 0.0
        degrees = math.degrees(math.atan2(dx, -dy))       # clockwise from the top
        edge = min(1.0, max(0.0, (18.4 - abs(degrees)) / 1.2))
        if edge <= 0.0:
            return 0.0
        ring = 0.95 * gauss(r - ARC_RING_FRACTION, 0.0045) + 0.3 * gauss(r - ARC_RING_FRACTION, 0.016)
        outer = 0.45 * gauss(r - 0.965, 0.003)
        return min(1.0, ring + outer) * edge
    return tga(n, n, a)


def outputs() -> dict[Path, bytes]:
    return {
        GUI: build_gui().encode("ascii"),
        MTR: build_mtr().encode("ascii"),
        SND: build_snd().encode("ascii"),
        TEX / "stroke.tga": tex_stroke(),
        TEX / "disc.tga": tex_disc(),
        TEX / "glow.tga": tex_glow(),
        TEX / "brand.tga": tex_brand(),
        TEX / "arc.tga": tex_arc(),
    }


def main() -> int:
    files = outputs()
    if "--check" in sys.argv[1:]:
        stale = [path for path, data in files.items() if not path.exists() or path.read_bytes() != data]
        for path in stale:
            print(f"stale: {path.relative_to(ROOT)}")
        return 1 if stale else 0
    for path, data in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        print(f"wrote {path.relative_to(ROOT)} ({len(data)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
