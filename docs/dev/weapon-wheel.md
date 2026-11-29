# The Weapon Wheel

The weapon wheel is a sigil drawn over the game while its button is held: an
inverted pentagram whose ten points hold the arsenal. It works in Doom 3 and
Resurrection of Evil, with a mouse or a controller, in single player and in
multiplayer, and it needs no retained document: it is a stock GUI
(`guis/weaponwheel.gui`) drawn by the game over the view, so it is the same
with `ui_retained 1` (the launch default) and `ui_retained 0`.

This note is the design record. What has been run and seen is in
[doom3-rebase.md](doom3-rebase.md) under "Verified"; nothing here claims more.

## Why a pentagram

A pentagram has five outer points and five inner ones, where its lines cross.
Seen from the centre the ten points fall at even steps of 36 degrees,
alternating between the inner pentagon and the tips, so a pick by direction
alone is a clean ten-way wheel: the radius never matters, and every point
has the same 36 degree target. Ten is also how many weapon keys Doom 3 has
(1 to 9, 0 and Q) once fists and chainsaw share a point, as they share key 1
in classic Doom.

Alternatives weighed:

- *A plain ring of twelve.* Fits Doom 3's twelve weapon slots exactly but has
  no shape of its own; 30 degree targets are smaller; it is the generic
  overlay the brief warns against.
- *A star of five with a second ring.* Five big targets and five small ones at
  a second radius: picking by radius is slow on a mouse and impossible on a
  stick, which springs back to the centre.
- *Ten points of a pentagram (chosen).* Equal targets, Doom 3's own number of
  keys, and an image that Doom 3 already uses for Hell: the inverted star of
  `guis/assets/common/pentagramfx2` turns behind the death screen and the
  `hellface` monitors.

The star is inverted, two horns up and one point down, as Doom 3's own Hell
art draws it.

## The ten points

Points are numbered clockwise from the top, 36 degrees apart. Even points are
corners of the inner pentagon, odd points are the star's tips. The order is the
number row, so point *n* is key *n + 1* and the last is Q:

