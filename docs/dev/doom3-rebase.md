# openD3 on the openQ4 engine: rebase record

This is the working record of openD3's move onto the current openQ4 engine. It
states what was done, what has been verified and how, and what is still open.
Update it when any of that changes; it is the place a future upstream sync
starts from.

## Where openD3 came from

- openD3 forked from openQ4 `abb9a688` (2026-02-18) and carried six commits of
  Doom 3 adaptation on that snapshot. The fork tree was byte-identical to that
  openQ4 commit apart from 42 stripped Quake 4 asset files.
- The game library lived in a companion repository, `openD3-GameLibs`, and was
  synchronised into `src/game` by script.
- openQ4 then gained about 2,350 commits: the renderer module split with the
  modern OpenGL and native Vulkan backends, shadow mapping, the SDL3 platform
  layer, the hardened savegame framework, the content pack pipeline and
  in-tree game sources.

The pre-rebase tree, including the uncommitted work that was on `main` at the
time, is preserved on the branch `pre-oq4-rebase` and is the first parent of
the rebase merge.

## How the rebase was done

The branch history, oldest first:

1. **Merge openQ4** through `55bbe166a`, taking the upstream tree unchanged.
   openQ4's history is now part of openD3's, so later syncs are ordinary
   merges of `openq4-upstream/main`. The latest sync merged upstream through
   `85c34e0c5` (2026-11-29): HDR10 and scRGB display output on Vulkan (a
   preview, `r_hdrOutput`), volumetric light in fog volumes, depth of field
   (`r_depthOfField`), stereoscopic 3D without a headset (`r_stereo3D`),
   shadow-map work (sunlight that softens with the caster's distance,
   cascades that keep their scale while the view turns, the static world
   cast from a light's prelight volume, layered Vulkan point-shadow cubes,
   shadow caches kept per render world, fixes from a GL and Vulkan audit),
   static vertex, index and shadow-volume streams kept resident on Vulkan,
   the Vulkan render thread overlapping again, mirrors clipped at their
   plane as Doom 3 does, BC7 normal maps that keep X in alpha, PK4 members
   inflated with zlib-ng, reused PK4 read handles and level-load caches
   written off the load thread, the original game's sample-repeat
   upsampling (`s_retailUpsampling`), a 23rd-order sinc resampler and
   headphone HRTF off unless chosen, video capture (`recordVideo`),
   controller aim assist, gyro and an on-screen keyboard, an HTTPS
   server-list fallback (`net_serverListUrl`), engine-side bans, mutes and
   an admin log (the engine side only: aim assist has no game to pick its
   targets, the keyboard has no Doom 3 document and the ban list nothing to
   feed it; see the [roadmap](roadmap.md)), retained GUIs in saves that survive an edited document,
   a Low preset without shadows, integrated GPUs detected as Low, a
   `fatal.log` on Windows, and VR session work. The one before it, through
   `d3056567a` (2026-11-21), brought HBAO and GTAO beside SSAO (`r_ssaoMethod`) with
   SSAO filtered so it no longer dithers, shadowed volumetric haze, parallax
   occlusion mapping for PBR height maps, one loading-frame pacer for the
   start-up and level loading screens (`LoadingFramePacer`,
   `common->LoadingCheckpoint`), a map change from the start-up screen
   handed straight to the loading screen, the level's first view drawn
   unseen before the hand-over, the start autosave written on the storage
   worker, texture reloads limited to the images a setting reaches, spread
   across frames and decoded on worker threads, and cheaper retained UI
   events. The one before it, through
   `b1f6ed617` (2026-11-21), brought one GLSL program per shader source with
   unchanged uniforms skipped, sixteen `shaderTexture`s per GLSL stage, and
   the retained runtime's frame savings (no layout pass at rest beside
   settings controls, lists, fields and scrollbars; sliding vectors
   compiled at cached phases; a vector's alike paths drawn as one
   geometry). The one before that, through
   `966d8ae6f` (2026-11-20), brought cascaded outdoor shadow maps on Quality and
   Ultra, a per-receiver normal offset for distant lights' shadows, layered
   OpenGL point-shadow cubes, BC6H (HDR) textures and more texture-pack
   formats, a pak found in two search roots mounted once, particle, decal
   and reverb savings (FPS-08), and upstream's own fix for
   surface GUI winding. The one before it, through `65305957d` (2026-11-18),
   brought PNG textures and screenshots, BC7 decoding and texture-pack bump
   rebuilds, render demos in checked blocks with keyframes, network protocol
   2.42 and its netcode fixes, the in-game updater, PCSS-lite soft shadows on
   the modern OpenGL path, self-shadowing characters under shadow maps,
   light-interaction and collision bookkeeping cuts, VR body and controller
   work, and retained interface warming. Before those, the syncs through
   `f3b2f9583` (2026-11-14) and `7c74cd712` (2026-11-11) brought the
   shadow-mapping fixes (FPS-03, REN-01).
2. **Remove the Quake 4 game library and content.** `src/game` and
   `src/mpgame` (Quake 4 SDK), the SDK licence and the Quake 4 runtime content
   leave the tree. The engine-side content moves to `content/baseod3`.
3. **Import the Doom 3 game library with its history.** `src/game` (base game)
   and `src/d3xp` (Resurrection of Evil) come from `openD3-GameLibs` `c450f9c`
   at their existing paths; that repository's history is a parent of the
   import commit. See [game-source-provenance.md](game-source-provenance.md).
4. **Transplant openPREY's engine layer.** openPREY already carried, on openQ4
   `b4d3fd700`, the engine work a Doom 3-lineage game needs: the unified
   in-tree game module build, Doom 3 particle and FX declarations,
   `idRenderModelPrt`, the Doom 3 `.proc` header, AAS 1.07, the collision
   world fallbacks, `idBitMsg` helpers, `idSoundEmitter` reference sounds, ARB
   interaction stages and the game API bridging in the session and async
   layers. That delta was applied by three-way merge, unedited, as its own
   commit.
5. **Convert that layer from Prey to Doom 3** and get the tree building,
   running and staging. The sections below describe the result.

## Engine/game contract

