# openD3 development roadmap

> **Development status:** openD3 has no release yet. This plan follows the
> current source. What has been run, and how, is in the
> [rebase record](doom3-rebase.md) under "Verified"; nothing here claims more.

This is openD3's plan for closing the gaps between what the openQ4 engine
offers and what a Doom 3 or Resurrection of Evil player can actually use. The
items come from two comparisons with upstream on 29 November 2026: a
file-by-file comparison of the engine trees, and a pass over every category
of upstream's own roadmap against openD3's code. At the time openD3 had last
merged upstream at `85c34e0c5`, and `openq4-upstream/main` was `5440073e8`.

The [rebase record](doom3-rebase.md)'s "Open items" stay the record of what
is open and why; this page says what to do about it, in what order, and what
counts as done. When an item closes, its evidence goes into "Verified" and
the item is removed here.

## How items work

Each item has an ID, a priority and a kind.

- **Priority.** **P0** is evidence and safety: without it other work cannot
  be judged. **P1** is a gap a Doom 3 player meets in the intended product.
  **P2** is broader functionality. **P3** is optional, done when there is
  demand.
- **Kind.**
  - *Merge*: upstream engine work that arrives with the next sync.
  - *Reach*: the engine already has it, but a Doom 3 player cannot use it:
    no menu row, no document, or nothing on the game side calls it.
  - *Game*: upstream built it in its game library, which is under the Quake 4
    SDK licence and must never be copied. openD3 needs its own GPL code in
    `src/game` and `src/d3xp`, and sometimes a change to the game API.
  - *Process*: tests, CI, packaging and release work.

Upstream's work-item IDs (`PAD-05`, `MP-18` and so on) are given where an
item follows one of upstream's, so its acceptance can be read in upstream's
roadmap.

## Overview

