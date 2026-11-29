# Copyright (C) 2026 DarkMatter Productions. GPL-3.0-or-later.
"""The weapon wheels as retained (RUI) documents: guis/hud/weaponwheel.rui and
guis/hud/weaponwheel_pentagram.rui.

The engine routes the stock wheels to these (RemasteredRoutes in
src/ui/RetainedHud.cpp) while the retained interface is on and the HUD layout
is not Classic; the document then receives every gui:: value the game writes
to the stock GUI (src/game/WeaponWheel.cpp) and draws in its place. The
geometry is build_doom3_weapon_wheel.py's, in dp (1 u = 1.5 dp) on the 960x720
dp canvas: the cells, the circle and the star are vector paths, crisp at any
resolution; icons, nodes, glows and the death screen's sigil are images tinted
by the colours the game publishes; text is the shipped TrueType faces.

No timeline: every animated value comes from the game, so the document only
binds.
"""
from __future__ import annotations

import math

import build_retained_screens as ui
from remastered_hud_base import HudDocument, S, anchor, gameplay_root, layout_state, op, sel, text_box, u

U = 1.5
CX, CY = 480.0, 360.0                     # the canvas centre in dp
ROTATE = 1.0                              # retained transforms turn clockwise for positive degrees
FALLBACK_IMAGE = ""                       # no image: the node draws nothing


def num(value: float) -> dict:
    return ui.number(round(value, 5))


def rgba(colour) -> dict:
    return ui.colour([round(c, 4) for c in colour])


def clock(degrees: float, radius_u: float) -> tuple[float, float]:
    rad = math.radians(degrees)
    return CX + radius_u * U * math.sin(rad), CY - radius_u * U * math.cos(rad)


def full(ident: str, children=(), **props) -> dict:
    return ui.group(ident, {**ui.FULL, "display": ui.keyword("block"), **props}, children)


def rotated(ident: str, degrees: float, children: list, **props) -> dict:
    transform = ui.transform()
    transform["value"][4] = round(ROTATE * degrees, 4)
    return full(ident, children, transform=transform, **props)


def vector(ident: str, paths: list, **props) -> dict:
    return ui.vector(ident, {**ui.FULL, "display": ui.keyword("block"), **props}, paths)


def instance(doc: "WheelDocument", ident: str, symbol: str, paths: list, **props) -> dict:
    """A vector node drawing shared art: every cell and arc is one outline turned
    into place, so the document carries each path once."""
    doc.symbols.setdefault(symbol, paths)
    return {"id": ident, "type": "vector", "properties": {**ui.FULL, "display": ui.keyword("block"), **props},
            "symbol": symbol}


def picture(ident: str, source: str, cx: float, cy: float, w: float, h: float, *, tint=(1, 1, 1, 1), opacity=1.0,
            blend: str | None = None, fit: str = "fill") -> dict:
    props = {**ui.absolute(left=round(cx - w / 2, 3), top=round(cy - h / 2, 3), width=round(w, 3), height=round(h, 3)),
             "display": ui.keyword("block"), "image-color": rgba(tint), "opacity": num(opacity),
             "pointer-events": ui.keyword("none")}
    if blend:
        props["image-blend"] = ui.keyword(blend)
    return ui.picture(ident, source, props, fit)


def colour_of(key: str) -> list:
    return [S(f"{key}_r"), S(f"{key}_g"), S(f"{key}_b"), S(f"{key}_a")]


def glow_strokes(colour, width_dp: float, alpha: float) -> list:
    """A glowing hairline as strokes: the core, then two wider, fainter passes."""
    r, g, b = colour
    return [(width_dp * 5, [r, g, b, round(alpha * 0.10, 4)]), (width_dp * 2.6, [r, g, b, round(alpha * 0.22, 4)]),
            (width_dp, [r, g, b, round(alpha, 4)])]


def stroked(ident: str, points: list, colour, width_dp: float, alpha: float = 1.0, closed: bool = False,
            blend: str | None = "additive") -> list:
    return [ui.path(f"{ident}-{i}", points, stroke=ui.stroke(ui.solid(c), w, minimum=0, join="round", cap="round"),
                    closed=closed, blend=blend)
            for i, (w, c) in enumerate(glow_strokes(colour, width_dp, alpha))]