- **One define marks the difference from upstream.** `OPEND3` is set for every
  target. It guards the engine sites where Doom 3's game API or file formats
  differ from openQ4's Quake 4 ones: the AAS file version (1.07), the map
  geometry CRC (Doom 3 does not hash `model` key/values), the Quake 4 game
  services BSE and the async layer would otherwise call, Quake 4-only
  precaches, the Quake 4 language-archive check, Doom 3's own render
  demo layout (`OPEND3_RENDERDEMO_DOOM3_LAST_VERSION`, versions 1 and 2),
  the collision models a map change leaves behind (Doom 3's game frees
  none, so `LoadMap` releases the previous map's) and sample names with a
  dotted base (`rocket_launcher_reload.st.wav` loading the retail
  `rocket_launcher_reload.st.ogg`).
- **The game API is Doom 3's**, `GAME_API_VERSION` 8, defined in
  `src/game/Game.h`. The engine includes that header. Call sites pass Doom 3's
  arguments (`ServerClientConnect` with the guid, `ClientPrediction` with
  `lastPredictFrame`). `src/framework/Doom3GameCompat.h` answers the Quake 4
  game services upstream's retained screens and ban list ask for.
- **Gate D9.** Bots, multi-view and network demos, voice chat, the rcon admin
  page and the repeater need game API calls Doom 3 does not have. Their entry
  points are compiled but inert and carry `OPEND3-GATED(D9)` markers (upstream's
  repeater is itself only stubs). Re-enabling one is game API design work.
- **Collision handles.** Doom 3 game code uses integer collision handles (0 is
  the world). `idCollisionModelManager` provides them as inline overloads over
  the engine's pointer interface, so the vtable matches upstream.
- **Decl parsing.** The engine parses decls through the three-argument
  `Parse( text, length, noCaching )`. Game-side decl classes must implement
  it; `idDeclModelDef` forwards it to its two-argument parser.
- **Shutdown order.** The engine destroys game-owned decls after
  `idGame::Shutdown` returns. The game releases model-def animation references
  in `Shutdown`, before its animation manager goes away.
- **BSE** stays compiled and linked, as in openPREY, but nothing drives it:
  Doom 3 uses its own particle and FX declarations.

## Game modules

| Module | Source | Defines | State |
| --- | --- | --- | --- |
| `game_<arch>` | `src/game` | | Builds, loads and runs |
| `game-d3xp_<arch>` | `src/d3xp` | `_D3XP`, `CTF` | Builds, loads and initialises; not played |

`src/d3xp` was imported in id's GPL form. The 64-bit and engine-ABI port that
`src/game` already carried was applied to it by three-way merge per file
(base: id's GPL `neo/game`; incoming: the ported `src/game`; target:
`src/d3xp`). `Anim_Import.cpp`, `SaveGame.cpp` and `PlayerView.cpp` were
resolved by hand. A fix that applies to both games goes into both trees.

The engine selects `game-d3xp` when `d3xp` is `fs_game` or `fs_game_base`.
`d3xp` is an official game directory: it needs no `mod.json`, its retail
`game0x.pk4` binary packs are left out of the search path like the base
game's, and the module is loaded from `baseod3/`. The engine's own expansion
switch, `ID_ALLOW_D3XP`, is on.

## Verified

Windows x64, `debugoptimized`, MSVC 19.50, 2026-11-11, against the Steam
release of Doom 3 (1.3.1 packs):

- Configure, compile, link and stage of the client, the dedicated server, the
  OpenGL and Vulkan renderer modules and both game modules.
- `vk_shader_header_pin` passes after the Vulkan SPIR-V headers were
  regenerated from the merged shader sources.
- Startup finds the Steam install without `fs_basepath`, validates
  `pak000`–`pak004` by checksum and leaves `game00`–`game03` out of the search
  path.
- `game/mars_city1` loads in single player (1,969 entities), plays the intro
  cinematic with its in-world GUIs and remote camera views, writes its
  autosave and exits cleanly, on OpenGL. The same map loads and renders on the
  native Vulkan renderer (`r_renderApi vulkan`).
- The stock main menu path starts and plays the intro video.
- Both consoles carry Doom 3's colours, seen over the main menu: the in-game
  console draws cyan text, prompt, version and rule on opaque black, and the
  Win32 system console draws the same cyan on a dark slate taken from the
  menus' dialog plate. The completion popup, text selection and the SDL system
  console on Linux and macOS take the same palette but were not looked at.
- GUI and console text is drawn from the five reconstructed TrueType faces by
  default ([font system](ttf-font-system.md)). At startup the engine loads
  `fonts/english.ttf`, `an.ttf`, `bank.ttf`, `micro.ttf` and `bigchars.ttf`
  from `baseod3/pak0.pk4`, fits each face's 12, 24 and 48 point slots to the
  retail `.dat` metrics and rebuilds the console sheet. Captured at 2560x1440
  on OpenGL: the main menu, and the HUD on `game/alphalabs1` (loaded with
  `devmap`, 2,106 entities). `tools/tests/ttf_font_integrity.py` passes.
- Wide and tall screens ([layout](widescreen-layout.md)): with the layout
  patches in `baseod3/pak0.pk4`, captured on OpenGL at 4:3 (1280x960, unchanged
  from the stock layout), 16:9 (2560x1440), 21:9 (2400x1028) and 4:5
  (1024x1280). The main menu and its Options, New Game, Load Game,
  Multiplayer (Create Server), Credits and Exit screens (driven with
  `opend3_guiAction`) reach both screen edges at 21:9 and stay centred
  vertically at 4:5 with no parked panel in view. The HUD on
  `game/alphalabs1` sits in the screen corners at 16:9 and 21:9. The PDA,
  opened there with `give pda` and `impulse 19`, keeps its 4:3 canvas over the
  softened view, also on Vulkan at 1920x1080. The loading screens
  (`alphalabs1`, `generic`), the death screen, the multiplayer HUD, the
  scoreboard and the game-over screen were shown with `testGUI` at 21:9 and,
  for the loading screen and multiplayer HUD, at 4:5. On 20 November 2026, on
  Vulkan at 1680x720, 1280x720, 960x1280 and 720x1280: the HUD's health,
  armour and ammunition counts on `game/alphalabs1` and the multiplayer HUD's
  on `game/mp/d3dm1` sit in their frames at the two tall shapes (they slid
  out sideways before the shear pivot followed screen alignment), the
  message line ("Game Saved") starts at the left edge, and the in-game
  multiplayer menu's line about Escape, stock and retained, sits in the
  bottom-left corner. On OpenGL at the same four shapes the stock message
  box's dim covers the whole screen. The main menu's grid
  continues across the canvas edge at 16:9 with every fifth line brighter, in
  step on both sides, and above and below it at 4:5. With the profile in
  `.home` (a borderless 2560x1440 window, 150% display scaling) on OpenGL and
  Vulkan, the menu's arrow is drawn at 32 units with its tip within 2 px of the
  real pointer at the centre, the corners and the left expansion; with the
  window unfocused, only the system pointer shows. On OpenGL with the real
  pointer moved over each in turn, MULTIPLAYER, LOAD GAME (straight after
  MULTIPLAYER), NEW GAME, OPTIONS, MODS and EXIT each light up under the arrow
  with their own tooltip, and so do CONTROLS and GAME OPTIONS in the opened
  Options list.
- Shadow maps (`r_useShadowMap 1`, with `r_shadowMapPointLights 1`) on
  OpenGL and Vulkan, after the `7c74cd712` sync. Captured from the starting
  view of `mc_underground`, `alphalabs1`, `delta2a`, `hell1`, `recycling1` and
  `site3` with shadow maps and with stencil shadows. The pictures match, and no
  log reports a shadow-map error. Frozen with `g_stopTime 1` and measured, the
  mapped and stencil pictures of `alphalabs1` differ in about 5,000 of 3.7
  million pixels on both backends (the contact edges of the soft shadows),
  `hell1` in 0 (OpenGL) and 182 (Vulkan), and no mapped pixel is brighter than
  the unshadowed picture. Before the specular fix below, OpenGL differed in
  311,739 pixels there.
- Shadow maps again after the `f3b2f9583` sync, on the same six starting views
  on OpenGL and Vulkan, against the build before the sync (`6a720672f`). Each
  launch freezes one frame (`+g_stopTime 1`, view weapon hidden, mouse off)
  and captures it mapped, stencilled, unshadowed and mapped again. On
  `mc_underground`, `alphalabs1` and `recycling1` the merged build's mapped
  and stencil pictures differ in the same pixels as before the sync, by more
  than 8 levels in 28,843, 6,867 and 29,947 of 3.7 million (Vulkan; OpenGL
  within 120 of those), along the soft shadows' contact edges; on Vulkan its
  mapped `mc_underground` and `recycling1` frames are identical to the old
  build's. `hell1`'s mapped, stencil and unshadowed frames are identical on
  both backends. `delta2a` and `site3` keep animated lights while frozen, so
  their frames differ between two mapped captures as much as between mapped
  and stencil, before the sync and after. The old build marked `hell1`'s
  lights with nothing to cast for the stencil fallback 30 times (OpenGL) and
  6 times (Vulkan) in one launch; the merged build marks none, in any capture.
  With time running, `mc_underground` and `alphalabs4`, whose lights swing on
  binds, render mapped on both backends with no shadow-map error or fallback.
- No stencil shadows under shadow maps (2026-11-22). A temporary hook logged
  every stencil volume draw while `r_useShadowMap` was 1 (OpenGL
  `RB_StencilShadowPass`, Vulkan `VK_StencilShadowPass`). Each of 27
  campaign maps, `mars_city1` to `cpuboss`, ran on both backends: about
  900 frames from the start, with god mode, `give all`, the flashlight raised,
  a zombie and an imp spawned beside the player and noclip on. With point
  lights mapped and subview policy 0 the hook logged nothing on either
  backend. With `r_shadowMapPointLights 0` (Enhanced's old value) it logged
  92 draws on `alphalabs1`'s start on each. `delta2a`'s bathroom mirror with
  the flashlight drew no stencil under subview policy 0 or 1. Applying
  Enhanced to a profile holding `r_shadowMapPointLights 0` sets it to 1, and
  the preset self-test passes.
- The same hook, with two more that logged a light drawn unshadowed for a
  missing map (OpenGL `RB_ShadowMapRunPass`, Vulkan's receiver pass) and a
  remote camera view, on a tour of each of the 27 maps on both backends: 16
  places spread over the map, chosen from where players, monsters, items and
  path corners stand, four headings each, with the flashlight raised. It
  found three causes, now fixed: Vulkan's scratch cube pool was full (85 cubes;
  one view inside `alphalabs3` needed 92), two empty surfaces of `hell1`'s
  `guardianroom.lwo` sent seven lights to stencil on both backends, and
  Vulkan drew stencil for the optional ownership of a light whose other
  ownership had to be mapped (a spot in `hellhole`). After the fixes no view
  inside a map drew a stencil volume or an unshadowed light on either
  backend. Some places lie outside the playable space, where Doom 3 shows
  every area (300 to 555 lights in one view): there Vulkan's 256-light table
  overflows and lights go unshadowed for a frame, then stencil. Players
  never stand there. The `alphalabs2` security console, driven through its
  own `setkeyval` commands, showed three cameras' live views on both
  backends with no stencil or unshadowed light; the mirrors of `delta2a` and
  `delta3` likewise. On each of `d3dm1` to `d3dm5` a listen server and a
  second client (OpenGL and Vulkan in both roles across the five) ran with
  the server's player moved in front of the client, so the client drew
  another player under shadow maps: neither logged a stencil volume or an
  unshadowed light. Not covered: Resurrection of Evil
  (this machine has no `d3xp/pak000.pk4`), combat beyond spawned monsters
  standing by, the cinematics.
- After the `65305957d` sync (2026-11-18), on the staged build: configure,
  compile and stage of every target; `vk_shader_header_pin` passes.
  `game/mars_city1` loads on OpenGL (1,969 entities), runs its intro, saves
  and loads back into the cinematic. Its log carries the same set of warnings
  as the build before the sync run with the same commands, and no error.
  `game/alphalabs1` loads and draws with its HUD on Vulkan (2,106 entities).
  A listen server on `game/mp/d3dm1` (`spawnServer`, Deathmatch) spawns 887
  entities and shows the warmup HUD. The retained title (`ui_retained 1`)
  draws as before. Not run: a remote client against a server (network
  protocol 2.42), the updater, texture packs, PNG textures, the expansion, and
  upstream's native tests (`build_native_tests`).
- In-world GUIs after that sync. Upstream's mirrored-model winding
  (`1a09a52a2`) turned the front face for any space with a reflecting model
  matrix, and a surface GUI's matrix through its texture axes is one, so the
  merged build drew `mars_city1`'s Traffic Monitoring Station and console
  screens black on OpenGL. A surface GUI's space now winds by its host's
  reflection alone (`R_SpaceWindsReflected` in `tr_local.h`, used by
  `RB_SetSurfaceWinding` and the Vulkan `VK_Exec_SurfaceMirrored`). Captured
  on OpenGL and Vulkan: the station screen during the intro and the control
  room's consoles after a save and load draw as before the sync, the text
  reads the right way round, and the OpenGL log has the same warnings as the
  build before the sync.
- After the `966d8ae6f` sync (2026-11-20), on the staged build: configure,
  compile and stage of every target, and `vk_shader_header_pin` passes on the
  regenerated headers. `game/mars_city1` loads on OpenGL and Vulkan (1,969
  entities), saves and loads, and draws the Traffic Monitoring Station and
  the control room's consoles. Its OpenGL log has the same warnings as the
  pre-sync build run the same way, and no log has an error. `game/alphalabs1`
  draws with its HUD on Vulkan, and with `r_useShadowMap 1` and
  `r_shadowMapPointLights 1` on OpenGL and Vulkan with no shadow warning. A
  `game/mp/d3dm1` listen server spawns 887 entities and shows the warmup HUD,
  and the retained title draws as before. Not run: the new outdoor cascades
  (no outdoor map was captured), BC6H textures, texture packs and a remote
  client.
- After the `b1f6ed617` sync (2026-11-21), on the staged build: compile and
  stage of every target. At 1280x720 `game/alphalabs1` draws with its HUD
  on OpenGL, and a `game/mp/d3dm1` listen server draws the world and HUD on
  OpenGL and Vulkan and the death screen on OpenGL. The retained title and
  its pages draw as before (`docs/dev/ui/retained-menus.md`, second
  refinement round), and the start-up screen draws in about 120 draws a
  frame where it took about 240. Logs have no error. Not run: shadow maps,
  `mars_city1`, saves, and Resurrection of Evil.
- After the `d3056567a` sync (2026-11-21), on the staged build at 1280x720:
  compile and stage of every target, and `vk_shader_header_pin` passes on
  the regenerated headers. `game/mars_city1` loads on OpenGL (1,969
  entities), draws the Traffic Monitoring Station, saves and loads.
  `game/alphalabs1`, started with `map`, draws with its HUD on OpenGL and
  Vulkan and writes its start autosave through the storage worker; with
  `r_ssao 1`, `r_ssaoMethod` 0, 1 and 2 (SSAO, HBAO, GTAO) each change the
  picture on both renderers. With `ui_retained 1`, `+map game/alphalabs1`
  at launch goes from the start-up screen to the loading screen and into the
  level on Vulkan, and at the title `opend3_system open` is accepted
  (`result=1`) and the SYSTEM page draws. A `game/mp/d3dm1` listen server
  draws the world and HUD on Vulkan (887 entities), and the dedicated server
  spawns the same map with `si_map` and `spawnServer`. Logs have no error;
  the warnings are the known retail ones. Not run: shadow maps, volumetric
  haze and parallax occlusion (no stock Doom 3 content uses them), texture
  reloads from the settings, and Resurrection of Evil.
- After the `85c34e0c5` sync (2026-11-29), on the staged build at
  1280x720: configure, compile and stage of every target, and
  `vk_shader_header_pin` passes on the regenerated headers. On OpenGL,
  `game/mars_city1` loads (1,969 entities), draws the Traffic Monitoring
  Station, saves and loads back, and `game/alphalabs1` draws with its HUD
  (2,106 entities), with and without `r_depthOfField`. Run with the same
  command line, the pre-sync build logs the same 27 distinct warnings (the
  merged build's generated-image keys carry upstream's BC7 normal-map
  suffix). On Vulkan, `game/alphalabs1` and a `game/mp/d3dm1` listen server
  (887 entities) load and are captured. Started minimized, a Vulkan level
  loads its 1,975 images after the swapchain fix (before it, none). The
  dedicated server spawns `game/mp/d3dm1` with `si_map` and `spawnServer`
  with the same seven warnings as the pre-sync build. Logs have no error.
  The first launch builds the modern GL shader library at start-up, which
  took 23 s on a cold driver cache; level loads were faster than the
  pre-sync build's (`mars_city1` 4.2 s against 6.2 s). Not run: HDR output,
  volumetric fog, stereo 3D, video capture, controllers, VR, the server
  list and moderation, upstream's native tests (`build_native_tests`), a
  remote client, and Resurrection of Evil.
- The game library's loading checkpoints and indexed script immediates
  (2026-11-21), on OpenGL at the staged build's default window, `ui_retained
  1`, `+map game/alphalabs1` at launch, seven runs before the change and
  seven after (`com_loadingFrameTrace` 1 or 2). With `g_disasm 1` the
  disassembly of the compiled scripts is byte for byte the same as before.
  `doom_main.script` compiles in 345-570 ms instead of 537-701 ms with the
  start-up screen drawing (216 ms with `ui_retained 0`). Before, the stall
  sampler found start-up gaps of 46-77 ms with the script compiler or its
  includes on the stack (`idCompiler::GetImmediate`, `idProgram::GetDefList`,
  `idParser::Directive_include`); after, those gaps are 44-50 ms, the
  start-up pacer's own cadence (intervals p50 about 43 ms). `INITIALIZATION_PRESENTATION maxGapMsec`
  stays 130-290 ms in most runs either way, because it is set by the
  start-up screen's first vector tessellation and first present (127-409 ms,
  retained interface and driver), not by the game; in the runs where that
  falls before the window it was 57 ms before and 50-51 ms after. The
  start-up took 2,061 ms on average instead of 2,189 ms. The level load's
  gaps did not change (max 96-208 ms after, 83-128 ms before, the same
  spread): on `alphalabs1` no gap over 25 ms has script or animation code on
  the stack before or after, and the longest are the game's first hidden
  frames (`idPhysics_AF::Evaluate`) and the driver at the hand-off. The logs
  have the same 75 warning lines before and after and no error.
  Resurrection of Evil's module carries the same change and was built, not run.
- Stock specular follows Doom 3 on every path. `r_correctspecular` and
  `r_normalizebumpmap` default to 0 (they came from Prey at 1), and the OpenGL
  ARB path passes the specular constant unscaled, as id's `draw_arb2.cpp`
  does, because Doom 3's `interaction.vfp` doubles the specular map itself.
  This was measured against the shadow-map and Vulkan pictures above, not
  against retail Doom 3.
- The player's own shadow, in first person. With a light spawned behind the
  player, the body, head and held weapon cast their shadow on the surface in
  front: in single player on `mc_underground` (`g_showPlayerShadow` now
  defaults to 1; 0 removes the shadow) and in a `d3dm1` deathmatch listen
  server, each on OpenGL and Vulkan, with stencil shadows and with shadow
  maps. The shadow-map report confirms that the test light was shadow-mapped
  in each case, with the player's models among its casters.
- The dedicated server spawns `game/mp/d3dm1` (887 entities).
- The test set ([Testing openD3](testing.md), roadmap QA-02, 2026-11-29).
  Each of the 789 Python scripts inherited from openQ4 was run against
  openD3: 379 tested Quake 4 or Prey content, upstream's game library or
  removed features and were retired, and of the 410 kept, 163 were adapted;
  13 wait for other roadmap items. `tools/validation/opend3_validate.py
  checks` runs the 381 source and contract checks, which pass on a configured
  and built tree. The native suite (`-Dbuild_native_tests=true`) configures
  again, and its 209 tests pass in a `debugoptimized` build run through
  `meson_setup.ps1`. The `runtime` profile passes on the staged build against
  the Steam install: the dedicated server loads `game/mp/d3dm1` headless and
  quits cleanly, the two asset checks read Doom 3's 593 speech shaders, and
  one hidden-window client on `game/alphalabs1` passes every scenario of
  `controller_runtime.py`: openD3's four button layouts and both resets,
  controller hand-over, twin devices, the battery notices, the stick turn
  rates (157.7 and 159.1 degrees a second at full stick in two runs, against
  157.5; the Dynamic preset 356.3 and 361.9, against 357.5), the gyro
  (quarter turns within 1.5 degrees) and the pause when the pad in use is
  lost. The turn-rate and gyro figures
  are measured against real time, so they need a machine with no other
  client running.
- The VS Code tasks and launches. The default build task compiles `builddir`
  and fast-stages `.install`. Run with their own arguments and an isolated
  `fs_savepath`, these launches load their map and exit cleanly on the given
  renderer: `mars_city1` load-and-quit (OpenGL), `comm1` (Vulkan) and the
  `d3dm1` deathmatch listen server (OpenGL). `tools/tests/vscode_fast_build.py`
  passes.
- The "Bake Light Grids (All MP)" task (`bakeLightGrids all-mp`) bakes Doom
  3's five `game/mp/` maps as deathmatch maps in one batch on OpenGL, writes a
  `.lightgridpack` for each and exits cleanly. A later `d3dm3` listen server
  loads its pack from the save path and draws with it. The bake still warns,
  for every map, that another copy of the pack comes first; none exists, and
  the warning is the bake's own read-back check failing (see "Open items").
- `+set fs_game d3xp` mounts the expansion directory, loads `game-d3xp_x64`
  and initialises the game. On the test machine, which has only the
  expansion's patch pack, startup then stops with a parse error in the
  expansion's `guis/mainmenu.gui`.
- With `+set ui_retained 1` the retained title, single-player pause and
  message box present in place of the stock ones, in the vector design of the
  [visual design specification](ui-visual-design.md): the title at 4:3, 16:9,
  21:9 and in a tall window; the difficulty list, from which MARINE loads
  `game/mars_city1`; the exit and quit-game dialogs; the pause over that game
  and its return; the hand-off to the stock options list and credits and
  back; the Load Game and Save Game pages, from which a game in
  `game/alphalabs1` was saved, saved over and deleted; and the options list
  with its CONTROLS, GAME OPTIONS and SYSTEM pages, on which a key was bound,
  two game settings changed and vertical sync was applied through the
  settings service, and the DEFAULTS dialog, whose YES put a changed game
  setting and an unbound key back to their defaults; the mods panel and the
  credits page; and the multiplayer
  list and Game Browser, from which a client joined a dedicated server of the
  same build on the same machine as far as the map load and the player's
  spawn; and the Create Server page, from which a LAN deathmatch server was
  started on `game/mp/d3dm3` with the name, limits and warmup set on the
  page; and the Multiplayer Settings panel, on which the data rate, Always
  Run, the player's name and skin were changed and read back from the
  written config; and the death screen, from which a killed player
  restarted the map, opened the Load Game page and returned to the title;
  and the level loading screen over the stock pictures of `alphalabs1`,
  `admin` and `d3dm1`, at 4:3, 16:9 and 21:9; and the in-game multiplayer
  menu on a local server, from which a player set ready, spectated,
  changed team, said a line of team chat, changed name and skin, bound a
  key, called a frag limit vote that passed, and disconnected, and whose
  System tab opened the SYSTEM page over the game, where vertical sync was
  applied; and the hell level's and the first level's loading screens on
  `hell1` and `mars_city1`; and, in stills taken mid-motion, the menus'
  choreography: the nav band standing aside and dimming, sub-lists and
  pages closing, the top bar's slide, the hint's wipe, the bindings' row
  flash and the grid lighting under the pointer; and the same screens in a
  720x1280 window, where the retained furniture goes to the top and bottom
  edges; and the start-up screen, shown through `testGUI` at seven shapes
  from 32:9 to 9:16 and traced through a real start-up, and the same
  screen standing in for the fallback loading screen on
  `testmaps/test_box`, with the planet's fires drawn on the turning globe;
  and (29 November) the session's stand-in frame between start-up and that
  level's loading screen, which had drawn the stock launch picture and now
  draws the start-up screen on, seen in window grabs of a `+devmap` start.
  [Retained Doom 3 menus](ui/retained-menus.md) lists each check and
  what was not seen. From the merge of 18 November until 20 November the
  settings service refused the retained SYSTEM page (upstream's catalog
  gained `r_shadowMapCharacterSelfShadow`) and the stock page stood in;
  the generator now checks the page against the engine's schema.
- Level pictures (2026-11-20, `ui_retained 1`). `FindMapScreenshot` looked
  for Quake 4's `gfx/guis/loadscreens/<map>.tga`, found nothing in Doom 3's
  packs and fell back to the generic picture, so the stock and retained
  Create Server and the Game Browser showed the start-up planet for every
  map. Under `OPEND3` it looks for Doom 3's `guis/assets/splash/<map>.tga`,
  as Doom 3 does; Create Server on `game/mp/d3dm1` now shows Tomiko
  Reactor's own picture. The Game Browser, a saved game without its own
  shot and the stock pages were not looked at.
- openD3 levelshots (2026-11-20, OpenGL, `ui_retained 0`). Twenty-five level
  pictures are recaptured at the recovered retail camera with shadow maps and
  their wide and tall tiles, in the client-only `baseod3/pak2.pk4`
  ([levelshot capture](levelshot-capture.md)). With it staged,
  `FindMapScreenshot` returns `guis/assets/levelshots/<map>`, and the level
  loading screens of `game/alphalabs2`, `game/delta3` and `game/cpu`, held at
  press-to-continue, show the new picture at 1024x768 and the picture composed
  from the tiles at 1680x720 and 720x1280, with the bars, title and
  description in place. The other loading screens, the menus' level pictures
  and Vulkan were not looked at. Glass in off-axis views (levelshot tiles)
  refracts correctly after the heat-haze vertex-program rewrite in
  `draw_arb2.cpp`; ordinary views were not compared before and after.
- Saving and loading in the same build (2026-11-14, OpenGL, console
  `saveGame` and `loadGame`, an isolated `fs_savepath`). On `game/alphalabs1`
  (`devmap`), with `god`, `noclip` and `give all` set, the player moved with
  `setviewpos` and a `monster_zombie_fat` spawned: after moving away and
  loading, `getviewpos` reports the saved position and yaw, and captures taken
  before the save and five seconds after the load show the same view, the
  zombie still advancing and the same armour, health and ammunition on the
  HUD. The game ran ten more seconds and quit cleanly, and the load logs only
  the warnings an ordinary load of the map does. The same save loads from the
  main menu of a fresh process. A save made 500 frames into the opening
  cinematic of `game/mars_city1` loads back into the cinematic. Before these
  fixes no save loaded; see "Savegames are not stamped" under "Open items".
- Saves that cannot be loaded. A save with one byte changed, one cut to half
  its length and a missing one are each refused before the running map is
  touched, and play continues. Two saves damaged inside the game's payload and
  given a matching integrity trailer by hand, one naming an unknown class and
  one with 64 bytes overwritten halfway, each end with "could not restore
  saved state" and the LOAD FAILED message at the main menu, and a good save
  then loads in the same process.
- Performance presets and the startup system check, 2026-11-21, OpenGL,
  windowed 1280x720 and 720x1280, a profile saved against an older preset
  system (`com_performancePresetCheck` stale, `com_performancePreset low`).
  A plain start opens the check before the main menu: the stock
  `guis/presetcheck.gui` with `ui_retained 0`, `guis/menu/presetcheck.rui`
  over the stock screen's stars and Mars with `ui_retained 1`. Both show the
  detected GPU, memory, threads and display, the ladder with Low outlined and
  Enhanced lit, Enhanced's scale and frame cap, and OPTIONS > SYSTEM in the
  footer. KEEP CURRENT records the version and keeps Low; APPLY RECOMMENDED
  applies Enhanced (15 settings), restarts the renderer and sound and opens
  the main menu; Back records nothing, and the next start asks again. The
  stock System page's High Quality button applies Balanced and lights High,
  and its hardware scan applies the recommendation. The retained SYSTEM page
  steps Video Quality Low, Medium, High (Low, Performance, Balanced), and
  APPLY CHANGES with KEEP saves Balanced.
- Volume follows Doom 3 (2026-11-22). A fresh profile starts at full volume
  (`s_volume_dB 0`, `s_volume 1`, as retail's `DoomConfig.cfg`), with
  `s_quadraticFalloff 1` and the music scale at unity, since Doom 3 has no
  music volume. A profile still on the old -6 dB master and music pairs moves
  to 0 dB once (audio migration step 3). Quake 4's speaker attenuation, which
  cut every spatialized sound but the weapon and item channels by 3.7 dB, is
  gone with `s_speakerFraction` and `s_radioChatterFraction`. Shader volumes
  are no longer clamped at +10 dB (56 retail shaders ask for more), and
  `leadinVolume` is read in dB, as Doom 3 reads it. On `game/mars_city1`
  with `s_soundDistances` during the intro, all 106 live channels carry
  exactly the shader volume times the quadratic falloff. The game converts
  its dB values to the engine's linear scale in three places: an entity's
  `s_volume` (where 0 still means the shader's volume), `SetSoundVolume`
  (bouncing moveables, ragdolls and projectiles, which Doom 3 played at
  0 to +1 dB in place of the shader's volume) and the heartbeat. Those three
  were checked by reading the code, not in play. Doom 3's software mixer
  panning (`s_globalFraction`, `s_dotbias2`, `s_minVolume2`) is not
  replicated, since OpenAL pans, and neither is RoE's slow-motion distance
  scaling (`s_slowAttenuate`).
- Sixteen-player multiplayer, 2026-11-23, Vulkan, windowed. `si_maxPlayers`
  takes 1 to 16 in both games (`MP_MAX_PLAYERS`, 8 by default; Doom 3 took
  1 to 4 and Resurrection of Evil 1 to 8). A dedicated server on
  `game/mp/d3dm1` (deathmatch, 16 seats, LAN, loopback) took 15 clients run
  on the same machine: they joined, spawned and suicided on cue, and three
  timed out while the others were starting (two rejoined), which was not
  looked into further. One client's HUD rank list then showed the leader
  (1 frag), two players level on 0 and its own box framed, numbered
  1, 2, 2, 2, as the server log's frags say. Four telefrags in that match
  came from joining players sent to spawn points idle players stood on;
  `SpawnSpotChoices` (both games) now keeps the choice to free points, which
  was checked by reading the code, not rerun in play. The client that
  spectated saw "Spectating" without the scoreboard, so the scoreboard has
  not been seen with game data: openD3's `guis/scoreboard.gui`
  (`tools/ui/build_doom3_scoreboard.py`) was checked with `testGUI` and
  made-up state at 16:9 with 4, 8, 12 and 16 seats, Team DM at 16, and its
  opening, against the retail board at 4 seats, which it matches but for the
  player count in the title row; the HUD's rank list likewise, crowded
  (1, 2, 2, 9 with the last box framed) and with four players (Doom 3's,
  unnumbered). Create Server's Max Players: the retained page took 12, saved
  to the config, and refused 30; the stock page showed 12 and the log
  confirmed `mainmenu.layout`'s patch reached its field. Not shown: the
  listen-server warning (`#str_100625`, now in all twelve string tables),
  Team DM, Tourney and Last Man with many players, and anything in
  Resurrection of Evil.
- Fixes from the comparison with upstream (2026-11-29, staged build, OpenGL,
  windowed, one profile per run under `.tmp/`):
  - `+set fs_game_base nosuchbase` logs "Ignoring fs_game_base 'nosuchbase':
    missing mod.json", and the profile writes to `baseod3`. `fs_game_base` is
    held to `fs_game`'s check again; the check was lost when The Awakening's
    `7926e2a42`, which had moved it, was reversed.
  - `campaignSelect doom3` selects the campaign without reloading the engine
    (`CAMPAIGN_SELECTED id=doom3 gameDir=baseod3 module=game`). It compared
    the active module with upstream's `game_sp`, which openD3 never loads, so
    every call reloaded, its own continuation included.
  - Render demos are version 15: an entity record keeps Doom 3's
    `weaponDepthHack`, which the writer had commented out, so a played demo's
    view weapon keeps its squashed depth range. A 400-frame demo recorded on
    `game/alphalabs1` read back as v15, and `timeDemoQuit` rendered all 400
    frames. The weapon itself was not looked at. Version 14 and earlier read
    as before, without the flag.
  - Stepping back in a paused render demo seeks to the previous frame's own
    time, upstream's general half of `e20144d74`, lost when that retail-demo
    commit was reversed. `demoStep -1` logged a seek that reached frame 198;
    the frame it stepped from is not logged.
  - Checked by reading the code only: the server relays other players'
    commands by reading `clientInPVS` as the bytes Doom 3's game writes. Read
    as 32-bit words, players in slots 8 to 15 were never relayed, so other
    clients predicted them from stale commands; no game with more than eight
    players has been run since. `opend3://` links compared 11 characters
    (openPREY's `openprey://`) with the 9 of `opend3://`, so every link was
    refused; no link has been opened since.
- Doom 3 rules that the openPREY transplant had replaced (2026-11-29, same
  build and settings):
  - Choice values are drawn left-aligned again, as Doom 3 and upstream force
    them: retail GUIs set `textalign` on 50 of their 67 choiceDefs from when
    it did nothing. Seen on the stock System Options page at 1280x720:
    "640x480", "No", "Stereo" and "On" start right after their labels.
  - Window text is drawn in `foreColor`, not `hoverColor` under the
    pointer, so the menus' own hover fades show again. Not seen: it needs
    the pointer over a menu.
  - `DECAL_MACRO` is Doom 3's (polygon offset, discrete, decal sort, no
    shadows). Prey's version, which still serves `DECAL_ALPHATEST_MACRO`,
    `SCORCH_MACRO` and `OVERLAY_MACRO`, forced translucent coverage, so 113
    of retail Doom 3's 242 macro decals, the lit ones, skipped the depth fill
    and took light without stencil shadows. Not looked at in a level.
  - Create Server's rate presets are Doom 3's 8000, 9500 and 10500 and
    upstream's 25600 for the highest, in place of openPREY's 12000 to 32000.
    Checked by reading the code.
  - The client carries the start-up splash and console logo again
    (`IDB_BITMAP_LOGO`, `assets/splash/doom3_splash.bmp`, 768,040 bytes,
    found in the staged executable's resources), and Meson stages the
    bitmap on other platforms. The splash was not captured.
  - `timeDemoQuit` of an `.mvd` warns "Can't time 'nothing.mvd':
    multi-view demos are disabled for Doom 3's game API" and quits, where it
    failed silently and left the run waiting.
- Retail render demos, 2026-11-29, staged build, windowed at 1280x720, one
  profile per run under `.tmp/`:
  - `timeDemoQuit demo1` plays the retail `demos/demo1.demo`
    (`game/mc_underground`, 2,148 frames) to its end and quits: "2148 frames
    rendered in 22.4 seconds = 96.0 fps" on OpenGL, 21.2 s and 101.5 fps on
    Vulkan, with a fresh profile's settings. The demo logged no warning. A
    Vulkan screenshot taken partway shows Energy Processing with the HUD
    (64 armour, 84 health), the flashlight on and an imp throwing fire.
    Rerun on OpenGL after merging `fca445865` (Doom 3's `DECAL_MACRO` among
    it), the same run took 33.2 seconds, 64.7 fps; whether that is the
    decals or other load on the machine was not looked into.
  - `playDemo shot_demo001` and `playDemo shot_demo002` each hold their one
    frame (OpenGL, `screenshot`): the Mars City Hangar (`mars_city1`) with
    the HUD at 100 health and a marine by the crates, and the B2 Material
    Transfer Lift (`caverns1`) with two cacodemons, the HUD's health, armour
    and ammunition, and the view shotgun. The shotgun is black: the only
    light in that recording that reaches the player is a fog light.
  - Doom 3's own demos are v1 (Doom 3 1.0 and 1.1: no `DS_VERSION`, and the
    retail files have no magic either) or v2 (1.2 and later), and keep id's
    layouts, now read wherever a version is at most
    `OPEND3_RENDERDEMO_DOOM3_LAST_VERSION` (`Session.h`): entity and light
    records with Doom 3's 12 shader parms (the engine keeps 13), the
    reference sound's emitter index after the names, `weaponDepthHack`, and
    in v2 `timeGroup` and `xrayIndex`; the sound world's `SCMD_STATE` as Doom
    3's savegame wrote it; and Doom 3's listener, update and modify records
    (no velocity, six parms with the volume in dB). The state rebuilds each
    emitter with its place and overrides and starts its looping sounds
    again; a one-shot sound caught halfway is not restarted. Before the
    engine work, a script read all three files with id's layout to their
    last byte.
  - openD3's own render demos still play: a 900-frame recording on
    `game/alphalabs1` read back as v15, and `timeDemoQuit` rendered all 900
    frames and quit.
  - The frame keeps its shape on screens that are not 4:3 (2026-11-29,
    OpenGL, `ui_retained 1`). The recorded 2D, laid out for 640x480, had
    stretched across 16:9: `GuiModel.cpp` now draws a Doom 3 demo's
    full-screen surfaces (the damage vignette, double vision, the armour
    effect) full-screen, keeps the crosshair centred and docks every other
    surface to the nearer edge at its own shape, as openD3's live HUD layout
    does; `ui_widescreenLayouts 0` centres the 4:3 HUD and
    `ui_aspectCorrection 0` stretches it, as for the stock HUD. The recorded
    view, framed with Doom 3's 4:3 fields of view, keeps its vertical one
    and widens the horizontal one as `idGameLocal::CalcFov` does (the
    reverse where the screen is taller than 4:3). Seen at 1280x720 on
    `shot_demo001`, `shot_demo002` and demo1 partway, and at 600x900 on
    `shot_demo002`: the panels sit in the corners like the live HUD on
    `alphalabs1`, the crosshair is round, and the cacodemons keep their
    shape, where the tall window had squeezed them. Every surface the three
    retail demos draw lies wholly in the screen's left or right half, the
    middle third or across the whole width, which is what the docking reads;
    a recording with a full-screen GUI such as the PDA was not at hand.
- The retained interface as the default for launches (2026-11-29, OpenGL,
  1280x720, `ui_retained 1`): a map load on `game/alphalabs1` logs the same
  47 distinct warnings as with `ui_retained 0`; before, it added the missing
  Remastered HUD document, the missing HUD artwork for `guis/hud.gui` and
  `guis/cursor.gui`, and five images upstream's retained HUD precaches.
  The HUD drawn is the stock one with openD3's wide layout.
  - Not checked: sound during `playDemo` (a timedemo is muted; its sound
    commands were all read without a warning); the 26 frames of demo1 that
    record Doom 3's double vision (crop, render, capture `_scratch`, uncrop),
    which playback replays as Doom 3's did, before the frame's scene is
    drawn; and a Doom 3 1.2 or later recording, since none was at hand. Such
    a file starts with Doom 3's magic, `DOOM 3 RDEMO`, which `DemoFile.cpp`
    now accepts with Doom 3's compression schemes 0 to 3.
- The weapon wheel ([weapon-wheel.md](weapon-wheel.md)), 2026-11-29, on the
  staged build of its branch, Vulkan, a 1280x720 window, `ui_retained 0`
  `s_noSound 1`, `g_weaponWheelDebug 1`; input from a virtual controller
  (`virtualController`, LB held for the wheel) and the engine's synthetic
  mouse (`in_presentationViewProbe`):
  - Doom 3, `game/alphalabs1` after `give all`: the wheel put each of the
    player definition's weapons on its point by name. Holding LB opened it;
    captures mid-opening, unlit and lit show the inverted pentagram burning in
    over the level, the retail icons, ammunition, chalk for none and the ring
    on the weapon in hand. Pointing the stick at point 6 lit the plasma gun and
    releasing took it (the plasma gun was then in hand). With LB held, 1,600
    counts of mouse motion through the ordinary mouse path lit the machine gun
    and took it, and `getviewpos` read yaw 90.0 before, during and after: the
    view held still. A 60 ms tap took the soul cube (impulse 9). The world ran
    at 0.30 while the wheel was open and at 1.00 after each close. The same
    run on the build merged with `448562047`, with `ui_retained 1` (now the
    launch default), gave the same log and the same picture.
  - Multiplayer, a listen server on `game/mp/d3dm1` (deathmatch, loopback) and
    one client: the server's own player took the rocket launcher; the client
    took its fists, which went to the server as `EVENT_WEAPONWHEEL` and came
    back in the snapshot (the client then had the fists in hand). Neither
    slowed its world. Captures from both were looked at. The client's wheel
    loads its icons at the client's spawn, after its level load, so they join
    the "non pre-cached" warnings its HUD and view effects already give there.
  - Resurrection of Evil: after the 85c34e0c5 sync `game-d3xp_x64` did not
    load at all (`idSysLocal::DLL_GetFileName` had lost openD3's `game-`
    prefix and looked for `game-d3xp_x64x64.dll`); restored. With only the
    expansion's patch pack on this machine, its module was run on
    `game/alphalabs1` from a base folder holding Doom 3's `base` and an empty
    `d3xp`, with a temporary stand-in for RoE's player layout (grabber,
    double-barrel and artifact inheriting Doom 3's fists, shotgun and soul
    cube, at RoE's slot numbers, with its `weapontoggle0` and `weapontoggle3`).
    The wheel put them on their points by name; it took the double-barrel and
    then its partner the shotgun, the grabber and then the fists, and the
    artifact; the world slowed and recovered each time; the expansion's
    weapons without a known icon showed their names. Without the stand-in
    the module drops the map at once in its own HUD code (`Unknown weapon in
    decl 'weapon_bloodstone_passive'`). The expansion's first run re-executes
    `default.cfg` (`g_xp_bind_run_once`), whose `unbindall` had removed
    openD3's defaults (the wheel's Q and LB); it now runs
    `opend3_defaults.cfg` after it.
  - Not covered: a physical keyboard, mouse or controller; B and Escape to
    cancel; the mouse wheel's step; reduced motion; OpenGL; screen shapes
    other than 16:9; the sounds (not heard; their samples are in the retail
    packs); Resurrection of Evil with its own content.
  - The second round (2026-11-29, same settings, `ui_retained 1`, one client):
    the HUD-style wheel, now the default, built its ten cells from white
    flashes clockwise and lit the plasma gun's; with `g_weaponWheelPentagram
    1` the next opening drew the smaller, lighter pentagram; both took their
    weapon. Each opening logged "depth of field", and the captures show the
    corridor well out of focus behind the wheel with the view weapon sharp
    (the lens request; the engine's wheel mode had barely blurred it). With
    `r_depthOfField 0` both logged "soft focus" and the captures show the
    view softened by the nine-tap copy, the weapon included; the first try,
    one tap of a 128x64 copy, looked blocky. The crosshair was hidden while a
    wheel showed. Not run again: multiplayer, Resurrection of Evil's tree.
  - The offset (2026-11-29, one client, 1280x720): with `ui_weaponWheelOffset`
    at its default 27 both wheels drew to the right of the centre, whole and on
    screen, with the crosshair showing; with 0 the HUD wheel was centred.
    Both took their weapons. Not looked at: other screen shapes, where the
    clamp holds the wheel on screen.
  - The retained documents (2026-11-29, one client, Vulkan, 1280x720,
    `ui_retained 1`, `ui_hudLayout` 1): both wheel documents loaded inside the
    level load ("parse prefetched", 14 ms and 9 ms) once the prefetch named
    them; before, the first opening parsed the pentagram's on the spot in
    839 ms and loaded its images then. With the HUD layout at 1 each wheel
    drew from its document, to the right at the default offset: the HUD
    style's ten vector cells, icons, ammunition, pips and readout plate with
    the shotgun lit, and the pentagram's circle, strokes, nodes, sigil and
    readout with the plasma gun lit; setting `ui_hudLayout 0` mid-hold
    switched each to its stock GUI, and the captures match apart from the
    vector strokes' glow. `ui_weaponWheelOffset 0` mid-hold re-centred the
    pentagram's document. The first attempt was refused with "State ID is
    reserved by the GUI source contract: name"; the readout's weapon name is
    now `gui::title`. The pips' smaller size and the lit cell's dimmer box
    were set after the run (and seen in the cursor dot's runs below). Not covered: the
    sigil's turning direction, multiplayer, Resurrection of Evil's tree, the
    Minimal layout (`ui_hudLayout 2`) and other screen shapes. The virtual
    controller's left bumper did not reach the wheel in two of the runs; the
    run that drew both styles bound the wheel to JOY1 to JOY6 in its script.
  - The cursor dot (2026-11-29, two runs of one client, same settings, the
    wheel bound to the bumpers in the script): in both styles and both
    presentations (the retained documents and, with `ui_hudLayout 0`, the
    stock GUIs) the dot showed dim at the centre on opening, ran to the rim
    with the synthetic mouse (`in_presentationViewProbe`) and lit the machine
    gun and the BFG, and sat half way out at a half push of the stick (the
    soul cube lit). In the first run a released stick left the dot where the
    stick last pointed, which looked like the neighbouring weapon; in the
    second it settled on the lit point (the grenades) in both styles. The
    smaller pips and dimmer lit cell set after the previous run were seen
    here. Not covered: a physical mouse or stick, the mouse wheel's step
    moving the dot, reduced motion.
  - Mouse input and clipping as openQ4's wheel (2026-11-29, one client,
    same settings, `sensitivity 20`): the cursor now reads the usercmd's raw
    mouse counts. `in_presentationViewProbe` reached them only after it was
    made to advance the running counts a real mouse advances (`MouseProbe` in
    `UsercmdGen.cpp`, an `OPEND3` site). About 6,000 counts to the right held
    the HUD wheel's dot on its cells' outer edge (225 px from the centre at
    720p, 150 units) with the machine gun lit; 100 counts back brought it to
    63 units at once (60 expected), so none of the overshoot was kept. The
    pentagram did the same leftwards: the dot held on the circle (about 123
    units) with the BFG lit, and came back to 43 units (34 expected; the
    probe's timing is a frame either way). The raised view sensitivity made
    no difference. Not covered: a physical mouse, vertical motion and
    inverted pitch (the probe moves sideways only), the mouse wheel's step
    keeping the cursor's reach.
- Controller layouts (2026-11-29; the buttons are listed under "Controllers"
  in `docs/user/client-settings.md`). Classic is now `opend3_defaults.cfg`'s
  controller binds; Bumper Jumper and the one-handed left and right layouts
  are `controller_layout_<name>.cfg`, written for Doom 3. Three test runs of
  the staged client on OpenGL in a 1280x720 window that was never
  activated, `ui_retained 1`, `s_noSound 1`, `g_debugWeapon 1`, each with
  no saved settings in its `fs_savepath`: `+devmap game/alphalabs1
  +waitMsec 22000 +exec <cfg>`, with input from a virtual Xbox controller
  (`virtualController`) and state read with `getviewpos`, the weapon
  states, `bind` and `ui_retainedStatus`:
  - A fresh profile starts in Classic (`in_joystickLayout 1`,
    `controllerLayout` answers "classic") with every Classic button bound.
    After `give all` and the machine gun: the right trigger fired (six
    `Fire` states in two pulls), X reloaded (`Reload`), the left stick
    walked 136 units in 0.7 s, the right stick turned the view from yaw 90
    to 34.3, A jumped (view height 164 to 209) and B crouched (164 to 128).
    Y took the chaingun, D-pad left the machine gun back, the right bumper
    the flashlight and a second press the machine gun again; the left
    bumper opened the weapon wheel (the world slowed to 0.30 and recovered
    on release); the left trigger held zoom (captured beside the same view
    unzoomed); Menu opened the retained pause menu, four times out of four.
    View closed the PDA that `give pda` opened with its first-use tip, and
    opened and closed it again. With View held, the context layer gave A
    `savegame quick`; the save itself was not seen, because a context
    command is appended to the command buffer, where the test's own script
    reached `quit` first.
  - Each preset applied and reported its number (2, 3, 4), its binds and
    its settings: the one-handed layouts set `in_toggleCrouch 1`, the left
    one `in_joystickSouthpaw 1`, and choosing Classic afterwards put all
    three settings back to `0`. Bumper Jumper's left bumper jumped (164 to
    210). One-handed left fired from the left trigger, walked forward 136
    units on the left bumper, turned with the left stick (yaw 90 to 36.1)
    and opened the pause menu from View, which is bound to `togglemenu`
    (newly honoured by `idSessionLocal::ProcessEvent`). One-handed right
    walked forward on the right bumper and crouched and stood with two
    presses of B.
  - Rebinding one button showed Custom (`0`). `resetController` after the
    one-handed left layout restored Classic, the stick swap and the toggle
    and left a changed keyboard bind alone. The retained title's DEFAULTS
    (YES) after unbinding the right trigger, the left bumper and Q put all
    three back; before, the menus' resets ran `default.cfg` alone, whose
    `unbindall` dropped openD3's defaults. The fallback for a missing
    layout file had the same gap and now restores Classic (not run).
  - The PDA with a controller (`idPlayer::RouteGuiStick` in both game
    trees; one more run like the above, with `gui_debug 1` to print the
    PDA's cursor position): `give pda` opened the PDA with its first-use
    tip and the cursor at (-107, 0), the left edge of a 16:9 screen in the
    PDA's 640x480 units. The right stick at 0.6 for one second took it to
    (75, 0) and the right trigger then dismissed the tip, which takes
    clicks from 10 s after it opens. The stick at 0.5 down for 0.7 s took
    the cursor to (75, 70), and the right trigger there opened USER EMAIL:
    the inbox and the first email were shown. After View closed the PDA
    and the stick turned the view from yaw 90 to 4.9, View opened it again
    with the cursor still at (75, 70). The cursor itself is not drawn in
    these captures: the PDA is a menu GUI, which draws no cursor while the
    window has no focus.
  - Not covered: a physical controller; navigating or leaving the menus
    with the controller (B closed the pause menu in two of five tries; the
    retained menus refuse input while the window has no focus, which
    these runs never gave it, so the misses were not judged); the run
    button (see the next item); multiplayer; Vulkan; Resurrection of
    Evil, whose bindings use the same impulses but whose `default.cfg` was
    not at hand.
- Running and Always Run (2026-11-29). `in_alwaysRun` now applies only in
  multiplayer, as id's `UsercmdGen.cpp` had it: `IsRunButtonActive` and
  `InitCurrent` test `idAsyncNetwork::IsActive()` at two `OPEND3` sites,
  and the CVar's help says "only in MP". Its default stays `1`. That value
  now matters only in multiplayer, where Doom 3 left the choice to the
  Multiplayer settings page (Always Run, `#str_04102`, which openD3's
  retained and stock pages both show), and the controller's default look
  speed (PAD-02) is still derived from it. Upstream's
  `MigrateLegacyRunDefaults`, which turned a saved `in_alwaysRun 0` into
  `1` once for Quake 4's footstep-authored run animations, is compiled
  out with its `in_runDefaultMigrated` flag: in Doom 3 a saved `0` is the
  player's choice. Two runs of the staged client on OpenGL in a 1280x720
  window that was never activated, `ui_retained 1`, `s_noSound 1`, with
  no saved settings: `+devmap game/alphalabs1 +waitMsec 22000 +exec
  <cfg>`. Each measured leg pushed a virtual Xbox controller's left stick
  (`virtualController`) fully forward for 700 ms, then waited 500 ms for
  the player to stop, and did the same backwards. The run button was
  Classic's left-stick click (`_speed`). Positions came from `getviewpos`
  and game time from `sys.getTime()` through `script`. The second run's
  figures, each leg 1.0 to 1.3 s of game time:
  - Single player: a fresh profile reads `in_alwaysRun 1`, and
    `in_runDefaultMigrated` no longer exists. The stick alone walked 98
    and 100 units. With the click held the player ran 161 units, and a
    forward leg that stopped at 138 met something at the same spot as the
    layouts run's 136 (y 935.7). After 26 s of walking back and forth the
    click still ran 161 and 164 units. After 26 s of running back and
    forth with it held, it gave 108 and 113, against 98 and 85 for
    walking straight afterwards; after 6 s standing still it ran 161
    again. Doom 3's player runs at 220 units a second for 20 of its 24 s
    of stamina and then slows to the 140 of a walk (`idPlayer::AdjustSpeed`,
    the player definition's `pm_` keys), so the run button now runs,
    walking spends no stamina, and running does.
  - Multiplayer: a listen server on `game/mp/d3dm1` (Deathmatch, in
    warmup), started by `spawnServer` from the same script. The stick
    alone ran 204 and 199 units, and with the click held the player
    walked 116 and 114 (the first run; the second run's spawn point put a
    step and a slope in the way, and gave 186 and 152 against 75 and 114).
  - The first run's three legs after the running shuttle came out at
    about half length, which was not explained: that window had been
    minimized from outside once, and its mouse was live (the view turned
    2 degrees). The second run added the game-time stamps and
    `in_mouse 0`, and was not minimized.
  - Not covered: Shift and the other keyboard paths (the same `_speed`
    button, but no key was pressed); the turn keys, which in single
    player now turn faster only while the run button is held, as in
    Doom 3; `in_toggleRun`; Resurrection of Evil, whose player runs and
    spends stamina by the same code; the Android touch controls'
    always-run switch, which sets `in_alwaysRun` and so now changes only
    multiplayer.

- The campaign through its level changes (roadmap PLAY-01, 2026-11-29),
  on the staged build of its branch: OpenGL, a 1280x720 window parked
  beyond the desktop and never activated, OpenAL's null device,
  `ui_retained 1`, `com_maxfps 60`, a fresh profile in its own
  `fs_savepath`. One launch of `tools/tests/campaign_runtime.py` took
  Doom 3's 27 maps from `+map game/mars_city1` to the end of the game in
  1,350 s and quit cleanly; no log line is an error. The chain is each
  map's `target_endlevel` `nextMap` (`hellhole`'s has `endOfGame`), the
  order of `docs/user/campaigns.md`. The game ran each map's config as the
  map started or a save was restored (`opend3_mapExec`), and the configs
  used openD3's own helper commands, `opend3_*` in `gamesys/SysCmds.cpp`
  of both game trees (none read or copied from upstream's game). The run
  did not walk the levels or play their scripted events between start and
  exit, kept god mode on, and gave weapons with `give`:
  - How each level was left. `opend3_exit` traces the map's
    `target_endlevel` back through the entities that target it to the
    panel or trigger that fires it, and stands the player there (in front
    of a panel in noclip, as `nextGUI` does). On 22 maps the attack button
    then pressed the exit panel and the level ended: `mars_city1`,
    `mars_city2`, `admin`, `alphalabs1` to `alphalabs4`, `enpro`,
    `commoutside`, `comm1`, `recycling1`, `recycling2`, `monorail`,
    `delta1`, `delta2b`, `delta3`, `hell1`, `delta5`, `cpu`, `cpuboss`,
    `site3` and `caverns1`. On three, the press did not end the level
    within 12 s and the panel's own command (`activate`, what its button
    sends) did: `mc_underground`, whose panel is a light that only switches
    on after the scripted invasion; `delta2a`, whose teleporter panel then
    ran its teleporter sequence; and `caverns2`. On `delta4` the player was
    put in the exit trigger (`trigger_once_2`) and the level ended 10 s
    later; in play the deaths of its two hell knights count down to that
    trigger, but they take no damage while hidden and were left alone.
    `hellhole` ended as the game does: the Cyberdemon's death started the
    ending (its death, the ending camera, the credits camera), the credits
    were skipped at game time 99.7 s, as Escape would, and the game
    disconnected to the main menu. No level needed the fallback `map`
    command. In an earlier run `delta2a`'s teleporter sequence outlasted a
    15 s wait, the fallback started `delta2b` with a fresh player, and the
    wait became 40 s.
  - What the level changes carried. `give all` on `mars_city1` gave the
    arsenal and armour, and both reached every level up to `delta4` with
    the ammunition topped up (`give ammo`). `hell1`'s own
    `target_removeweapons` left the fists, the soul cube and the PDA, as
    the map intends; the run skips the pickups that follow, so `delta5`
    gave the weapons back. Every level wrote its level-start autosave, and
    at each map change the collision manager released the previous map's
    models (see the fix below).
  - The opening and the PDA. `mars_city1`'s intro cinematic played to its
    end (game time 96 s) and was not skipped; later openings were skipped
    after 4 s. The player was then moved onto the welcome video disc
    (`item_videocd_18`, picked up by touch) and the security desk's PDA was
    triggered (`trigger player_pda`). The PDA opened with its first-use
    tip, and `opend3_pda` clicked its 640x480 canvas as the mouse would:
    the tip away, VIDEO DISKS (the page opened, `PDVideo::visible` 1), the
    first video and PLAY, which sent `updatePDA2 ; playpdavideo`. Captures
    4 s apart show two different frames of "Welcome to Mars Research
    Facility One" in the video window. USER EMAIL then showed the inbox and
    Director Banks's welcome message. The PDA also held the Marine Command
    Briefing disc the personal PDA brings.
  - Combat. A fight ran on 25 maps (not on `mars_city1`, a no-weapons map,
    nor on `mc_underground`, whose weapons stay disabled until its
    invasion), and on 23 of them the log shows hits or deaths in play;
    nothing reached the player on `caverns1` and `caverns2`.
    `opend3_wakeHostiles` activated the four nearest hostile monsters still
    waiting for their trigger, as that trigger would (hidden ones teleport
    in), the engine's `spawn` put an imp and a fat zombie in front of the
    player, and for 16 s `opend3_autoFight` turned the player to the
    nearest hostile in sight and held attack, with the chaingun where the
    player had one. The combat log (`opend3_logCombat`) recorded 62 moves
    toward the player (`to_enemy`, `to_attack_position`) with each
    monster's position as it came, 66 hits on the player (imp fireballs
    and claws, zombie bullets and fists; damage 0 under god mode) and 60
    deaths in play, 58 of them to the player's fire: 45 spawned monsters
    and 13 of the maps' own. `opend3_killHostiles` then killed the rest
    within range through the damage path, 474 in all, so their deaths ran
    as in play, death targets included; Sabaoth died that way on `cpuboss`.
    The Guardian (`hell1`) and the Cyberdemon (`hellhole`) take no damage
    from the player's weapons and were killed outright (`force`): the
    Guardian's death switched `hell1`'s teleporter panel on, and the
    Cyberdemon's started the ending.
  - Saves across a level change. On `mc_underground` a console save
    (`saveGame`) was made; at the end of the next level, `mars_city2`,
    `loadGame` restored it (position (3848 -1216 232), yaw -180, health
    100, armour 125 and the thirteen weapons, as saved), the restored
    level was left through its exit again, and `mars_city2` was played a
    second time. In the same way `alphalabs1`'s level-start autosave
    (`Autosave_game_alphalabs1`) loaded from the end of `alphalabs2`, at
    the start position (-668 800 96) with the arsenal it was written with.
  - Fixed on the way, each an `OPEND3` site: the collision manager kept
    every level's models (Doom 3's game frees none at a map change, since
    id's `LoadMap` freed the previous map's, and never gives back the
    reference each clip model's `LoadModel` takes), so the 2,048-slot table
    ran out on the fourth map ("LoadModel: no free slots" going from
    `mars_city2` to `admin`); `LoadMap` of a new map now releases the
    previous map's references and purges the unused models, and each
    release left 0 of 570 to 803 slots in use. Sample names with a dotted
    base lost their sound: `player_rocketlauncher_reload`'s
    `rocket_launcher_reload.st.wav` (the retail file is `….st.ogg`) and
    `admin`'s `arm_1.5s.wav` and two like it played the default, because
    the loader took the dotted part for the extension; it now also tries
    the name with `.ogg` and `.wav` appended, as Doom 3 swapped only the
    last extension, and the warnings are gone. The chapter list named
    `game/communications` for `game/comm1`.
  - The warnings, 1,289 lines of 368 kinds, triaged: 291 kinds are
    openQ4's "Loading non pre-cached … decl" (the sounds and decls Doom 3's
    map scripts start by name at run time, which id's engine loaded on
    demand without a word); the Quake 4 menu images (at every level load),
    `guisounds`, `#str_107240`, `s_driver` and `r_showSkel` are open item 4;
    the retail data's own are 35 images and 7 sounds its packs lack or
    misname (`inner1` for `inner_1.ogg`, `soiund/xian/pulse`), a missing
    model, two GUI keys naming entities, an unknown classname on
    `mars_city2`, `af_pose` missing for three marines, 11 cinematic actors
    without AAS, `map_commoutside.script` triggering an `$end_level` the
    map lacks and `delta4` calling a `map_delta4::d4_fadesounds` no script
    defines; the run's own are two moveables falling out of the world (drops
    of monsters killed in their closets), monsters that could not reach their path corners and the helpers'
    lookups of `damage_triggerhurt_1000` and `ammo_types`. The `}` image of
    open item 13 appears once per process, at the first level change.
  - Not covered: walking the levels, their mid-level scripts, keycards
    and lifts, fights without god mode, mid-level cinematics played
    through, the PDA's audio logs and objectives, quicksaves and loading
    from the menus, Vulkan, Resurrection of Evil.

