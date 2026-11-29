# Client Settings Guide

> **Development documentation:** openD3 has no release yet. This page follows the current source tree. See [release status](release-status.md) for what has been run and what has not.

This guide covers the handful of settings you need to run openD3 today, and where the rest will come from.

## Best Places to Start

For now, most of what you will change is on the command line:

- **The interface**: openD3's retained menus, or Doom 3's own with `+set ui_retained 0`
- **The window**: windowed or fullscreen
- **The renderer**: OpenGL or Vulkan
- **Logging**: a log file to attach when something goes wrong

Doom 3's own Options menu is there too, reached from the main menu. It has not been gone through page by page on openD3, and at least one of its entries refers to a setting the engine no longer has, so expect some options to do nothing.

## Recommended First Checks

- Launch in a window the first time: `+set r_fullscreen 0`
- Leave the renderer on OpenGL unless you want to try Vulkan
- Turn on the log file before reporting a problem

## Launch Options

Put these after the executable name. Each `+set` takes a name and a value.

| Option | What it does |
|---|---|
| `+set ui_retained 0` | Use Doom 3's own menus throughout instead of the retained ones; see [The Interface](#the-interface) |
| `+set r_fullscreen 0` | Start in a window. `1` starts fullscreen |
| `+set r_renderApi vulkan` | Use the Vulkan renderer. `gl`, the default, is OpenGL. Read at startup only |
| `+set fs_basepath "<folder>"` | The Doom 3 folder that contains `base/`, if openD3 does not find it by itself |
| `+set fs_savepath "<folder>"` | Keep settings, saves and logs in this folder instead of the default |
| `+set fs_game d3xp` | Select Resurrection of Evil. Not playable yet; see [Campaigns](campaigns.md#resurrection-of-evil) |
| `+set logFile 2 +set logFileName logs/opend3.log` | Write a log under your save folder |
| `+map game/mars_city1` | Start a map directly |

A complete example:

```text
openD3-client_x64 +set r_fullscreen 0 +set logFile 2 +set logFileName logs/opend3.log
```

`r_mode`, `r_customWidth`, `r_customHeight` and `r_screen` choose the display mode and monitor. They come from openQ4 and have not been checked on openD3.

## The Renderer

openD3 has two renderers, each in its own module beside the executable:

- **OpenGL** (`r_renderApi gl`) is the default and the one most of the testing has used.
- **Vulkan** (`r_renderApi vulkan`) has loaded and drawn the first campaign map. It needs a Vulkan 1.3 driver.

The choice is read when openD3 starts, so set it on the command line or restart after changing it.

## The Interface

openD3 starts in its retained interface (`ui_retained 1`), vector pages drawn in Doom 3's style: the start-up screen, the system check, the title screen, the pause menu, the message box, the death screen, the level loading screens, the in-game multiplayer menu and the Load Game, Save Game, Controls, Game Options, System, Mods, Credits, Game Browser, Create Server and Multiplayer Settings pages. Every other page, the HUD and the in-world screens are Doom 3's originals. `+set ui_retained 0` uses Doom 3's original menus throughout; the setting is saved, so set it back to 1 to return.

On a widescreen or tall display the menus, HUD and loading screens use the whole screen: the HUD sits in the corners and the menu frame reaches the edges, without stretching the artwork. The PDA keeps its 4:3 screen, with a softened view of the game beside it. Doom 3's own recorded demos (`timeDemo demo1`) are drawn the same way: their HUD sits in the corners at its own shape and their view widens to the screen.

| Setting | Default | What it does |
| --- | --- | --- |
| `ui_widescreenLayouts` | `1` | `0` draws the stock menus and HUD as a centred 4:3 picture instead. Takes effect when the menu or map next loads |
| `ui_aspectCorrection` | `1` | `0` stretches all 2D interface to the screen shape instead of keeping its proportions |

## Graphics Presets

openD3 sets its graphics as one of nine presets, from **Minimum** to **Maximum**, and picks one for your PC the first time it starts. Doom 3's Video Quality choices under OPTIONS > SYSTEM apply four of them: **Low** is Low, **Medium** is Performance, **High** is Balanced and **Ultra** is Ultra. The button that scans your hardware applies the preset recommended for your PC.

When a new version of openD3 changes the presets, the next start shows a system check before the main menu. It lists what it detected and the recommended preset beside your current one. **Apply Recommended** switches to it, **Keep Current** keeps your settings and stops asking until the presets change again, and **Ask Me Next Time** (or Escape) asks again at the next start.

| Setting | Default | What it does |
| --- | --- | --- |
| `com_performancePreset` | detected | The current preset: `minimum`, `lowpower`, `low`, `performance`, `balanced`, `enhanced`, `quality`, `ultra` or `maximum`. Set it with `applyPerformancePreset <name>`, or `autoDetectPerformancePreset` |
| `com_performancePresetCheck` | - | The preset version you last answered the system check for. `performancePresetCheck reset` clears it so the next start asks again |

## Shadows

Doom 3's stencil shadows are the default. Shadow maps replace them light by light: soft edges, and the same shapes as the stencil shadows. Both draw your own shadow: your body, head and held weapon throw a shadow you can see in first person, in single player and in multiplayer.

| Setting | Default | What it does |
| --- | --- | --- |
| `g_showPlayerShadow` | `1` | `0` hides your own shadow from your view in single player, as Doom 3 did. Other players always see it, and multiplayer always draws it |
| `r_useShadowMap` | `0` | `1` draws shadow maps instead of stencil shadows. A light the shadow-map path cannot take that frame keeps its stencil shadows |
| `r_shadowMapPointLights` | `1` | `0` keeps stencil shadows for point lights, which are most of Doom 3's lights, and shadow-maps only projected lights |
| `r_shadowMapSubviewPolicy` | `0` | Mirrors and security monitors render shadow maps like the main view. `1` lets them reuse a resident map and otherwise draw stencil shadows; `2` prefers stencil shadows there. A settings file still holding the old default `1` moves to `0` once |

The performance presets choose these for you. **Balanced** and below use stencil shadows only (**Minimum** and **Low Power** draw no shadows). **Enhanced**, **Quality**, **Ultra** and **Maximum** shadow-map every light, point lights included.

These settings are saved like any other, so a settings file written by an earlier build keeps its old values: `g_showPlayerShadow 0`, and Prey's specular model in `r_correctspecular 1` and `r_normalizebumpmap 1`. Set them to `1`, `0` and `0` once for your shadow and Doom 3's lighting.

## The Weapon Wheel

Hold the weapon wheel button and a ring of ten cells builds itself to the right of the screen's centre in the style of Doom 3's HUD, with your arsenal in it. Move the mouse (or point the right stick) towards a weapon and let go of the button to take it; a dot shows where you are aiming, and its ring closes in when a weapon lights. Weapons you have are lit with their ammunition beneath and a pip at the rim; weapons you have not found yet are faint outlines; a weapon out of ammunition turns amber. The weapon in your hands has the brighter pip. Behind the wheel the scene goes out of focus while your gun stays sharp.

Prefer Hell? `g_weaponWheelPentagram 1` draws the wheel as an inverted pentagram that burns in over the game, its weapons glowing orange, with Hell's whispers when it opens. Everything else works the same.

- **Buttons.** Hold **Q**, or **LB** on a controller. A quick tap of Q (under a fifth of a second) still selects the soul cube, as Q did in Doom 3. Pressing attack while the wheel is open takes the weapon at once.
- **Points.** Clockwise from the top, in the order of the number keys: fists and chainsaw (choosing that point again swaps between them), pistol, shotgun, machine gun, chaingun, grenades, plasma gun, rocket launcher, BFG 9000 and the soul cube. In Resurrection of Evil the grabber shares the fists' point, the double-barrel shotgun the shotgun's, and the artifact takes the soul cube's. The flashlight stays on its own key (F).
- **Changing your mind.** Bring the mouse back to the middle and let go, or press Escape (B on a controller). The mouse wheel steps round the weapons you have while the wheel is open.
- **While it is open** your view and your gun hold still, and you can still move. In single player the world slows down; in multiplayer it never does, and the focus is lighter. With Depth of Field off (the lower graphics presets turn it off), the wheel softens the view itself, the gun included.
- With the retained interface and the Remastered or Minimal HUD layout, both wheels are drawn as sharp vector art at any resolution; the Classic layout draws the original versions.

- The wheel's buttons come from `opend3_defaults.cfg`; a settings file from an earlier build keeps its own bindings. Bind it yourself with `bind <key> _weaponWheel`.

| Setting | Default | What it does |
| --- | --- | --- |
| `g_weaponWheelPentagram` | `0` | `1` draws Hell's pentagram instead of the HUD-style ring |
| `ui_weaponWheelOffset` | `27` | How far right of the centre the wheel sits, as a percentage of the screen's width; `0` centres it, negative values move it left |
| `g_weaponWheelSlowMo` | `0.3` | How fast the world runs in single player while the wheel is open. `1` keeps full speed |
| `g_weaponWheelMouseSpeed` | `0.9` | How far the mouse moves the wheel's cursor, per count of raw mouse motion; your mouse sensitivity and inverted look do not change it |
| `g_weaponWheelTap` | `9` | What a quick tap of the button does, as an impulse: `9` is Doom 3's soul cube key, `-1` nothing |
| `in_weaponWheelSensitivity` | `4` | The cursor speed for a controller whose stick direction the engine cannot read directly |

## Controllers

A controller plays Doom 3 as soon as it is plugged in: the left stick moves, the right stick looks and the buttons follow the **Classic** layout below. The button names are an Xbox controller's; on other controllers the buttons in the same places do the same.

| Button | Classic | Bumper Jumper |
| --- | --- | --- |
| Right trigger | Fire | Fire |
| Left trigger | Zoom | Zoom |
| Left bumper | Weapon wheel (hold, point with the right stick) | Jump |
| Right bumper | Flashlight (again to put it away) | Weapon wheel |
| A | Jump | Flashlight |
| B | Crouch | Crouch |
| X | Reload | Reload |
| Y | Next weapon | Next weapon |
| D-pad right / left | Next / previous weapon | Next / previous weapon |
| Left stick click | Run | Run |
| View | PDA; the scores in multiplayer | PDA; the scores in multiplayer |
| Menu | The menu | The menu |

D-pad up and down and the right stick's click are left free in both. **Run** holds Doom 3's run button, as Shift does on the keyboard. In single player you walk unless you hold it, and running spends stamina: after about twenty seconds of it you slow to a walk until you rest. Always Run (`in_alwaysRun`, on by default; Always Run on the Multiplayer settings page) applies only in multiplayer, as it did in Doom 3. There you run all the time, with no stamina, and holding Run walks.

Two one-handed layouts put what you need to play on one half of the controller and leave the rest on the other half, for a second hand or a helper. Crouch becomes a toggle in both (a press crouches, the next stands):

| | One-handed (left) | One-handed (right) |
| --- | --- | --- |
| Look | Left stick (the sticks swap) | Right stick |
| Walk forward | Left bumper | Right bumper |
| Fire | Left trigger | Right trigger |
| Jump / crouch | D-pad up / down | A / B |
| Reload | D-pad left | X |
| Next weapon | D-pad right | Y |
| Flashlight | Left stick click | Right stick click |
| The menu | View (and Menu) | Menu |
| On the other half | Right trigger zoom, right bumper weapon wheel (point with the left stick), Y PDA, X previous weapon | Left trigger zoom, left bumper weapon wheel, View PDA, D-pad left previous weapon |

- **Choosing a layout.** There is no controller page in the menus yet, so use the console: `controllerLayout classic`, `bumperjumper`, `onehandedleft` or `onehandedright`, or `set in_joystickLayout` to `1`, `2`, `3` or `4`. `controllerLayout` on its own names the layout the buttons are now; any other change to a controller button makes it **custom** (`in_joystickLayout 0`).
- **What a layout changes.** Only the controller's buttons, and three settings it states: the stick swap (`in_joystickSouthpaw`) and the crouch and zoom toggles (`in_toggleCrouch`, `in_toggleZoom`). The two toggles also apply to the keyboard. A layout that does not turn one of them on turns it off, so going back to Classic undoes a one-handed layout completely.
- **Resetting.** `resetController` puts back the Classic layout and the controller's settings and leaves the keyboard and mouse alone; `resetKeyboardMouse` does the opposite. DEFAULTS on the Options menu resets everything, the controller included.
- **The Menu button** always opens the menu, whatever it is bound to. Any other button or key bound to `togglemenu` opens it too.
- **Quick save and quick load.** Holding View is meant to turn A into quick save and X into quick load in single player (View opens the PDA as you press it; press View again to put it away). A test confirmed that A takes the quick save command while View is held, but has not yet seen the save made.
- **The PDA.** While it is open the right stick moves its cursor and the right trigger clicks, so you can pick emails, audio logs and videos with the controller. A small push moves the cursor slowly and a full push crosses the screen in about a second; `g_pdaStickSpeed` (default `720`, screen units per second at full push; `0` leaves the cursor to the mouse) sets the speed. View (or Menu) closes the PDA. Screens in the world take their cursor from the crosshair rather than the mouse, so they should answer the right stick, but that has not been tried yet.
- **Settings files from earlier builds** keep their own bindings, which had no controller buttons apart from the weapon wheel's. Run `resetController` once to get the layout.
- The layouts are plain configs in `baseod3/pak0.pk4`: the Classic buttons are in `opend3_defaults.cfg`, the others in `controller_layout_<name>.cfg`. Bind a button yourself with `bind JOY<n> <command>`; `JOY1` is the left bumper, `JOY2` the right, `JOY3` to `JOY6` are A, B, Y and X, `JOY7` Menu, `JOY8` View, `JOY9` to `JOY12` the D-pad's up, down, right and left, `JOY13` and `JOY14` the stick clicks, `JOY15` the right trigger and `JOY16` the left.

The rest of the controller settings (dead zones, sensitivity, rumble, gyro) come from openQ4 and are reachable only as `in_joystick*` and `in_gyro*` console settings; see [Settings Inherited from openQ4](#settings-inherited-from-openq4).

## Where Settings Are Saved

Settings are written to `openD3Config.cfg` in your save folder, together with saves, screenshots and logs:

- On Windows the save folder is `%LOCALAPPDATA%\openD3\baseod3\`.
- `+set fs_savepath "<folder>"` moves it; the files then go under `<folder>\baseod3\`.

## Which Guide Covers What?

- [Getting Started](getting-started.md) - what you need, first launch and folder layout
- [Campaigns](campaigns.md) - starting levels, Resurrection of Evil and saves
- [Server Setup](server-setup.md) - starting a dedicated server
- [Release Status](release-status.md) - what has been run and what has not

## Settings Inherited from openQ4

The engine brings openQ4's display, input and rendering features with it: performance presets, shadow maps, light grids, post-processing, controller support and more. They are described in [openQ4's guides](https://github.com/themuffinator/openQ4/tree/main/docs/user). Apart from shadow maps (see "Shadows" above) and the controller's buttons and sticks (see "Controllers"), none has been checked with Doom 3 yet, and those guides describe menus openD3 does not have, so use their console variable names rather than their menu paths.

If you want deeper technical details or console-level configuration, see [TECHNICAL.md](../../TECHNICAL.md).