| Category | Items | Main remaining work |
| --- | ---: | --- |
| [Upstream sync (SYNC)](#upstream-sync) | 1 | Merge through `5440073e8` |
| [Play evidence (PLAY)](#play-evidence) | 3 | The campaign past its first cinematic, Resurrection of Evil, a real match |
| [Game library and API (GAME)](#game-library-and-api) | 12 | Interpolation, stamped saves, the services the engine asks for |
| [Interface and settings (MENU)](#interface-and-settings) | 9 | On-screen keyboard, settings with no row, the HUD |
| [Rendering and performance (GFX)](#rendering-and-performance) | 6 | A measurement harness, Vulkan on Doom 3, the default renderer |
| [Platforms and release (PLAT)](#platforms-and-release) | 6 | Linux and Steam Deck, a first release, the master server |
| [Tooling and documentation (QA)](#tooling-and-documentation) | 4 | CI, the start-up warnings, the last Quake 4 and Prey handling |

## Priorities and sequence

1. **Evidence first** (P0): CI (QA-01) running the [test set](testing.md), a
   way to drive maps for measurements and playthroughs (GFX-03, PLAY-01).
2. **Gaps a player meets** (P1): the menus that cannot be reached without a
   keyboard (MENU-01), settings that exist only as CVars (MENU-02 to
   MENU-04), saves that survive a new build (GAME-02), smooth motion above
   60 Hz (GAME-01), Resurrection of Evil in play (PLAY-02), Linux and the
   Steam Deck (PLAT-01).
3. **Broader functionality** (P2): the game-side services the engine already
   asks for, Vulkan qualification, the remaining interface.
4. **Optional** (P3): bots, VR, splitscreen and enhanced physics.

Upstream syncs (SYNC) continue throughout; each one is checked against
"Verified" before it lands.

## Upstream sync

- **SYNC-01** Merge upstream through `5440073e8`. *P1, Merge.* Thirteen
  commits after `85c34e0c5`. The engine parts:
  - the Experimental tab's settings allow-list (`5ebe09835`), useful once
    MENU-04 adds the rows;
  - openQ4-ios's fixes for every platform (`5440073e8`): POSIX signal
    handling, the SDL3 backend, OpenAL voices, the Vulkan device, and server
    lists accepted from every configured master;
  - one save-layout rule for trees without git history (`7d3a479fc`).
    openD3's unstamped saves take a different path under `OPEND3`;
    check that an exported tree, which builds as build 0, still loads its
    own saves.

  Upstream's enhanced physics and vehicle crosshairs are game-tree work and
  stay out. Also bring in what the `d8aacfccc` sync missed: upstream's
  shadow-map shaders in `content/baseod3/pak0/glprogs` (open item 15;
  `renderer_vulkan_shadow_compatibility.py` is pending on them). Done when
  merged as "Syncing with upstream" describes and the checks under
  "Verified" pass again.

## Play evidence

- **PLAY-01** Play the campaign past its first cinematic. *P0, Game and
  Process; upstream Q4-02.* "Verified" covers no combat, AI, video discs,
  level transitions or saves across a level change. Upstream drives its own
  audit with a kill-hostiles command in its SDK-licensed game. Done when a
  GPL kill-hostiles (or equivalent) command exists in both game trees and a
  recorded run takes the 27-map chain through its level changes, with
  combat, a video disc and a save and load across a level change.
- **PLAY-02** Play Resurrection of Evil. *P1.* Open item 1. Done when, with a
  complete RoE install, the expansion's menu parses and its maps are played:
  the grabber, the artifact's slow motion, and the 16-seat scoreboards in
  its own `scoreboard.gui` and `ctfscoreboard.gui`. The renderer's
  `xrayIndex` and the sound world's `SetSlowmo` exist only so the expansion
  compiles; make them work or record why not.
- **PLAY-03** Play a real multiplayer match. *P1; upstream MP-01.* Done when
  two clients fight a Deathmatch or Tourney match on `d3dm1` through to its
  end, and an RoE CTF match is played after PLAY-02.

## Game library and API

These need openD3's own GPL code in `src/game` and `src/d3xp`; some need new
`idGame` calls and a `GAME_API_VERSION` step.

- **GAME-01** Interpolate presentation frames between game ticks. *P1, Game;
  upstream HF-02 to HF-06.* Doom 3 ticks at 60 Hz. `com_maxfps` defaults to
  240 and auto-detection sets it to the display's refresh rate, so on 90,
  144 or 165 Hz screens each tick is shown an uneven number of times, which
  judders. `idGameLocal::Draw` draws the last tick's state; upstream's
  interpolation is in its SDK-licensed game. Late look
  (`in_presentationView`, `UsercmdGen.cpp`) is archived and described, but
  nothing in either game tree calls `GetPresentationViewAngles`. Done when
  both trees interpolate the camera, view weapon, entity transforms and
  skeletons and remote views between ticks without changing saves, demos or
  network play, and late look has a caller. Until then, cap gameplay
  presentation at a multiple of 60 and hide late look.
- **GAME-02** Write a stamped savegame payload. *P1, Game.* Open item 2: saves
  load only in the build that wrote them. Done when the game writes a
  versioned, checksummed payload, written for openD3, that a later build
  loads.
- **GAME-03** Report cinematics across the game API. *P2, Game.*
  `Doom3Game_InCinematic` always answers no, so the background-save and
  retained-save guards never refuse during a cinematic, the frame pacer
  cannot log one, and Android's touch controls stay up.
- **GAME-04** Feed the retained screens. *P2, Game.* The pause screen gets no
  mission or total time and no objectives, level images are not precached,
  and the loading screen has no server roster (`Session.cpp`,
  `Doom3GameCompat.h`).
- **GAME-05** Pick aim-assist targets. *P2, Game; upstream PAD-03.* The engine
  applies `in_aimAssistSlow`, `in_aimAssistYaw` and `in_aimAssistPitch`;
  only upstream's game sets them.
- **GAME-06** Rumble on weapon fire and damage. *P2, Game; upstream PAD-08.*
  `idSys::ControllerRumblePulse` exists, but nothing in either game tree
  calls it; only sound-driven rumble happens. Done when fire, damage and the
  chainsaw pulse under `in_joystickRumble`, checked with the virtual pad.
- **GAME-07** Comfort options. *P2, Game.* `g_fov` is not archived in either
  tree, so a changed field of view is lost on restart (MENU-02 adds the
  row). Scales for view kick and screen shake matter for motion comfort,
  given Doom 3's heavy shakes. A Last Weapon impulse is P3.
- **GAME-08** Server moderation. *P2, Game; upstream MP-18.* Doom 3's game has
  votes and kick only. The engine's ban list is always empty and its admin
  log has nothing to show. Done when text mutes, a chat flood window, a name
  policy and address bans feed `Doom3Game_PopulateBanList`, and kicks and
  bans are logged.
- **GAME-09** Subtitles. *P2, Game and Reach; upstream AUD-07.* The engine
  collects caption cues (`ui_subtitles`, `GetSubtitles`); only upstream's
  game draws them, and the Prey path needs a `guis/subtitles.gui` openD3
  lacks. Retail Doom 3 has no lip-sync text, and only 18 of its 593 speech
  shaders have a usable description, so coverage depends on caption packs,
  which must not be extracted transcripts. Done when a GPL overlay draws
  them, a pack template lists Doom 3's speech and the setting has a row.
- **GAME-10** The features behind gate D9. *Game.* Voice chat (*P2*): the
  microphone capture works but nothing sends or plays it. Multi-view and
  network demos (*P2*): no command exists. Bots (*P3*): need a GPL bot AI
  written from scratch. The rcon admin page (*P3*). Each needs the `idGame`
  calls "Engine/game contract" lists.
- **GAME-11** VR hands, weapon and body. *P3, Game; upstream VR.* Doom 3's game
  API has no VR hooks, so the first-launch VR offer is not made.
- **GAME-12** Optional game features. *P3, Game.* Enhanced physics (upstream
  PHYS, off by default there), lag compensation (MP-07), objective markers
  for RoE's CTF (MP-15) and splitscreen (MP-25: Doom 3's API has one local
  player).

## Interface and settings

openD3's menus are generated by `tools/ui/doom3_menu_*.py`. Many engine
settings exist only as CVars because no page names them.

- **MENU-01** Ship an on-screen keyboard document. *P1, Reach; upstream
  PAD-05.* The session loads `guis/menu/keyboard.rui` and returns silently
  when it is missing, and `baseod3` has none, so a controller-only player
  cannot name a save, set a player name or type a server password. Done when
  a generated Doom 3-style keyboard does all three with a controller alone.
- **MENU-02** Field of view and input rows. *P1, Reach.* FOV (with GAME-07's
  archive), weapon FOV (`cl_gunfov`, unchecked with Doom 3's view weapon),
  toggle crouch and zoom, and mouse CPI, filtering and acceleration. Done
  when the rows are on Game Options and Controls and checked at 16:9 and
  21:9.
- **MENU-03** Controller settings. *P1, Reach.* The layouts are config presets;
  no page offers dead zones, curves, sensitivities, inversion, southpaw,
  rumble, gyro or the choice of layout.
- **MENU-04** Renderer and display rows. *P1, Reach; upstream HF-07, FPS-02.*
  The SYSTEM page keeps the stock rows. It declares `r_renderApi`,
  `com_maxfps`, `r_displayRefresh`, `r_screenFraction`, `r_borderless`,
  `r_bloom`, `r_ssao`, `r_motionBlur` and `r_useShadowMap` in its state but
  edits none of them, and player docs send people to `+set r_renderApi
  vulkan`. Done when it has renderer and GPU (with the restart flow),
  refresh and frame cap (consistent with GAME-01), window mode and render
  scale, an advanced group for post-processing and shadows, and the opt-in
  features: HDR output, stereo 3D, video capture and the experimental
  previews (SSR, SSGI, froxel volumetrics, dynamic resolution, GPU
  skinning).
- **MENU-05** An audio mix that fits Doom 3. *P2, Reach; upstream AUD-01,
  AUD-04, AUD-06.* Music volume keys on Quake 4's paths
  (`SND_IsMusicSamplePath`: `sound/musical/` and `sound/music/`); Doom 3's
  music is mostly under `sound/ed/music/` and `sound/xian/music/`, so it
  reaches three references. Dialogue volume keys on `sound/vo`, and whether
  that covers all of Doom 3's speech is unchecked. Reverb (31 base and 20
  RoE `efxs/*.efx` files) has never been listened to. Done when music and
  speech follow Doom 3's paths, both have rows, and reverb is heard on a few
  maps against dhewm3.
- **MENU-06** Retained HUD documents. *P2, Reach.* Open item 5: the HUD is the
  stock one, so retained HUD settings (`ui_hudScale`, `ui_reducedFlashing`)
  do nothing.
- **MENU-07** A demo library and playback controls. *P2, Reach.* `demoMenu`
  opens a document only when a mod ships one; the console commands work.
- **MENU-08** The remaining stock pages. *P2, Reach.* Open item 5 lists which
  pages have no retained document.
- **MENU-09** Drop Quake 4's controller context actions. *P1.* Open item 14: in
  a match RB runs `buymenu`, and D-pad up can become voice chat (PAD-06).

## Rendering and performance

- **GFX-01** Choose the default renderer. *P1, decision.* `r_renderApi best`
  means OpenGL on desktop, where upstream means Vulkan, for a reason (Prey's
  ARB interaction stages) that does not apply to Doom 3. Decide on GFX-02's
  evidence.
- **GFX-02** Qualify Vulkan on Doom 3 content. *P2 (P1 if Vulkan becomes the
  default); upstream VK-01, VK-04.* No validation-layer run on Doom 3 is
  recorded; `colorProcess.vfp` (7 retail materials) goes only through the
  generic ARB translation; `hell1` draws brighter on OpenGL (open item 10);
  the OpenGL path has no GPU context-reset recovery (upstream REL-03). Done
  when every map is swept on both renderers with validation layers clean
  and the contact sheets match.
- **GFX-03** Measure Doom 3. *P0, Game and Process; upstream FPS-01, FPS-09.*
  `tools/tests/performance_suite.py` drives its scenarios with
  `g_autoExecAfterMapLoad` and `benchmarkViewSweep`, which exist only in
  upstream's game, and its baselines name Quake 4 maps. Done when GPL
  equivalents exist in both trees, Doom 3 scenarios and GL and Vulkan
  budgets are declared on one reference machine, and the presets (Enhanced
  maps point lights for Doom 3 and was never re-timed), the Steam Deck and
  the integrated-GPU ceilings are timed on Doom 3.
- **GFX-04** Draw while a Vulkan window is minimized. *P2.* Open item 11.
- **GFX-05** Shadow-map follow-ups. *P2.* Open item 10.
- **GFX-06** Stop the light-grid bake's false warning. *P3.* Open item 9.

## Platforms and release

- **PLAT-01** Linux x64 and the Steam Deck. *P1, Process; upstream PLAT-01.*
  Only Windows x64 has been built. The Deck launcher and profile ship, but
  the profile sets six `pm_*` CVars from Quake 4's game and `ui_hudScale`,
  which reaches only a retained HUD; the Deck's Performance ceiling comes
  from Quake 4 measurements. Done when openD3 builds, stages and finds Doom
  3 in a Linux Steam library, runs `mars_city1` and `d3dm1` on both
  renderers, and the Deck profile names only settings openD3 has.
- **PLAT-02** macOS arm64 and Linux ARM64. *P2.*
- **PLAT-03** Adapt or remove the Android host. *P2; upstream AND-01, AND-03.*
  It still checks Quake 4's pak CRCs (`RetailData.java`), loads `quake4`
  from a `q4base` folder, uses Quake 4's icon and packs no `game-d3xp`
  module. The Quake 4 checks go by the project's rule; a qualified APK
  that reaches `mars_city1` is P3. `android_build.py` and
  `renderer_gles_symbol_closure.py` are pending on the defects in open
  item 15.
- **PLAT-04** Prepare the first release. *P1 before 0.1, Process; upstream
  REL-01 to REL-04, PKG-06.* The packager and installer have not been run
  for openD3, upstream's release-qualification tooling was not kept, the
  updater's signing key is empty and `content_packs.json` cites a document
  that does not exist. Done when a frozen package passes a Doom 3 matrix
  (the campaign, the multiplayer maps, saves, demos, a clean install) and
  the supported platforms are stated.
- **PLAT-05** Choose the master server. *P1, decision.* Open item 12.
- **PLAT-06** Run the map compilers on Doom 3 maps. *P2; upstream CORE-05,
  TOOL-01 to TOOL-04.* Done when one single-player map and `d3dm1` are
  rebuilt with dmap and runAAS (AAS 1.07), compared with retail, and AI
  navigates the result; `runAASTactical` is Quake 4's and is gated or
  dropped.

## Tooling and documentation

- **QA-01** CI. *P0, Process.* Open item 7: openQ4's workflows were removed.
  The entry point is ready ([Testing openD3](testing.md)):
  `opend3_validate.py checks` runs on a configured tree with Python,
  `clang++`, a JDK and the Vulkan SDK's `glslangValidator`, and can be split
  across jobs with `--python-shard`; `push` adds the native suite; `runtime`
  needs a Doom 3 install, so it belongs on a machine that has one. Done when
  every push runs `checks` and the native suite, and the pending tests join
  as their items close.
- **QA-03** Clear the start-up warnings. *P1.* Open item 4.
- **QA-04** Remove the remaining Quake 4 and Prey handling. *P2.* Open item 3
  and the smaller items in 13: Prey image aliases, Quake 4 HUD routes,
  language-pack listing, image and font fallbacks, `ArenaCampaign.cpp`'s
  module names, `g_roadhouseCompleted` and `ui_hitscanTint`, the Prey
  subtitle table behind `listSubtitles`, Prey wording in the macOS
  launcher, and the stock splash on the fallback screen. Also open item
  15's Game Browser game types and Prey's material registers
  (`server_browser_contract.py` and `material_constant_registers_contract.py`
  are pending on them).
- **QA-05** Player guides. *P2.* Open item 8: display, input, gameplay and
  rendering guides once their features are checked with Doom 3.