That is all that has been run. In particular, nothing here is evidence for:
playing the campaign's levels through by hand (the campaign run moved the
player to each exit and kept god mode on), their mid-level scripted events,
the PDA's audio logs and objectives, fighting between players in
multiplayer, Linux, macOS, Android, ARM64 or VR. The TrueType text was not compared
screen by screen with the bitmap path, and was not checked on Vulkan, in the
PDA, on in-world screens or in a language other than English. The wide and
tall layouts were not checked in a multiplayer match, with the HUD's
objective, inventory and pickup notices showing, on the message boxes, intro
and credits as the game raises them, or in Resurrection of Evil. Saves were
loaded only in the states listed above: not from the menus, not a quicksave,
not during combat or with projectiles in flight, not on Vulkan and
not in Resurrection of Evil, whose module carries the same fixes but has not
run a map.

- Bind prompts in the retained menus (2026-11-29, OpenGL, 1280x720): the
  hint line's SELECT, BACK, CLEAR, DELETE and REFRESH prompts follow mouse,
  keyboard and a simulated controller (`testPromptDevice`, `in_promptStyle`,
  `in_swapConfirmBack`), and a click on BACK closes CONTROLS
  (`docs/dev/ui/retained-menus.md`, Verified). No physical controller.

## Open items

Listed roughly by how much they block a player. The [roadmap](roadmap.md)
plans the work that closes them, with the gaps against upstream, in order
and with what counts as done.

