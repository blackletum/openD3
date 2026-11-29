#!/usr/bin/env python3
"""The bind prompts of openD3's retained Doom 3 menus.

Section 12.4 of docs/dev/ui-visual-design.md: the hint line at the
bottom-leading corner carries the actions the screen accepts, each as a glyph
and a verb, ahead of the description; section 12.5 draws the glyphs. A prompt
follows the device in use, in the frame it changes:

    mouse        Back and the keyboard keys of the other actions; no Accept,
                 which the mouse gives by clicking the control itself
    keyboard     each action's key as a keycap
    controller   the button of the family the platform reports (prompt.glyphs:
                 1 Xbox, 2 PlayStation, 3 Nintendo, 4 Steam Deck, 5 generic),
                 with Accept and Back exchanged while Swap Confirm and Back
                 is on (prompt.swapped)

The adapter owns prompt.glyphs, prompt.swapped, prompt.accept (the verb the
focused control names, or empty while nothing focused can be activated) and,
under OPEND3, prompt.pointer (the mouse moved or pressed last). A click on a
prompt does what its key does. An action without a keyboard key (the face
buttons' secondary and tertiary actions) is prompted only on a controller.

Doom 3 has no prompt art: the glyphs are drawn in the menus' own vocabulary,
hairline outlines in text.action, and a keycap is the sub-menu item (section
6.4) at glyph size. doom3_menu_kit.Document.hint_line places the row.
"""

from __future__ import annotations

from doom3_menu_kit import (
    FACE_BANK, FACE_DEFAULT, U, colour, group, keyword, label, length, number, path, point, solid, stroke, token,
    transform, typeface, vector,
)

GLYPHS = "prompt.glyphs"
SWAPPED = "prompt.swapped"
ACCEPT = "prompt.accept"
POINTER = "prompt.pointer"

FAMILIES = ("xbox", "playstation", "nintendo", "steamdeck", "generic")   # prompt.glyphs 1..5
FACE_LETTERS = {
    "xbox": {"south": "A", "east": "B", "west": "X", "north": "Y"},
    "nintendo": {"south": "B", "east": "A", "west": "Y", "north": "X"},
    "steamdeck": {"south": "A", "east": "B", "west": "X", "north": "Y"},
}
PS_SYMBOLS = {"south": "cross", "east": "circle", "west": "square", "north": "triangle"}
SWAP = {"south": "east", "east": "south"}

# Keys (Doom 3's own key names, strings/english.lang) and verbs.
KEY_ENTER = "#str_07019"       # ENTER
KEY_ESC = "#str_233530"        # ESC (openD3: Doom 3 only has ESCAPE)
VERB_SELECT = "#str_231042"    # SELECT
VERB_BACK = "#str_230045"      # BACK
VERB_DELETE = "#str_231521"    # DELETE
VERB_REFRESH = "#str_231536"   # REFRESH
VERB_CLEAR = "#str_233531"     # CLEAR (a binding)
KEY_DEL = "#str_07049"         # DEL

SIZE = 16.0      # dp: a glyph's box, the hint line's cap height and a little over
GAP = 5.0        # dp between a glyph and its verb
SPACING = 15.0   # dp between prompts, and after the last one
INK = token("text.action")

# What a prompt is: the menu input it gives, the face it sits on, its key on a
# keyboard (None: prompted only on a controller) and the event a click runs
# where it is not Accept or Back.
ROLES = {
    "accept": ("accept", "south", KEY_ENTER),
    "back": ("back", "east", KEY_ESC),
    "secondary": (None, "west", None),
    "tertiary": (None, "north", None),
}
EVENTS = {"secondary": "onSecondary", "tertiary": "onTertiary"}


def st(name: str) -> dict:
    return {"state": name}


def eq(left, right) -> dict:
    return {"op": "==", "args": [left, right]}


def both(*terms) -> dict:
    result = terms[0]
    for term in terms[1:]:
        result = {"op": "&&", "args": [result, term]}
    return result


def negate(term) -> dict:
    return {"op": "!", "args": [term]}


def shown(condition) -> dict:
    return {"op": "select", "args": [condition, "block", "none"]}