| Point | Where | Doom 3 | Resurrection of Evil | Retail key |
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
| Choose | move the mouse: a cursor moves inside the sigil; the point in its direction lights once it leaves the centre | point the look stick: the point in its direction lights at 35% deflection; letting go keeps it lit |
| Take | release the button, or press attack | release the button, or press attack |
| Cancel | bring the cursor back to the centre and release, or Escape | B (the engine's radial Back, `ui_radialCancel`) |
| Step | mouse wheel (next/previous weapon) walks the lit point round the owned weapons, pairs one at a time | the next/previous weapon buttons do the same |

- **Tap.** A press shorter than 200 ms that lights nothing does what the key
  did in retail Doom 3: Q was the soul cube (`_impulse9`). The impulse is
  `g_weaponWheelTap` (default 9; -1 for none), so Q keeps its old meaning and
  gains the wheel. The sigil draws only after 120 ms of holding, or at once if
  the cursor moves, so a tap shows nothing.
- **The view and the gun are frozen** while the wheel is held: look input moves
  the cursor, not the view, and attack does not fire. Movement goes on. Both
  ends of a network game apply this from the usercmd (`idPlayer::WeaponWheelHeld`
  in `UpdateViewAngles` and the attack filter in `Think` and
  `ClientPredictionThink`), so prediction agrees with the server. Attack stays
  held off after the wheel closes until the button is let go, so taking a
  weapon with attack never fires it.
- **Mouse cursor.** The cursor is the change in the usercmd's view angles
  while the view is held, at `g_weaponWheelSensitivity` canvas units per degree
  (default 12: about eight degrees of mouse look cross the sigil), clamped to
  the sigil. Inside 30% of the radius nothing is lit.
- **Stick.** The engine publishes the look stick's raw deflection
  (`ui_radialStickX/Y`, `ui_radialStickActive`, before dead zone and inversion);
  the wheel uses its direction directly when the controller was the last
  input. Otherwise it falls back to the stick-driven angle change at
  `in_weaponWheelSensitivity`.
- The wheel will not open while dead, spectating, in a cinematic, with the PDA
  open, in a `no_Weapons` map or without a weapon entity. Number keys still
  work while it is open and close it.
- The game sets `ui_radialOwner 1` while the wheel is open, so the engine
  routes B to the wheel and keeps it from the binding beneath.
- Resurrection of Evil runs `default.cfg` once more on its first start
  (`g_xp_bind_run_once`, for the expansion's own bindings), and its `unbindall`
  took openD3's defaults with it; `src/d3xp/Game_local.cpp` now runs
  `opend3_defaults.cfg` after it, as the engine does at start-up.

## What it shows

- **Owned weapons** burn: their retail line-art icon (`guis/assets/hud/icons/*w`)
  tinted fire orange, with their ammunition (clip and reserve together, as
  one number) beneath.
- **Unowned weapons** are chalk: the same icon as a faint bone-white outline,
  no number. A point this game has no weapon for shows only its node.
- **Dry weapons** (owned, no ammunition, not allowed empty) smoulder dull red
  and cannot be taken.
- **The weapon in hand** wears a brand: a ring burns round its node.
- **The lit point** flares: its node and icon go to hot gold, an ember glow
  burns behind the icon and flickers, the death screen's hover ping sounds, and
  the centre names it with its ammunition and, when it cannot be taken, why
  ("In hand", "No ammunition", "Not yet found": `#str_233520` to `#str_233522`,
  in all twelve languages).
- **A pair** shows the partner small beside the main icon.
- The soul cube, when charged, shows its spiked halo turning
  (`guis/assets/hud/icons/scube2w`), as the HUD does.
- The mouse's cursor is a small ember; with a stick there is none, as the
  stick's direction is the pointer.

Weapons without a retail icon in the installed packs (Resurrection of Evil's
grabber, double-barrel and artifact, whose icons are in the expansion's packs
under names openD3 does not know yet, or a mod's weapons) show their name in
the point instead.

## How it is drawn

`tools/ui/build_doom3_weapon_wheel.py` writes the GUI (`guis/weaponwheel.gui`),
its materials (`materials/weaponwheel_opend3.mtr`), its sound shaders
(`sound/weaponwheel_opend3.sndshd`) and five small textures of its own
(`guis/assets/opend3/wheel/`: a soft stroke, a soft disc, a wide ember glow, a
ring and a 36 degree arc of the circle). `--check` reports output that differs
from what it would write. Everything else is retail Doom 3, referenced by name
from the installed packs and never copied:

| Layer | Source |
| --- | --- |
| Veil: a black dim with demonic faces drifting in it | `gui/faces1` and `gui/faces2` over black, as the Hell monitors (`guis/demonic/hellface.gui`) use them |
| The Baphomet sigil, turning slowly behind the star | `guis/assets/common/pentagramfx2`, the death screen's |
| The circle (ten arcs) and the five strokes of the star | the wheel's own arc and stroke textures, tinted fire |
| Nodes, sparks, the cursor, the ember glow, the brand | the wheel's own disc, glow and ring textures |
| Icons, ammunition, the centre's name | `guis/assets/hud/icons/*w`; Doom 3's `an` and `bank` fonts |
| Open: Hell's horror choir and a whisper | `sound/ed/hell/choir_cluster_loop3_horror`; one of `sound/vo/hell/whisper_death`, `whisper_life`, `sound/xian/unsettling/1shot_clutter_02`, `_04` |
| A new point lights / a weapon is taken | the death screen's `sound/ed/gui/ping` and `ping2` |

Opening: the veil, faces and sigil fade in over 180 ms; the circle burns round
in ten pieces 14 ms apart; then the star is traced as one stroke from the
bottom point, its five lines 55 ms apart, each burning from tip to tip with a
spark at its burning end; the points light from 60 ms. Closing fades everything
in 120 ms. With `ui_retainedReducedMotion 1` the lines appear whole, the sigil
holds still and the flicker holds its mean.

The game drives every animated value from the real clock (`sys->Milliseconds`),
not game time, so the wheel's own motion keeps its speed while the world slows.
GUI `rotate` turns a window counter-clockwise on screen
(`idWindow::SetupTransforms`); the generator places each stroke with that sign.

## Single player and multiplayer

| | Single player | Multiplayer |
| --- | --- | --- |
| World | slows to `g_weaponWheelSlowMo` (default 0.3) over 120 ms, back over 120 ms (`common->SetGameTimeScale`, which slows the world's sounds with it and is reset by the engine on every map change) | never slows |
| View | soft focus on the view weapon (`renderSystem->SetViewDepthOfField`, the engine's wheel mode), with the open amount | sharp |
| Veil | 45% dim | 25% dim |
| The pick | `SelectWheelWeapon` directly | the listen server's own player: directly; a client sends `EVENT_WEAPONWHEEL` with the slot to the server, which runs `SelectWheelWeapon` for it; the snapshot brings the change back |
| Sound | local (`gameSoundWorld->PlayShaderDirectly`) | local only; no other player hears it |

The wheel's state (open, cursor, lit point) lives only on the machine whose
player holds it; only the button bit and the final pick cross the network.

## Departures from the visual specification

[ui-visual-design.md](ui-visual-design.md) describes Doom 3's interface as cold
UAC hardware. The wheel is not hardware: it is Hell's answer when the marine
calls for a weapon, and it borrows from the one family the specification gives
to Hell, the death screen ("the menu pieces retinted warm over fire, blood and
turning pentagrams"). Deliberate departures:

- **Warm light on a HUD overlay.** The HUD palette is blue-green (10.2); the
  wheel is fire orange, ember red and hot gold. The specification keeps warm
  colour for "hell and blood" and danger (2), which is what this is.
- **A circle.** HUD furniture has no circles (2, "Divergences to avoid"). The
  sigil is a drawn circle round a star, as in every retail pentagram texture.
- **A wheel at all.** 10.5 records that the stock HUD has twelve pips and "no
  weapon bar, list or wheel". The pips are untouched; the wheel is an addition
  shown only while held.
- **Sound on a new point.** The front end is silent on hover (8.7). The wheel
  whispers when a new point lights, as the death screen pings on hover, the
  specification's own exception for a different device.

Kept from the specification: the lit point gets brighter, never bigger, and
nothing moves under the cursor (trait 9); the icons are the retail line art,
tinted by element and never filled (10.5); the sigil is built and then lit, its
pieces firing in sequence (trait 8).

## Settings

| CVar | Default | Effect |
| --- | --- | --- |
| `g_weaponWheelSlowMo` | 0.3 | single-player time scale while open; 1 turns the slow-down off |
| `g_weaponWheelSensitivity` | 12 | mouse cursor speed, canvas units per degree of look |
| `g_weaponWheelTap` | 9 | impulse a short tap sends; 9 is Doom 3's Q (soul cube), -1 none |
| `g_weaponWheelDebug` | 0 | logs the points as resolved, opening, lit points, picks, the weapon in hand and the world speed |
| `in_weaponWheelSensitivity` | 4 | engine: controller cursor speed when the stick's direction is not published |

## Code

| Piece | Where |
| --- | --- |
| Wheel state, points, cursor, GUI feed | `src/game/WeaponWheel.cpp`, `.h`; the same in `src/d3xp/` |
| Freeze, attack filter, pick, network event | `idPlayer` in `src/game/Player.cpp` and `src/d3xp/Player.cpp` |
| CVars | declared in `WeaponWheel.cpp` (both trees) |
| GUI, materials, sounds, textures | `tools/ui/build_doom3_weapon_wheel.py`, output under `content/baseod3/pak0/` |
| Default binds | `content/baseod3/pak0/opend3_defaults.cfg` |
| Input (unchanged) | `src/framework/UsercmdGen.cpp`: `_weaponWheel`, the radial stick cvars, `ui_radialOwner` and `ui_radialCancel` |

The retained interface's wheel routes (`src/ui/UserInterfaceRetained.cpp`,
`src/ui/RetainedHud.cpp`) were written for Quake 4's game and stay inert; the
wheel has no retained document.

`WeaponWheel.cpp` and `WeaponWheel.h` are byte-identical in the two trees;
`_D3XP` marks the expansion's differences (a clip's rounds kept apart from the
inventory, the artifact always selectable). Copy one over the other after a
change. The view and attack hooks in `idPlayer` are the same in both trees, and
`idPlayerView::RenderPlayerView` asks for the soft focus before the world
renders and draws the wheel last, over every view effect.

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
