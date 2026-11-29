# The Weapon Wheel

The weapon wheel holds the arsenal on ten points round the screen's centre
while its button is held. It works in Doom 3 and Resurrection of Evil, with a
mouse or a controller, in single player and in multiplayer. It comes in two
styles, the same in everything but their look and sound:

- **The HUD wheel** (the default): a ring of ten chamfered teal cells traced by
  glowing hairlines, in the palette, type and motion of Doom 3's HUD.
- **Hell's pentagram** (`g_weaponWheelPentagram 1`): an inverted pentagram
  whose five tips and five inner corners are the points, burning in over the
  game.

Each style is a stock GUI (`guis/weaponwheel.gui`, `guis/weaponwheel_pentagram.gui`)
that the game draws over the view, and a retained document
(`guis/hud/weaponwheel.rui`, `guis/hud/weaponwheel_pentagram.rui`) that draws
in its place with the retained interface on (`ui_retained 1`, the launch
default) and a HUD layout other than Classic (`ui_hudLayout 1` or 2). The
document is a vector version of the GUI, fed the same values; Classic, or
`ui_retained 0`, draws the stock GUI.

This note is the design record. What has been run and seen is in
[doom3-rebase.md](doom3-rebase.md) under "Verified"; nothing here claims more.

## Ten points

Seen from the centre the points fall at even steps of 36 degrees, so a pick by
direction alone is a clean ten-way wheel: the radius never matters and every
point has the same target. Ten is also how many weapon keys Doom 3 has (1 to 9,
0 and Q) once fists and chainsaw share a point, as they share key 1 in classic
Doom.

The pentagram came first: its five tips and the five corners of its inner
pentagon fall exactly at those steps, alternating, and Doom 3 already draws
that star for Hell (the inverted star of `guis/assets/common/pentagramfx2`
turns behind the death screen and the `hellface` monitors). A plain ring of
twelve would have fitted Doom 3's twelve weapon slots but with smaller targets;
a five-point star with a second ring would have made the stick, which springs
back to the centre, pick by radius. The HUD wheel keeps the ten directions and
puts them on a ring, every cell the same.

Points are numbered clockwise from the top. In the pentagram even points are
corners of the inner pentagon and odd points the tips; the star is inverted,
two horns up and one point down, as Doom 3's Hell art draws it. The order is
the number row, so point *n* is key *n + 1* and the last is Q:

| Point | Pentagram | Doom 3 | Resurrection of Evil | Retail key |
| --- | --- | --- | --- | --- |
| 0 | top, inner | chainsaw / fists | grabber / fists (and the chainsaw, if a map gives it) | 1 and 0 |
| 1 | right horn | pistol | pistol | 2 |
| 2 | inner | shotgun | double-barrel shotgun / shotgun | 3 |
| 3 | lower-right tip | machine gun | machine gun | 4 |
| 4 | inner | chaingun | chaingun | 5 |
| 5 | bottom tip | hand grenades | hand grenades | 6 |
| 6 | inner | plasma gun | plasma gun | 7 |
| 7 | lower-left tip | rocket launcher | rocket launcher | 8 |
| 8 | inner | BFG 9000 | BFG 9000 | 9 |
| 9 | left horn | soul cube | the artifact (soul cube, if given) | Q |