1. **Resurrection of Evil is unverified.** The expansion mounts and its
   module initialises, but no map of its own has been loaded: the machine this
   was done on has no complete RoE data, and with the patch pack alone the
   expansion's main menu fails to parse. (Its module has run a Doom 3 map
   only with a stand-in player definition; see the weapon wheel under
   "Verified".) That needs repeating with a full install before
   deciding whether it is a GUI parser gap. The renderer carries
   `renderEntity_t::xrayIndex` and the sound world `SetSlowmo` only so the
   game compiles; neither has an effect. The expansion seats 16 players like
   the base game, but its own `guis/scoreboard.gui` and
   `guis/ctfscoreboard.gui`, which its packs put ahead of `baseod3`, were
   made for its 8 and may not show them all; no RoE board has been looked at.
2. **Savegames are not stamped.** The engine's hardened savegame framework
   expects the game to write a versioned, checksummed payload. Doom 3's game
   library writes its original unstamped payload, which `Session.cpp` accepts
   under `OPEND3` for the build that wrote it. Writing the stamped payload is
   game-side work; it must be written for openD3, not copied from openQ4's or
   openPREY's game trees, which are under their SDK licences.

   A save now loads in the build that wrote it (see "Verified"). Four things
   stood in the way, fixed in `src/game` and `src/d3xp` alike where they are
   the game's:
   - `idScriptObject::Restore` read the object's size, an `int`, through a
     cast into a `size_t`. On a 64-bit build half of it stayed unset, so the
     first script object, the player's, was refused. `idEvent`'s trace
     argument stored a material pointer the same way; it now stores whether
     there was one. The same pass made queued events keep their string
     arguments and a trace's entity number, which were never written, and
     made the clip system's own models keep their trace models across a
     restore, which had left a warning at every shutdown after a load.
   - The session (`Session.cpp`, `OPEND3`) reported the unstamped payload as
     version 0, so the engine read the GUI state inside it as an old payload's
     raw records while the save had written the current encoding. The payload
     is this build's own and is now read as the current version.
   - A failed restore crashed. `idRestoreGame::Error` deleted every object of
     the save and `idGameLocal::MapClear` then deleted `frameCommandThread`
     again; deleting half-restored objects could also crash earlier, because a
     restored object's destructor reaches into objects that hold nothing yet.
     `idRestoreGame::Abandon` now ends a failed restore whatever raised the
     error: objects never restored are deleted, the others are left allocated
     and unreferenced, and the game forgets every pointer it read. A failed
     restore therefore leaks the objects it had already restored.
   - The unstamped payload had no integrity check. The session already appends
     its integrity trailer to every save; under `OPEND3` the unstamped payload
     is now held to it, so a damaged or truncated file is refused before the
     map is torn down.

   Still open: the stamped payload itself, and with it saves that survive a
   new build. The game's readers trust what they read, so a file that passes
   the integrity check and is wrong inside (a deliberately built one, or a
   save and restore that disagree) can still restore into a wrong state
   without an error. Only the 64-bit mistakes that the tested states reached,
   or that a search for casts in the save code found, are fixed; other entity
   classes may hold more.
