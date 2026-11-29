# Testing openD3

> **Development status:** openD3 has no release yet. This page lists the
> checks that pass against openD3 and how to run them. What has been played or
> looked at is in the [rebase record](doom3-rebase.md) under "Verified".

openD3 inherited 789 Python test and validation scripts from openQ4 (some by
way of openPREY), with their C++ fixtures, renamed mechanically. On 29
November 2026 (roadmap QA-02) each one was run against openD3. 379 tested
Quake 4 or Prey content, upstream's game library or features openD3 removed,
and were retired: deleted, with the reason listed at the end of this page. Of
the 410 kept, 163 were adapted to openD3 and Doom 3. Nothing under
`tools/tests/` or `tools/validation/` is left that neither passes nor is
listed here as pending.

## Running the checks

One entry point runs the passing set: `tools/validation/opend3_validate.py`.
Run it from the repository root.

```powershell
python tools/validation/opend3_validate.py checks
```

| Profile | What it runs |
| --- | --- |
| `checks` | The source and contract checks. No build of its own. |
| `push` | `checks`, then the native suite in `builddir-tests`: configure with `-Dbuild_native_tests=true`, compile, `meson test`. |
| `pr` | `checks`, a clean build of the native suite in `.tmp/validation/pr-builddir`, staging into `.install/` and the staged-package check. |
| `runtime` | The runtime checks: the staged build in `.install/` and the asset checks, against an installed Doom 3. |

`--runtime` adds the runtime checks to `push` or `pr`. `--list` prints the
selected checks without running them, `--python-jobs N` sets how many run at
once (default: the CPU count), and `--python-shard K/N` runs one of N slices,
so a CI job can split them. `--skip-python-tests` and `--skip-build` leave a
part out, and `--runtime-timeout` bounds each launch. `validate_push.ps1`,
`validate_push.sh`, `validate_pr.ps1` and `validate_pr.sh` in
`tools/validation/` run the `push` and `pr` profiles. On Windows the native
suite runs through `tools/build/meson_setup.ps1`, as every build does: some of
its tests compile a fixture with the MSVC tools it puts on `PATH`.

What the `checks` profile needs:

- Python 3.11 and a C++ compiler for the checks that build a fixture from the
  engine's sources: `clang++`, or the one `CXX` names.
- The dependencies Meson unpacks into `subprojects/` (RmlUi, jsoncpp, SDL3 and
  the rest): configure any build directory first.
- A built `builddir` for `ui_document_canvas.py` and `ui_focus_reveal.py`,
  which link a fixture against its RmlUi and jsoncpp libraries; the two
  Windows text checks read the SDL3 headers Meson unpacks into
  `subprojects/SDL3-3.4.18`.
- A JDK on `PATH` for the ten Android host checks (`android_*.py`), and
  `glslangValidator` (the Vulkan SDK) for the three shader pins
  (`vk_shader_header_pin.py`, `vk_display_color_mapping_shader_pin.py`,
  `vk_temporal_resolve_shader_pin.py`).
- On Windows, the OpenAL Soft runtime the build stages
  (`src/external/openal-soft/bin/win64/OpenAL32.dll`, see
  [BUILDING.md](../../BUILDING.md)) for
  the three OpenAL checks; the other hosts leave those out.

Most checks finish in seconds. The slowest build and test fixture variants
(`ui_native_*`, `ui_settings_*`, `ui_retained_adapter.py`, the mutation runs)
take several minutes each: the whole profile took 27 minutes on eight
parallel jobs here, on a machine doing other work.

Any check also runs on its own: `python tools/tests/<name>.py`, with the
arguments the runner gives it (`--list` shows them). Checks put scratch files
under `.tmp/` and remove them.

The runtime checks find Doom 3 through `--basepath`, `$OPEND3_DOOM3_BASEPATH`
or the Steam library folders (`tools/tests/doom3_install.py`); they read the
install and never write to it. The two that launch open no visible window:
the dedicated server has none, and the controller check runs one client
with a hidden window, no sound and no mouse.

`tools/tests/suite_inventory.py`, one of the checks, fails when a script under
`tools/tests/` or `tools/validation/` is neither in the runner, nor a helper or
fixture one of them uses, nor listed below as pending. A new test therefore
goes into `opend3_validate.py` (`python_checks` or `runtime_checks`) when it is
added.

## The passing set

### Source and contract checks (381)

Run by the `checks` profile, with the arguments shown. They read the
source tree and the content under `content/baseod3/`, and some compile a
fixture from the engine's own source and run it.

**Renderer and Vulkan** (100): `arb_color_zero_floor_contract.py`, `bc7_reference.py`, `generated_image_pak_content_stamp.py`, `hdr_output_math.py`, `hdr_postprocess_math.py`, `image_block_mips.py`, `interaction_cull_bits_test.py`, `material_hit_map_lifetime.py`, `material_quality_reparse_contract.py`, `parallax_occlusion_contract.py`, `pbr_orm_packer.py`, `renderer_advanced_lighting.py`, `renderer_cel_shading.py`, `renderer_classic_cinematic_post_domain.py`, `renderer_classic_deform_domain.py`, `renderer_classic_fog_blend_domain.py`, `renderer_classic_gui_domain.py`, `renderer_classic_interaction_domain.py`, `renderer_classic_special_frame_domain.py`, `renderer_classic_subview_domain.py`, `renderer_classic_world_ambient_domain.py`, `renderer_consumed_policy.py` (`--mutations`), `renderer_consumed_upload_batches.py` (`--mutations`), `renderer_debug_readback.py`, `renderer_deferred_light_interaction_table.py`, `renderer_demo_projection_safety.py`, `renderer_display_presentation.py`, `renderer_display_services.py`, `renderer_foreground_observer.py`, `renderer_frame_identity.py`, `renderer_frame_ownership.py`, `renderer_gl_display_policy.py`, `renderer_gl_window_view_contract.py`, `renderer_gles_alpha.py`, `renderer_gles_dispatch.py`, `renderer_gles_upload.py`, `renderer_gpu_frame_timing.py`, `renderer_gpu_skinning.py`, `renderer_hardening_contract.py`, `renderer_image_content.py` (`--mutations`), `renderer_image_policy_boundaries.py` (`--mutations`), `renderer_image_policy_lifetimes.py` (`--mutations`), `renderer_image_policy_metadata.py` (`--mutations`), `renderer_image_policy_restart.py` (`--mutations`), `renderer_image_recovery_codec.py` (`--mutations`), `renderer_image_recovery_cold.py` (`--mutations`), `renderer_image_recovery_fixture.py`, `renderer_image_recovery_lifecycle.py` (`--mutations`), `renderer_image_recovery_loader.py` (`--mutations`), `renderer_image_recovery_module.py` (`--mutations`), `renderer_image_recovery_owner.py` (`--mutations`), `renderer_image_reduction.py` (`--mutations`), `renderer_image_residency.py`, `renderer_input_latency.py`, `renderer_low_tier_costs.py`, `renderer_md5r_conversion_contract.py`, `renderer_module_completion_safety.py`, `renderer_motion_blur_contract.py`, `renderer_mp_flat_items.py`, `renderer_msaa_cvar_safety.py`, `renderer_native_ui_output.py`, `renderer_pbr_materials.py`, `renderer_pbr_probe_prefilter_contract.py`, `renderer_picmip_policy.py`, `renderer_player_visibility.py`, `renderer_presentmon.py`, `renderer_render_thread_contract.py`, `renderer_render_thread_runtime.py`, `renderer_scaled_scene_presentation.py`, `renderer_screenshot_readback.py`, `renderer_selection_startup.py`, `renderer_settings_reports.py`, `renderer_shadow_alpha_fallback_contract.py`, `renderer_shadow_cache_worlds.py`, `renderer_shared_domain_targets.py`, `renderer_show_shadows_color_contract.py`, `renderer_silhouette_edges.py`, `renderer_snapshot_copy.py`, `renderer_special_effect_snapshot.py`, `renderer_supersampling_safety.py`, `renderer_temporal_presentation.py`, `renderer_texture_filter.py`, `renderer_upload_storage.py` (`--mutations`), `renderer_vid_restart_route.py`, `renderer_vulkan_decal_compatibility.py`, `renderer_vulkan_gui_residency.py`, `renderer_vulkan_gui_upload.py`, `renderer_vulkan_material_cache.py`, `renderer_vulkan_material_resources.py`, `renderer_vulkan_md5r_compatibility.py`, `renderer_vulkan_probe_safety.py`, `renderer_vulkan_static_geometry.py`, `renderer_vulkan_world_interaction_compatibility.py`, `validation/gpu_skinning_evidence.py` (`--self-test`), `video_capture_contract.py`, `vk_display_color_mapping.py`, `vk_display_color_mapping_capture.py` (`--self-test`), `vk_display_color_mapping_shader_pin.py`, `vk_shader_header_pin.py`, `vk_temporal_resolve_shader_pin.py`.

**Interface: retained, legacy GUI, menus and settings** (82): `choice_gui_value_contract.py`, `gui_clipping_contract.py`, `gui_expression_storage.py`, `gui_initial_save_state.py`, `gui_state_debug_log_contract.py` (`--mutations`), `gui_transition_operand_contract.py`, `key_bind_presentation.py`, `list_window_selection_contract.py`, `loading_continue_input.py`, `loading_pacifier_pacing.py`, `loading_pacifier_reentry_contract.py`, `loading_wipe_capture_crop_contract.py`, `menu_controller_navigation.py`, `pure_expanded_loadscreen_contract.py`, `settings_configuration_persistence.py`, `system_console_presentation.py`, `system_settings_archive_policy.py`, `ui_background_cursor.py`, `ui_capture_display_device.py`, `ui_capture_display_settings.py`, `ui_capture_managed.py`, `ui_capture_settings_recovery.py`, `ui_capture_system_settings.py`, `ui_choice_scroll_interaction.py` (`--mutations`), `ui_controller_menu_pump.py`, `ui_cursor_state_safety.py`, `ui_display_settings_fixture.py`, `ui_document_canvas.py` (`--repository .`), `ui_document_edit.py` (`--mutations`), `ui_embedded_icons.py`, `ui_engine_thread.py`, `ui_event_delivery.py`, `ui_focus_reveal.py`, `ui_generated_font_precache.py`, `ui_generated_images.py`, `ui_inventory_revision.py`, `ui_legacy_expression.py` (`--mutations`), `ui_legacy_feedback.py`, `ui_legacy_import.py`, `ui_legacy_inventory.py`, `ui_legacy_observation.py` (`--mutations`), `ui_list_selection_safety.py`, `ui_managed_native_owner.py`, `ui_manager_lifecycle.py`, `ui_native_collection_coordinator.py`, `ui_native_text_collection.py`, `ui_native_text_document.py`, `ui_native_text_editor.py`, `ui_number_clipboard.py`, `ui_number_drafts.py`, `ui_number_native.py`, `ui_performance_presets.py` (`--mutations --adjacent`), `ui_popup_placement.py` (`--mutations`), `ui_presentation_bridge.py`, `ui_rendering_settings.py`, `ui_requirement_acceptance.py`, `ui_requirement_archive.py`, `ui_retained_adapter.py`, `ui_retained_atlas.py`, `ui_retained_hud_state.py`, `ui_retained_input.py`, `ui_retained_layer_pool.py`, `ui_retained_resource_lifecycle.py`, `ui_retained_state_sources.py`, `ui_scrollbar_interaction.py` (`--mutations`), `ui_session_test_gui.py`, `ui_settings_automatic.py`, `ui_settings_decimal_precision.py`, `ui_settings_display_service.py`, `ui_settings_effect_journal.py`, `ui_settings_exact_values.py` (`--mutations`), `ui_settings_service.py`, `ui_stock_level_load.py`, `ui_system_display.py`, `ui_system_settings_host.py`, `ui_text_edit_model.py`, `ui_text_input.py`, `ui_text_owner.py`, `ui_window_state_safety.py`, `windows_text_collection_bridge.py` (`--sdl-include` with paths; `--list` shows them), `windows_text_session.py` (`--sdl-include` with paths; `--list` shows them), `windows_text_store.py`.