# -------------------------------------------------------------------- the glyphs

def ring(ident: str, cx: float, cy: float, r: float, width: float, *, fill: bool = False) -> dict:
    """A circle as four cubic quarter arcs."""
    k = 0.5523 * r

    def at(dx, dy):
        return point(cx + dx, cy + dy)
    result = {"id": ident, "commands": [
        {"id": "m", "op": "move", "points": [at(r, 0)]},
        {"id": "a", "op": "cubic", "points": [at(r, k), at(k, r), at(0, r)]},
        {"id": "b", "op": "cubic", "points": [at(-k, r), at(-r, k), at(-r, 0)]},
        {"id": "c", "op": "cubic", "points": [at(-r, -k), at(-k, -r), at(0, -r)]},
        {"id": "d", "op": "cubic", "points": [at(k, -r), at(r, -k), at(r, 0)]},
        {"id": "z", "op": "close"}]}
    if fill:
        result["fill"] = solid(INK)
    else:
        result["stroke"] = stroke(solid(INK), width, minimum=1)
    return result


def face_mark(mark: str, scale: float) -> list:
    """A face button's letter or symbol as strokes, in a 22-unit box at
    `scale` dp a unit: the letters 9 units tall."""
    width = stroke(solid(INK), 1.7 * scale, minimum=1)

    def line(name: str, points: list, closed: bool = False) -> dict:
        return path(f"mark-{name}", [(x * scale, y * scale) for x, y in points], closed=closed, stroke=width)

    def curve(name: str, commands: list) -> dict:
        built = [{"id": f"c{index}", "op": op, "points": [point(x * scale, y * scale) for x, y in points]}
                 for index, (op, points) in enumerate(commands)]
        return {"id": f"mark-{name}", "commands": built, "stroke": width}
    if mark == "A":
        return [line("a1", [(7.4, 15.5), (11, 6.5), (14.6, 15.5)]), line("a2", [(8.8, 12.3), (13.2, 12.3)])]
    if mark == "B":
        return [curve("b1", [("move", [(8.2, 15.5)]), ("line", [(8.2, 6.5)]), ("line", [(11.3, 6.5)]),
                             ("cubic", [(13.7, 6.5), (13.7, 10.9), (11.3, 10.9)]), ("line", [(8.2, 10.9)])]),
                curve("b2", [("move", [(8.2, 10.9)]), ("line", [(11.8, 10.9)]),
                             ("cubic", [(14.5, 10.9), (14.5, 15.5), (11.8, 15.5)]), ("line", [(8.2, 15.5)])])]
    if mark == "X":
        return [line("x1", [(7.6, 6.6), (14.4, 15.4)]), line("x2", [(14.4, 6.6), (7.6, 15.4)])]
    if mark == "Y":
        return [line("y1", [(7.6, 6.6), (11, 11.2), (14.4, 6.6)]), line("y2", [(11, 11.2), (11, 15.4)])]
    if mark == "cross":
        return [line("x1", [(7.6, 7.6), (14.4, 14.4)]), line("x2", [(14.4, 7.6), (7.6, 14.4)])]
    if mark == "circle":
        return [ring("mark-o", 11 * scale, 11 * scale, 4.3 * scale, 1.7 * scale)]
    if mark == "square":
        return [line("s", [(7.5, 7.5), (14.5, 7.5), (14.5, 14.5), (7.5, 14.5)], closed=True)]
    if mark == "triangle":
        return [line("t", [(11, 6.6), (15.2, 14.2), (6.8, 14.2)], closed=True)]
    raise ValueError(mark)