3. **Engine features with no stock Doom 3 content.** Kept deliberately,
   because custom content and mods could use them: BSE effects, MD5R models,
   light grids, the retained RmlUi interface, the Arena ladder (it loads only
   when a package ships its campaign file), and the extensions that came with
   the openPREY layer (glow stages, extra material keywords and deforms, GUI
   window types, subtitles, loading music, the libogg/libvorbis decode
   fallback). Many of their comments still describe Quake 4 or Prey content.
   Handling tied to one retail product was removed: the Awakening expansion's
   campaign, content checks and substitutions, the Quake 4 savegame names and
   the Prey data blocks formerly behind `HUMANHEAD`, and the stretching of
   Quake 4's message dimmer and Tourney warm-up bar, which layout patches
   replace. The chapter list and the campaign commands now name Doom 3's maps. Still to go through: the Quake 4
   HUD routes in the retained HUD, the Quake 4 language-pack listing,
   Quake 4 image and font fallbacks, and the Prey retail image aliases and
   known-missing list in `src/renderer/Image_load.cpp`
   (`PREY_RETAIL_IMAGE_ALIASES`), which came with the openPREY layer.
4. **Startup warnings still to clear** (Procedure 1 in `AGENTS.md`): the
   engine's chat window and menu background precache four Quake 4 menu images;
   the retained HUD looks for a Quake 4 HUD document; the engine asks for a
   `guisounds` shader and string `#str_107240`, which Doom 3 does not have;
   the stock menus reference the removed `s_driver` cvar; the engine and the
   game both declare `r_showSkel`. A `mars_city1` load currently logs about 25 distinct warnings,
   some of them the retail content's own. The Quake 4 menu images are
   warned about again at every level load: 62 times each in the campaign
   run. That run's other warnings are triaged under "Verified"; most are
   the retail data's own, and openQ4's "Loading non pre-cached … decl"
   lists the decls Doom 3's map scripts reach at run time.