**Input, windowing and the platform layer** (79): `android_async.py`, `android_basepath.py`, `android_console_input.py`, `android_document_export.py`, `android_document_source.py`, `android_host_storage.py`, `android_interface_setup.py`, `android_lifecycle.py`, `android_private_export.py`, `android_retail_import.py`, `android_savepath.py`, `android_setup_flow.py`, `android_setup_task.py`, `android_touch_controls.py`, `android_touch_input.py`, `android_touch_layout.py`, `android_touch_setup.py`, `android_window_lifecycle.py`, `event_disposition_storage.py`, `event_journal.py`, `linux_appimage_packaging.py`, `linux_arm64_ci_coverage.py`, `linux_arm64_cross_compile.py`, `linux_arm64_source_portability.py`, `linux_dedicated_server_smoke_contract.py`, `linux_dedicated_stock_map_smoke_contract.py`, `linux_gui_presentation_defaults.py`, `linux_highdpi_mouse.py`, `linux_metadata_fuzz.py`, `linux_physical_host_evidence.py`, `linux_physical_host_evidence_contract.py`, `linux_pk4_legacy_tools.py`, `linux_sanitizer_ci.py`, `linux_sanitizer_source_contract.py`, `linux_sdl3_glew_loader.py`, `linux_vsync_support.py`, `linux_wayland_build_contract.py`, `macos_apple_gl21_arb2_corridor.py`, `macos_dedicated_server_smoke_contract.py`, `macos_gamelibs_alignment.py`, `macos_metal_bridge.py`, `macos_moltenvk_policy.py`, `macos_native_backend_containment.py`, `macos_native_backend_guard.py`, `macos_openal_provider_policy.py`, `macos_package_robustness.py`, `macos_renderer_phase_breadcrumbs.py`, `macos_renderer_startup_guard.py`, `macos_sdl3_backend_guard.py`, `macos_shadow_policy.py`, `macos_static_policy.py`, `macos_universal2_runtime.py`, `native_event_disposition.py`, `native_event_retirement.py`, `native_glx_shutdown.py`, `native_input_driver.py` (`--mutations`), `native_input_facts.py`, `native_input_lifecycle.py`, `native_input_route.py`, `native_input_terminal.py`, `native_queue_batch.py`, `posix_memory_management.py`, `posix_monotonic_time.py`, `posix_network_resolution.py`, `posix_thread_shutdown.py`, `presentation_clock_ownership.py`, `presentation_hf_contract.py` (`--mutations`), `sdl3_clipboard_status.py`, `sdl3_input_coalescing.py`, `sdl3_input_disposition.py`, `sdl3_input_parity.py`, `sdl3_multidisplay_windowing.py`, `sdl3_native_fence.py`, `sdl3_settings_placement.py`, `sdl3_strict_window.py`, `sdl3_text_provenance.py`, `sdl3_wayland_mode_contract.py`, `steam_deck_support.py`, `sys_event_queue_ownership.py`.

**Network, multiplayer and demos** (29): `async_client_frame_contract.py`, `async_client_resume.py`, `async_drop_client_contract.py`, `async_rcon_verify_contract.py` (`--mutations`), `async_session_command_contract.py`, `async_usercmd_window_contract.py`, `campaign_demo_contract.py`, `chat_history.py`, `demo_playback.py`, `endpoint_loopback.py`, `master_protocol.py`, `mp_client_combat_effects.py`, `mp_client_prediction_state.py`, `mp_server_discovery.py`, `mp_view_decoder.py`, `mvd_recording_failure_contract.py`, `mvd_recovery_contract.py`, `mvd_storage_budget.py`, `network_channel_backlog_state.py`, `network_fragment_state.py`, `network_impairment_contract.py`, `network_impairment_state.py`, `network_ipv4_support.py`, `network_ipv6_support.py`, `network_security.py`, `oob_reply_budget_state.py`, `oob_reply_contract.py`, `voice_capture_lifecycle.py`, `voice_transport.py`.

**Sound, effects, maps and tools** (34): `aas_compiler_contract.py`, `aas_liquid_area_state.py`, `aas_settings_contract.py`, `audio_center.py` (`--library`, `--output` with paths; `--list` shows them), `audio_decode_budget.py`, `audio_memory.py`, `audio_memory_class.py`, `audio_mod_reverb.py` (`--library`, `--output` with paths; `--list` shows them), `audio_payload_restore.py`, `audio_stream_budget.py`, `audio_streaming.py`, `audio_subtitles.py`, `bse_retail_parity.py`, `dmap_optimizer_zero_area.py`, `dmap_patch_texture_groups.py`, `dmap_render_geometry_lifecycle.py`, `dmap_sky_areas.py`, `dmap_tjunction_slivers.py`, `dmap_vertex_sharing.py`, `level_load_cache.py`, `lightgrid_bake_autoquit.py`, `lightgrid_bake_contract.py`, `lightgrid_map_identity.py`, `openal_device_pause.py`, `openal_ogg_decode_contract.py`, `openxr_lifecycle.py`, `openxr_vr_contract.py`, `sound_recovery.py`, `sound_resampler.py` (`--library`, `--require-provider`, `--output` with paths; `--list` shows them), `sound_retail_reverb_contract.py`, `sound_screen_shake.py`, `sound_settings.py`, `sound_vr_hrtf.py`, `ttf_font_integrity.py`.

**Savegames, campaigns and the game modules** (14): `archived_settings_across_modules.py`, `campaign_chapters.py`, `game_module_completion_safety.py`, `lang_table_encoding.py`, `save_codec.py`, `savegame_corruption_contract.py`, `savegame_durability.py`, `savegame_pointer_width_safety.py`, `savegame_restore_matrix.py` (`--self-test`), `savegame_restore_recovery.py`, `savegame_v3_contract.py`, `startup_language_override.py`, `untrusted_file_bounds.py`, `weapon_wheel_time_scale.py`.

**Core library, file system, build and repository** (43): `base64_input_safety.py`, `clang_tidy_input_safety.py`, `cmdargs_append_contract.py`, `console_completion_contract.py`, `console_input_contract.py`, `decl_checksum_stability_contract.py`, `docs_link_integrity.py`, `durable_file.py` (`--mutations`), `fatal_error_startup_safety.py`, `filesystem_case_segments.py`, `filesystem_duplicate_pak_contract.py`, `filesystem_find_file_contract.py`, `filesystem_length_probe_contract.py`, `filesystem_mod_manifest.py`, `filesystem_write_qpath_safety.py`, `idstr_input_safety.py`, `idstr_last_color_code.py`, `in_game_difficulty_restart.py`, `lexer_input_safety.py`, `lexer_peek_contract.py`, `log_write_failure.py`, `module_only_render_geo_lifecycle.py`, `opend3_filesystem_policy.py`, `opend3_pure_pack.py`, `opend3_runtime_branding.py`, `opend3_tool_branding.py`, `openurl_security.py`, `packaging_safety.py`, `parallel_job_system.py`, `parser_include_paths_contract.py`, `performance_preset_check.py`, `pinned_archive_headers.py`, `preprocessor_macro_safety.py`, `pure_image_cache_eviction_contract.py`, `pure_level_load_cache_contract.py`, `release_tooling_safety.py`, `repository_path_portability.py`, `source_charset_integrity.py`, `suite_inventory.py`, `update_manifest_tool.py`, `validation_hardening.py`, `vscode_fast_build.py`, `wrap_sources.py`.

### Native suite (209 tests)

Configured with `-Dbuild_native_tests=true` and run by `meson test`; the `push`
and `pr` profiles build it in their own directory. Each test builds engine
code from its own sources, so none needs a game, a window or Doom 3's data.
They cover the image codecs (PNG, BC6H, BC7) and the render-demo block
container, idLib containers, dictionaries, command arguments, bit messages,
the compressor and the cryptographic hashes, the in-memory file, savegame
checkpoints and durable commits, the level-load cache and pipeline, the job
system, the retained interface's runtime (documents, layout, text input and
editing, number fields, settings transactions and journals, scrolling,
choice lists and pop-ups, focus, Windows text services), controller look,
gyro, aim-assist maths and the device roster, presentation pacing, clocks
and interpolation, the renderer's post-processing, lighting, shadow and
probe-atlas cores and its frame and render-thread contracts, sound reverb,
dialogue, output recovery, memory trimming and capture, voice packets, the
updater core and its helper, OpenXR's lifecycle and maths, the Android
host's path and lifecycle fixtures, the material compiler, the ARB
translator, the level editor's document and authoring code, and the Python
checks that drive a native fixture. Of upstream's suite, the tests of its
game library and of its Quake 4 retained documents (screens, HUDs, scopes,
SYSTEM rows) are gone; see "Retired".

### Runtime checks (4)

- `windows_dedicated_server_smoke.py`: the staged dedicated server starts headless from the Doom 3 install, loads `game/mp/d3dm1` and quits; no window (Windows only)
- `controller_runtime.py`: one client with a hidden window, no sound and no mouse, on `game/alphalabs1`: SDL virtual controllers drive openD3's button layouts, controller hand-over, battery notices, stick turn rates, the gyro and the pause on a lost pad
- `audio_asset_inventory.py`: inventories the speech shaders in Doom 3's packs and writes the caption-pack template (roadmap GAME-09); it fails only when it finds no packs
- `audio_dialogue_coverage.py`: classifies every Doom 3 speech shader by the engine's dialogue rule (`sound/vo`) and fails on a gap

`controller_runtime.py`'s turn-rate and gyro scenarios measure against real
time, so run them on a machine with no other openD3 client busy: on 29
November they came out up to 9% off while another session's client was
running, and within 1% of the expected rates without it.

## Pending

These are not in the passing set and not retired:

- `android_build.py`: roadmap PLAT-03: adapted to openD3, and fails on two defects in the Android host: `PackageStorage.java` requires `pak1.pk4`, which openD3 does not ship, and `LauncherActivity.java` calls `openD3Activity.headsetBuild()`, which upstream's Quest change added and the renamed activity lacks
- `campaign_runtime.py`: the campaign run of roadmap PLAY-01 (closed; see "Verified" in the rebase record): one launch plays all 27 maps in about 22 minutes with a window parked off the desktop, so it is run by hand, not by a profile
- `content_pack_release_tests.py`: roadmap PLAT-04: tests the release packager, installer and update archives, which still expect upstream's `pak1.pk4` light-grid pack and GitHub release workflow
- `material_constant_registers_contract.py`: an engine inconsistency: the material parser (from openPREY) makes `fragmentPrograms` varying and adds Prey's `scopeView`, `spiritWalk`, `shuttleView`, `parm12` and `distance` registers, while the runtime self-test (from openQ4) expects `fragmentPrograms` folded to a constant, as id's Doom 3 does
- `performance_cvar_defaults.py`: roadmap GFX-03: checks the performance baselines (`docs/dev/performance-cvar-defaults.json`), which are to be declared for Doom 3
- `performance_suite.py`: roadmap GFX-03: it drives its scenarios with upstream's `g_autoExecAfterMapLoad` and `benchmarkViewSweep`, and its baselines name Quake 4 maps
- `renderer_budget_contract.py`: roadmap GFX-03: the per-map renderer budgets, which name Quake 4 maps until Doom 3 budgets are declared
- `renderer_gles_symbol_closure.py`: roadmap PLAT-03: the OpenGL ES module calls `R_ARBProgramUsesInteractionInputs` and `R_LoadARBProgramsForStartup`, which live only in `draw_arb2.cpp`, excluded from that module; openPREY's `gles_Backend.cpp` has stubs that openD3's lacks
- `renderer_vulkan_shadow_compatibility.py`: a merge gap: the `d8aacfccc` sync did not bring upstream's shadow-map shader changes into `content/baseod3/pak0/glprogs` (`dof.fs` and `dof.vs` are missing, `shadow_interaction.*` and `shadow_point_interaction.fs` are stale), which need a three-way merge with openD3's stock-specular site
- `server_browser_contract.py`: a Game Browser defect: `ServerScan.cpp` filters on Quake 4's game types ("DM", "Arena CTF" and so on; id's list is Deathmatch, Tourney, Team DM, Last Man, CTF) and labels them with 16 Quake 4 string ids that no Doom 3 or openD3 table defines
- `tools/validation/renderer_budget_contract.py`: roadmap GFX-03: the per-map renderer budgets, which name Quake 4 maps until Doom 3 budgets are declared
- `tools/validation/renderer_per_map_budgets.json`: roadmap GFX-03: the per-map renderer budgets, which name Quake 4 maps until Doom 3 budgets are declared
- `ui_document_canvas_mutations.py`: needs the result directory of a `ui_document_canvas.py --view` run and about 50 minutes of compiles for its 30 mutants; 8 were run and caught. Not wired into the runner yet

