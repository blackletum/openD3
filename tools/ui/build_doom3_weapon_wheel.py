#!/usr/bin/env python3
# Copyright (C) 2026 DarkMatter Productions. GPL-3.0-or-later.
"""Writes openD3's weapon wheels: their GUIs, materials, sound shaders and textures.

The weapon wheel (docs/dev/weapon-wheel.md) is drawn over the game while
_weaponWheel is held. Its ten points sit 36 degrees apart, clockwise from the
top. It comes in two styles, chosen by g_weaponWheelPentagram:

    guis/weaponwheel.gui            the default: Doom 3's HUD, a ring of ten
                                    chamfered teal cells traced by glowing
                                    hairlines, with scan lines and pips
    guis/weaponwheel_pentagram.gui  Hell's pentagram: even points on the
                                    corners of the inner pentagon, odd points
                                    on the star's tips

src/game/WeaponWheel.cpp (and its src/d3xp twin) feeds both GUIs every
animated value as gui:: state, colours included, and draws them with the real
clock; this script places every window and must agree with that file on the
point angles.

Also written, all under content/baseod3/pak0/:

    materials/weaponwheel_opend3.mtr     the materials of both styles
    sound/weaponwheel_opend3.sndshd      their sound shaders
    guis/assets/opend3/wheel/*.tga       small textures of openD3's own

Everything else is retail Doom 3, referenced by name from the installed packs
and never copied: the HUD's weapon icons (guis/assets/hud/icons/*w, named by
the game) and pip (guis/assets/hud/weapons), the soul cube's halo, Doom 3's
GUI clicks; for the pentagram the death screen's Baphomet sigil
(guis/assets/common/pentagramfx2), the Hell monitors' faces (gui/faces1,
gui/faces2), Hell's whispers and choir and the death screen's pings.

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
GUI_HUD = PAK / "guis" / "weaponwheel.gui"
GUI_PENTAGRAM = PAK / "guis" / "weaponwheel_pentagram.gui"
MTR = PAK / "materials" / "weaponwheel_opend3.mtr"
SND = PAK / "sound" / "weaponwheel_opend3.sndshd"
TEX = PAK / "guis" / "assets" / "opend3" / "wheel"

CX, CY = 320.0, 240.0
POINTS = 10
# GUI rotation (idWindow::SetupTransforms): positive degrees turn a window counter-clockwise on screen
ROTATE_SIGN = -1.0
FONT_NAME = "fonts/an"
FONT_LABEL = "fonts/bank"

# --- the pentagram ------------------------------------------------------------------------------
R_RING = 124.0                                           # the circle; the tips lie on it
R_INNER = R_RING * math.cos(math.radians(72)) / math.cos(math.radians(36))   # 47.4
R_ICON_INNER = 86.0                                      # icons of the inner points, in the valleys
R_ICON_TIP = 158.0                                       # icons of the tips, beyond the circle
P_ICON_H = 31.0
STROKE_H = 10.0
ARC_RING_FRACTION = 0.90                                 # the arc texture's ring radius / half its size
ARC_SIZE = 2.0 * R_RING / ARC_RING_FRACTION
TIP_ORDER = (2, 4, 1, 3, 0)                              # the star is traced from the bottom tip

# --- the HUD ring -------------------------------------------------------------------------------
H_R_IN = 92.0                                            # the cells' inner and outer radii
H_R_OUT = 150.0
H_HALF = 158.0                                           # half the sector texture's span
H_SECTOR_HALF_DEG = 16.2                                 # half a cell's angle: 3.6 degree gaps
H_CHAMFER = 9.0                                          # the 45 degree cut on a cell's outer corners
H_ICON_R = 124.0
H_ICON_H = 28.0
H_PLATE_W, H_PLATE_H, H_PLATE_CUT = 144.0, 58.0, 10.0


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


def square(cx: float, cy: float, size: float) -> str:
    return f"rect {num(cx - size / 2)}, {num(cy - size / 2)}, {num(size)}, {num(size)}"


def veil() -> list[str]:
    return [window("Veil", ["rect 0, 0, 640, 480", 'backcolor 0, 0, 0, "gui::veil"', "noevents 1",
                            "screenstretchx fill", "screenstretchy fill"])]


def point_contents(p: int, ix: float, iy: float, icon_h: float, halo_color: str) -> list[str]:
    """A point's icon, its name where no icon is installed, its partner and its ammunition."""
    key = f"p{p}"
    wide = f"gui::{key}_wide"
    parts = []
    if p == 9:
        halo = icon_h * 1.6
        parts.append(window(f"Halo{p}", [square(ix, iy, halo), 'background "guis/assets/hud/icons/scube2w"',
                                         f'matcolor {halo_color}, "gui::{key}_halo"', "noevents 1"]))
    parts.append(window(f"Icon{p}", [
        f"rect {plus(ix - icon_h / 2, wide, -icon_h / 2)}, {num(iy - icon_h / 2)}, {plus(icon_h, wide, icon_h)}, {num(icon_h)}",
        f'background "gui::{key}_icon"', f"matcolor {color(key + '_i')}", "noevents 1"]))
    parts.append(window(f"Label{p}", [
        f"rect {num(ix - 45)}, {num(iy - 7)}, 90, 14", f'text "gui::{key}_label"', f'font "{FONT_LABEL}"',
        "textscale 0.16", "textalign 1", f"forecolor {color(key + '_i')}", "noevents 1"]))
    small = icon_h * 0.45
    altwide = f"gui::{key}_altwide"
    parts.append(window(f"Alt{p}", [
        f"rect {num(ix + icon_h * 0.55)}, {num(iy - icon_h * 0.5 - small * 0.5)}, {plus(small, altwide, small)}, {num(small)}",
        f'background "gui::{key}_alt"', f'matcolor {color(key + "_i").rsplit(",", 1)[0]}, "gui::{key}_alt_a"', "noevents 1"]))
    parts.append(window(f"Ammo{p}", [
        f"rect {num(ix - 40)}, {num(iy + icon_h / 2 - 1)}, 80, 13", f'text "gui::{key}_ammo"', f'font "{FONT_NAME}"',
        "textscale 0.18", "textalign 1", f"forecolor {color(key + '_t')}", "noevents 1"]))
    return parts