5. **The retained interface has fifteen Doom 3 documents.** The start-up
   screen, the title, the
   single-player pause, the message box, the death screen's choices, the
   level loading screens' furniture, the in-game multiplayer menu, and the
   Load Game, Save Game,
   Controls, Game Options, System, Credits, Game Browser and Create Server
   pages, with the Mods and Multiplayer Settings panels in the title, are
   built to the
   [visual design specification](ui-visual-design.md) and present with
   `ui_retained 1` ([retained Doom 3 menus](ui/retained-menus.md)), the
   default, which launches and the generated launch configurations now pin
   (2026-11-29). Every other page and the HUD have none: the pages without a
   document are the stock ones, reached from the retained home, and the HUD
   is the stock one. openD3 ships no retained HUD artwork or Remastered HUD
   documents, so under `OPEND3` the retained HUD no longer warns at every map
   load that they are missing, nor precaches upstream's HUD images.
6. **Packaging and release tooling is inherited and unadapted.** The tests
   now test openD3 ([Testing openD3](testing.md); see "Verified"), but
   coverage that upstream had on Quake 4 content was retired with its
   scripts rather than rebuilt for Doom 3: renderer qualification and capture
   runs on maps (GFX-02), the PBR laboratory, performance (GFX-03), Linux,
   macOS and Android lanes (PLAT-01 to PLAT-03), and multiplayer, bot and VR
   runtime smokes. 13 scripts are pending, each on a named defect or roadmap
   item. The packager, installer and release verifiers still name Quake 4
   and Prey layers (`content_pack_release_tests.py` fails on them) and have
   not been run; of the release tooling only the documentation side has
   (`generate_release_docs.py` and `docs_link_integrity.py`).