## Retired

Each retired script was deleted. The reasons fall into three kinds: the script
tested Quake 4 or Prey maps, assets or content; it tested upstream's
SDK-licensed game library, which openD3 does not have (openD3's game library
is id's GPL Doom 3 code); or it tested a feature, document or tool openD3
removed. Upstream's versions stay in openQ4's history.

385 scripts, by what they tested:

### Savegames, campaigns and game code (58)

| Script | Reason |
| --- | --- |
| `ai_medic_approach_watchdog.py` | Tests the rvAIMedic::TakePatient/State_Medic approach watchdog (Quake 4 medic/tech AI, src/game/ai/AI_Medic.cpp; hangar1's Tech Li), which Doom 3's game does not have |
| `airdefense_performance.py` | Fullscreen 150 FPS qualification on Quake 4's game/airdefense1 with the Remastered HUD (guis/hud/remastered_marine.rui) |
| `airdefense_performance_contract.py` | Negative controls for airdefense_performance.py's Quake 4 airdefense1/Remastered HUD evidence; retires with it |
| `arena_campaign.py` | Pins the Quake 4 Arena ladder's content (arena/opend3_campaign.cfg of stock Quake 4 MP maps and bot roster, botfiles/characters, arena_menu.gui, arena_pause.gui, summary.gui) that openD3 does not ship |
| `arena_campaign_presentation_contract.py` | Arena match presentation in upstream's src/game/mp (GameState.cpp, RoundGameState.cpp, RoundModes.h); file is marked Quake 4 SDK EULA |
| `arena_decided_result.py` | Pins game_mp's PublishArenaCampaignDecidedResult/ui_arenaDecidedResult in upstream's MultiplayerGame.cpp, the half of the Arena handoff Doom 3's game lacks |
| `arena_restart_in_place.py` | Pins ArenaCampaignRestartAuthorized and the Arena restart guard in upstream's MultiplayerGame/Game_local/Player; Doom 3's game has no Arena |
| `arena_sound_pause.py` | Compiles idMultiplayerGame::UpdateArenaSoundPause from upstream's MultiplayerGame.cpp, which Doom 3's game does not have |
| `arena_sound_runtime.py` | Runtime Arena pause/result probe (campaignSelect arena) that needs game_mp's Arena match layer and an Arena ladder; Doom 3's game has neither |
| `arm64_abi_contract.py` | Pins upstream's SDK-game 64-bit port (IDCLASS_ALLOC_HEADER_SIZE/idClass_AllocBlock, idEvent_ReadIntPtr and legacy event layouts, intptr_t script types); openD3's Doom 3 port is a different one; file is marked Quake 4 SDK EULA |
| `campaign_scope.py` | The Awakening expansion's class substitutions and campaign isolation (GetAwakeningContentInfo, src/game/awakening, q4xbase), removed from openD3 |
| `campaign_selection_runtime.py` | Runtime discovery and switching of the Awakening campaign (q4xbase, AWAKENING_MAPS, def/q4xdamage.def) and Arena; needs --retail/--awakening Quake 4 installs |
| `campaign_split_state_transition.py` | Pins Quake 4's mcc_2 -> storage1/storage2 -> tram1 split-map transition (entityFilter first/second) in renderer_gameplay_benchmark.py and an entityFilter target_endlevel; Doom 3 has no split maps |
| `checkpoint_performance.py` | Checkpoint phase timing and round trip on Quake 4's game/airdefense1 at the Quality preset (imports airdefense_performance) |
| `client_entity_registration.py` | Compiles idGameLocal::RegisterClientEntity/UnregisterClientEntity for rvClientEntity (Quake 4 client entities) from upstream's Game_local.cpp |
| `clip_empty_model_behavior.py` | Executes upstream's idClipModel::HasCollisionModel filter in idClip::GetTraceClipModels, which Doom 3's Clip.cpp lacks; also imports the removed awakening_gameplay_contract |
| `clip_owner_behavior.py` | Executes upstream's out-of-line idClipModel::SetOwner/GetOwner owner lifetime; Doom 3's are inline in Clip.h with id's restore; also imports the removed awakening_gameplay_contract |
| `game_class_allocator_alignment.py` | Pins upstream's SDK-game idClass allocator (IDCLASS_ALLOC_HEADER_SIZE, Mem_Alloc16) and its docs/dev/release-completion.md ARM64 note; Doom 3's Class.cpp keeps id's allocator |
| `game_regression_suite.py` | Runs the inventory of upstream SDK game-library regressions (docs/dev/game-test-coverage.json, 83 historical tests), which openD3 does not have |
| `game_type_module_selection.py` | Pins upstream's game library (src/game/mp/GameTypes.cpp mpGameTypeInfoTable/si_gameTypeArgs, GAME_API_VERSION 66, its two-phase Game_local shutdown) and openPREY's one-module rule |
| `generated_animation_cache.py` | Pins upstream's generated MD5 animation cache in its game (idMD5Anim::LoadGeneratedAnim, g_useGeneratedAnimCache in anim/Anim.cpp) and its guide docs/user/level-load-cache.md; Doom 3's game has none |
| `german_localization_smoke.py` | Wrapper for localization_smoke.py's German case, which launches Quake 4's game/airdefense1 and mp/q4dm1 |
| `localization_smoke.py` | Launches Quake 4's game/airdefense1 and mp/q4dm1 from a Quake 4 install and drives Quake 4's main-menu language chooser and Match Control; openD3's menus have no language chooser |
| `map_entity_strings.py` | .ent/.entx entity strings are applied by upstream's game (mapFile->ApplyEntityStringFiles after collision load in its Game_local.cpp); Doom 3's game never calls it, and its guide docs/user/map-entity-strings.md is gone |
| `medic_yield_behavior.py` | Executes idAI::RequestMoveAside and rvAASFindGoalOutOfRange (Quake 4 medic AI) from upstream's AI.cpp/AAS_Find.cpp; also imports the removed awakening_gameplay_contract |
| `monster_hit_materials.py` | Spawns Quake 4's monster_berserker, monster_strogg_marine and monster_gladiator on game/airdefense1 and reads q4base's effects/weapons/machinegun/impact_flesh.fx |
| `player_air_readout_state.py` | Upstream game's MP air readout (src/game/PlayerAirReadout.h, EVENT_AIR_READOUT, ServerWriteServerDemoSnapshot); Doom 3's game has none |
| `push_teleport_contract.py` | Pins upstream's SDK-game teleport guard in idPush::ClipTranslationalPush (for Quake 4's mcc_landing ship), absent from Doom 3's Push.cpp; file is marked Quake 4 SDK EULA |
| `rigid_body_recovery_diagnostics.py` | Pins upstream's SDK-game rigid-body diagnostics (DropToFloorAndRest 'forcing rest' DPrintf, SetClipModel inertia clamp), which Doom 3's Physics_RigidBody.cpp does not have |
| `savegame_cross_load.py` | Cross-platform legs for upstream game's portable stamped payload (version 5, wire ABI le64-portable1) on Quake 4 maps; Doom 3's game writes the unstamped payload, which loads only in the build that wrote it |
| `savegame_gui_layout_contract.py` | Pins Quake 4's serialized GUIs (hud.gui, hud_strogg.gui, wristcomm, vehicle HUDs, weapon scopes, the Awakening's HUDs) and their guis/savecompat revisions, none of which openD3 ships, read by upstream's ReadUserInterfaceRevision |
| `savegame_raw_inventory.py` | Inventory of upstream SDK-game raw save calls by roadmap Q4-06 stage (payload v5 legacy readers, vehicle/VehicleDriver.cpp); Doom 3's trees write the original unstamped payload, so the manifest would have to be written anew |
| `savegame_restore_af.py` | Fault-injects upstream's hardened idAF/idAFBody/idAFConstraint restores (owner argument, validated counts); its fixture does not compile against Doom 3's AF.cpp/Physics_AF.cpp |
| `savegame_restore_animation.py` | Executes upstream's rvStateThread/stateParms_t/stateCall_t restores and owner-taking idAnimState/IK restores, which Doom 3's Actor.cpp and IK.cpp do not have |
| `savegame_restore_bindings.py` | Needs upstream's idRestoreGame::PrepareMapShutdown and idEntity::PrepareFailedRestoreShutdown/RestoreBindingLinks/ValidateRestoredBindings; its fixture does not compile against Doom 3's Entity.cpp |
| `savegame_restore_classes.py` | Needs upstream's idScopedUnrestoredObjectCleanup/SaveGame_DeleteUnrestoredObjects around idRestoreGame::CreateObjects; openD3's failed restore uses its own idRestoreGame::Abandon |
| `savegame_restore_cleanup.py` | Needs upstream's object-ownership tracking in idRestoreGame::CreateObjects (BeginObjectOwnership, TrackObject), which Doom 3's SaveGame.cpp lacks |
| `savegame_restore_cleanup_runtime.py` | Runtime probe that rewrites upstream's stamped payload (OQ4S/OQ4I markers, le64-portable1) of a Quake 4 save from a q4base install; Doom 3's payload is unstamped |
| `savegame_restore_events.py` | Needs upstream's idEvent restore layout (EVENT_ARG_ALIGNMENT, idEvent_GetLegacyArgLayout legacy converters); Doom 3's Event.cpp carries openD3's own trace-argument fix instead |
| `savegame_restore_gui.py` | Compiles upstream's hardened idRestoreGame::ReadUserInterface admission; its fixture does not compile against Doom 3's SaveGame.cpp |
| `savegame_restore_identity.py` | Needs upstream's GameLocal_RestoreEntityTable and rvClientEntity::Restore identity reads |
| `savegame_restore_movers.py` | Needs upstream's idRestoreGame::PrepareMapShutdown and idMover_Binary::PrepareFailedRestoreShutdown |
| `savegame_restore_physics.py` | Requires every physics restore to go through upstream's owner entry point (idRestoreGame::ReadPhysicsObject, owner-checked contacts); Doom 3's AF.cpp restores its physics directly |
| `savegame_restore_recovery_runtime.py` | Runtime fixtures that edit upstream's stamped payload class table (OQ4S) and rvClientEntity records of a Quake 4 save |
| `savegame_restore_render_handles.py` | Needs upstream's client entities (src/game/client/ClientModel.cpp) and hardened render-handle restores |
| `savegame_restore_resources.py` | Executes upstream's resource transactions in idInventory, rvVehiclePart, rvVehiclePosition and rvPhysics_Particle restores; Doom 3's game has no vehicles and id's idInventory::Restore |
| `savegame_restore_spawn_refs.py` | Needs upstream's client entity table (src/game/client/ClientEntity.h) and its typed weak-pointer restores |
| `savegame_restore_threads.py` | Needs upstream's idThread::RestoreOwnedThread/ValidateRestoreOwnership and idAnimated::PrepareFailedRestoreShutdown |
| `script_vm_conformance.py` | Loads a retail Prey map (e.g. game/feedingtowera) over prey_main.script with the fixture content/baseod3/dev/script/opend3_vm_conformance.script, which is gone; imports the removed prey_map_load_condump_audit |
| `sp_turbo_weapon_wheel.py` | Executes upstream's turbo/reload code in its weapon classes (weapon/WeaponRocketLauncher.cpp, WeaponShotgun.cpp) and its radial wheel (gamesys/WeaponWheel.inl, WeaponWheelLegacy.inl) |
| `stock_aas_availability.py` | Audits Quake 4's retail AAS files in q4base (tram1b.aas32, mcc_1.aas48 as navigation-free compiles) and pins upstream's idAI::SetAAS warning in ai/AI_Move.cpp |
| `turbo_lift_runtime.py` | Runs Quake 4's hangar1 Viper Squad lift (map_hangar1::viperToLift) in a client |
| `turbo_scripted_movers.py` | Pins upstream game's turbo-mode mover exemption (openD3_TurboMoversActive in Mover.cpp hangar1); Doom 3's Mover.cpp has no turbo mode |
| `vehicle_hud.py` | Executes upstream's vehicle HUD updates (src/game/vehicle/Vehicle*.cpp); Doom 3 has no vehicles |
| `vehicle_sound_contract.py` | Occupied-vehicle looping sounds in upstream's src/game/vehicle; file is marked Quake 4 SDK EULA |
| `weapon_gui_event_queue_contract.py` | RvWeapon::UpdateGUI's queued view-GUI events (Quake 4 weapons) |
| `weapon_wheel_behavior.py` | Executes upstream's radial wheel and quick chat (gamesys/WeaponWheel.inl, WeaponWheelLegacy.inl, QuickChat.inl); openD3's pentagram wheel is src/game/WeaponWheel.cpp |
| `weapon_zoom_view_alignment.py` | Zoom-scope yaw in upstream's Quake 4 weapon classes (weapon/WeaponMachinegun.cpp and the other scoped weapons) |