A point lists weapon *definitions by name*, not slot numbers, because the two
games number their slots differently (Doom 3's `def/player.def` puts the
chainsaw at slot 10 and the soul cube at 9; Resurrection of Evil adds the
grabber, the double-barrel and the artifact and moves others). At spawn the
game reads its own `def_weapon0` to `def_weapon<MAX_WEAPONS-1>` and puts each
slot on the point that names it (`idWeaponWheel::Resolve`). A cycling weapon no
point names (a mod's) goes to a point this game leaves empty, or failing that
joins point *slot mod 10*. Multiplayer needs no table of its own: the player
definition names the same weapons, and `idGameLocal::FindEntityDef` picks
their `_mp` definitions.

The pairs are Resurrection of Evil's own: its player definition toggles fists
and grabber on one key (`weapontoggle0`) and the two shotguns on another
(`weapontoggle3`), and Doom 3's soul cube and the expansion's artifact are the
same kind of relic. Fists and chainsaw pair as in classic Doom.

Left off the wheel:

- **The flashlight.** Doom 3 makes it a toggle on its own key (F,
  `weapon11_toggle`): pressing it again puts the light away and brings the last
  weapon back. On the wheel it would be one more pick for the item used most,
  and pairing it would put it behind a partner.
- **The PDA.** Not a weapon (`weapon12_cycle 0`); it keeps Tab.
- **The artifact's powered states** (`weapon_bloodstone_active1` to `3`): the
  game moves between them itself.

### What a pick does

A point shows the weapon its pick would give, so what is lit is what you get:

- if the weapon in hand is on that point, the pick gives its partner (as
  pressing the key again does in Resurrection of Evil); a single weapon in hand
  is a pick that changes nothing;
- otherwise it gives the partner last taken from that point, at first the
  stronger one (chainsaw before fists, grabber before fists, double-barrel
  before shotgun).

A pick selects the weapon directly (`idPlayer::SelectWheelWeapon`), with the
checks of `SelectWeapon` (owned, ammunition or `weapon<n>_allowempty`, not dead,
spectating or in a cinematic, not a `no_Weapons` map) but without its toggles,
so picking the soul cube twice never sends it away again and Resurrection of
Evil's toggle lists never pick a different weapon from the one shown. Picking an
unowned point, a dry point or the centre changes nothing.

## Opening, choosing, closing

`_weaponWheel` is the engine's existing wheel button (`BUTTON_WEAPONWHEEL` in
the usercmd). Hold it to open the wheel, release it to take the lit point.