class WheelDocument(HudDocument):
    def numbers(self, *keys: str) -> None:
        for key in keys:
            self.number(key)

    def colours(self, *keys: str) -> None:
        for key in keys:
            self.numbers(f"{key}_r", f"{key}_g", f"{key}_b", f"{key}_a")

    def opacity(self, node: dict, value) -> None:
        self.bind(node["id"] + ".opacity", node["id"], "opacity", value)


def point_contents(doc: WheelDocument, p: int, ix: float, iy: float, icon_h_u: float) -> list:
    """A point's icon, its name where no icon is installed, its partner and its ammunition."""
    key = f"p{p}"
    doc.numbers(f"{key}_alt_a", f"{key}_halo")
    doc.colours(f"{key}_i", f"{key}_t")
    doc.string(f"{key}_image", FALLBACK_IMAGE)
    doc.string(f"{key}_alt", FALLBACK_IMAGE)
    doc.string(f"{key}_label")
    doc.string(f"{key}_ammo")
    h = icon_h_u * U
    nodes = []
    # the icon: a 2:1 box, square icons fitted to its middle
    icon = picture(f"{key}-icon", FALLBACK_IMAGE, ix, iy, h * 2, h, fit="contain")
    doc.bind(f"{key}-icon.image", icon["id"], "image", S(f"{key}_image"))
    doc.bind(f"{key}-icon.colour", icon["id"], "image-color", colour_of(f"{key}_i"))
    nodes.append(icon)
    label = text_box(f"{key}-label", "", face="bank", size=u(9.5), colour=[1, 1, 1, 1], baseline=iy + u(3.5), center=ix,
                     width=u(100))
    doc.bind(f"{key}-label.text", label["id"], "text", S(f"{key}_label"))
    doc.bind(f"{key}-label.colour", label["id"], "color", colour_of(f"{key}_i"))
    nodes.append(label)
    s = h * 0.45
    alt = picture(f"{key}-alt", FALLBACK_IMAGE, ix + h * 0.55 + s, iy - h * 0.5 - s * 0.1, s * 2, s,
                  fit="contain")
    doc.bind(f"{key}-alt.image", alt["id"], "image", S(f"{key}_alt"))
    doc.bind(f"{key}-alt.colour", alt["id"], "image-color",
             [S(f"{key}_i_r"), S(f"{key}_i_g"), S(f"{key}_i_b"), S(f"{key}_alt_a")])
    doc.show(alt["id"], op(">", S(f"{key}_alt_a"), 0.001))
    nodes.append(alt)
    ammo = text_box(f"{key}-ammo", "", face="an", size=u(10), colour=[1, 1, 1, 1], baseline=iy + h / 2 + u(10),
                    center=ix, width=u(80))
    doc.bind(f"{key}-ammo.text", ammo["id"], "text", S(f"{key}_ammo"))
    doc.bind(f"{key}-ammo.colour", ammo["id"], "color", colour_of(f"{key}_t"))
    nodes.append(ammo)
    return nodes


def soul_halo(doc: WheelDocument, ix: float, iy: float, icon_h_u: float, rotation=None) -> dict:
    halo = picture("p9-halo", "guis/assets/hud/icons/scube2w", ix, iy, icon_h_u * U * 1.6, icon_h_u * U * 1.6,
                   tint=(1, 0.65, 0.2, 1), opacity=0)
    doc.opacity(halo, S("p9_halo"))
    if rotation is not None:
        halo["properties"]["transform"] = ui.transform()
        doc.bind("p9-halo.turn", halo["id"], "transform", [0, 0, 1, 1, rotation])
    return halo