### Platforms, packaging and release (33)

| Script | Reason |
| --- | --- |
| `android_device_qualification.py` | Runs Quake 4's hangar1, hangar2, mcc_landing, airdefense1, convoy1, process1 and mp/q4dm1 on a device, driven by upstream's g_autoExecAfterMapLoad and addbot |
| `android_emulator_smoke.py` | Plays Quake 4's game/hangar1, game/airdefense1 and mp/q4dm1 (recorded Q4DM1 spawn poses) from a q4base install, driven by upstream's g_autoExecAfterMapLoad |
| `android_retail_data.py` | Checks the Android host's Quake 4 retail verifier (RetailData.java: Quake 4's pak001-pak025/q4cmp/zpak CRCs, q4base folder, game000-game300 code paks) |
| `content_pack_split_smoke.py` | Needs Quake 4's q4base install and mp/q4dm1; it also drives the client with upstream's g_autoExecAfterMapLoad and expects a pak1 light-grid pack openD3 does not have |
| `content_pack_status_smoke.py` | Launches against openQ4's `pak1.pk4` light-grid pack layout and release URL, which openD3 does not have |
| `gamelibs_layer_staging.py` | Tests upstream's GameLibs layer staging (tools/build/stage_gamelibs.py --layer, game_layer.py, the gamelibs_staging helper), which openD3 removed when the game library moved in-tree |
| `linux_arm64_release_evidence.py` | Tests upstream's Linux ARM64 release-evidence binding (verify_linux_arm64_release_evidence.py, docs/dev/linux-arm64-first-class-evidence.toml) for a release lane openD3 does not have |
| `linux_dedicated_server_smoke.py` | Its asset-free start needs upstream's game cvar g_allowAssetlessStartup; Doom 3's game has none and loads script/doom_main.script at init |
| `linux_dedicated_stock_map_smoke.py` | Runs Prey's game/dmroadhouse from a retail Prey (2006) install |
| `linux_packaging_guidance.py` | Checks upstream's Linux packaging and audit-status documents (BUILDING.md Linux section with Prey source paths, docs/dev/platform-support.md, openPREY's prey-rebase/status-ledger.md, release-completion.md) and workflows |
| `linux_wayland_stock_sp_smoke.py` | Plays Prey's game/roadhouse from a retail Prey (2006) install and saves/loads through upstream's g_autoExecAfterMapLoad |
| `linux_wayland_stock_sp_smoke_contract.py` | Only checks the Prey stock-SP runner (game/roadhouse), the workflows and validation entries that ran it, and openPREY's status ledger |
| `macos_dedicated_server_smoke.py` | Its asset-free start needs upstream's game_mp module and g_allowAssetlessStartup cvar, and it fakes Quake 4's q4base/pak001.pk4 |
| `macos_evidence_plumbing.py` | Checks upstream's macOS sign-off evidence documents and plumbing (macos-signoff-evidence.md, macos-vm-testing-workflow.md, archived plan, release-completion.md, workflows) |
| `macos_evidence_recording.py` | Tests upstream's macOS sign-off evidence recorder against docs/dev/macos-signoff-evidence.md, which openD3 does not have |
| `macos_intel_ci.py` | Checks upstream's macOS Intel CI corridor (commit, push, manual-release and universal2-candidate workflows, macos-support-matrix-policy.md, release notes) |
| `macos_local_validation_track.py` | Checks upstream's no-macOS-runtime validation track (docs/dev/macos-local-validation-track.md, archived plan, v0.6.5 notes, macos-debug workflow) |
| `macos_matrix_policy.py` | Checks upstream's macOS support-matrix policy and evidence documents (macos-support-matrix-policy.md, platform-support.md, macos-signoff-evidence.md, archived plan) and workflows |
| `macos_package_policy.py` | Checks upstream's macOS package-layout/release-policy, signoff and VM-workflow docs and manual-release.yml, none of which openD3 has |
| `macos_renderer_backend_policy.py` | Checks upstream's macOS renderer/backend policy doc, platform/build docs, release workflows and plan status; only four Meson warning strings would remain |
| `macos_sanitizer_ci.py` | Checks upstream's macos-sanitizer.yml workflow, its wiring and the macOS plan/release docs |
| `macos_signoff_archive.py` | Tests upstream's macOS runtime-signoff evidence validator (tools/macos/validate_signoff_archive.py), whose fixtures are Quake 4 runs (q4base PK4s, mp/q4dm1, game_mp) |
| `macos_support_claim_policy.py` | Checks upstream's macOS/ARM64 support-tier wording in README, release-completion, curated release notes, plan docs and workflows |
| `macos_support_intake.py` | Upstream's macOS support-data intake lane (support-data docs, plan status, workflows, collector packaging); the collector check expects 'q4base' wording |
| `macos_symbolication_policy.py` | Upstream's macOS dSYM symbol-archive release lane (manual-release.yml, macos-symbolication.md, plan status, CI) |
| `macos_universal2_assembly.py` | Upstream's macOS universal2 release assembly (tools/build/assemble_macos_universal2.py); its fixtures stage The Awakening's q4xbase layer |
| `macos_universal2_release_candidate.py` | Checks upstream's macos-universal2-candidate.yml workflow and the universal2 design/release docs |
| `opend3_rebase_contract.py` | OpenPREY's rebase contract: needs docs/dev/prey-rebase catalogs and ledger, and pins openPREY choices |
| `p0_governance_evidence.py` | Needs upstream's source-provenance manifest (docs/dev/source-provenance-manifest.json), its provenance/capability-matrix docs and workflows, removed with openQ4's documentation; its file counts describe upstream's tree |
| `release_archive_formats.py` | Upstream's Linux release-archive lane (.tar.xz plus .tar.gz for ModDB) and manual-release.yml fast paths |
| `release_profile_runtime.py` | Runtime release-profile harness on Quake 4: retail Quake 4 PK4s (--basepath with q4base), game/airdefense1 and airdefense2, The Awakening's path in profiles |
| `validation/audit_source_provenance.py` | Needs upstream's docs/dev/source-provenance-manifest.json, removed with openQ4's documentation; its only user is p0_governance_evidence.py |
| `windows_dedicated_server_smoke_contract.py` | Pins the asset-free smoke runner's synthetic Quake 4 q4base/pak001.pk4, g_allowAssetlessStartup and game_mp module; another batch is re-targeting that runner at Doom 3's game/mp/d3dm1, so re-pinning it would be a new test |

### Sound, VR, effects and tools (42)

| Script | Reason |
| --- | --- |
| `audio_dialogue.py` | Launches Quake 4's `game/airdefense1` and drives it with upstream's `testRadioChatter` game command and `g_autoExecAfterMapLoad` |
| `audio_graphs.py` | Drives upstream's game command testRadioChatter and Quake 4's HUD radio graph on game/airdefense1 (retail vo_1_1_3_55_2) |
| `audio_memory_runtime.py` | Launches Quake 4's `game/airdefense1` and drives it with upstream's `testRadioChatter` game command and `g_autoExecAfterMapLoad` |
| `audio_output_recovery_runtime.py` | Launches Quake 4's `game/airdefense1` and drives it with upstream's `testRadioChatter` game command and `g_autoExecAfterMapLoad` |
| `audio_scene_audit.py` | Audits speech across Quake 4's campaign (game/airdefense1 to game/core2) and the Awakening's maps via upstream's g_autoExecAfterMapLoad and opend3_killHostiles |
| `audio_scene_audit_contract.py` | Unit-tests audio_scene_audit.py's log parsing and cfg plans, built on upstream's g_autoExecAfterMapLoad and kill-hostiles commands |
| `audio_subtitles_runtime.py` | The subtitle overlay it captures is drawn by upstream's game (GAME-09), fed by testRadioChatter on game/airdefense1 and the Awakening (q4xbase) |
| `audio_surround_endpoint.py` | Launches Quake 4's `game/airdefense1` and drives it with upstream's `testRadioChatter` game command and `g_autoExecAfterMapLoad` |
| `bse_lifecycle_runtime.py` | Probes Quake 4's stock effect effects/levels/convoy/weld_sparks through func_fx on game/airdefense1 |
| `level_editor_authoring.py` | Edits, rebuilds and plays Quake 4's game/airdefense1 from q4base (tactical AI, 12 Quake 4 languages) through upstream's g_autoExecAfterMapLoad |
| `level_editor_runtime.py` | Opens, edits and plays Quake 4's maps/game/airdefense1.map read from q4base, via upstream's g_autoExecAfterMapLoad |
| `levelshot_inventory.py` | Checks Quake 4's retail maps.def and raven_mappack.def levelshot tiles (tools/tests/data/retail_levelshot_mapdefs.tsv) and the Awakening campaign's sets; content_packs.json has no gfx/guis/loadscreens pack |
| `lightgrid_pack_load_test.py` | Loads the light-grid packs openQ4 ships in `pak1.pk4`; openD3 ships none |
| `openxr_lifecycle_runtime.py` | XR loss and recovery in Quake 4's game/storage1 and mp/q4dm1, using upstream's g_autoExecAfterMapLoad, g_openD3Storage1NoDropPodState and opend3_reportMPState |
| `openxr_objective_markers.py` | CTF and DeadZone objective markers on Quake 4's mp/q4ctf1 and mp/q4dz1, drawn by upstream's game (GAME-12) |
| `openxr_vr_controller_profiles_smoke.py` | Game actions per controller profile in Quake 4's game/airdefense1 need upstream's game-side VR hands (GAME-11) and g_autoExecAfterMapLoad |
| `openxr_vr_detection_smoke.py` | Its offer cases need the first-launch VR offer, which openD3 does not make (GAME-11), and it plays Quake 4's game/airdefense1 via g_autoExecAfterMapLoad |
| `openxr_vr_haptics_smoke.py` | Event haptics come from upstream's game (VREventPulse, testVRHaptics) in Quake 4's airdefense1 and the Awakening (q4xbase, weapon_goobgun) |
| `openxr_vr_hold_closeup.py` | Captures the hand-held view weapon, which only upstream's game poses (GAME-11) |
| `openxr_vr_menu_smoke.py` | Drives upstream's retained VR SETUP and Virtual Reality tab (retained_vr.py), which openD3's menus lack, in Quake 4's game/airdefense1 |
| `openxr_vr_mp_smoke.py` | VR deathmatch on Quake 4's mp/q4dm1 through upstream's game-side VR player and g_autoExecAfterMapLoad |
| `openxr_vr_playspace_smoke.py` | Play spaces checked in Quake 4's game/airdefense1 with a spawned vehicle_walker, through upstream's game-side VR body and g_autoExecAfterMapLoad |
| `openxr_vr_smoke.py` | Single-player VR in Quake 4's game/airdefense1 (machinegun, vehicle_walker) through upstream's game-side VR and g_autoExecAfterMapLoad |
| `openxr_vr_stereo_cost.py` | Measures stereo frame cost on Quake 4's game/airdefense1, where upstream's game renders both eyes (GAME-11), via g_autoExecAfterMapLoad |
| `openxr_vr_stereo_share_smoke.py` | Stereo sharing needs eyes drawn by upstream's game (GAME-11); runs Quake 4's game/airdefense1 via g_autoExecAfterMapLoad |
| `openxr_vr_temporal_smoke.py` | Per-eye temporal AA needs upstream's game scene chain per eye (GAME-11); runs Quake 4's airdefense1 and mp/q4dm8 |
| `openxr_vr_touch_smoke.py` | Fingertip presses on world GUIs are upstream game code (FindVRTouch) in Quake 4's airdefense2 and the Awakening's m04_prison |
| `openxr_vr_volumetric_smoke.py` | Per-eye volumetric lighting needs eyes drawn by upstream's game (GAME-11), on Quake 4's game/airdefense1 via g_autoExecAfterMapLoad |
| `openxr_vr_wall_clearance_smoke.py` | Hand-held shot clearance is upstream game code (ClearVRShot, Weapon.cpp), checked on Quake 4's game/dispersal |
| `openxr_vr_wrist_smoke.py` | Wrist displays are drawn by upstream's game (VRWristDisplay.cpp), on Quake 4's airdefense1/storage2, mp/q4dm1 and the Awakening |
| `performance_presets_smoke.py` | Built on openPREY's gameplay benchmark (Prey's map manifest) and Quake 4's `game/airdefense1`; GFX-03 will time the presets on Doom 3 |
| `presentation_interpolation_contract.py` | Pins upstream's SDK game presentation interpolation (rvClientEntity/ClientEffect, idPlayer presentation state in src/game/client), absent from Doom 3's game (GAME-01) |
| `presentation_look_runtime.py` | Samples upstream's g_presentationClockCapture (game-side interpolation, GAME-01) on Quake 4's airdefense1/airdefense2/tram1 and mp/q4dm1 with vehicles and bots |
| `presentation_reference_suite.py` | Only runs presentation_look_runtime.py's HF-07/HF-08 cases, which need upstream's game-side presentation capture |
| `presentation_reference_suite_test.py` | Unit-tests the aggregation of presentation_reference_suite.py, retired with the upstream-game harness it drives |
| `sound_distance.py` | Unit tests of the distance-attenuation launch harness (`sound_distance_runtime.py`), retired with it (Quake 4 maps) |
| `sound_distance_retail.py` | Unit tests of the retail distance comparison harness (`sound_distance_retail_compare.py`), retired with it (Quake 4's retail game) |
| `sound_distance_retail_compare.py` | Compares openD3 against retail Quake4.exe on Quake 4's game/hangar1 with Quake 4's looping shaders |
| `sound_distance_runtime.py` | Measures the authored distance curves of Quake 4 shaders (SHADERS) placed as speakers on Quake 4's game/hangar1 from q4base |
| `stock_asset_baseline.py` | Pins the Quake 4 retail baseline of tools/validation/stock_asset_baseline.py (q4base/pak001.pk4, q4mp/game300.pk4, mp/q4dm1) |
| `stock_media_fallbacks.py` | Pins Quake 4's missing-stock-media fallbacks (brown_bubble images, splash_big sound, the Awakening's a4x_tactical) that openD3 is removing (QA-04) |
| `validation/stock_asset_baseline.py` | Captures the retail baseline from Quake 4's q4base/q4mp PK4s on game/storage1 and mp/q4dm1 (Steam Quake 4 root default) |