7. **No CI.** openQ4's GitHub workflows were removed rather than left to fail;
   they need rebuilding for openD3.
8. **Player guides are a first pass.** openQ4's documentation was removed
   because it describes Quake 4. `docs/user/` now holds five guides laid out
   like openQ4's (getting started, release status, client settings, campaigns
   and server setup). They state only what "Verified" covers and must follow
   it when it changes. openQ4's display, input, gameplay and rendering guides
   have no openD3 counterpart, because none of those features has been checked
   with Doom 3. The README has no screenshots yet. The rest of the
   documentation follows openQ4's layout: `BUILDING.md` and `TECHNICAL.md`
   take its sections, `docs/dev/` has the [source layout](source-layout.md)
   and [unreleased release notes](releases/unreleased.md), and
   `assets/release/README.html` (the package home page) and
   `assets/docs/README.html` (the project overview) are drawn in Doom 3's
   front-end menu style with openD3's TrueType faces, as is the generated
   documentation site.
9. **The light-grid bake warns falsely about its packs.**
   `LightGrid_BakeLoadsNextTime` reads the new pack back through the file
   system to confirm that it will load. For a pack written into a directory
   the bake created, that read fails, and the bake reports that another copy
   comes first although the pack loads on the next start.
10. **Shadow-map follow-ups.**
    - The performance presets are openQ4's but for one `OPEND3` value
      (2026-11-22): **Enhanced** (the one startup picked on the test machine)
      shadow-maps point lights too, where upstream leaves them on stencil
      shadows. Every tier that turns shadow maps on now maps every light.
      Upstream budgeted Enhanced for 144 Hz on Quake 4 content with point
      lights on stencil, and their cube maps were its largest cost; Enhanced
      has not been re-timed on Doom 3 since.
    - Subviews (mirrors, security monitors) render shadow maps like the main
      view under `OPEND3` (`r_shadowMapSubviewPolicy 0`, moved from the old
      default 1 once per profile). Upstream's policy 1 may draw stencil volumes
      in a subview on a cache miss; on `delta2a`'s bathroom mirror, with the
      flashlight on, it did not (the subview shares the main view's elided
      volumes, which forces a map), so the change is a safeguard rather than
      a fix for a seen fallback.
    - Stencil fallbacks that remain: a light whose map fails to render or
      sample (render, mask or resource failure, a full atlas, a Vulkan cube
      pool that video memory cannot grow) and receivers the map pass cannot
      shade keep stencil shadows rather than none, and
      `r_shadowMapPointLights 0`, `r_shadowMapSubviewPolicy 1`/`2` and
      `r_shadowMapMaxUpdatesPerView` above 0 still choose stencil when set by
      hand. Such a light, whose volumes were left out because a map was
      expected, draws unshadowed for the frame it fails.
    - Vulkan's scratch cube pool can now grow past `r_shadowMapPointCacheMegs`
      while the device-local heap stays under 80% of its budget, up to 512
      cubes (512 faces: about 6 MiB each). Unused cubes go back after five
      seconds. Tour views that saw most of a map, some of them from outside
      it, held 220 to 310 cubes.
      Not measured: the frame time of such views, and behaviour on a card
      with less video memory than the test machine's 8 GB.
    - Upstream's startup system check, which offers the detected preset when
      the preset table changes, runs with Doom 3 screens of openD3's own
      (see "Verified"). Not checked: Vulkan, a controller, a language
      other than English, and pointer or keyboard input on either screen
      (the answers were given through `performancePresetCheck` and the
      retained Back event).
    - Stale profiles keep old values: a config written before these defaults
      changed still holds `g_showPlayerShadow 0` and `r_correctspecular 1`,
      `r_normalizebumpmap 1`. There is no config migration.
    - On OpenGL, setting `r_correctspecular 1` or `r_normalizebumpmap 1`
      changes only the GLSL and Vulkan paths: the ARB program cannot follow
      them, so mapped and stencil pictures differ again.
    - OpenGL draws `hell1`'s first view brighter than Vulkan (about 420,000
      pixels), the same with shadow maps, stencil or no shadows. Not
      investigated.
    - Not covered: Resurrection of Evil, moving lights compared against
      stencil (they have only been seen rendering, with time running),
      cascaded shadow maps (`r_shadowMapCSM`).
11. **A minimized Vulkan window draws nothing.** Since the `85c34e0c5`
    sync a level loaded with the window minimized loads its images, but no
    frame is opened until the window is restored, so a screenshot or the
    PDA objective picture taken meanwhile fails; the pre-sync build drew
    and captured. Upstream's HDR output asks for a new swapchain at every
    display-state change and a zero extent cannot have one.
12. **The master server address is Quake 4's.** `IDNET_HOST`
    (`src/framework/licensee.h`) is `q4master.idsoftware.com`, as upstream
    has it. That server answers: an internet server started from the menu
    on 2026-11-14 sent it a heartbeat and answered its info request. Which
    master openD3 should announce to and browse is undecided.
13. **Gaps left by the comparison with upstream** (2026-11-29, against
    `6247f644c`, read from the code; the fixes it led to are under
    "Verified").
    - Not merged: thirteen upstream commits after `85c34e0c5`, through
      `5440073e8` (roadmap SYNC-01). The engine parts are an Experimental
      tab for the renderer's SSR, SSGI, froxel volumetrics, dynamic
      resolution and GPU skinning previews (openD3's SYSTEM page has no
      such tab), openQ4-ios's fixes for every platform, server lists from
      every configured master, and one save-layout rule for trees without
      git history.
    - Inert without game support, beyond gate D9: controller aim assist (the
      engine reads `in_aimAssistSlow`, `in_aimAssistYaw` and
      `in_aimAssistPitch`, which only upstream's game sets); VR hands, weapon
      and body; engine-side bans (the ban list is always empty); and
      `InCinematic`, which always answers no, so the background-save and
      retained-save guards never refuse during a cinematic, and Android's
      touch controls stay up.
    - Settings with no menu: no controller setting, video capture, HDR
      output, stereo 3D, VR, touch or experimental preview appears on
      openD3's pages, so each is reachable only as a CVar.
    - Demos: there are no network or multi-view demo commands (gate D9), and
      no demo library or playback GUI in `baseod3`. The retail render demos
      play (see "Verified"). `timeDemoQuit` of a render demo that stops at
      its first frame, as the retail demo1 did before the Doom 3 reader,
      leaves the run waiting, as upstream's does. Playback's loading screen
      warns about `guis/loading/generic.gui` and an image named `}`; the
      same `}` image is warned about once per process at the first level
      change of a campaign, as its loading screen comes up (seen in the
      campaign run; not traced to its material).
    - `r_renderApi best` means OpenGL on desktop, where upstream means
      Vulkan; the reason given is Prey's ARB interaction stages and a plan
      document that does not exist. Which default openD3 wants is undecided.
    - Smaller items:
      - the fallback screen draws the stock splash instead of the retained
        start-up screen;
      - `reloadModels` and `reloadGuis` can miss a changed pack member;
      - `ArenaCampaign.cpp` still tests upstream's `game_sp` and `game_mp`
        (the Arena ladder loads only with a campaign file).
14. **Controllers past the button layouts** (2026-11-29; the layouts are
    under "Verified").
    - Quake 4's context actions are still offered (`KeyInput.cpp`, PAD-06):
      with the scores held in a match RB runs `buymenu`, and D-pad up
      becomes voice chat when two buttons show the scores (none of openD3's
      layouts does that). Doom 3 has neither.
    - Doom 3's View button is the PDA (`_impulse19`), a toggle that opens
      on the press. Holding it for the campaign context actions (A quick
      save, X quick load) therefore opens the PDA as well, and an open PDA
      holds the view still; Quake 4 showed its objectives only while the
      button was held. Found by `controller_runtime.py`, whose layout
      scenario presses View a fourth time to close it.

15. **Defects the test pass found** (2026-11-29, QA-02). Each keeps a test
    pending ([Testing openD3](testing.md)):
    - The Game Browser (`ServerScan.cpp`) filters on Quake 4's game types
      ("DM", "Arena CTF" and so on, where id's list is Deathmatch, Tourney,
      Team DM, Last Man, CTF) and labels them with 16 Quake 4 string ids that
      no Doom 3 or openD3 table defines, so a game-type filter hides every
      Doom 3 deathmatch server and a Team DM server shows a raw `#str_` id.
    - The material parser (from openPREY) treats `fragmentPrograms` as
      varying and adds Prey's `scopeView`, `spiritWalk`, `shuttleView`,
      `parm12` and `distance` registers; the runtime self-test
      (`R_MaterialConstantRegistersSelfTest`, from openQ4) expects
      `fragmentPrograms` folded to a constant, as id's Doom 3 does.
    - The `d8aacfccc` sync did not bring upstream's shadow-map shader changes
      into `content/baseod3/pak0/glprogs`: `dof.fs` and `dof.vs` are missing
      (OpenGL depth of field loads `glprogs/dof.fs`) and
      `shadow_interaction.*` and `shadow_point_interaction.fs` are stale
      (the engine sets a `uShadowSunPenumbra` uniform they do not declare).
      They need a three-way merge with openD3's stock-specular site.
    - The Android host requires a `pak1.pk4` openD3 does not ship and calls
      `openD3Activity.headsetBuild()`, which upstream's Quest change added
      and the renamed activity lacks; the OpenGL ES module calls two ARB
      helpers that only `draw_arb2.cpp`, which it excludes, defines.
    - Fixed in the same pass: the uncompiled GLEW mirror
      (`src/external/glew/glew.c`) kept upstream's loader names, the Turkish
      and Ukrainian string tables lacked ten strings the `d8aacfccc` merge
      added to the others, and a Russian string carried a semicolon (a
      choice-list separator) the English has not.

## Naming

The project name is openD3 everywhere, in what users see and in the source:
binaries, window titles, config and log names, environment variables and
macros (`OPEND3_*`), functions (`openD3_*`), generated headers, Meson
variables, content file names (`*_opend3`) and the dependency patches. The
runtime directory is `baseod3`. The only places upstream's name appears are
prose about the upstream project, its repository URLs and the
`openq4-upstream` remote.

`tools/build/rebrand_upstream.py` performs the rename. It
maps `openQ4`/`OpenQ4` to `openD3`, `OPENQ4` to `OPEND3`, `openq4` to `opend3`
and `baseoq4` to `baseod3`, in file contents and in paths, and reports
collisions with `--check`. It also rewrites prose that is about the upstream
project ("built on the openQ4 engine") outside its list of skipped files: in
`assets/`, `docs/` and `tools/assets/` it did so on the `7c74cd712` sync.
After running it, keep its changes only in the files the merge brought in and
restore the rest.

## Syncing with upstream

Because openD3 renames upstream's identifiers, a plain merge conflicts on
every line upstream touched that carries its name. Merge in upstream's naming
instead:

```
git fetch openq4-upstream
git switch -c sync/upstream
git merge openq4-upstream/main        # resolve as described below
python tools/build/rebrand_upstream.py --check
python tools/build/rebrand_upstream.py
```

Expect conflicts wherever both sides changed a renamed line; taking upstream's
text for such a line and letting the script rename it afterwards is usually
right. Delete the extracted dependency folders under `subprojects/` and
reconfigure if the dependency patches changed.

Keep openD3's side for `src/game`, `src/d3xp`, `content/baseod3`, the openD3
identity and the `OPEND3` sites. Never take `src/mpgame`, upstream's `src/game`
or `content/baseoq4`. Where new upstream engine code calls a Quake 4-only
`idGame` method, adapt it to Doom 3's API or gate it as D9. Regenerate the
Vulkan SPIR-V headers if both sides touched the shader sources, then rebuild
and repeat the checks under "Verified".

Upstream also lands Quake 4 game features in engine files: the session, the
file system, the user-command buttons, the retained adapter and the engine
string tables. On the `f3b2f9583` sync these were The Awakening as a mod base
(`7926e2a42`), the multiplayer buy card (`eb6b5d399`), the Classic ruleset and
its grappling-hook button (`2a36515de`, `3ddce1949`) and Instagib
(`26c58d1cf`). Where they merge cleanly they arrive unnoticed, so after
resolving, reverse those commits' engine hunks (rebranded) and grep the engine
for their symbols (`FS_AwakeningActive`, `q4xbase`, `RETAINED_MP_BUY`,
`BUTTON_HOOK`, `Instagib`). A three-way merge of each conflicted file against
the rebranded base and upstream side (`git merge-file` on the converted
blobs) leaves only the real conflicts.

On the `65305957d` sync the Quake 4 features were The Awakening's pause menu
and settings-page family (`6b6c48a1f`, `ac1ea4b50`) and its levelshot sets
(`5ead3e6dd`), the multiplayer modifier layer and presets (`8bd169759`,
`1308a18fe`), the map database's settings hook (`0210f852a`, which calls a
Quake 4-only `idGame::ValidateServerSettings`) and the smart weapon switch's
`ui_autoSwitch` migration (`5afbc3e88`; Doom 3's `ui_autoSwitch` is a switch).
Their engine hunks were reversed, rebranded, with `git apply -R --3way`. The
sync also dropped upstream's new tests for the Quake 4 game library (the
enhanced-physics, live-event, HUD-catalog and clip fast-path checks). The
in-game updater arrived with upstream's release-signing key, which signs
openQ4's releases: openD3 empties it (`src/updater/UpdateSigningKey.h`), so an
update check can only open the release page.