def centre_readout(doc: WheelDocument, name_face: str, name_size: float, name_base: float, ammo_size: float,
                   ammo_base: float, note_base: float) -> list:
    doc.string("title")
    doc.string("ammo")
    doc.string("note")
    doc.colours("name", "digit")
    nodes = []
    for ident, key, face, size, base, colour in (("name", "title", name_face, name_size, name_base, "name"),
                                                 ("ammo", "ammo", "an", ammo_size, ammo_base, "digit"),
                                                 ("note", "note", "bank", u(8.5), note_base, "name")):
        node = text_box(f"centre-{ident}", "", face=face, size=size, colour=[1, 1, 1, 1], baseline=base, center=CX,
                        width=u(220))
        doc.bind(f"centre-{ident}.text", node["id"], "text", S(key))
        doc.bind(f"centre-{ident}.colour", node["id"], "color", colour_of(colour))
        nodes.append(node)
    return nodes


CURSORS: dict = {}      # set by build_doom3_weapon_wheel.py: (glow size, ring material, core size) per style
RING_IMAGES = {"guis/opend3/wheel/ring": "guis/assets/opend3/wheel/ring",
               "guis/opend3/wheel/brand": "guis/assets/opend3/wheel/brand"}


def cursor(doc: WheelDocument, which: str) -> dict:
    """The cursor dot, as the GUI draws it: a glow, a ring whose radius is
    gui::cur_r and a hard core, each tinted by the game (cur_g, cur_e, cur_c),
    all at gui::cx, gui::cy."""
    glow, ring, core = CURSORS[which]
    doc.numbers("cx", "cy", "cur_r")
    doc.colours("cur_c", "cur_e", "cur_g")
    rest = 8.0 if which == "hud" else 10.0       # the ring's radius at rest; the art is drawn for it
    place = [op("*", U, S("cx")), op("*", U, S("cy"))]
    nodes = []
    for ident, source, size, key, scaled in (("cursor-glow", "guis/assets/opend3/wheel/glow", glow, "cur_g", False),
                                             ("cursor-ring", RING_IMAGES[ring], rest * 2, "cur_e", True),
                                             ("cursor-dot", "guis/assets/opend3/wheel/dot", core, "cur_c", False)):
        node = picture(ident, source, 0, 0, u(size), u(size), blend="additive")
        node["properties"]["transform"] = ui.transform()
        doc.bind(f"{ident}.colour", ident, "image-color", colour_of(key))
        scale = op("/", S("cur_r"), rest) if scaled else 1
        doc.bind(f"{ident}.place", ident, "transform", [*place, scale, scale, 0])
        nodes.append(node)
    return full("cursor", nodes)


def frame(doc: WheelDocument, ident: str, screen: list, wheel: list) -> dict:
    """The full-screen layers, then the wheel: the canvas centred on the view
    and moved sideways by ui_weaponWheelOffset (gui::wheel_x, canvas units)."""
    layout_state(doc)
    doc.numbers("open", "veil", "wheel_x")
    veil = ui.group("veil", {**ui.FULL, "display": ui.keyword("block"), "background-color": rgba((0, 0, 0, 1)), "opacity": num(0)})
    doc.opacity(veil, S("veil"))
    shift = full(f"{ident}-shift", wheel, transform=ui.transform())
    doc.bind(f"{ident}-shift.offset", shift["id"], "transform", [op("*", U, S("wheel_x")), 0, 1, 1, 0])
    root = gameplay_root(doc, f"{ident}-root", [veil, *screen, anchor(doc, "cc", [shift], scale=1, ident=f"{ident}-centre")])
    return root


# --------------------------------------------------------------------------- the HUD wheel

HUD_PLATE = (0.09, 0.26, 0.26)
HUD_BOX = (0.30, 0.80, 0.70)
HUD_FRAME = (0.25, 0.45, 0.40)
HUD_HOT = (0.70, 1.00, 1.00)
HUD_WARN = (0.80, 0.50, 0.15)
HUD_PIP = (0.0, 0.6, 0.6)


def cell_outline(r_in: float, r_out: float, half_deg: float, cut: float) -> list:
    """The top cell, in dp about the canvas centre: an annular sector, its outer corners cut at 45 degrees."""
    half = math.radians(half_deg)
    cut_angle = cut / r_out
    points = []
    steps = 8
    # outer arc, left to right, between the cuts
    for i in range(steps + 1):
        a = -half + cut_angle + (2 * half - 2 * cut_angle) * i / steps
        points.append(clock(math.degrees(a), r_out))
    points.append(clock(math.degrees(half), r_out - cut))           # the right cut ends on the radial edge
    for i in range(steps + 1):                                        # inner arc, right to left
        a = half - 2 * half * i / steps
        points.append(clock(math.degrees(a), r_in))
    points.append(clock(math.degrees(-half), r_out - cut))
    return [(round(x, 3), round(y, 3)) for x, y in points]