### Multiplayer, network, demos and voice (49)

| Script | Reason |
| --- | --- |
| `chat_gameplay_smoke.py` | Runs Quake 4's mp/q4dm1 from a Quake 4 install (extracts q4base guis/mphud.gui and mpmsgmode.gui); drives it with upstream game's g_autoExecAfterMapLoad and opend3_assertMPClientActive, absent from openD3 |
| `mp_browser_smoke.py` | Joins a LAN server on Quake 4's mp/q4dm1; depends on upstream game's g_autoExecAfterMapLoad, opend3_reportMPState and opend3_assertMPClientActive, absent from openD3 |
| `mp_buying_rules_contract.py` | Pins upstream's SDK game buying rules (src/game/mp/Buying.cpp, mp/match/MatchRules.cpp, bots/Bot.cpp) and The Awakening's catalog; openD3's game has none |
| `mp_classic_grapple_contract.py` | Pins upstream's Classic ruleset grappling hook (src/game/mp/ClassicRules.cpp/.h, bots/BotCharacter.cpp); openD3's Doom 3 game has none |
| `mp_client_demo.py` | Pins client-view multi-view demo recording (MP-22), compiled out of openD3 behind gate D9 (OPEND3_ENABLE_MVD 0); also reads guis/demo_menu.gui, which baseod3 does not ship, and upstream game's PublishMVDMarkers |
| `mp_client_demo_smoke.py` | Runtime test of client-view MVD recording (gate D9, compiled out); on Quake 4's mp/q4dm1 with q4base; also imports mp_map_rotation_smoke, which no longer exists |
| `mp_control_smoke.py` | Exercises upstream game's Match Control and managed pauses (opend3_matchControl, opend3_reportMPState, MatchViewDecoder of src/game/mp/match); on Quake 4's mp/q4dm1 |
| `mp_damage_numbers_contract.py` | Pins upstream's multiplayer damage numbers (src/game/mp/HitFeedback.cpp, hud_damageNumber*); openD3's game has none |
| `mp_duel_queue_smoke.py` | Qualifies upstream game's managed Duel queue and forfeit (opend3_matchControl, MatchViewDecoder); needs installed Quake 4 assets and mp/q4dm1 |
| `mp_firing_view_capture.py` | Listen host on Quake 4's mp/q4dm1 with q4base; uses upstream game's bots (addbot, bot_pause), g_autoExecAfterMapLoad and opend3_reportMPState |
| `mp_gametype_selectability.py` | Pins upstream's data-driven game-type table (src/game/mp/GameTypes.cpp/.h); Doom 3's game types are fixed si_gameTypeArgs |
| `mp_instagib_contract.py` | Pins upstream game's Instagib modifier (si_instagib); neither openD3 game tree nor the engine declares it |
| `mp_lag_compensation_contract.py` | Pins upstream game's server-side lag compensation (idGameLocal::EstimateMPLagCompensation, weapon/WeaponGauntlet.cpp, WeaponLightningGun.cpp); Doom 3's game has none |
| `mp_lag_compensation_state.py` | Executes upstream game's lag-compensation state machine spliced from its Game_local.cpp (tools/tests/native/MpLagCompensationFixture.cpp); Doom 3's game has none |
| `mp_lan_reconnect_smoke.py` | Pure dedicated server on Quake 4's mp/q4dm1 with q4base paks; driven by upstream game's g_autoExecAfterMapLoad and opend3_reportMPState |
| `mp_liquid_air_smoke.py` | Upstream game's liquid physics and air readout (g_debugLiquid, game_mp module) on upstream's generated mp/liquid_lab, which openD3 does not ship; needs a Quake 4 q4base |
| `mp_liquid_effects_capture.py` | Upstream game's liquid splashes (g_debugLiquid, def/liquids_opend3.def, absent from content/baseod3) on upstream's mp/liquid_lab map; needs a Quake 4 q4base |
| `mp_liquid_swim_probe.py` | Upstream game's swimming and drowning (g_debugLiquid, in_movementProbe on its player physics) on upstream's mp/liquid_lab map; needs a Quake 4 q4base |
| `mp_master_smoke.py` | Dedicated server on Quake 4's mp/q4dm1 with q4base; upstream game's g_autoExecAfterMapLoad; also imports mp_map_rotation_smoke, which no longer exists |
| `mp_mod_admission_smoke.py` | Pure server on Quake 4's mp/q4dm1 that needs stock Quake 4 assets; driven by upstream game's g_autoExecAfterMapLoad and opend3_reportMPState |
| `mp_mvd_quota_smoke.py` | MVD storage quota and bounded recording, compiled out behind gate D9 (OPEND3_ENABLE_MVD 0); on Quake 4's mp/q4dm1 with q4base |
| `mp_mvd_seek_smoke.py` | Paused MVD seeks, compiled out behind gate D9; also uses upstream game's opend3_reportMPState/opend3_reportMPWorld and a q4base install |
| `mp_mvd_smoke.py` | Replays an MVD linked from upstream's match report (--match-report), compiled out behind gate D9; upstream game's opend3_reportMPState/opend3_reportMPWorld |
| `mp_path_mtu_soak.py` | Full match on Quake 4's mp/q4ctf1 with q4base; upstream game's bots (bot_minPlayers) and opend3_reportMPState |
| `mp_pause_lifecycle_smoke.py` | Managed match/round/arena pauses of upstream's game (MatchView.cpp in src/game/mp/match, via mp_series_smoke); on Quake 4's mp/q4dm1 and mp/q4tourney1 |
| `mp_pause_world_smoke.py` | Pauses against upstream game state (opend3_launchMPTestProjectile, opend3_reportMPWorld, src/game/mp/match/MatchView.cpp via mp_series_smoke); none exist in openD3 |
| `mp_predicted_hitscan_state.py` | Executes upstream game's predicted hit-scan bookkeeping spliced from its Game_local.cpp/Weapon.cpp (tools/tests/native/MpPredictedHitscanFixture.cpp); Doom 3's game has none |
| `mp_recording_ownership_smoke.py` | Manual/automatic MVD recording ownership in a BO1 series, compiled out behind gate D9; the series is upstream game's (mp_series_smoke) |
| `mp_remote_weapon_capture.py` | Listen host on Quake 4's mp/q4dm1 with q4base; upstream game's bots (addbot, bot_skill, bot_chat) firing Quake 4 weapons, opend3_reportMPState |
| `mp_retail_protocol_smoke.py` | Needs retail Quake 4 1.4.x (Quake4Ded.exe hosting q4dm1 under q4mp, Quake4.exe's challenge layout) to qualify refusing protocol 2.85 peers |
| `mp_roster_smoke.py` | Upstream game's roster invitation/review (opend3_matchControl, opend3_reportMPState); on Quake 4's mp/q4dm1 with stock Quake 4 assets |
| `mp_round_remote_smoke.py` | Round turnover and flag captures of upstream game's Clan Arena/Freeze Tag/Red Rover/CTF modes (opend3_reportMPState, opend3_assertMPClientActive); on Quake 4's mp/q4dm1 and mp/q4ctf1 |
| `mp_runtime_freshness.py` | Tests the staged-runtime freshness guard of upstream's multiplayer smokes (`mp_round_remote_smoke.py`), retired with them |
| `mp_series_smoke.py` | Managed series of upstream's game (MatchViewDecoder compiles src/game/mp/match/MatchView.cpp, absent); on Quake 4's mp/q4dm1 with q4base and its generated mp/oq4seriesrollback |
| `mp_tourney_smoke.py` | Four-player Tourney bracket of upstream's game with its bots (addbot, bot_pause); needs installed Quake 4 assets and mp/q4tourney1 |
| `mp_vote_security_contract.py` | Pins upstream SDK game's ready/vote/admin-message security (botManager, ServerCallPackedVote, VOTE_BUYING, mpmain.gui); 'Preserved from openD3-game; Quake 4 SDK EULA applies' |
| `mp_warmup_arsenal_contract.py` | Pins upstream game's si_warmupWeapons arsenal (src/game/mp/GameState.cpp); openD3's game has none |
| `mp_weapon_switch_contract.py` | Pins upstream game's rvWeapon (NoFireWhileSwitching, rvViewWeapon, WeaponLightningGun.cpp, rvWeaponShotgun); Doom 3's idWeapon has none of it |
| `mp_wsl_peer_smoke.py` | A staged Linux WSL server on Quake 4's mp/q4dm1 with q4base paks; upstream game's g_autoExecAfterMapLoad and opend3_reportMPState |
| `multiview_demo.py` | The versioned multi-view demo contract, compiled out behind gate D9 (OPEND3_ENABLE_MVD 0); its game wiring is upstream's src/game/mp/GameState.cpp and its docs (docs/*/multiview-demos.md) are not openD3's |
| `mvd_navigation_contract.py` | MVD 1.3 navigation (markers, keyframes, auto-track), compiled out behind gate D9; needs upstream's src/game/mp/MvdMarkers.h, DemoAutoTrack.h and Game.h ServerWriteServerDemoBaseline |
| `mvd_seek_debris_contract.py` | MVD seek handling in upstream's client moveables (src/game/client/ClientMoveable.cpp, BSE debris); MVD itself is behind gate D9 |
| `mvd_seek_weapon_state.py` | Compiles upstream's Quake 4 idPlayer::UpdateWeapon (SetWeapon, netWeaponRaiseTime, MVD seek catch-up); openD3's src/game/Player.cpp is Doom 3's, a different function |
| `mvd_server_api_contract.py` | Game-facing server MVD lifecycle API, behind gate D9; also requires upstream's game API history comment '// 42: durable server MVD publication results' in Game.h (openD3's is Doom 3's v8) |
| `mvd_start_state_contract.py` | MVD start-state validation, compiled out behind gate D9; splices upstream game's MP_StartStatePowerupBits and The Awakening's POWERUP_MAX widths |
| `voice_chat_runtime.py` | Voice chat, which openD3 leaves inert behind gate D9 (no Doom 3 game voice path); peers on Quake 4's mp/q4dm1; upstream game's g_autoExecAfterMapLoad and opend3_reportMPState |
| `voice_chat_soak.py` | Long voice soak (testVoiceChat through the codec and OpenAL) of voice chat, inert behind gate D9; on Quake 4's mp/q4dm1 |
| `voice_mixed_version.py` | Mixed-release voice interoperability against a published openD3 release that has no voice either (gate D9); on Quake 4's mp/q4dm1 |
| `voice_protocol_gating_contract.py` | Pins the voice capability cvars si_voiceProtocol/ui_voiceProtocol in upstream's src/game/mp/VoiceComms.cpp; openD3 declares neither (voice is gate D9) |

### Multiplayer match layer and bots (88)

| Script | Reason |
| --- | --- |
| `competitive_match_layer.py` | Upstream's competitive mode registry in src/game/mp/GameTypes.cpp and src/game/MultiplayerGame.cpp (Duel, Clan Arena, Freeze Tag, Red Rover), plus Quake 4's mainmenu.gui/mpmain.gui/mphud.gui and the managed-match presentation doc |
| `competitive_match_localization.py` | String-id references in upstream's src/game/mp/match (MatchRules.cpp, MatchSeries.cpp) |
| `match_control_localization_bridge.py` | Upstream's src/game/mp/match MatchControlLocalization/MatchControlProjection bridge and Quake 4's matchcontrol.gui |
| `match_control_ui_contract.py` | Upstream's Match Control GUI (Quake 4 mpmain.gui/matchcontrol.gui) and src/game/mp/match MatchOperations/MatchProtocol/MatchSeries |
| `mp_bot_air_recovery_replay.py` | Runtime replay of upstream's src/game/bots on Quake 4's mp/q4dm8 and mp/q4ctf5 (needs a game launch) |
| `mp_bot_audit.py` | Runtime audit of upstream's bots (addbot, bot_minPlayers, think/nav-build timings) on Quake 4's mp/q4dm1 (needs a game launch) |
| `mp_bot_audit_clock.py` | Tests the clock of upstream's bot audit harness (`mp_bot_audit.py`), retired with upstream's bots |
| `mp_bot_characters.py` | Upstream's src/game/bots BotCharacter manager, botfiles content and Prey's hhArtificialPlayer (src/Prey); the engine updateUI bridge is a few lines of a 2500-line bot test |
| `mp_bot_combat.py` | Upstream's src/game/bots/BotCombat.{h,cpp} |
| `mp_bot_death_policy.py` | Unit-tests the impulse-death classifier of mp_bot_impulse_replay, which reads BOT_IMPULSE logs from upstream's src/game/bots (Quake 4 characters Cortez/Rhodes/Sledge, mp/q4ctf5) |
| `mp_bot_drop_replay.py` | Runtime replay of upstream's src/game/bots/Bot.cpp on Quake 4's mp/q4ctf5 (needs a game launch) |
| `mp_bot_gameplay_smoke.py` | Runtime smoke of upstream's bots (addbot, bot_minPlayers) on Quake 4's mp/q4dm1 and mp/q4ctf1 (needs a game launch) |
| `mp_bot_goal_contracts.py` | Upstream's src/game/bots/Bot.{h,cpp} goal selection |
| `mp_bot_hazards.py` | Compiles upstream's src/game/bots/NavMesh.cpp in a hazard fixture |
| `mp_bot_hit_recovery_replay.py` | Runtime replay of upstream's bots on Quake 4's q4dm8/q4ctf3/q4ctf5/q4ctf7 (needs a game launch) |
| `mp_bot_impulse_replay.py` | Runtime replay of upstream's bots from a bot-audit report (addbot, BOT_IMPULSE logs; launches the game) |
| `mp_bot_intelligence.py` | Upstream's src/game/bots Bot/BotCombat/BotObjective sources |
| `mp_bot_jump_replay.py` | Runtime replay of upstream's bot jumps (src/game/bots Bot/NavMesh) on Quake 4's mp/q4dm8, mp/q4ctf5, mp/q4xdm13 (needs a game launch) |
| `mp_bot_jump_trajectories.py` | Compiles upstream's src/game/bots/NavMesh.cpp jump/transport links in native fixtures |
| `mp_bot_navigation.py` | Upstream's src/game/bots navmesh and bot wiring; its engine slice expects the Quake 4 API call ServerClientBegin(i, true, ...) that openD3 replaces with Doom 3's ServerClientBegin(int) |
| `mp_bot_navmesh_search.py` | Compiles upstream's src/game/bots/NavMesh.cpp search in a native fixture |
| `mp_bot_objectives.py` | Upstream's src/game/bots/BotObjective.{h,cpp} |
| `mp_bot_pad_traffic_replay.py` | Runtime replay of upstream's bots on Quake 4's mp/q4ctf3 jump pads (needs a game launch) |
| `mp_bot_recovery_traffic.py` | Compiles upstream's src/game/bots/NavMesh.cpp recovery traffic in a native fixture |
| `mp_bot_regressions.py` | Compiles upstream's src/game/bots Bot.cpp/BotCombat.cpp in a native fixture |
| `mp_bot_rim_replay.py` | Runtime replay of upstream's src/game/bots Bot/NavMesh on Quake 4's mp/q4ctf5 (needs a game launch) |
| `mp_bot_server_menu.py` | Bot rows (bot_minPlayers, bot_skill from upstream's game_mp) in Quake 4's mainmenu.gui create-server popup, which openD3 does not ship |
| `mp_bot_skill_ladder.py` | Runtime skill ladder of upstream's bots on Quake 4's mp/q4dm1 (needs a game launch) |
| `mp_bot_team_balance.py` | Upstream's src/game/bots/Bot.{h,cpp} team balance and its MultiplayerGame hooks |
| `mp_bot_team_orders.py` | Compiles upstream's src/game/bots Bot/BotObjective team orders in a native fixture |
| `mp_bot_walk_replay.py` | Runtime replay of upstream's bots on Quake 4's mp/q4dm8 (needs a game launch) |
| `mp_match_artifact_io_state.py` | Compiles upstream's src/game/mp/match evidence/series-report/series-recovery filesystem writers |
| `mp_match_authentication_contract.py` | Upstream's src/game/mp/match/MatchAuthentication.{h,cpp} |
| `mp_match_casual_rules_contract.py` | Upstream's src/game/mp/GameTypes.cpp and src/game/mp/match/MatchRules.cpp |
| `mp_match_control_actions_contract.py` | Upstream's src/game/mp/match MatchControlModel/MatchOperations/MatchProtocol |
| `mp_match_control_live_adapter_contract.py` | Upstream's idMultiplayerGame::AcceptClientMatchView and Match Control adapter in its MultiplayerGame.cpp (absent from Doom 3's) |
| `mp_match_control_model_contract.py` | Upstream's src/game/mp/match/MatchControlModel.{h,cpp} (fixtures use Quake 4 maps) |
| `mp_match_control_projection_contract.py` | Upstream's src/game/mp/match/MatchControlProjection.{h,cpp} |
| `mp_match_control_team_join_smoke.py` | Runtime Match Control team-join smoke against Quake 4 assets on mp/q4dm1 with bots (needs a game launch) |
| `mp_match_deadzone_contract.py` | Upstream's DeadZone mode in src/game/mp/GameState.h (Quake 4 mode and maps) |
| `mp_match_demo_follow_contract.py` | Upstream's CanLocalServerDemoFollow and managed-match demo follow in its MultiplayerGame.cpp (absent from Doom 3's) |
| `mp_match_disclosure_policy_contract.py` | Upstream's src/game/mp/match/MatchDisclosurePolicy and src/game/mp/GameState.cpp |
| `mp_match_duel_queue_contract.py` | Upstream's idMultiplayerGame::RotateManagedDuelQueue and src/game/mp/match MatchSession/MatchTeams |
| `mp_match_duel_result_contract.py` | Upstream's Duel mode (src/game/mp/GameTypes.cpp, idMultiplayerGame duel results, src/game/mp/match) |
| `mp_match_edges_smoke.py` | Runtime Match Control edge smoke against stock Quake 4 assets (needs a game launch) |
| `mp_match_evidence_contract.py` | Upstream's src/game/mp/match/MatchEvidence.{h,cpp} |
| `mp_match_evidence_observer_contract.py` | Upstream's src/game/mp/match/MatchEvidenceObserver.{h,cpp} |
| `mp_match_evidence_storage_contract.py` | Upstream's src/game/mp/match MatchEvidenceStorage/MatchEvidenceFileSystem (reads engine FileSystem.h only to compile them) |
| `mp_match_evidence_view_contract.py` | Upstream's src/game/mp/match/MatchEvidenceView.{h,cpp} |
| `mp_match_flag_map_contract.py` | Upstream's flag modes in src/game/mp/GameTypes.cpp (One Flag/Arena CTF on Quake 4 maps) |
| `mp_match_flow_contract.py` | Upstream's src/game/mp/GameState.cpp and src/game/mp/match/MatchSession.cpp match flow |
| `mp_match_flow_smoke.py` | Runtime managed-match flow smoke against Quake 4 assets on mp/q4dm1, q4ctf1, q4dz1, q4tourney1 (needs a game launch) |
| `mp_match_freeze_body_contract.py` | Upstream's Freeze Tag mode in src/game/mp/GameTypes.cpp |
| `mp_match_freeze_rescue_contract.py` | Upstream's Freeze Tag rescue in src/game/mp/RoundModes.cpp |
| `mp_match_item_timing_contract.py` | Upstream's src/game/mp/match/MatchItemTiming.{h,cpp} |
| `mp_match_legacy_admin_contract.py` | Upstream's idMultiplayerGame::RejectManagedLegacyMutation managed-match admin guards (absent from Doom 3's MultiplayerGame.cpp) |
| `mp_match_live_adapter_contract.py` | Upstream's src/game/mp/match MatchOperations/MatchSession live adapter |
| `mp_match_local_view_contract.py` | Upstream's idMultiplayerGame::RefreshLocalClientMatchView (absent from Doom 3's MultiplayerGame.cpp) |
| `mp_match_operations_contract.py` | Upstream's src/game/mp/match MatchOperations/MatchProposal/MatchSeries/MatchSession (fixtures use Quake 4 maps) |
| `mp_match_pause_contract.py` | Upstream's match pause/clock in src/game/mp (GameState, RoundGameState, RoundModes, Tourney), src/game/gamesys/State.cpp and its idGameLocal frame timing |
| `mp_match_proposal_contract.py` | Upstream's src/game/mp/match/MatchProposal.{h,cpp} |
| `mp_match_proposal_lifecycle_contract.py` | Upstream's MatchProposal lifecycle in src/game/mp/match and its MultiplayerGame.cpp |
| `mp_match_protocol_contract.py` | Upstream's src/game/mp/match MatchProtocol/MatchSession |
| `mp_match_ranking_contract.py` | Upstream's src/game/mp Duel.{h,cpp} and GameState.cpp ranking |
| `mp_match_round_adapter_contract.py` | Upstream's src/game/mp/RoundGameState.{h,cpp} |
| `mp_match_round_restart_contract.py` | Upstream's src/game/mp/RoundGameState.cpp round restart |
| `mp_match_round_teams_contract.py` | Upstream's round modes and match teams (src/game/mp/RoundModes.cpp, src/game/mp/match MatchTeams/MatchTeamCommunication) |
| `mp_match_rules_contract.py` | Upstream's src/game/mp/match/MatchRules.{h,cpp} |
| `mp_match_series_binding_contract.py` | Upstream's idMultiplayerGame::BeginCompetitiveFrame series binding (absent from Doom 3's MultiplayerGame.cpp) |
| `mp_match_series_checkpoint_contract.py` | Upstream's src/game/mp/match MatchSeries/MatchSeriesRecovery/MatchSeriesReport checkpoints |
| `mp_match_series_contract.py` | Upstream's src/game/mp/match/MatchSeries.{h,cpp} (fixtures use Quake 4 maps) |
| `mp_match_series_live_transaction_contract.py` | Upstream's src/game/mp/match MatchOperations/MatchSeries/MatchSeriesRecovery live transactions |
| `mp_match_series_recovery_contract.py` | Upstream's src/game/mp/match/MatchSeriesRecovery.{h,cpp} |
| `mp_match_series_recovery_filesystem_contract.py` | Upstream's src/game/mp/match/MatchSeriesRecoveryFileSystem.{h,cpp} |
| `mp_match_series_report_contract.py` | Upstream's src/game/mp/match/MatchSeriesReport.{h,cpp} (fixtures use Quake 4 maps) |
| `mp_match_series_report_filesystem_contract.py` | Upstream's src/game/mp/match/MatchSeriesReportFileSystem (reads engine FileSystem.h only to compile it) |
| `mp_match_series_report_storage_contract.py` | Upstream's src/game/mp/match/MatchSeriesReportStorage.{h,cpp} |
| `mp_match_session_contract.py` | Upstream's src/game/mp/match/MatchSession.{h,cpp} |
| `mp_match_side_ballot_smoke.py` | Runtime Match Control side-ballot smoke against stock Quake 4 assets (needs a game launch) |
| `mp_match_spectator_follow_contract.py` | Upstream's managed-match spectator follow (src/game/mp/match MatchDisclosurePolicy/MatchSession) |
| `mp_match_summary_contract.py` | Upstream's match summary (src/game/mp/GameTypes.cpp, src/game/mp/match MatchRules/MatchSession) and Quake 4's summary.gui/english_guis.lang |
| `mp_match_team_communication_contract.py` | Upstream's src/game/mp/match/MatchTeamCommunication and src/game/mp/VoiceComms.cpp |
| `mp_match_teams_contract.py` | Upstream's src/game/mp/match/MatchTeams.{h,cpp} |
| `mp_match_termination_policy_contract.py` | Upstream's src/game/mp/match/MatchTerminationPolicy and src/game/mp/GameState.cpp |
| `mp_match_transaction_hardening_contract.py` | Upstream's src/game/mp/match MatchEvidence/MatchEvidenceStorage/MatchOperations transactions |
| `mp_match_userinfo_mirror_contract.py` | Upstream's idMultiplayerGame::ApplyMatchTeamsPlanToLegacy userinfo mirror (absent from Doom 3's MultiplayerGame.cpp) |
| `mp_match_view_contract.py` | Upstream's src/game/mp/match/MatchView.{h,cpp} codec |
| `mp_match_vote_electorate_contract.py` | Upstream's hardened vote helpers (IsValidVotePlayerSlot, ServerStartPackedVote, VoteKickTargetCurrent) in its MultiplayerGame.cpp, absent from Doom 3's |