def face_glyph(ident: str, family: str, position: str) -> dict:
    """One family's face button at `position` (section 12.5): a hairline
    ring in text.action around the letter or symbol the family prints there
    (Xbox and Steam Deck A B X Y, Nintendo with east and south exchanged,
    PlayStation its four symbols); a generic controller shows the four
    positions as a diamond of rings with this one filled."""
    scale = SIZE / 22
    if family == "generic":
        paths = []
        for spot, (cx, cy) in (("north", (11, 4.3)), ("west", (4.3, 11)), ("east", (17.7, 11)), ("south", (11, 17.7))):
            filled = spot == position
            paths.append(ring(f"dot-{spot}", cx * scale, cy * scale, (3.6 if filled else 2.7) * scale, 1.2 * scale, fill=filled))
    else:
        mark = PS_SYMBOLS[position] if family == "playstation" else FACE_LETTERS[family][position]
        paths = [ring("ring", 11 * scale, 11 * scale, 10 * scale, 1.2 * scale)] + face_mark(mark, scale)
    return vector(ident, {"position": keyword("relative"), "display": keyword("none"), "width": length(SIZE),
                          "height": length(SIZE), "pointer-events": keyword("none")}, paths)


def keycap(ident: str, key: str) -> dict:
    """A keyboard key (section 12.5): the sub-menu item at glyph size, a
    chrome.fill plate whose top-trailing corner is cut, inside a hairline in
    chrome.line, with the key's Doom 3 name in Default and text.action. It
    is as wide as the name."""
    cut = 4.5
    edge = [(0.5, 0.5), ({"fraction": 1, "dp": -cut}, 0.5), ({"fraction": 1, "dp": -0.5}, cut),
            ({"fraction": 1, "dp": -0.5}, {"fraction": 1, "dp": -0.5}), (0.5, {"fraction": 1, "dp": -0.5})]
    return vector(ident, {"position": keyword("relative"), "display": keyword("block"), "height": length(SIZE),
                          "padding-left": length(5), "padding-right": length(6), "pointer-events": keyword("none")}, [
        path("plate", edge, fill=solid(token("chrome.fill"))),
        path("line", edge, stroke=stroke(solid(token("chrome.line.hover")), 1, minimum=1))],
        [label(f"{ident}-key", key, {"position": keyword("relative"), "display": keyword("block"), "pointer-events": keyword("none"),
                                     **typeface(FACE_DEFAULT, 0.16, SIZE / U, INK)})])


def glyph(doc, ident: str, role: str, key: str | None) -> dict:
    """The glyph of a prompt for the device in use: its keycap while
    prompt.glyphs is 0, else the controller family's button, Accept's and
    Back's exchanged while prompt.swapped is set."""
    doc.state.setdefault(GLYPHS, {"type": "number", "initial": 0})
    position = ROLES[role][1]
    nodes = []
    if key:
        cap = keycap(f"{ident}-cap", key)
        doc.bind(f"{ident}-cap.display", f"{ident}-cap", "display", shown(eq(st(GLYPHS), 0)))
        nodes.append(cap)
    if position in SWAP:
        doc.state.setdefault(SWAPPED, {"type": "boolean", "initial": False})
    for index, family in enumerate(FAMILIES, 1):
        same = eq(st(GLYPHS), index)
        variants = [(f"{ident}-{family}", position, same)]
        if position in SWAP:
            variants = [(f"{ident}-{family}", position, both(same, negate(st(SWAPPED)))),
                        (f"{ident}-{family}-swapped", SWAP[position], both(same, st(SWAPPED)))]
        for node_id, spot, condition in variants:
            nodes.append(face_glyph(node_id, family, spot))
            doc.bind(f"{node_id}.display", node_id, "display", shown(condition))
    return group(f"{ident}-glyph", {"position": keyword("relative"), "display": keyword("flex"), "flex-direction": keyword("row"),
                                    "align-items": keyword("center"), "height": length(SIZE), "margin-right": length(GAP),
                                    "opacity": number(0.85), "transform": transform(), "pointer-events": keyword("none")}, nodes)


# ---------------------------------------------------------------------- the row