def build_hud(r_in: float, r_out: float, half_deg: float, cut: float, icon_r: float, icon_h: float,
              plate: tuple) -> dict:
    doc = WheelDocument("weaponwheel")
    outline = cell_outline(r_in, r_out, half_deg, cut)
    wheel = []
    for p in range(10):
        key = f"p{p}"
        doc.numbers(f"{key}_a", f"{key}_h", f"{key}_w", f"{key}_k", f"{key}_in", f"{key}_pip")
        a, h, w, k = S(f"{key}_a"), S(f"{key}_h"), S(f"{key}_w"), S(f"{key}_k")
        ready, dry, unowned = op("==", k, 2), op("==", k, 3), op("<", k, 1.5)
        layers = []

        def layer(name: str, paths: list, value):
            node = instance(doc, f"cell{p}-{name}", f"cell-{name}", paths, opacity=num(0))
            doc.opacity(node, value)
            layers.append(node)

        fill = lambda colour: [ui.path("f", outline, fill=ui.solid(list(colour) + [1]), closed=True)]
        layer("plate", fill(HUD_PLATE), op("*", a, sel(op(">", k, 1.5), 0.34, 0.14)))
        layer("box", fill(HUD_BOX), op("*", op("*", a, h), sel(ready, 0.3, sel(dry, 0.12, 0))))
        layer("edge", stroked("e", outline, HUD_FRAME, 1.5, 1.0, closed=True),
              op("*", a, sel(ready, 0.45, sel(dry, 0, 0.16))))
        layer("warn", stroked("w", outline, HUD_WARN, 1.5, 1.0, closed=True), op("*", a, sel(dry, op("+", 0.45, op("*", 0.5, h)), 0)))
        layer("hot", stroked("h", outline, HUD_HOT, 1.5, 1.0, closed=True),
              op("*", op("*", a, h), sel(ready, 0.95, sel(unowned, 0.3, 0))))
        layer("flash", [ui.path("f", outline, fill=ui.solid([1, 1, 1, 0.4]), closed=True),
                        *stroked("s", outline, (1, 1, 1), 1.5, 0.85, closed=True)], op("*", a, w))
        wheel.append(rotated(f"cell{p}", 36.0 * p, layers))
    # monitor scan lines across the ring, almost too weak to see
    doc.number("scan")
    scan = picture("scan", "guis/assets/opend3/wheel/scan", CX, CY, u(316), u(316), tint=(0.3, 0.8, 0.7, 1), opacity=0)
    doc.opacity(scan, S("scan"))
    wheel.append(scan)
    for p in range(10):
        key = f"p{p}"
        px, py = clock(36.0 * p, r_out - 8.0)
        pip = vector(f"pip{p}", [ui.path("pip", [(px - u(3.5), py - u(1.5)), (px + u(3.5), py - u(1.5)), (px + u(3.5), py + u(1.5)),
                                                 (px - u(3.5), py + u(1.5))], fill=ui.solid(list(HUD_PIP) + [1]))],
                     opacity=num(0))
        doc.opacity(pip, S(f"{key}_pip"))
        wheel.append(pip)
        ix, iy = clock(36.0 * p, icon_r)
        iy -= u(4)
        if p == 9:
            wheel.append(soul_halo(doc, ix, iy, icon_h))
        wheel += point_contents(doc, p, ix, iy, icon_h)
    # the readout plate at the centre
    pw, ph, pc = (v * U for v in plate)
    corners = [(CX - pw / 2 + pc, CY - ph / 2), (CX + pw / 2 - pc, CY - ph / 2), (CX + pw / 2, CY - ph / 2 + pc),
               (CX + pw / 2, CY + ph / 2 - pc), (CX + pw / 2 - pc, CY + ph / 2), (CX - pw / 2 + pc, CY + ph / 2),
               (CX - pw / 2, CY + ph / 2 - pc), (CX - pw / 2, CY - ph / 2 + pc)]
    doc.numbers("plate_a", "plate_e")
    plate_fill = vector("plate", [ui.path("f", corners, fill=ui.solid(list(HUD_PLATE) + [1]))], opacity=num(0))
    plate_edge = vector("plate-edge", stroked("e", corners, HUD_FRAME, 1.5, 1.0, closed=True), opacity=num(0))
    doc.opacity(plate_fill, S("plate_a"))
    doc.opacity(plate_edge, S("plate_e"))
    wheel += [plate_fill, plate_edge]
    wheel += centre_readout(doc, "bank", u(11), CY - u(14), u(19), CY + u(7), CY + u(21))
    wheel.append(cursor(doc, "hud"))
    root = frame(doc, "hud", [], wheel)
    return doc.build(root, {"canvas": {"height": 720, "minWidth": 960},
                            "extensions": {"opend3": {"reference": "docs/dev/weapon-wheel.md", "stock": "guis/weaponwheel.gui"}}})