def cursor(rgb: str) -> list[str]:
    size = 22.0
    return [window("Cursor", [f'rect "gui::cx" - {num(size / 2)}, "gui::cy" - {num(size / 2)}, {num(size)}, {num(size)}',
                              'background "guis/opend3/wheel/disc"', f'matcolor {rgb}, "gui::cur_a"', "noevents 1"])]


def header(style: str) -> str:
    return (f"// openD3 weapon wheel, {style}. Generated by tools/ui/build_doom3_weapon_wheel.py; do not edit.\n"
            "// docs/dev/weapon-wheel.md describes it; src/game/WeaponWheel.cpp feeds every gui:: value.\n\n")


FULL_SCREEN = ("Veil", "Faces", "Faces2")


def desktop(parts: list[str]) -> str:
    """The full-screen layers on the desktop; everything else in "Wheel", which the
    game moves sideways by ui_weaponWheelOffset (gui::wheel_x, canvas units)."""
    screen = [p for p in parts if p.split("{", 1)[0].split()[-1] in FULL_SCREEN]
    wheel = [p for p in parts if p not in screen]
    nested = "\n".join("\t" + line for part in wheel for line in part.split("\n"))
    container = ("\twindowDef Wheel {\n\t\trect \"gui::wheel_x\", 0, 640, 480\n\t\tnoclip 1\n\t\tnoevents 1\n\n"
                 + nested + "\n\t}")
    return ("windowDef Desktop {\n\trect 0, 0, 640, 480\n\tbackcolor 0, 0, 0, 0\n\tnocursor 1\n\n"
            + "\n".join(screen + [container]) + "\n}\n")