### Interface (26)

| Script | Reason |
| --- | --- |
| `crosshair_cvar_refresh_contract.py` | Player_RefreshCrosshairGUI(..., const rvWeapon *) and gamesys/AnimatedCrosshair.inl from upstream's game; file is marked Quake 4 SDK EULA |
| `crosshair_picker_contract.py` | Tests Quake 4's custom crosshair picker (player_marine_mp_ui's mtr_crosshair keys, Quake 4's crosshair art, guis/menu/settings/game.gui and game_hovers.gui); Doom 3's game has no g_crosshairCustomFile |
| `gui_precache_lifetime.py` | Compiles upstream's game library (idMultiplayerGame::Precache with idPlayer::PrecacheMultiplayerSpawn and Game_local's MATCH("gui_") spawn-arg cache for one game_sp/game_mp module); Doom 3's src/game has neither |
| `loadscreen_format_audit.py` | Launches Quake 4's `game/airdefense1` on each renderer and reads Quake 4's `gfx/guis/loadscreens/` pictures; openD3's are in `pak2.pk4` under `guis/assets/levelshots/` |
| `remastered_hud_behavior.py` | Compiles upstream's multiplayer match layer (src/game/mp/MatchPhase.h, MatchView roles, arenas, casual caster), which openD3's game does not have |
| `retained_view_effects.py` | Compiles upstream's game library src/game/gamesys/RetainedViewEffects.inl (idPlayerView's retained recovery fade over Quake 4's airdefense1/mcc_2 cinematics); openD3's src/game has no such file |
| `settings_menu_coverage.py` | Checks Quake 4's settings menus (guis/mainmenu.gui, guis/menu/settings/{audio,controls,game,game_hovers,popups,system}.gui) against upstream's docs/dev/settings-menu-registry.json; none exist in openD3 |
| `ui_capture_multiplayer_rosters.py` | Captures upstream's Quake 4 multiplayer roster documents (mp_welcome.rui, mp_summary.rui, the players tabs) on q4dm1; its tool imports tools/ui/retained_mp_menus.py, which reads upstream's game constant RETAINED_VOTE_MAPS |
| `ui_capture_system_exit.py` | The offline oracle of a capture of upstream's Quake 4 SYSTEM page: the capture tool builds on tools/ui/retained_system.py |
| `ui_capture_system_page.py` | The offline oracle of a capture of upstream's Quake 4 SYSTEM page: the capture tool builds on tools/ui/retained_system.py |
| `ui_capture_system_refresh.py` | The offline oracle of a capture of upstream's Quake 4 SYSTEM page: the capture tool builds on tools/ui/retained_system.py |
| `ui_choice_scroll_runtime.py` | Drives upstream's retained SYSTEM page document (settings-page-* tabs, settings_preset/settings_backend/... choice rows) through UiChoiceScrollRuntimeTest.cpp; openD3's generated Doom 3 system.rui has none of those nodes |
| `ui_generated_image_runtime.py` | Launches Quake 4's `game/storage1` and `mp/q4dm1` with upstream's bot cvars |
| `ui_hud_coverage.py` | Validates upstream's Quake 4 retained HUD catalog (content/baseod3/pak0/guis/hud/coverage.json, artwork.rui) from tools/ui/build_retained_hud.py, including the Awakening's gun_corecannon/freezegun/flamegun |
| `ui_player_identity.py` | Compiles upstream's game library player marks (idPlayer::IsPlayerMuted/MutePlayer/IsFriend/SetFriend in src/game/Player.cpp); Doom 3's idPlayer has none |
| `ui_player_targets.py` | Compiles upstream's game-library mute/vote/admin guards (idPlayer::MutePlayer, idMultiplayerGame vote and kick branches, Game_network reliable messages); Doom 3's game has none |
| `ui_popup_placement_runtime.py` | Drives upstream's retained SYSTEM page document (settings-body, settings-page-*, settings.display.* rows) through UiPopupPlacementRuntimeTest.cpp; openD3's generated Doom 3 system.rui has none of those nodes |
| `ui_retained_gate.py` | Its 6364 lines check upstream's Quake 4 retained screens and stock GUIs |
| `ui_retained_pause.py` | Compiles upstream's game library paused-scene path (idPlayerView::CanReusePausedScene in src/game/PlayerView.cpp, Game_local's presentation-clock constants); Doom 3's PlayerView has none |
| `ui_retained_scopes.py` | Builds and checks Quake 4's three weapon scopes (machinegun marks, rail aperture, nailgun hooks; tools/ui/build_retained_scopes.py, scope_paths.json) and upstream's game-side router src/game/gamesys/RetainedScope.h |
| `ui_scope_performance.py` | Profiles Quake 4's retained weapon scopes (guis/weapons/*_scope.rui) over Quake 4's game/airdefense1; a runtime launch |
| `ui_scrollbar_runtime.py` | Drives upstream's retained SYSTEM page document (settings-body, settings_body_scrollbar, settings_header_scrollbar) through UiScrollbarRuntimeTest.cpp; openD3's generated Doom 3 system.rui has none of those nodes |
| `ui_system_number_fields.py` | Checks upstream's Quake 4 SYSTEM page generator (tools/ui/build_retained_screens.py, retained_system.py: IMAGE QUALITY tab, settings_brightness/settings_ambient pairs) |
| `ui_system_presets.py` | Checks upstream's Quake 4 SYSTEM page generator's preset rows (build_retained_screens.py, retained_system.py, GRAPHICS tab), which openD3 replaced with build_doom3_menus.py/doom3_menu_system.py |
| `ui_system_presets_runtime.py` | Drives upstream's retained SYSTEM page document (settings-page-graphics/-image, settings-graphics-column-*, page.tab) through UiSystemPresetRuntimeTest.cpp; openD3's generated Doom 3 system.rui has none of those nodes |
| `ui_system_session_route.py` | Models upstream's SYSTEM route: Quake 4's mainmenu.gui multiplayer page (fromMp_toSystem, anim_retainedSystemFromMp) and the guis/menu/settings.rui hub with campaign/arena sub-pages |