def prompt(doc, ident: str, role: str, verb: str, *, event: str | None = None, when=None, key: str | None = None) -> dict:
    """One prompt: its glyph, then its verb in Bank 0.25 at text.dim, the hint
    line's face at its controller rest (section 12.4). The pointer lights it
    as it lights a footer link: the glyph to full, the verb white in 100 ms,
    back in 200; a press insets both 1 dp. A click gives the prompt's menu
    input, Accept to the focused control or Back, or runs `event` (the
    document's own handler of the button, onSecondary for the west face).
    `key` names the keyboard key where the screen gives the action one."""
    menu_input, _, own_key = ROLES[role]
    key = key or own_key
    words = label(f"{ident}-verb", verb, {"position": keyword("relative"), "display": keyword("block"), "pointer-events": keyword("none"),
                                          **typeface(FACE_BANK, 0.25, 12, token("text.dim")), "transform": transform()})
    rest, pressed = transform(), transform(tx=1, ty=1)

    def look(glyph_alpha: float, tint: list, moved: dict) -> list:
        return [(f"{ident}-glyph", "opacity", number(glyph_alpha)), (f"{ident}-glyph", "transform", moved),
                (f"{ident}-verb", "color", colour(tint)), (f"{ident}-verb", "transform", moved)]
    looks = {"default": look(0.85, token("text.dim"), rest), "hover": look(1, token("text.active"), rest),
             "focus": look(1, token("text.active"), rest), "pressed": look(1, token("text.active"), pressed),
             "disabled": look(0.4, token("text.dim", 0.2), rest)}
    ids = {}
    for state, parts in looks.items():
        ms = {"default": 200, "hover": 100, "focus": 100, "pressed": 100, "disabled": 150}[state]
        tracks = [{"node": node, "property": prop, "keys": [{"atMs": 0, "value": value}, {"atMs": ms, "value": value}]}
                  for node, prop, value in parts]
        ids[state] = doc.timeline(f"{ident}.{state}", ms, tracks)
    spec = {"role": "button", "label": verb, "states": ids, "focusable": False}
    if menu_input:
        spec["input"] = menu_input
    else:
        spec["event"] = event or EVENTS[role]
    node = group(ident, {"position": keyword("relative"), "display": keyword("flex"), "flex-direction": keyword("row"),
                         "align-items": keyword("center"), "height": length(U * 12), "margin-right": length(SPACING)},
                 [glyph(doc, ident, role, key), words], control=spec)
    # Accept stands down for the mouse and while nothing focused can be
    # activated, and names the focused control's own verb (prompt.accept).
    conditions = [] if when is None else [when]
    if role == "accept":
        doc.state[ACCEPT] = {"type": "string", "initial": verb}
        doc.state[POINTER] = {"type": "boolean", "initial": False}
        doc.bind(f"{ident}-verb.text", f"{ident}-verb", "text", st(ACCEPT))
        conditions += [negate(st(POINTER)), negate(eq(st(ACCEPT), ""))]
    if not key:
        conditions.append(negate(eq(st(GLYPHS), 0)))
    if conditions:
        doc.bind(f"{ident}.display", ident, "display", {"op": "select", "args": [both(*conditions), "flex", "none"]})
    return node


def prompt_row(doc, prompts: list) -> dict:
    """The row of prompts at the head of the hint line. `prompts` lists
    (role, verb[, options]) in order; options are prompt()'s `event`,
    `when` (a condition the prompt also needs) and `key`."""
    items = []
    for entry in prompts:
        role, verb = entry[0], entry[1]
        options = entry[2] if len(entry) > 2 else {}
        items.append(prompt(doc, f"prompt-{role}", role, verb, **options))
    return group("prompts", {"position": keyword("relative"), "display": keyword("flex"), "flex-direction": keyword("row"),
                             "align-items": keyword("center"), "height": length(U * 12), "flex-shrink": number(0)}, items)


# The prompts most screens carry: Accept as the focused control's verb, Back.
STANDARD = [("accept", VERB_SELECT), ("back", VERB_BACK)]


def prompt_bar(doc, prompts: list, ident: str = "prompt-bar") -> dict:
    """A screen without a hint line carries its prompts in the hint line's
    place, 17, 468 u from its bottom-leading corner: put it in a band pinned
    to the bottom edge, under no ancestor that refuses the pointer."""
    from doom3_menu_kit import box
    return group(ident, {**box(17, 468, 420, 12), "display": keyword("flex"), "flex-direction": keyword("row"),
                         "align-items": keyword("center"), "opacity": number(1)}, [prompt_row(doc, prompts)])