On the `966d8ae6f` sync the Quake 4 feature was switching between Quake 4
and The Awakening in place (`ca16875ce`): its engine side remounts the game
directories under the running engine and calls `FS_AwakeningActive` and the
Quake 4 game API. Every file it touched was rebuilt as openD3's side plus
upstream's other changes: a three-way merge of upstream's file against the
commit's own before and after drops the commit, and a second three-way merge
of that, rebranded, against openD3's file brings in the rest. The Russian
gameplay tables it added for Quake 4 (`d724454c6`) stay out, and openD3 keeps
its Russian engine strings, which upstream moved into those tables. Upstream's
surface-GUI winding fix (`966d8ae6f`) matches openD3's `62c9773c6`; the
merge takes upstream's wording. Both sides had touched the Vulkan shader
sources, so the SPIR-V headers were regenerated with the commands
`vk_shader_header_pin.py` prints.

On the `b1f6ed617` sync the Quake 4 features were the restructured
multiplayer menus (`3f3665233`: an in-match Audio route, more vote fields,
the multiplayer HUD's settings) and the weapon order dialog (`a1bd952bc`).
Their only engine hunks were in the session and the retained adapter's verb
and setting tables, so `src/framework/Session.cpp` and `Session_menu.cpp`
keep openD3's side and the adapter drops those verbs and CVars. Git's rename
detection carried the settings-tree and multiplayer strings from
`content/baseoq4`'s language tables into openD3's; `content/baseod3` keeps
openD3's side. No shader source changed.

On the `d3056567a` sync no Quake 4 feature reached the engine, but rename
detection carried upstream's Quake 4 game changes (the medic's combat stance,
an indexed lookup of script immediates, `common->LoadingCheckpoint` calls in
the script compiler and the model parser) into `src/game` and `src/d3xp`;
both trees keep openD3's side, and the new medic test stays out. Those are
SDK-licensed code. openD3's game library got its own GPL equivalent
afterwards, written from its own sources: `common->LoadingCheckpoint` after
each definition the script compiler finishes, after each script file is read
and before it is compiled, and after each animation `idAnimManager::GetAnim`
loads, and script immediates found through a hash of type and value instead
of a walk over all of them (`idCompiler::FindImmediate`), in both trees; the
"Verified" section has the measurements. The Ambient Occlusion choice adds `r_ssaoMethod` to the
settings service's catalog, so `tools/ui/doom3_menu_system.py` declares it
and `system.rui` was regenerated; openD3's SYSTEM page shows no ambient
occlusion row, so upstream's two new strings (`#str_232633`, `#str_232634`)
are not taken. `content/baseod3/pak0/glprogs/ssao.fs` takes upstream's new
OpenGL kernels. The stock Display page's `gui_set_sys_ao` sync in
`Session_menu.cpp` arrived with it and does nothing for Doom 3's menus.
openD3 does not keep upstream's new developer documents (loading
presentation, parallax occlusion, retained event costs) or the multiplayer
guide. The only real conflicts after the converted three-way merge were
`Image_load.cpp` (openD3's Prey alias table beside upstream's new include)
and `tr_fontTTF.cpp`, where upstream's parallel glyph rasterizer now passes
openD3's `verticalScale`. Both sides had touched the Vulkan shader sources;
the SPIR-V headers were regenerated after the rebrand, which renames the
parallax functions inside `pbr_direct.glsl`.

On the `85c34e0c5` sync (261 upstream commits) the merge was built by a
script: `git merge -s ours --no-commit openq4-upstream/main`, then for every
path upstream changed outside the game trees and `content/baseoq4`, a
three-way merge of openD3's file against the rebranded base and the
rebranded upstream file. Upstream's side had the Quake 4-only commits
reversed first, by a three-way merge of each touched file against the
commit's own before and after: retail Quake 4 render and network demo
playback (`fc8d7af97`, `1fa16d268`, `e20144d74`; `RetailNetDemo.*` and
`RenderWorld_demo_retail.cpp` stay out) and Quake 4's volume ranges
(`e2c580b29`), which would undo openD3's Doom 3 levels. A hand-written
resolver must match the `=======` marker line exactly: Doom 3's
`====================` comment banners start the same way.

Upstream folded its two game libraries into one module (CORE-07, game API
64 with `gameImport_t::mode`). openD3 keeps its own module loader in
`Common.cpp` (`game` and `game-d3xp`), its Doom 3 `gameImport_t` and its
`meson.build` game targets; upstream's other `meson.build` changes, zlib-ng
among them, are taken. `idSysLocal::DLL_GetFileName` (`sys_local.cpp`) must
keep openD3's `game-` prefix beside upstream's `game_`: this sync dropped it,
and `game-d3xp_x64` then went unfound until the weapon wheel's work restored
it. The session and retained adapter keep openD3's side
for upstream's Quake 4 multiplayer additions (the MP-12, MP-14, MP-16 and
MP-18 votes, the server presets and weapon arenas, the weapon order dialog,
Player Identity and the multiplayer HUD's settings) and for the server
browser's modifier names. In `tools/` the conflicts took upstream's side,
whose single `game_<arch>` naming matches openD3's base module, except
`content_packs.json` (no `pak3`), `game_source_inventory.py` and
`generate_savegame_compat_header.py`. Upstream's new tests of its Quake 4
game library (identity, moderation, autoaction, the wrist HUD, the
Awakening, the retail demos) stay out; `tools/master/opend3_master.py`,
which `net_serverListUrl`'s help names, comes in.

Adaptations on that sync: `RENDER_API_VERSION` is 41, upstream's 37-40
numbered on from openD3's 37. `idNetworkSystem::GetClientAddress` stays
non-virtual like the other engine-only helpers. The multi-view demo stubs
behind gate D9 gained upstream's new client-view recording, timedemo and
thumbnail entry points. The presets' shadow levels replace their old
columns, so `LowShadowMapPointLights` (`OPEND3`) maps point lights in the
low level, Enhanced's. Upstream's step 3 of the audio-default migration
(HRTF off) is step 4 after openD3's volume step. The first-launch offer to
play in VR is not made under `OPEND3` (`Session_vr.cpp`): Doom 3's game API
has no VR hooks. `doom3_menu_system.py` declares `r_depthOfField`, which the
settings catalog now has, and `system.rui` is regenerated; openD3 shows no
depth-of-field row, so its label is not taken. The language tables take
upstream's translations of ten engine strings openD3's screens can show
(`#str_232640`, `#str_232700`, `#str_232701`, `#str_232769`, `#str_232770`,
`#str_233504`, `#str_233509`-`#str_233512`), and a new start-up message
uses Doom 3's `#str_04351` for Quake 4's `#str_104351`. The new `zlib-ng`
wrap's archives were copied from openQ4's `subprojects/packagecache`.

The merged build skipped every level image when a Vulkan level loaded with
the window minimized: upstream's HDR output asks for a new swapchain when
the display's HDR state changes, a minimize changes it, and the recreation
at a zero extent was recorded as a failed one, which
`R_RendererDeviceAwaitsRestart` reads as a lost device. Upstream has the
same code. `VK_Device_RecreateSwapchain` now checks the extent before it
opens the presentation change scope; this belongs upstream too.

Reversing a Quake 4 commit whole can drop a general fix it carried. The
`fs_game_base` check, which The Awakening's `7926e2a42` had moved, and the
render-demo step back of `e20144d74` were lost that way; both were restored
on 2026-11-29. Read a reversed commit's hunks before dropping all of them.
openD3 numbers its render-demo versions on from upstream's 14: version 15
keeps `weaponDepthHack`. A merge that brings upstream's own version 15 must
renumber one side. Versions 1 and 2 are Doom 3's own layout: a merge that
changes upstream's pre-v6 readers in `RenderWorld_demo.cpp` or the sound
commands in `snd_world.cpp` must keep the sites that compare a version with
`OPEND3_RENDERDEMO_DOOM3_LAST_VERSION`, and `timeDemoQuit demo1` checks them.

`rebrand_upstream.py` has no `--help`: any argument other than `--check`
runs it for real. Besides the files below, it renames openD3's own
`Session_ShowOpenD3Levelshot` in `src/framework/Session.cpp`; restore it.

The script also rewrites openD3's own prose in `docs/` and `assets/` and a
few tools that the merge did not touch, and the legacy `openq4-ui` format
names in `src/ui/retained`: restore those, and comments about upstream's own
packages.

When testing from the command line, remember that every `+set` is applied at
startup wherever it stands on the line. A setting meant to change later in the
command sequence (`g_stopTime 1` after a `waitMsec`) is written `+g_stopTime 1`.