### Renderer and Vulkan (80)

| Script | Reason |
| --- | --- |
| `pbr_laboratory_fixture.py` | Tests the station layout of upstream's PBR laboratory, retired with it |
| `pbr_procedural_fixture.py` | Tests the procedural textures of the PBR fixture generator (`generate_pbr_fixture.py`), retired with the PBR laboratory |
| `renderer_ao_reference.py` | Launches the client on Quake 4's game/storage2 and game/hub2 poses from q4base (--basepath must contain q4base) |
| `renderer_classic_colors.py` | PBR laboratory capture: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_debug_capture.py` | PBR laboratory capture: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_font_reload.py` | PBR laboratory capture: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_gameplay_benchmark.py` | Runs Prey's game/roadhouse, feedingtowera, biolabsa, superportal, shuttlea, lotaa and dmroadhouse from the Prey map manifest .vscode/prey-maps.json (absent); its Quake 4 scene sets are emptied |
| `renderer_hdr_highlights.py` | Launches Quake 4's game/airdefense1 from q4base for its HDR highlight and portal-sky captures (via the retired gameplay benchmark) |
| `renderer_hdr_linear_capture.py` | PBR laboratory capture: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_hdr_linear_compare.py` | Offline comparer of GL/Vulkan reports that only PBR laboratory captures produce: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_hdr_output.py` | Freezes Quake 4's game/airdefense1 from q4base to measure the Vulkan HDR output pass (via the retired gameplay benchmark) |
| `renderer_hdr_stock_fallback.py` | Freezes Quake 4's game/airdefense1 and game/process1 from q4base to qualify stock Quake 4 materials under the linear HDR scene |
| `renderer_image_capture.py` | PBR laboratory capture: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_milestone_d_acceptance.py` | Runs the Milestone D six-case matrix on the fixture built from Quake 4's maps/tools/mv2.map, through the retired gameplay benchmark |
| `renderer_milestone_d_fixture.py` | Builds its fixture from Quake 4's maps/tools/mv2.map and video/idlogo.roq out of an extracted Quake 4 asset tree and an installed Quake 4 root |
| `renderer_motion_blur_qualification.py` | Launches the staged client into Quake 4's game/airdefense1 (and the Milestone D mv2 mirror fixture) for REN-08 motion blur |
| `renderer_overlap_benchmark.py` | Launches Quake 4's game/airdefense1, game/hub2 and game/medlabs (and the sp-airdefense1 benchmark case) for its mode 0/1/2 comparisons |
| `renderer_overlap_benchmark_test.py` | Unit test of the overlap and gameplay benchmark harnesses retired here, built on Quake 4 specs (sp-airdefense1 game/airdefense1, mp-q4dm1) |
| `renderer_parallax_occlusion.py` | Generated parallax laboratory (tools/validation/generate_parallax_validation_map.py): upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_pbr_ambient_parity.py` | Offline comparer of GL/Vulkan reports that only PBR laboratory captures produce: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_pbr_diagnostic_parity.py` | Offline comparer of GL/Vulkan reports that only PBR laboratory captures produce: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_pbr_environment_parity.py` | Offline comparer of GL/Vulkan reports that only PBR laboratory captures produce: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_pbr_geometry_parity.py` | Offline comparer of GL/Vulkan reports that only PBR laboratory captures produce: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_pbr_laboratory.py` | PBR laboratory capture: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_pbr_native_gl_parity.py` | Offline comparer of GL/Vulkan reports that only PBR laboratory captures produce: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_pbr_preview.py` | PBR laboratory capture: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_pbr_probe_parity.py` | Offline comparer of GL/Vulkan reports that only PBR laboratory captures produce: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_render_target_lifetime.py` | PBR laboratory capture: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_screen_space_effects_qualification.py` | Launches Quake 4's game/airdefense1, medlabs, tram1, hangar1 and building_b poses for REN-06 SSR/SSGI captures |
| `renderer_shadow_mapping_maps.py` | Captures Quake 4's stock maps airdefense1, airdefense2, storage1, storage2, medlabs, mcc_landing, q4dm1 and q4dm9 with mapped/stencil/no shadows |
| `renderer_shadow_mapping_movers.py` | Door-team fixtures on Quake 4's airdefense2 (func_door_63, models/mapobjects/strogg/doors/generic/prison/door_*.lwo) |
| `renderer_shadow_mapping_outdoor.py` | Matched outdoor camera poses on Quake 4's airdefense1 |
| `renderer_shadow_mapping_scenes.py` | Console fixtures for Quake 4's airdefense2 (light 168, first corridor) spawning models/mapobjects/strogg/crates/crate1_small.lwo |
| `renderer_shadow_mapping_terrain.py` | Terrain shadow regions measured on Quake 4's q4dm2 and airdefense1 screenshots |
| `renderer_shadow_mapping_transitions.py` | Transition scenarios on Quake 4's airdefense2, q4dm9 and storage2 with strogg crate models |
| `renderer_shadow_motion_qualification.py` | Tours Quake 4's game/airdefense1 outdoor poses with benchmarkViewSweep |
| `renderer_shadow_stencil_parity_scan.py` | Reads light entities of Quake 4 stock maps from q4base/*.pk4 (e.g. game/mcc_landing) and captures each light |
| `renderer_shared_domain_qualification.py` | Runs Quake 4's game/airdefense1 and maps/tools/mv2; its generated subview room is built from Quake 4 stock textures/models (textures/common_trims/trim2_1, strogg crates, guis/common/strogg/camera1.gui) |
| `renderer_smaa_orientation.py` | SMAA orientation captures in the generated PBR laboratory (engine feature openD3 keeps): upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_stencil_debug_capture.py` | Stencil debug-view captures in the generated PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_temporal_qualification.py` | Temporal AA qualification on Quake 4's game/airdefense1 (plus the Milestone D tools fixture) with benchmarkViewSweep |
| `renderer_temporal_stability.py` | Temporal AA stability captures on Quake 4's game/airdefense1 and mp/q4dm1 |
| `renderer_tiled_capture.py` | Tiled-capture GL/Vulkan comparison in the generated PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_validation_matrix.py` | OpenPREY's renderer validation matrix: it loads Prey's map manifest (`.vscode/prey-maps.json`) at import and its budget file names only Quake 4 maps |
| `renderer_view_capture.py` | View/GUI capture GL/Vulkan comparison in the generated PBR laboratory (generated opend3_view_capture.gui and materials): upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad` |
| `renderer_volumetric_fog.py` | Fog-volume cases on Quake 4's game/airdefense2 door pair and game/process1 |
| `renderer_volumetric_lighting.py` | Volumetric lighting scenes on Quake 4's game/airdefense1 and game/process1 |
| `renderer_volumetric_motion.py` | Volumetric motion cases on Quake 4's game/airdefense2 (strogg prison doors) and game/airdefense1, plus the Quake 4-built REN-01 fixture room |
| `renderer_volumetric_tiers.py` | Cost tiers measured on Quake 4's game/airdefense1, airdefense2, process1 and tram1 |
| `renderer_vulkan_arb_programs.py` | Authored ARB program captures on generated textures/opend3/authored_arb in the PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_descriptor_pressure.py` | Vulkan descriptor-pressure captures on generated textures/opend3/descriptor_pressure in the PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad` |
| `renderer_vulkan_hdr_gameplay.py` | Vulkan HDR gameplay on Quake 4's game/airdefense1 and mp/q4dm1 (requires q4base) |
| `renderer_vulkan_hdr_post.py` | Vulkan HDR post-processing captures in the generated PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_hdr_post_compare.py` | Compares the Vulkan and GL reports of renderer_vulkan_hdr_post.py: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_hdr_scene.py` | Vulkan HDR scene composition/ambient/recovery captures in the generated PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_hdr_scene_compare.py` | Compares the Vulkan (and GL) reports of renderer_vulkan_hdr_scene.py: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_material_capacity.py` | Vulkan material capacity under edits in the generated PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_material_lighting.py` | Authored material lighting captures (textures/opend3/authored_lighting, lights/opend3) in the PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad` |
| `renderer_vulkan_material_programs.py` | Authored GLSL material program captures (textures/opend3/authored_glsl) in the PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_material_reload.py` | Material reload captures (textures/opend3/authored_reload) in the PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_pbr_ambient.py` | PBR ambient captures in the generated PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_pbr_baked.py` | Baked-lighting PBR captures against a completed GL laboratory bake report: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_pbr_capacity.py` | PBR capacity captures in the generated PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_pbr_cutout.py` | PBR cutout captures (generated cutout_mip_sphere.ase) in the PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_pbr_cutout_alpha.py` | PBR cutout-alpha captures in the generated PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_pbr_diagnostics.py` | PBR debug-view captures in the generated PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_pbr_fog.py` | PBR fog captures in the generated PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_pbr_geometry.py` | PBR geometry captures (generated backface_receiver.ase) in the PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_pbr_probes.py` | PBR probe captures (generated probe_validation markers) in the PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_pbr_resources.py` | PBR resource-lifetime captures in the generated PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_pbr_transparency.py` | PBR transparency captures in the generated PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_pipeline_pressure.py` | Vulkan pipeline-pressure captures (textures/opend3/pipeline_pressure) in the PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `renderer_vulkan_presentation.py` | Windowed Vulkan pacing/resource profiles on Quake 4's game/airdefense1 |
| `renderer_vulkan_qualification.py` | Sweeps Quake 4's 29 stock SP maps (game/airdefense1 ... game/core2) and 20 MP maps (mp/q4dm1 ... q4ctf8, with bot matches) and soaks a ring of them |
| `renderer_vulkan_recovery_gameplay.py` | Gameplay after Vulkan startup recovery on Quake 4's game/airdefense1 and mp/q4dm1 (requires q4base) |
| `renderer_vulkan_uniform_pressure.py` | Vulkan uniform-pressure captures (textures/opend3/uniform_pressure) in the PBR laboratory: upstream's PBR laboratory needs a Quake 4 install (`q4base`) and `g_autoExecAfterMapLoad`; Doom 3 PBR qualification is roadmap GFX-02 |
| `rendering_selection_smoke.py` | System-menu GPU selection, then gameplay on Quake 4's game/airdefense1 (Quake 4 asset root) |
| `validation/generate_parallax_validation_map.py` | Generates fixtures for upstream's PBR laboratory and parallax runs, retired with them (the PBR fixture is bound to Quake 4's `maps/tools/mv2`) |
| `validation/generate_pbr_fixture.py` | Generates fixtures for upstream's PBR laboratory and parallax runs, retired with them (the PBR fixture is bound to Quake 4's `maps/tools/mv2`) |
| `validation/generate_pbr_validation_map.py` | Generates fixtures for upstream's PBR laboratory and parallax runs, retired with them (the PBR fixture is bound to Quake 4's `maps/tools/mv2`) |

### Fixtures and data (9)

| Script | Reason |
| --- | --- |
| `tests/audio_graph_atlas.cjs` | Used only by retired scripts |
| `tests/data/retail_levelshot_mapdefs.tsv` | Used only by retired scripts |
| `tests/generate_aas_tactical_test.py` | Generates the tactical AAS fixture from upstream's `ai/AAS_tactical.cpp`, which Doom 3's game has not |
| `tests/generate_save_dict_test.py` | Generates the native savegame dictionary fixture from upstream's `SaveGame.cpp`; it cannot parse Doom 3's |
| `tests/native/ (36 files)` | C++ fixtures that only retired scripts or the removed native tests built: `AasTacticalTest.cpp`, `BotFrameProfileTest.cpp`, `ClipEmptyModelBehavior.cpp`, `ClipOwnerBehavior.cpp`, `Ed25519SignTest.cpp`, `GuiPrecacheLifetimeTest.cpp`, `MatchArtifactIoFixture.cpp`, `MedicYieldBehavior.cpp`, `MpBotHazardsFixture.cpp`, `MpBotJumpTrajectoriesFixture.cpp`, `MpBotNavSearchFixture.cpp`, `MpBotRecoveryTrafficFixture.cpp`, `MpBotRegressionsFixture.cpp`, `MpBotTeamOrdersFixture.cpp`, `MpBotTransportFixture.cpp`, `MpLagCompensationFixture.cpp`, `MpPredictedHitscanFixture.cpp`, `MpRespawnWeaponRaiseFixture.cpp`, `MvdNavigationFixture.cpp`, `MvdStartStateFixture.cpp`, `ObjectiveMarkerLayoutTest.cpp`, `SaveDictTest.cpp`, `UiHudChecks.inl`, `UiRemasteredHudChecks.inl`, `UiRetainedBuyChecks.inl`, `UiRetainedRosterChecks.inl`, `UiRetainedScreensTest.cpp`, `UiRetainedSummaryChecks.inl`, `UiStatusBarChecks.inl`, `UiSystemDimensionsTest.cpp`, `UiSystemDisplayCatalogTest.cpp`, `UiSystemDisplayControlsTest.cpp`, `UiSystemInterfaceSettingsTest.cpp`, `UiSystemPresetRuntimeTest.cpp`, `UiSystemRenderOptionsTest.cpp`, `UiSystemTextScaleTest.cpp` |
| `tests/pbr_reference.py` | Used only by retired scripts |
| `tests/windows_install_processes.ps1` | Used only by retired scripts |
| `validation/validate_macos_static.ps1` | Ran the removed `macos-static` profile, upstream's macOS release lane |
| `validation/validate_macos_static.sh` | Ran the removed `macos-static` profile, upstream's macOS release lane |

