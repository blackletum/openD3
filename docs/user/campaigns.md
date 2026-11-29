# Doom 3 and Resurrection of Evil campaigns

> **Development documentation:** openD3 has no release yet. This page follows the current source tree. See [release status](release-status.md) for what has been run and what has not.

openD3 builds a game module for each campaign: one for Doom 3 and one for its expansion, Resurrection of Evil. A scripted test run has taken Doom 3's campaign through all 27 levels, from the intro to the end of the game, leaving each level by its own exit; the levels have not yet been played through by a person. Resurrection of Evil's module loads, but no expansion level has been run.

## Doom 3

Start the first level directly from the command line:

```text
openD3-client_x64 +map game/mars_city1
```

`game/mars_city1` loads, plays the intro cinematic to its end with its in-world screens and writes its autosave. In the scripted run the PDA then opened, played a video disc and showed its email, and each later level was reached through the previous level's own exit, with the player's weapons and ammunition carried over (until Hell takes the weapons, as the game intends). The run ended with the game's own ending and credits, then returned to the main menu.

The run did not walk the levels: the player was moved to each level's exit and used it, and the monsters it fought were the ones nearest the start, woken where they stood or spawned beside the player, with god mode on. See [release status](release-status.md) for what that covers.

Doom 3's own main menu also starts and plays the intro video, and NEW GAME on openD3's title screen starts `game/mars_city1`.

## Levels

The campaign's levels in order, with the name to give `map`. Each one follows from the one before it through that level's own exit.

| Level | Map |
| --- | --- |
| Mars City | `game/mars_city1` |
| Mars City Underground | `game/mc_underground` |
| Mars City (return) | `game/mars_city2` |
| Administration | `game/admin` |
| Alpha Labs Sector 1 | `game/alphalabs1` |
| Alpha Labs Sector 2 | `game/alphalabs2` |
| Alpha Labs Sector 3 | `game/alphalabs3` |
| Alpha Labs Sector 4 | `game/alphalabs4` |
| EnPro Plant | `game/enpro` |
| Communications Transfer | `game/commoutside` |
| Communications | `game/comm1` |
| Monorail Skybridge | `game/recycling1` |
| Recycling Sector 2 | `game/recycling2` |
| Monorail | `game/monorail` |
| Delta Labs Level 1 | `game/delta1` |
| Delta Labs Level 2A | `game/delta2a` |
| Delta Labs Level 2B | `game/delta2b` |
| Delta Labs Level 3 | `game/delta3` |
| Delta Labs Level 4 | `game/delta4` |
| Hell | `game/hell1` |
| Delta Complex | `game/delta5` |
| CPU Complex | `game/cpu` |
| Central Processing | `game/cpuboss` |
| Site 3 | `game/site3` |
| Caverns Area 1 | `game/caverns1` |
| Caverns Area 2 | `game/caverns2` |
| Primary Excavation | `game/hellhole` |

## Resurrection of Evil

Resurrection of Evil is not playable yet.

Select it the way the original game does:

```text
openD3-client_x64 +set fs_game d3xp
```

openD3 then mounts the `d3xp` folder of your Doom 3 install and loads its own expansion module, `game-d3xp`, from `baseod3/`. The retail expansion's game binaries are never loaded.

What has been seen so far:

- The expansion folder mounts, the module loads and the game initialises.
- No expansion level has been loaded.
- On the one machine it was tried on, which has the expansion's patch pack but not its full data, startup then stopped with an error reading the expansion's main menu. It has not been repeated with a complete install, so it is not yet known whether a complete install gets further.

You need the expansion's own data in `d3xp/` beside `base/`. openD3 does not include it.

## Saves and switching

- Doom 3's saves go under `baseod3/` in your save folder; see [Client Settings](client-settings.md#where-settings-are-saved).
- A save loads only in the build that wrote it. openD3 does not yet stamp saves with a version it can check, so a save from another build is not accepted. Expect to start again after updating.
- Saving and loading work in the same build. This has been tried from the console on `game/alphalabs1` and the opening of `game/mars_city1`, and across a level change: a save made on Mars City Underground loaded after moving on to `game/mars_city2`, and Alpha Labs Sector 1's level-start autosave loaded from Alpha Labs Sector 2. Every level writes its start autosave. Loading from the menus and quicksaves have not been tried yet.
- A save that is damaged or cut short is refused with a message, and the game you are playing carries on. If a save passes that check and still cannot be restored, you are returned to the main menu with a LOAD FAILED message.

## Console use

- `map game/<name>` starts a level, for example `map game/mars_city1`.
- `+map game/<name>` on the command line does the same at startup.