def build_gui_pentagram() -> str:
    parts = veil()
    stretch = ["screenstretchx fill", "screenstretchy fill"]
    # a soft dark disc behind the wheel keeps it legible without dimming the view
    parts.append(window("Backing", [square(CX, CY, 470.0), 'background "guis/opend3/wheel/shadeglow"',
                                    'matcolor 0, 0, 0, "gui::backing"', "noevents 1"]))
    # the faces of the Hell monitors drifting in the veil
    parts.append(window("Faces", ["rect 0, 0, 640, 480", 'background "gui/faces1"',
                                  'matcolor "gui::faces" * 0.55, "gui::faces" * 0.08, "gui::faces" * 0.03, 1',
                                  "noevents 1", *stretch]))
    parts.append(window("Faces2", ["rect 0, 0, 640, 480", 'background "gui/faces2"',
                                   'matcolor 0.35, 0.06, 0.03, "gui::faces" * 0.5', "noevents 1", *stretch]))
    # the death screen's Baphomet sigil, turning slowly behind the star
    parts.append(window("Sigil", [square(CX, CY, 340.0), 'background "guis/opend3/wheel/sigil"',
                                  'matcolor 0.75, 0.14, 0.04, "gui::sigil"', 'rotate "gui::sigil_rot"', "noevents 1"]))
    parts.append(window("Shade", [square(CX, CY, 104.0), 'background "guis/opend3/wheel/shade"',
                                  'matcolor 0, 0, 0, "gui::shade"', "noevents 1"]))

    # the circle, in ten pieces that burn round
    for k in range(POINTS):
        parts.append(window(f"Arc{k}", [square(CX, CY, ARC_SIZE), 'background "guis/opend3/wheel/arc"',
                                        f'matcolor 1, 0.42, 0.1, "gui::arc{k}"',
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
        spark = 18.0
        srect = ", ".join([plus(ax - spark / 2, var, length * dx), plus(ay - spark / 2, var, length * dy),
                           num(spark), num(spark)])
        parts.append(window(f"Spark{k}", [f"rect {srect}", 'background "guis/opend3/wheel/disc"',
                                          f'matcolor 1, 0.85, 0.5, "gui::l{k}_spark"', "noevents 1"]))

    # the points
    for p in range(POINTS):
        tip_point = p % 2 == 1
        nx, ny = clock(36.0 * p, R_RING if tip_point else R_INNER)
        ix, iy = clock(36.0 * p, R_ICON_TIP if tip_point else R_ICON_INNER)
        node = 18.0 if tip_point else 14.0
        key = f"p{p}"
        parts.append(window(f"Brand{p}", [square(nx, ny, node + 14.0), 'background "guis/opend3/wheel/brand"',
                                          f'matcolor 1, 0.62, 0.22, "gui::{key}_brand"', "noevents 1"]))
        parts.append(window(f"Node{p}", [square(nx, ny, node), 'background "guis/opend3/wheel/disc"',
                                         f"matcolor {color(key + '_n')}", "noevents 1"]))
        parts.append(window(f"Glow{p}", [f"rect {num(ix - P_ICON_H * 1.8)}, {num(iy - P_ICON_H * 1.3)}, {num(P_ICON_H * 3.6)}, {num(P_ICON_H * 2.6)}",
                                         'background "guis/opend3/wheel/glow"', f'matcolor 1, 0.32, 0.06, "gui::{key}_glow"',
                                         "noevents 1"]))
        parts += point_contents(p, ix, iy, P_ICON_H, "1, 0.65, 0.2")

    # the heart names the lit point
    parts.append(window("Name", [f"rect {num(CX - 110)}, {num(CY + 2)}, 220, 18", 'text "gui::name"', f'font "{FONT_NAME}"',
                                 "textscale 0.24", "textalign 1", f"forecolor {color('name')}", "noevents 1"]))
    parts.append(window("AmmoLine", [f"rect {num(CX - 110)}, {num(CY + 19)}, 220, 16", 'text "gui::ammo"', f'font "{FONT_NAME}"',
                                     "textscale 0.21", "textalign 1", f"forecolor {color('digit')}", "noevents 1"]))
    parts.append(window("Note", [f"rect {num(CX - 110)}, {num(CY + 35)}, 220, 13", 'text "gui::note"', f'font "{FONT_LABEL}"',
                                 "textscale 0.15", "textalign 1", f"forecolor {color('name')}", "noevents 1"]))
    parts += cursor("1, 0.75, 0.4")
    return header("Hell's pentagram (g_weaponWheelPentagram 1)") + desktop(parts)


def build_gui_hud() -> str:
    parts = veil()
    size = 2 * H_HALF
    # ten cells, each a plate and its hairline, built and lit one after another
    for p in range(POINTS):
        key = f"p{p}"
        rotate = f"rotate {num(ROTATE_SIGN * 36.0 * p)}"
        parts.append(window(f"Cell{p}", [square(CX, CY, size), 'background "guis/opend3/wheel/cell"',
                                         f"matcolor {color(key + '_f')}", rotate, "noevents 1"]))
        parts.append(window(f"Edge{p}", [square(CX, CY, size), 'background "guis/opend3/wheel/celledge"',
                                         f"matcolor {color(key + '_e')}", rotate, "noevents 1"]))
    # monitor scan lines across the ring, almost too weak to see
    parts.append(window("Scan", [square(CX, CY, size), 'background "guis/opend3/wheel/scan"',
                                 'matcolor 0.3, 0.8, 0.7, "gui::scan"', "noevents 1"]))
    for p in range(POINTS):
        key = f"p{p}"
        # the HUD's weapon pip at the cell's rim: owned, or in hand
        px, py = clock(36.0 * p, H_R_OUT - 8.0)
        parts.append(window(f"Pip{p}", [f"rect {num(px - 5)}, {num(py - 3)}, 10, 6", 'background "guis/assets/hud/weapons"',
                                        f'matcolor 0, 0.6, 0.6, "gui::{key}_pip"', "noevents 1"]))
        ix, iy = clock(36.0 * p, H_ICON_R)
        parts += point_contents(p, ix, iy - 4.0, H_ICON_H, "1, 0.65, 0.2")

    # the readout plate at the centre
    parts.append(window("Plate", [f"rect {num(CX - H_PLATE_W / 2)}, {num(CY - H_PLATE_H / 2)}, {num(H_PLATE_W)}, {num(H_PLATE_H)}",
                                  'background "guis/opend3/wheel/plate"', 'matcolor 0.09, 0.26, 0.26, "gui::plate_a"', "noevents 1"]))
    parts.append(window("PlateEdge", [f"rect {num(CX - H_PLATE_W / 2)}, {num(CY - H_PLATE_H / 2)}, {num(H_PLATE_W)}, {num(H_PLATE_H)}",
                                      'background "guis/opend3/wheel/plateedge"', 'matcolor 0.25, 0.45, 0.4, "gui::plate_e"',
                                      "noevents 1"]))
    parts.append(window("Name", [f"rect {num(CX - 70)}, {num(CY - 25)}, 140, 15", 'text "gui::name"', f'font "{FONT_LABEL}"',
                                 "textscale 0.19", "textalign 1", f"forecolor {color('name')}", "noevents 1"]))
    parts.append(window("AmmoLine", [f"rect {num(CX - 70)}, {num(CY - 10)}, 140, 22", 'text "gui::ammo"', f'font "{FONT_NAME}"',
                                     "textscale 0.34", "textalign 1", f"forecolor {color('digit')}", "noevents 1"]))
    parts.append(window("Note", [f"rect {num(CX - 70)}, {num(CY + 13)}, 140, 12", 'text "gui::note"', f'font "{FONT_LABEL}"',
                                 "textscale 0.14", "textalign 1", f"forecolor {color('name')}", "noevents 1"]))
    parts += cursor("0.7, 1, 1")
    return header("Doom 3's HUD (the default)") + desktop(parts)


def build_mtr() -> str:
    add = "blend gl_src_alpha, gl_one"
    entries = [
        ("guis/opend3/wheel/sigil", add, "guis/assets/common/pentagramfx2.tga", "pentagram: the death screen's Baphomet sigil (retail)"),
        ("guis/opend3/wheel/stroke", add, "guis/assets/opend3/wheel/stroke.tga", "pentagram: a stroke of the star"),
        ("guis/opend3/wheel/arc", add, "guis/assets/opend3/wheel/arc.tga", "pentagram: a tenth of the circle"),
        ("guis/opend3/wheel/brand", add, "guis/assets/opend3/wheel/brand.tga", "pentagram: the ring round the weapon in hand"),
        ("guis/opend3/wheel/glow", add, "guis/assets/opend3/wheel/glow.tga", "pentagram: the ember glow behind the lit point"),
        ("guis/opend3/wheel/shadeglow", "blend blend", "guis/assets/opend3/wheel/glow.tga", "pentagram: the soft backing behind the wheel"),
        ("guis/opend3/wheel/shade", "blend blend", "guis/assets/opend3/wheel/disc.tga", "pentagram: the dark well at the heart"),
        ("guis/opend3/wheel/disc", add, "guis/assets/opend3/wheel/disc.tga", "both: nodes, sparks and the cursor"),
        ("guis/opend3/wheel/cell", "blend blend", "guis/assets/opend3/wheel/cell.tga", "HUD: a cell's plate"),
        ("guis/opend3/wheel/celledge", add, "guis/assets/opend3/wheel/celledge.tga", "HUD: a cell's glowing hairline"),
        ("guis/opend3/wheel/scan", "blend blend", "guis/assets/opend3/wheel/scan.tga", "HUD: scan lines over the ring"),
        ("guis/opend3/wheel/plate", "blend blend", "guis/assets/opend3/wheel/plate.tga", "HUD: the readout plate"),
        ("guis/opend3/wheel/plateedge", add, "guis/assets/opend3/wheel/plateedge.tga", "HUD: the readout plate's hairline"),
    ]
    out = ["// openD3 weapon wheel materials. Generated by tools/ui/build_doom3_weapon_wheel.py; do not edit.", ""]
    for name, blend, image, note in entries:
        out += [f"// {note}", name, "{", "\t{", f"\t\t{blend}", f"\t\tmap\t{image}", "\t\tcolored", "\t\tclamp", "\t}", "}", ""]
    return "\n".join(out)


def build_snd() -> str:
    shaders = [
        ("opend3_wheel_open", "HUD: the wheel opens, a device answering", -10, ["sound/guis/1shot_open.wav"]),
        ("opend3_wheel_tick", "HUD: a new point lights, the list's row click", -12, ["sound/ed/gui/click3.wav"]),
        ("opend3_wheel_take", "HUD: a weapon is taken, the forward click", -8, ["sound/ed/gui/menuclickup.wav"]),
        ("opend3_pentagram_open", "pentagram: the wheel opens, Hell's horror choir", -11,
         ["sound/ed/hell/choir_cluster_loop3_horror.wav"]),
        ("opend3_pentagram_whisper", "pentagram: the wheel opens, a whisper from Hell", -6,
         ["sound/vo/hell/whisper_death.wav", "sound/vo/hell/whisper_life.wav",
          "sound/xian/unsettling/1shot_clutter_02.wav", "sound/xian/unsettling/1shot_clutter_04.wav"]),
        ("opend3_pentagram_tick", "pentagram: a new point lights, the death screen's hover ping", -10, ["sound/ed/gui/ping.wav"]),
        ("opend3_pentagram_take", "pentagram: a weapon is taken, the death screen's chosen ping", -7, ["sound/ed/gui/ping2.wav"]),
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
    header_bytes = struct.pack("<BBBHHBHHHHBB", 0, 0, 10, 0, 0, 0, 0, 0, width, height, 32, 0x28)
    out = bytearray(header_bytes)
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


def hairline(distance_units: float) -> float:
    """The specification's glowing hairline: a 1 u line, then 24, 18, 12 and 6% falling off over 4 u."""
    d = abs(distance_units)
    if d <= 0.5:
        return 1.0
    return max(0.0, 0.27 - 0.066 * (d - 0.5))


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


def cell_distance(ux: float, uy: float) -> float:
    """Signed distance in canvas units to the top cell's outline (positive inside): the
    annular sector between H_R_IN and H_R_OUT, H_SECTOR_HALF_DEG either side of the top,
    its two outer corners cut at 45 degrees."""
    r = math.hypot(ux, uy)
    theta = math.atan2(ux, -uy)                            # clockwise from the top
    half = math.radians(H_SECTOR_HALF_DEG)
    d_in = r - H_R_IN
    d_out = H_R_OUT - r
    d_side = r * math.sin(half - abs(theta)) if abs(theta) < math.pi / 2 else -r
    # the cut: a line through the points H_CHAMFER from the outer corner along both edges
    cx, cy = H_R_OUT * math.sin(half), -H_R_OUT * math.cos(half)                 # right outer corner
    ax_, ay_ = (H_R_OUT - H_CHAMFER) * math.sin(half), -(H_R_OUT - H_CHAMFER) * math.cos(half)
    ang = half - H_CHAMFER / H_R_OUT
    bx_, by_ = H_R_OUT * math.sin(ang), -H_R_OUT * math.cos(ang)
    nx, ny = by_ - ay_, -(bx_ - ax_)                       # normal of the cut
    length = math.hypot(nx, ny)
    nx, ny = nx / length, ny / length
    if nx * (0.0 - ax_) + ny * (-H_R_IN - ay_) < 0:        # point the normal inward
        nx, ny = -nx, -ny
    px = abs(ux)
    d_cut = nx * (px - ax_) + ny * (uy - ay_)
    del cx, cy
    return min(d_in, d_out, d_side, d_cut)


def tex_cell(edge: bool) -> bytes:
    n = 512
    scale = (2 * H_HALF) / n                               # canvas units per texel

    def a(x, y):
        ux, uy = (x + 0.5 - n / 2) * scale, (y + 0.5 - n / 2) * scale
        if uy > -H_R_IN * 0.8:
            return 0.0
        d = cell_distance(ux, uy)
        if edge:
            return hairline(d)
        return max(0.0, min(1.0, d / scale + 0.5))
    return tga(n, n, a)


def tex_scan() -> bytes:
    n = 512
    scale = (2 * H_HALF) / n

    def a(x, y):
        r = math.hypot(x + 0.5 - n / 2, y + 0.5 - n / 2) * scale
        inside = min(r - H_R_IN, H_R_OUT - r)
        if inside <= 0:
            return 0.0
        return (1.0 if y % 3 == 0 else 0.0) * min(1.0, inside / 3.0)
    return tga(n, n, a)


def plate_distance(ux: float, uy: float) -> float:
    hw, hh = H_PLATE_W / 2, H_PLATE_H / 2
    px, py = abs(ux), abs(uy)
    d_box = min(hw - px, hh - py)
    d_cut = (hw + hh - H_PLATE_CUT - px - py) / math.sqrt(2.0)
    return min(d_box, d_cut)


def tex_plate(edge: bool) -> bytes:
    w, h = 256, 104
    sx, sy = H_PLATE_W / w, H_PLATE_H / h

    def a(x, y):
        ux, uy = (x + 0.5 - w / 2) * sx, (y + 0.5 - h / 2) * sy
        d = plate_distance(ux, uy)
        if edge:
            return hairline(d - 1.0)
        return max(0.0, min(1.0, d / sx + 0.5))
    return tga(w, h, a)


def outputs() -> dict[Path, bytes]:
    return {
        GUI_HUD: build_gui_hud().encode("ascii"),
        GUI_PENTAGRAM: build_gui_pentagram().encode("ascii"),
        MTR: build_mtr().encode("ascii"),
        SND: build_snd().encode("ascii"),
        TEX / "stroke.tga": tex_stroke(),
        TEX / "disc.tga": tex_disc(),
        TEX / "glow.tga": tex_glow(),
        TEX / "brand.tga": tex_brand(),
        TEX / "arc.tga": tex_arc(),
        TEX / "cell.tga": tex_cell(False),
        TEX / "celledge.tga": tex_cell(True),
        TEX / "scan.tga": tex_scan(),
        TEX / "plate.tga": tex_plate(False),
        TEX / "plateedge.tga": tex_plate(True),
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