# ---------------------------------------------------------------------------- the pentagram

FIRE = (1.0, 0.42, 0.10)


def build_pentagram(r_ring: float, r_inner: float, r_icon_inner: float, r_icon_tip: float, icon_h: float,
                    tip_order: tuple) -> dict:
    doc = WheelDocument("weaponwheel_pentagram")
    doc.numbers("faces", "backing", "sigil", "sigil_rot", "shade")
    faces = ui.picture("faces", "guis/assets/test/faces", {**ui.FULL, "display": ui.keyword("block"),
                                                            "image-color": rgba((0.55, 0.08, 0.03, 1)), "opacity": num(0),
                                                            "image-blend": ui.keyword("additive"),
                                                            "pointer-events": ui.keyword("none")}, "cover")
    doc.opacity(faces, S("faces"))
    # the death screen's second layer of faces, laid over the first
    faces2 = ui.picture("faces2", "guis/assets/test/facesov1", {**ui.FULL, "display": ui.keyword("block"),
                                                                 "image-color": rgba((0.35, 0.06, 0.03, 1)),
                                                                 "opacity": num(0), "pointer-events": ui.keyword("none")},
                        "cover")
    doc.opacity(faces2, op("*", 0.5, S("faces")))
    wheel = []
    backing = picture("backing", "guis/assets/opend3/wheel/glow", CX, CY, u(470), u(470), tint=(0, 0, 0, 1), opacity=0)
    doc.opacity(backing, S("backing"))
    sigil = picture("sigil", "guis/assets/common/pentagramfx2", CX, CY, u(340), u(340), tint=(0.75, 0.14, 0.04, 1),
                    opacity=0, blend="additive")
    sigil["properties"]["transform"] = ui.transform()
    doc.opacity(sigil, S("sigil"))
    doc.bind("sigil.turn", sigil["id"], "transform", [0, 0, 1, 1, op("*", ROTATE, S("sigil_rot"))])
    shade = picture("shade", "guis/assets/opend3/wheel/disc", CX, CY, u(104), u(104), tint=(0, 0, 0, 1), opacity=0)
    doc.opacity(shade, S("shade"))
    wheel += [backing, sigil, shade]
    # the circle, in ten pieces that burn round, and its faint outer ring
    for k in range(10):
        doc.number(f"arc{k}")
        arc = [clock(-18 + 36 * i / 8, r_ring) for i in range(9)]
        outer = [clock(-18 + 36 * i / 8, r_ring * 0.965 / 0.9) for i in range(9)]
        node = instance(doc, f"arc{k}-paths", "arc", stroked("ring", arc, FIRE, 1.6) +
                      [ui.path("outer", outer, stroke=ui.stroke(ui.solid(list(FIRE) + [0.4]), 0.9, minimum=0, cap="round"),
                               closed=False, blend="additive")], opacity=num(0))
        doc.opacity(node, S(f"arc{k}"))
        wheel.append(rotated(f"arc{k}", 18.0 + 36.0 * k, [node]))
    # the five strokes of the star, each burning from tip to tip
    doc.colours("line")
    tips = [clock(36.0 + 72.0 * j, r_ring) for j in range(5)]
    for k in range(5):
        ax, ay = tips[tip_order[k]]
        bx, by = tips[tip_order[(k + 1) % 5]]
        length = math.hypot(bx - ax, by - ay)
        angle = math.degrees(math.atan2(by - ay, bx - ax))
        mx, my = (ax + bx) / 2, (ay + by) / 2
        height = u(14)
        doc.numbers(f"l{k}", f"l{k}_a", f"l{k}_spark")
        line = ui.vector(f"line{k}-paths", {**ui.FULL, "display": ui.keyword("block"), "opacity": num(0),
                                            "transform": ui.transform()},
                         stroked("s", [(0, height / 2), (length, height / 2)], FIRE, 1.6))
        doc.opacity(line, S(f"l{k}_a"))
        # grow from the first tip: scale about the box centre, moved back by what it lost
        doc.bind(f"line{k}.grow", line["id"], "transform",
                 [op("*", -length / 2, op("-", 1, S(f"l{k}"))), 0, op("max", 0.001, S(f"l{k}")), 1, 0])
        transform = ui.transform()
        transform["value"][4] = round(ROTATE * angle, 4)
        box = ui.group(f"line{k}", {**ui.absolute(left=round(mx - length / 2, 3), top=round(my - height / 2, 3),
                                                  width=round(length, 3), height=round(height, 3)),
                                    "display": ui.keyword("block"), "transform": transform}, [line])
        wheel.append(box)
        spark = picture(f"spark{k}", "guis/assets/opend3/wheel/disc", ax, ay, u(18), u(18), tint=(1, 0.85, 0.5, 1),
                        opacity=0, blend="additive")
        spark["properties"]["transform"] = ui.transform()
        doc.opacity(spark, S(f"l{k}_spark"))
        doc.bind(f"spark{k}.travel", spark["id"], "transform",
                 [op("*", bx - ax, S(f"l{k}")), op("*", by - ay, S(f"l{k}")), 1, 1, 0])
        wheel.append(spark)
    # the points
    for p in range(10):
        key = f"p{p}"
        tip_point = p % 2 == 1
        nx, ny = clock(36.0 * p, r_ring if tip_point else r_inner)
        ix, iy = clock(36.0 * p, r_icon_tip if tip_point else r_icon_inner)
        node_size = u(18 if tip_point else 14)
        doc.numbers(f"{key}_brand", f"{key}_glow")
        doc.colours(f"{key}_n")
        brand = picture(f"{key}-brand", "guis/assets/opend3/wheel/brand", nx, ny, node_size + u(14), node_size + u(14),
                        tint=(1, 0.62, 0.22, 1), opacity=0, blend="additive")
        doc.opacity(brand, S(f"{key}_brand"))
        node = picture(f"{key}-node", "guis/assets/opend3/wheel/disc", nx, ny, node_size, node_size, blend="additive")
        doc.bind(f"{key}-node.colour", node["id"], "image-color", colour_of(f"{key}_n"))
        glow = picture(f"{key}-glow", "guis/assets/opend3/wheel/glow", ix, iy, u(icon_h * 3.6), u(icon_h * 2.6),
                       tint=(1, 0.32, 0.06, 1), opacity=0, blend="additive")
        doc.opacity(glow, S(f"{key}_glow"))
        wheel += [brand, node, glow]
        if p == 9:
            wheel.append(soul_halo(doc, ix, iy, icon_h, rotation=op("*", -2 * ROTATE, S("sigil_rot"))))
        wheel += point_contents(doc, p, ix, iy, icon_h)
    wheel += centre_readout(doc, "an", u(12), CY + u(16), u(10.5), CY + u(31), CY + u(44))
    wheel.append(cursor(doc, "pentagram"))
    root = frame(doc, "pentagram", [faces, faces2], wheel)
    return doc.build(root, {"canvas": {"height": 720, "minWidth": 960},
                            "extensions": {"opend3": {"reference": "docs/dev/weapon-wheel.md",
                                                      "stock": "guis/weaponwheel_pentagram.gui"}}})