| | Keyboard and mouse | Controller |
| --- | --- | --- |
| Open | hold Q (openD3's default since the openQ4 import, `opend3_defaults.cfg`) | hold LB (`JOY1`, same file, in the Classic layout; RB in Bumper Jumper and the one-handed left layout; see "Controllers" in `docs/user/client-settings.md`) |
| Choose | move the mouse: a cursor moves inside the ring; the point in its direction lights once it leaves the centre | point the look stick: the point in its direction lights at 35% deflection; letting go keeps it lit |
| Take | release the button, or press attack | release the button, or press attack |
| Cancel | bring the cursor back to the centre and release, or Escape | B (the engine's radial Back, `ui_radialCancel`) |
| Step | mouse wheel (next/previous weapon) walks the lit point round the owned weapons, pairs one at a time | the next/previous weapon buttons do the same |

- **Tap.** A press shorter than 200 ms that lights nothing does what the key
  did in retail Doom 3: Q was the soul cube (`_impulse9`). The impulse is
  `g_weaponWheelTap` (default 9; -1 for none), so Q keeps its old meaning and
  gains the wheel. The wheel draws only after 120 ms of holding, or at once if
  the cursor moves, so a tap shows nothing.
- **The view and the gun are frozen** while the wheel is held: look input moves
  the cursor, not the view, and attack does not fire. Movement goes on. Both
  ends of a network game apply this from the usercmd (`idPlayer::WeaponWheelHeld`
  in `UpdateViewAngles` and the attack filter in `Think` and
  `ClientPredictionThink`), so prediction agrees with the server. Attack stays
  held off after the wheel closes until the button is let go, so taking a
  weapon with attack never fires it.
- **Mouse cursor.** The cursor moves by the mouse's raw counts, the usercmd's
  running `mx` and `my` read since the last frame, at `g_weaponWheelMouseSpeed`
  canvas units per count (default 0.9: about 170 counts from the centre to the
  rim, as openQ4's wheel). The view's sensitivity, inverted pitch, smoothing
  and acceleration do not change it, and the view angles' share of the same
  motion is ignored. A frame without mouse counts leaves the cursor alone
  unless a controller is the input (below).
- **Clipping.** The cursor's travel ends on the wheel's outer rim: the HUD
  cells' outer edge (150 units) or the pentagram's circle (124). A push past
  the rim holds it there and further motion slides it round the ring; none of
  the overshoot is kept, so reversing the mouse starts back at once. Inside
  27% of the rim (40 and 33 units) nothing is lit. Stepping with the mouse
  wheel turns a cursor that is out on the ring to the new point at the same
  reach, so the next motion does not light the old point again; one in the
  dead zone stays there. This is openQ4's wheel's behaviour.
- **Stick.** The engine publishes the look stick's raw deflection
  (`ui_radialStickX/Y`, `ui_radialStickActive`, before dead zone and inversion);
  the wheel uses its direction directly when the controller was the last
  input; a full push reaches the rim. Otherwise it falls back to the
  stick-driven angle change at `in_weaponWheelSensitivity` canvas units per
  degree, bounded the same way.
- The wheel will not open while dead, spectating, in a cinematic, with the PDA
  open, in a `no_Weapons` map or without a weapon entity. Number keys still
  work while it is open and close it.
- The game sets `ui_radialOwner 1` while the wheel is open, so the engine
  routes B to the wheel and keeps it from the binding beneath.
- Resurrection of Evil runs `default.cfg` once more on its first start
  (`g_xp_bind_run_once`, for the expansion's own bindings), and its `unbindall`
  took openD3's defaults with it; `src/d3xp/Game_local.cpp` now runs
  `opend3_defaults.cfg` after it, as the engine does at start-up.
- `g_weaponWheelPentagram` is read each time the wheel opens from closed.

## The scene behind the wheel

The wheel is meant to cost the player as little of the view as it can:

- **Focus.** Both styles put the scene out of focus and keep the view weapon
  sharp: a thin lens focused 12 units out, f/1.4, with up to 18 pixels of blur
  at 1080 lines (`renderSystem->SetViewDepthOfField` with
  `VIEW_DOF_SHARP_VIEW_WEAPON`). It fades with the wheel and is lighter in
  multiplayer (0.6), where the world goes on. The engine's own wheel mode
  (`VIEW_DOF_FOCUS_VIEW_WEAPON`) was tried first, but it keeps 128 units sharp
  and blurs at most 14 pixels, which in Doom 3's corridors barely shows.
- **Without depth of field.** The lens needs the player's Depth of Field
  setting (`r_depthOfField`, which the presets below Enhanced turn off) and a
  back end that has it; `SetViewDepthOfField` says when it is not drawn. The
  wheel then softens the view itself, the way Doom 3's double vision draws:
  `idPlayerView::RenderPlayerView` renders the scene at 256x128 into
  `_scratch`, and `idWeaponWheel::DrawSoftFocus` stretches it over the scene,
  before the HUD, as nine taps a texel apart in equal shares, so it reads as a
  blur and not as blocks. The view weapon is softened with the rest.
- **Beside the centre.** Like openQ4's wheel, both sit to the right of the
  centre by `ui_weaponWheelOffset` per cent of the view's width (the engine's
  cvar, default 27, -40 to 40; 0 centres them). The share is of the whole
  view, so on a wide screen the wheel moves into the room the wider canvas
  gives; it is held back so it never leaves the screen (on a 4:3 screen the
  pentagram stops at 125 units, the HUD wheel at 162). `UpdateGui` sets
  `gui::wheel_x`, the x of the `Wheel` window that holds everything but the
  full-screen layers. Picking is by direction, so the offset changes nothing
  about choosing.
- **The crosshair** hides only while a wheel covers the centre (an offset
  under 150 units).
- **A light veil**: 10% black (6% in multiplayer) for the HUD wheel, 12% (6%)
  for the pentagram, which also lays a soft dark disc behind its star instead
  of dimming the whole view.
- **Single player slows the world** to `g_weaponWheelSlowMo` (default 0.3)
  over 120 ms and back over 120 ms (`common->SetGameTimeScale`, which slows the
  world's sounds with it and is reset by the engine on every map change).
  Multiplayer never slows.

The game drives every animated value from the real clock (`sys->Milliseconds`),
not game time, so the wheel's own motion keeps its speed while the world slows.

## The HUD wheel

It is drawn as the HUD would draw it ([ui-visual-design.md](ui-visual-design.md),
section 10):

- **Cells.** Ten annular cells between 92 and 150 units from the centre, 32.4
  degrees each with 3.6 degree gaps, their outer corners cut at 45 degrees
  (trait 3). A cell is a faint plate (`hud.plate`, 14% unowned, 34% owned) and
  a glowing hairline: a 1 unit line with its 4 unit falloff (6.2 and trait 4)
  in `hud.frame`. Scan lines run across the ring at 8% (trait 10), and the
  furniture breathes a few per cent (10.4).
- **Built, then lit.** Opening, each cell is born a white flash that settles to
  its tint over 260 ms, 22 ms after the one before, clockwise from the top
  (trait 8). A newly lit cell flashes white and settles in 250 ms, and cools
  over 250 ms when the cursor leaves (trait 9); nothing grows or moves.
- **The lit cell** goes to `hud.box` with a pale cyan hairline; its icon to
  near-white.
- **Icons** are the retail line art (`guis/assets/hud/icons/*w`) in `hud.icon`,
  half the brightness at rest; unowned at 12%; out of ammunition amber, the
  HUD's warning hue, as is the cell's hairline. Ammunition is in `hud.digit`
  under each icon.
- **Pips.** Each cell carries the HUD's own weapon pip
  (`guis/assets/hud/weapons`) at its rim: owned at 40%, the weapon in hand at
  90%, none for a weapon not found, as 10.5 has them.
- **The readout plate** at the centre, chamfered, holds the lit weapon's name
  in Bank Gothic small capitals (`hud.caption` brightening to `hud.gain.name`),
  its ammunition in the HUD's numerals and, when it cannot be taken, why.
- The soul cube's turning halo is in `hud.cube` orange, as on the HUD.
- **Sound** as a device answers (8.7): Doom 3's `sound/guis/1shot_open` on
  opening, the list row's `sound/ed/gui/click3` when a cell lights, the forward
  click `sound/ed/gui/menuclickup` on taking.

Departures from the specification: the cells are curved (HUD furniture has no
curves; a radial selector needs them), and 10.5 records that the stock HUD has
twelve pips and "no weapon bar, list or wheel": the pips are untouched, and the
wheel is an addition shown only while held.

## Hell's pentagram

- **Owned weapons** burn: their icon tinted fire orange, with their ammunition
  beneath. **Unowned weapons** are chalk, a faint bone-white outline. **Dry
  weapons** smoulder dull red. **The weapon in hand** wears a brand: a ring
  burns round its node.
- **The lit point** flares: its node and icon go to hot gold, an ember glow
  burns behind the icon and flickers, the death screen's hover ping sounds, and
  the centre names it.
- **Geometry.** The circle is 124 units in radius, the star's tips on it and
  its inner corners at 47 units; inner points' icons sit in the star's valleys
  at 86 units, the tips' just beyond the circle at 158.
- **Opening**: the circle burns round in ten pieces 10 ms apart, then the star
  is traced as one stroke from the bottom point, its five lines 40 ms apart,
  each burning from tip to tip with a spark at its burning end; the points
  light from 40 ms.

Its layers, all retail Doom 3 by name except the wheel's own textures:

| Layer | Source |
| --- | --- |
| A soft dark disc behind the star | the wheel's glow texture, black |
| Demonic faces drifting in the veil, at 7% | `gui/faces1` and `gui/faces2`, as the Hell monitors (`guis/demonic/hellface.gui`) use them |
| The Baphomet sigil, turning slowly behind the star, at 16% | `guis/assets/common/pentagramfx2`, the death screen's |
| The circle (ten arcs) and the five strokes | the wheel's own arc and stroke textures |
| Nodes, sparks, the cursor dot, the ember glow, the brand | the wheel's own disc, dot, glow and ring textures |
| Open: Hell's horror choir and a whisper | `sound/ed/hell/choir_cluster_loop3_horror`; one of `sound/vo/hell/whisper_death`, `whisper_life`, `sound/xian/unsettling/1shot_clutter_02`, `_04` |
| A new point lights / a weapon is taken | the death screen's `sound/ed/gui/ping` and `ping2` |

The pentagram departs from the specification on purpose. Doom 3's interface is
cold UAC hardware; the pentagram is Hell's answer when the marine calls for a
weapon, and borrows from the one family the specification gives to Hell, the
death screen ("the menu pieces retinted warm over fire, blood and turning
pentagrams"): warm light on a HUD overlay (the specification keeps warm colour
for "hell and blood", section 2), a drawn circle, and a sound when a new point
lights, as the death screen pings on hover. Kept: the lit point gets brighter,
never bigger (trait 9); the icons are the retail line art, tinted and never
filled (10.5); the sigil is built and then lit (trait 8).

## Both styles

- The centre names the lit point with its ammunition and, when it cannot be
  taken, why ("In hand", "No ammunition", "Not yet found": `#str_233520` to
  `#str_233522`, in all twelve languages).
- A pair shows the partner small beside the main icon.
- Weapons without a retail icon in the installed packs (Resurrection of Evil's
  grabber, double-barrel and artifact, whose icons are in the expansion's packs
  under names openD3 does not know yet, or a mod's) show their name instead.
- A cursor dot shows where the aim is, for the mouse and the stick alike. It
  follows the mouse's cursor, or the stick itself, tilt included (a half push
  puts it half way out); once the stick is let go it settles on the lit point
  itself, three quarters of the way out.
  It eases over a few frames (35 ms), sits at 45% inside the dead zone, where
  letting go takes nothing, and gathers in while it lights a point: its ring
  tightens by a fifth and brightens with the point's heat. The HUD wheel's is a
  hard teal dot in a hairline ring with a faint glow; the pentagram's is a hot
  ember in a burnt ring (the brand's) with a flickering glow. The game writes
  its place (`cx`, `cy`), the ring's radius (`cur_r`) and the colours of core,
  ring and glow (`cur_c`, `cur_e`, `cur_g`).
- With `ui_retainedReducedMotion 1` cells and strokes appear whole, the sigil
  holds still and flicker holds its mean.

## Single player and multiplayer

| | Single player | Multiplayer |
| --- | --- | --- |
| World | slows to `g_weaponWheelSlowMo` | never slows |
| Focus | the lens at full strength | the lens at 0.6 |
| Veil | 10% (HUD), 12% (pentagram) | 6% |
| The pick | `SelectWheelWeapon` directly | the listen server's own player: directly; a client sends `EVENT_WEAPONWHEEL` with the slot to the server, which runs `SelectWheelWeapon` for it; the snapshot brings the change back |
| Sound | local (`gameSoundWorld->PlayShaderDirectly`) | local only; no other player hears it |

The wheel's state (open, cursor, lit point) lives only on the machine whose
player holds it; only the button bit and the final pick cross the network.

## How it is drawn

`tools/ui/build_doom3_weapon_wheel.py` writes both GUIs, their materials
(`materials/weaponwheel_opend3.mtr`), their sound shaders
(`sound/weaponwheel_opend3.sndshd`) and twelve small textures of openD3's own
(`guis/assets/opend3/wheel/`): for the pentagram a soft stroke, a 36 degree arc
of the circle and a ring; for the HUD wheel a cell and its hairline, scan lines,
the readout plate and its hairline, and the cursor's hairline ring; for both a
soft disc, the cursor's hard dot and a wide glow.
`--check` reports output that differs from what it would write. Everything else
is retail Doom 3, referenced by name from the installed packs and never copied.

`idWeaponWheel::UpdateGui` feeds every animated value as `gui::` state, colours
included, from the style's palette (`wheelStyles` in `WeaponWheel.cpp`); both
GUIs read the same keys, each the ones it draws. GUI `rotate` turns a window
counter-clockwise on screen (`idWindow::SetupTransforms`); the generator places
each stroke and cell with that sign.

Every write goes through `PublishFloat` or `PublishString`, which skip a value
the GUI already holds (a float that moved less than 0.002). Most of the wheel's
three hundred values hold still from frame to frame, and each write costs a
dictionary update and, under the retained interface, a forward to the document
and a fresh evaluation of what binds it. The cache is per style and is never
cleared: both GUIs live for the player's lifetime.

### The retained documents

`tools/ui/doom3_weapon_wheel_rui.py`, called by the same generator, builds the
two documents from the GUIs' geometry, in dp on the 960x720 dp canvas
(1 unit = 1.5 dp). The route (`RemasteredRoutes` in `src/ui/RetainedHud.cpp`,
under `OPEND3`) forwards each `gui::` key the document declares.

- The HUD cells are vector paths: one chamfered sector, drawn as six layers
  (plate, lit box, hairline, dry warning, hot hairline, white flash), each a
  shared symbol turned into place. Instead of the GUI's mixed colours the
  layers' opacities are composed from four values per point: `pN_a` (alpha),
  `pN_h` (heat), `pN_w` (white flash) and `pN_k` (0 no weapon, 1 not found,
  2 ready, 3 dry). Hairlines are three strokes, a core and two faint wider
  passes, added for the glow.
- The pentagram's circle (ten arcs, one shared symbol) and its five strokes are
  vector paths; a stroke grows from its first tip by a bound scale on its
  length, and its spark travels by a bound translation.
- Icons, nodes, glows, brands, the sigil and the Hell faces are images tinted
  by the colours the game publishes. Icons go by `pN_image`, because the route
  turns a key ending in "icon" into a bare name.
- Text is the shipped TrueType faces (`an`, `bank`).
- There is no timeline: every animated value comes from the game.
- The wheel is the 640x480 canvas centred on the view, moved by `wheel_x` as
  the GUI's `Wheel` window is; the veil and the faces cover the view.
- Both documents are on the level-load prefetch list (`WheelDocuments` in
  `src/ui/UserInterfaceRetained.cpp`, under `OPEND3`), so they parse during
  the load, not on the first opening.
- A retained document cannot declare a state key called `name`, so the
  readout's weapon name is published as `title`.
- The documents' cells, pips and text sit where the GUIs put them; the vector
  hairlines carry a glow the GUI's textures do not.

## Settings

| CVar | Default | Effect |
| --- | --- | --- |
| `g_weaponWheelPentagram` | 0 | 1 draws Hell's pentagram instead of the HUD wheel |
| `g_weaponWheelSlowMo` | 0.3 | single-player time scale while open; 1 turns the slow-down off |
| `g_weaponWheelMouseSpeed` | 0.9 | mouse cursor speed, canvas units per mouse count |
| `g_weaponWheelTap` | 9 | impulse a short tap sends; 9 is Doom 3's Q (soul cube), -1 none |
| `g_weaponWheelDebug` | 0 | logs the points as resolved, opening and style, the focus used, lit points, picks, the weapon in hand and the world speed |
| `in_weaponWheelSensitivity` | 4 | engine: controller cursor speed when the stick's direction is not published |
| `ui_weaponWheelOffset` | 27 | engine: the wheel's sideways shift, per cent of the view's width; 0 centres it |
| `r_depthOfField` | per preset | engine: the player's Depth of Field setting; off, the wheel softens the view itself |

## Code

| Piece | Where |
| --- | --- |
| Wheel state, points, cursor, styles, GUI feed, focus | `src/game/WeaponWheel.cpp`, `.h`; the same in `src/d3xp/` |
| Freeze, attack filter, pick, network event, hidden crosshair | `idPlayer` in `src/game/Player.cpp` and `src/d3xp/Player.cpp` |
| Focus request, soft focus copy, drawing order | `idPlayerView::RenderPlayerView` and `SingleView` in both trees' `PlayerView.cpp` |
| CVars | declared in `WeaponWheel.cpp` (both trees) |
| GUIs, materials, sounds, textures | `tools/ui/build_doom3_weapon_wheel.py`, output under `content/baseod3/pak0/` |
| Retained documents | `tools/ui/doom3_weapon_wheel_rui.py` (run by the generator above), output `guis/hud/weaponwheel*.rui` |
| Retained route | `RemasteredRoutes` in `src/ui/RetainedHud.cpp` |
| Default binds | `content/baseod3/pak0/opend3_defaults.cfg` |
| Input (unchanged) | `src/framework/UsercmdGen.cpp`: `_weaponWheel`, the radial stick cvars, `ui_radialOwner` and `ui_radialCancel` |

The retained interface's own radial-menu routes (`src/ui/UserInterfaceRetained.cpp`)
were written for Quake 4's game and stay inert; the wheel's documents use the
HUD route instead.

`WeaponWheel.cpp` and `WeaponWheel.h` are byte-identical in the two trees;
`_D3XP` marks the expansion's differences (a clip's rounds kept apart from the
inventory, the artifact always selectable). Copy one over the other after a
change. `idPlayerView::RenderPlayerView` asks for the focus before the world
renders and draws the wheel last, over every view effect; in Resurrection of
Evil the soft focus copy goes over the scene after its full-screen effects
(`fxManager->Process`).

## What has been seen, and what is open

[doom3-rebase.md](doom3-rebase.md) ("Verified") records the runs. Open:

- Resurrection of Evil with its own content: this machine has only the
  expansion's patch pack, so the expansion's tree was run on Doom 3's maps with a
  stand-in player definition in RoE's layout. Its real `def/player.def`, its
  icons and its default bindings are unchecked.
- The expansion's own icons for the grabber, double-barrel and artifact: their
  names are not known here, so those points show text.
- Keyboard and mouse were driven through the engine's synthetic mouse path
  (`in_presentationViewProbe`) with the button held from a virtual controller;
  a physical keyboard, mouse and controller have not been tried.
- The HUD wheel, the lens focus and the soft focus have been seen in single
  player only; multiplayer was last run before them.
- The retained documents have been seen in single player, Doom 3's tree, at
  16:9, in the Remastered HUD layout. The sigil's turning direction in the
  pentagram's document has not been compared with the GUI's.
- The style is a console variable only: neither the stock options menu nor the
  retained Game Options page has a row for it.
