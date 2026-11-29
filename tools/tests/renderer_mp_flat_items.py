#!/usr/bin/env python3
"""Focused contracts for multiplayer flat-shaded items and world weapons.

The feature crosses a deliberately narrow renderer/game ABI: the game tags a
render entity with an icon-derived RGB colour, while the renderer substitutes
only the lit diffuse image and optionally carries a soft upward lightness band.
These checks pin the arithmetic, every shipping lighting path, the versioned
ABI, legacy simple-item compatibility, live style changes, and the two menu
controls without needing retail assets.
"""

from __future__ import annotations

import math
import os
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[2]
RENDERER = ROOT / "src" / "renderer"
GLPROGS = ROOT / "content" / "baseod3" / "pak0" / "glprogs"
VK_SHADERS = RENDERER / "Vulkan" / "shaders"
GAME_LIBS_ROOT = Path(
    os.environ.get("OPEND3_GAMELIBS_REPO", ROOT)
).resolve()

GL_INTERACTIONS = (
    "material_interaction",
    "shadow_interaction",
    "shadow_point_interaction",
)
VK_INTERACTIONS = (
    "interaction",
    "interaction_shadow",
    "interaction_shadow_point",
)

SWEEP_STRENGTH = 0.30
SWEEP_CYCLES_PER_SECOND = 0.28
SWEEP_INNER_EDGE = 0.045
SWEEP_OUTER_EDGE = 0.16


def read(path: Path) -> str:
    if not path.is_file():
        raise AssertionError(f"required contract source is missing: {path}")
    return path.read_text(encoding="utf-8")


def assert_true(condition, message):
    if not condition:
        raise AssertionError(message)


def require(source: str, token: str, message: str):
    assert_true(token in source, message)


def reject(source: str, token: str, message: str):
    assert_true(token not in source, message)


def compact(source: str) -> str:
    return re.sub(r"\s+", "", source)


def delimited_body(source: str, marker: str, opener: str = "{", closer: str = "}") -> str:
    start = source.find(marker)
    assert_true(start >= 0, f"{marker} should exist")

    open_at = source.find(opener, start + len(marker))
    assert_true(open_at >= 0, f"{marker} should have a {opener}{closer} body")

    depth = 0
    for index in range(open_at, len(source)):
        char = source[index]
        if char == opener:
            depth += 1
        elif char == closer:
            depth -= 1
            if depth == 0:
                return source[open_at + 1 : index]

    raise AssertionError(f"{marker} should have a closed {opener}{closer} body")


def cxx_function_body(source: str, signature: str) -> str:
    return delimited_body(source, signature)


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def smoothstep(edge0: float, edge1: float, value: float) -> float:
    t = clamp((value - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def sweep_phase(time_seconds: float) -> float:
    unwrapped = time_seconds * SWEEP_CYCLES_PER_SECOND
    return unwrapped - math.floor(unwrapped)


def sweep_band_at_phase(height: float, phase: float) -> float:
    height = clamp(height, 0.0, 1.0)
    phase = phase - math.floor(phase)
    distance = abs(height - phase)
    distance = min(distance, 1.0 - distance)
    return 1.0 - smoothstep(SWEEP_INNER_EDGE, SWEEP_OUTER_EDGE, distance)


def lift_toward_white(rgb: tuple[float, float, float], band: float) -> tuple[float, float, float]:
    amount = SWEEP_STRENGTH * clamp(band, 0.0, 1.0)
    return tuple(channel + (1.0 - channel) * amount for channel in rgb)


def test_upward_cyclic_soft_band_math_and_true_lightness():
    period = 1.0 / SWEEP_CYCLES_PER_SECOND
    for time_seconds in (0.0, 0.2, 1.0, 12.5):
        assert_true(
            math.isclose(sweep_phase(time_seconds), sweep_phase(time_seconds + period), abs_tol=1.0e-9),
            "the sweep phase must repeat exactly once per cycle",
        )
        assert_true(0.0 <= sweep_phase(time_seconds) < 1.0, "the phase must stay normalized")

    lower_phase = 0.20
    upper_phase = 0.55
    assert_true(
        sweep_phase(lower_phase / SWEEP_CYCLES_PER_SECOND)
        < sweep_phase(upper_phase / SWEEP_CYCLES_PER_SECOND),
        "positive time must move the band from low model-local Z toward high model-local Z",
    )
    assert_true(
        sweep_band_at_phase(lower_phase, lower_phase) == 1.0
        and sweep_band_at_phase(upper_phase, lower_phase) == 0.0,
        "the earlier phase must peak at the lower height",
    )
    assert_true(
        sweep_band_at_phase(upper_phase, upper_phase) == 1.0
        and sweep_band_at_phase(lower_phase, upper_phase) == 0.0,
        "the later phase must peak at the higher height",
    )

    assert_true(
        math.isclose(
            sweep_band_at_phase(0.99, 0.01),
            sweep_band_at_phase(0.01, 0.99),
            abs_tol=1.0e-12,
        ),
        "the band must cross the top/bottom seam without a one-frame reset",
    )
    assert_true(
        sweep_band_at_phase(0.0, 0.0) == 1.0 and sweep_band_at_phase(1.0, 0.0) == 1.0,
        "normalized height endpoints must meet at the cyclic seam",
    )

    distances = [index / 1000.0 for index in range(0, 251)]
    samples = [sweep_band_at_phase(distance, 0.0) for distance in distances]
    assert_true(all(0.0 <= sample <= 1.0 for sample in samples), "the soft band must stay bounded")
    assert_true(
        all(left + 1.0e-12 >= right for left, right in zip(samples, samples[1:])),
        "the band must ease monotonically away from its centre",
    )
    assert_true(
        sweep_band_at_phase(SWEEP_INNER_EDGE, 0.0) == 1.0,
        "the band must retain a small tasteful full-strength centre",
    )
    assert_true(
        0.0 < sweep_band_at_phase((SWEEP_INNER_EDGE + SWEEP_OUTER_EDGE) * 0.5, 0.0) < 1.0,
        "the band edge must be feathered rather than hard-stepped",
    )
    assert_true(
        sweep_band_at_phase(SWEEP_OUTER_EDGE, 0.0) == 0.0,
        "the band must fade completely by its outer edge",
    )

    saturated_red = lift_toward_white((1.0, 0.0, 0.0), 1.0)
    assert_true(
        saturated_red == (1.0, SWEEP_STRENGTH, SWEEP_STRENGTH),
        "the cue must lift saturated icon colours toward white, not multiply unchanged channels",
    )
    for original in ((0.0, 0.2, 0.8), (1.0, 0.0, 0.0), (1.0, 1.0, 1.0)):
        lifted = lift_toward_white(original, 1.0)
        assert_true(
            all(before <= after <= 1.0 for before, after in zip(original, lifted)),
            "the lightness cue must never darken or overbright an icon colour",
        )


def test_cpu_diffuse_gate_preserves_alpha_layers_and_excludes_view_weapons():
    source = read(RENDERER / "FlatDiffuse.cpp")

    active = cxx_function_body(source, "bool RB_FlatDiffuseSurfaceActive( const drawSurf_t *surf )")
    require(
        active,
        "!surf->space->weaponDepthHack",
        "the back end must reject the depth-hacked first-person weapon",
    )
    require(active, "REF_FLAT_DIFFUSE", "flat diffuse must be an explicit per-entity renderer flag")

    sweep = cxx_function_body(source, "bool RB_FlatDiffuseSweepActive( const drawSurf_t *surf )")
    require(sweep, "REF_FLAT_DIFFUSE_SWEEP", "the moving band must have its own opt-in flag")
    require(
        sweep,
        "surf->space->flatDiffuseInvHeight > 0.0f",
        "a sweep without valid local-height bounds must stay disabled",
    )

    params = cxx_function_body(
        source, "void RB_GetFlatDiffuseParams( const drawSurf_t *surf, idVec4 &params )"
    )
    require(params, "params.Zero();", "disabled and held-weapon sweeps must upload zero strength")
    require(
        params,
        "FLAT_DIFFUSE_SWEEP_STRENGTH = 0.30f",
        "the CPU strength must match the arithmetic contract",
    )
    require(
        params,
        "FLAT_DIFFUSE_SWEEP_CYCLES_PER_SECOND = 0.28f",
        "the CPU speed must match the arithmetic contract",
    )
    require(params, "phase -= idMath::Floor( phase );", "the CPU must wrap phase cyclically")

    apply = cxx_function_body(
        source,
        "void RB_ApplyFlatDiffuseStage( const drawSurf_t *surf, idImage **diffuseImage, "
        "float diffuseColor[4], idVec4 &params )",
    )
    require(
        apply,
        "*diffuseImage = globalImages->whiteImage;",
        "flat colour must replace only the lit diffuse texture",
    )
    require(
        apply,
        "component < 3",
        "the flat-colour loop must be restricted to RGB so authored alpha survives",
    )
    require(
        apply,
        "diffuseColor[component] *= flatColor;",
        "the entity's icon colour must tint the diffuse RGB",
    )
    require(
        apply,
        "*diffuseImage == globalImages->blackImage",
        "materials with no diffuse contribution must not acquire one",
    )
    reject(apply, "diffuseColor[3]", "flat shading must not overwrite stage alpha")
    reject(apply, "specular", "flat shading must not alter the specular layer")
    reject(apply, "bump", "flat shading must not alter the bump layer")

    interactions = read(RENDERER / "tr_render.cpp")
    interaction_body = cxx_function_body(
        interactions,
        "void RB_CreateSingleDrawInteractionsFiltered( const drawSurf_t *surf, "
        "void (*DrawInteraction)(const drawInteraction_t *), "
        "drawInteractionStageFilter_t StageFilter )",
    )
    diffuse_at = interaction_body.find("case SL_DIFFUSE:")
    apply_at = interaction_body.find("RB_ApplyFlatDiffuseStage(")
    specular_at = interaction_body.find("case SL_SPECULAR:")
    assert_true(
        0 <= diffuse_at < apply_at < specular_at,
        "the CPU substitution must occur inside the diffuse case before the separate specular case",
    )
    assert_true(
        interaction_body.count("RB_ApplyFlatDiffuseStage(") == 1,
        "the standard interaction decomposition must not apply flat shading to another stage",
    )

    front_end = read(RENDERER / "tr_light.cpp")
    view_entity = cxx_function_body(
        front_end, "viewEntity_t *R_SetEntityDefViewEntity( idRenderEntityLocal *def )"
    )
    require(
        view_entity,
        "def->parms.weaponDepthHackInViewID != 0 || def->parms.allowSurfaceInViewID != 0",
        "view-only render entities must be rejected even in mirrors and render demos",
    )
    guard = delimited_body(
        view_entity,
        "if ( def->parms.weaponDepthHackInViewID != 0 || "
        "def->parms.allowSurfaceInViewID != 0 )",
    )
    require(guard, "vModel->flatDiffuseColor.Zero();", "view-only entities must lose their flat colour")
    require(guard, "vModel->flatDiffuseFlags = 0;", "view-only entities must lose both flat flags")

    for name in ("ModernGLDrawPlan.cpp", "ModernGLExecutor.cpp"):
        modern = read(RENDERER / name)
        require(
            modern,
            "RB_FlatDiffuseSurfaceActive( draw.legacyDrawSurf )",
            f"{name} must leave tagged materials on the stage-faithful legacy owner",
        )
        require(
            modern,
            "flat-diffuse-legacy" if name == "ModernGLExecutor.cpp" else "materialFallbackDraws",
            f"{name} must explicitly record the compatibility fallback",
        )


def test_gl_interactions_share_the_diffuse_only_lightness_lift():
    normalized_bodies = {}
    expected_lift = "returnmix(diffuse,vec3(1.0),uFlatDiffuseParams.x*band);"

    for stem in GL_INTERACTIONS:
        fragment_name = f"{stem}.fs"
        fragment = read(GLPROGS / fragment_name)
        require(
            fragment,
            "uniform vec4 uFlatDiffuseParams;",
            f"{fragment_name} must receive the per-surface sweep parameters",
        )
        sweep = cxx_function_body(fragment, "vec3 ApplyFlatDiffuseSweep( vec3 diffuse, float localZ )")
        require(
            compact(sweep),
            expected_lift,
            f"{fragment_name} must lift diffuse lightness toward white",
        )
        reject(
            compact(sweep),
            "diffuse*(1.0+",
            f"{fragment_name} must not use multiplicative brightening that disappears on saturated RGB",
        )
        reject(sweep, "specular", f"{fragment_name}'s sweep helper must be diffuse-only")
        normalized_bodies[fragment_name] = compact(sweep)

        diffuse_at = fragment.find("vec3 diffuse = texture2D(")
        sweep_at = fragment.find("diffuse = ApplyFlatDiffuseSweep(", diffuse_at)
        specular_at = fragment.find("vec3 specularSample =", sweep_at)
        assert_true(
            0 <= diffuse_at < sweep_at < specular_at,
            f"{fragment_name} must sweep diffuse before sampling the untouched specular layer",
        )

        vertex_name = f"{stem}.vs"
        vertex = compact(read(GLPROGS / vertex_name))
        require(
            vertex,
            "vLightFalloffTexCoord=vec4(dot(position,uLightFalloffS),0.5,position.z,1.0);",
            f"{vertex_name} must carry model-local Z to the fragment without another varying",
        )

    assert_true(
        len(set(normalized_bodies.values())) == 1,
        "all three OpenGL interaction families must carry one identical sweep",
    )

    backend = read(RENDERER / "draw_arb2.cpp")
    backend_compact = compact(backend)
    for program in (
        "g_materialInteractionProgram",
        "g_shadowMapProgram",
        "g_pointShadowMapProgram",
    ):
        require(
            backend_compact,
            f'{program}.flatDiffuseParams=glGetUniformLocationARB(programObject,"uFlatDiffuseParams");',
            f"{program} must resolve the flat-diffuse uniform",
        )
        require(
            backend_compact,
            f"glUniform4fvARB({program}.flatDiffuseParams,1,din->flatDiffuseParams.ToFloatPtr());",
            f"{program} must refresh the flat-diffuse uniform per interaction",
        )

    material_path = cxx_function_body(
        backend, "static void RB_DrawMaterialInteractions( const drawSurf_t *surf )"
    )
    require(
        material_path,
        "RB_DrawSurfChainNeedsFlatDiffuseSweep( surf )",
        "a swept item must select the GLSL interaction path even when enhanced materials are off",
    )
    require(
        material_path,
        "RB_FlatDiffuseSweepActive( &singleSurf )",
        "mixed light chains must choose GLSL only for surfaces that need the moving band",
    )


def test_light_grid_uses_the_same_diffuse_only_sweep():
    fragment = read(GLPROGS / "lightgrid_indirect.fs")
    vertex = read(GLPROGS / "lightgrid_indirect.vs")

    require(fragment, "uniform vec4 uFlatDiffuseParams;", "light-grid shading must receive sweep parameters")
    require(vertex, "varying float vLocalZ;", "the light-grid vertex stage must expose local height")
    require(vertex, "vLocalZ = gl_Vertex.z;", "the light-grid height must stay in model-local space")

    light_grid_sweep = cxx_function_body(
        fragment, "vec3 ApplyFlatDiffuseSweep( vec3 diffuse, float localZ )"
    )
    standard_sweep = cxx_function_body(
        read(GLPROGS / "material_interaction.fs"),
        "vec3 ApplyFlatDiffuseSweep( vec3 diffuse, float localZ )",
    )
    assert_true(
        compact(light_grid_sweep) == compact(standard_sweep),
        "direct and light-grid illumination must use the same cyclic lightness ramp",
    )

    sample_at = fragment.find("vec3 diffuseSample = texture2D(")
    sweep_at = fragment.find("diffuseSample = ApplyFlatDiffuseSweep(", sample_at)
    lighting_at = fragment.find("vec3 diffuseLighting =", sweep_at)
    assert_true(
        0 <= sample_at < sweep_at < lighting_at,
        "light-grid shading must sweep only the diffuse sample before indirect lighting",
    )

    backend = read(RENDERER / "draw_common.cpp")
    require(
        backend,
        '{ "uFlatDiffuseParams", 4 }',
        "the light-grid program table must reserve the four sweep parameters",
    )
    require(
        backend,
        "RB_ApplyFlatDiffuseStage( surf, &diffuseImage, diffuseColor, flatDiffuseParams );",
        "light-grid albedo must use the same diffuse-only CPU substitution",
    )
    require(
        backend,
        "RB_GetFlatDiffuseParams( surf, representativeFlatDiffuseParams );",
        "receiver-only light-grid draws must refresh the phase for their representative diffuse stage",
    )
    require(
        compact(backend),
        "shaderParmLocations[RB_LIGHTGRID_UNIFORM_FLAT_DIFFUSE_PARAMS],1,"
        "flatDiffuseParams.ToFloatPtr());",
        "light-grid draws must upload the sweep parameters",
    )


def test_vulkan_interactions_match_and_generated_payloads_exist():
    for stem in VK_INTERACTIONS:
        fragment_name = f"{stem}.frag"
        vertex_name = f"{stem}.vert"
        fragment = read(VK_SHADERS / fragment_name)
        vertex = read(VK_SHADERS / vertex_name)

        for source, name in ((fragment, fragment_name), (vertex, vertex_name)):
            require(
                source,
                "vec4 flatDiffuseParams;",
                f"{name} must keep the Vulkan UBO layout in sync with the CPU block",
            )

        require(
            compact(vertex),
            "vLightFalloffTexCoord=vec4(dot(position,inter.lightFalloffS),0.5,position.z,1.0);",
            f"{vertex_name} must carry model-local Z to the fragment",
        )

        sweep = cxx_function_body(fragment, "vec3 ApplyFlatDiffuseSweep(vec3 diffuse, float localZ)")
        require(
            compact(sweep),
            "returnmix(diffuse,vec3(1.0),inter.flatDiffuseParams.x*band);",
            f"{fragment_name} must use the same true lightness lift as OpenGL",
        )
        reject(
            compact(sweep),
            "diffuse*(1.0+",
            f"{fragment_name} must not regress to multiplicative brightening",
        )
        reject(sweep, "specular", f"{fragment_name}'s sweep helper must be diffuse-only")

        # RetailTexture is texture() unless the retail Parallaxbump ray (REN-11) runs.
        diffuse_at = fragment.find("vec3 diffuse = RetailTexture(diffuseMap,")
        sweep_at = fragment.find("diffuse = ApplyFlatDiffuseSweep(", diffuse_at)
        specular_at = fragment.find("vec3 specular =", sweep_at)
        assert_true(
            0 <= diffuse_at < sweep_at < specular_at,
            f"{fragment_name} must sweep diffuse before computing untouched specular",
        )

    backend = read(RENDERER / "Vulkan" / "vk_Interactions.cpp")
    block = delimited_body(backend, "typedef struct vkInteractionBlock_s")
    require(
        block,
        "float\t\t\tflatDiffuseParams[ 4 ];",
        "the Vulkan CPU UBO mirror must reserve one vec4 for the sweep",
    )
    require(
        compact(backend),
        "memcpy(block.flatDiffuseParams,din->flatDiffuseParams.ToFloatPtr(),"
        "sizeof(block.flatDiffuseParams));",
        "the Vulkan interaction UBO must copy each draw's sweep parameters",
    )

    interactions = cxx_function_body(
        backend, "static void VK_CreateSingleDrawInteractions( const drawSurf_t *surf )"
    )
    diffuse_at = interactions.find("case SL_DIFFUSE:")
    apply_at = interactions.find("RB_ApplyFlatDiffuseStage(")
    specular_at = interactions.find("case SL_SPECULAR:")
    assert_true(
        0 <= diffuse_at < apply_at < specular_at,
        "Vulkan must apply flat shading only inside its diffuse stage",
    )
    assert_true(
        interactions.count("RB_ApplyFlatDiffuseStage(") == 1,
        "Vulkan's standard decomposition must not apply flat shading to another layer",
    )

    generated = read(VK_SHADERS / "gui_shaders_spv.h")
    for stem in VK_INTERACTIONS:
        for stage in ("vert", "frag"):
            symbol = f"vk_{stem}_{stage}_spv"
            require(generated, f"static const unsigned char {symbol}[]", f"{symbol} must be packaged")
            require(generated, f"{symbol}_size", f"{symbol} must publish its generated byte size")


def test_render_entity_render_demo_and_module_abi_are_versioned():
    engine_header = read(RENDERER / "RenderWorld.h")
    game_header = read(GAME_LIBS_ROOT / "src" / "renderer" / "RenderWorld.h")

    for source, owner in ((engine_header, "engine"), (game_header, "companion game modules")):
        require(source, "REF_FLAT_DIFFUSE = 1 << 0", f"{owner} must agree on the base flag bit")
        require(
            source,
            "REF_FLAT_DIFFUSE_SWEEP = 1 << 1",
            f"{owner} must agree on the sweep flag bit",
        )
        entity = delimited_body(source, "typedef struct renderEntity_s")
        match = re.search(
            r"idVec4\s+flatDiffuseColor\s*;\s*int\s+flatDiffuseFlags\s*;",
            entity,
            re.MULTILINE,
        )
        assert_true(match is not None, f"{owner} renderEntity_t must append colour then flags")

    session = read(ROOT / "src" / "framework" / "Session.h")
    current = re.search(r"OPEND3_RENDERDEMO_CURRENT_VERSION = (\d+);", session)
    assert_true(
        current is not None and int(current.group(1)) >= 10,
        "new render demos must advertise the flat-diffuse payload (v10) and later",
    )
    require(
        session,
        "OPEND3_RENDERDEMO_FLAT_DIFFUSE_VERSION = 10",
        "flat-diffuse demo reads must have their own compatibility gate",
    )

    demo = read(RENDERER / "RenderWorld_demo.cpp")
    writer = cxx_function_body(
        demo,
        "void\tidRenderWorldLocal::WriteRenderEntity( qhandle_t handle, "
        "const renderEntity_t *ent )",
    )
    color_at = writer.find("WriteVec4( ent->flatDiffuseColor )")
    flags_at = writer.find("WriteInt( ent->flatDiffuseFlags )")
    assert_true(0 <= color_at < flags_at, "render demos must write flat colour before its flags")

    reader = cxx_function_body(demo, "bool\tidRenderWorldLocal::ReadRenderEntity()")
    require(
        reader,
        "renderEntity_t\t\tent = {};",
        "old render demos must leave the new presentation fields safely zeroed",
    )
    gate = delimited_body(
        reader,
        "if ( session->renderdemoVersion >= OPEND3_RENDERDEMO_FLAT_DIFFUSE_VERSION )",
    )
    require(gate, "ent.flatDiffuseColor", "version 10 demos must restore flat colour")
    require(gate, "ent.flatDiffuseFlags", "version 10 demos must restore flat flags")

    api = read(RENDERER / "RenderModuleAPI.h")
    require(api, "#define RENDER_API_VERSION\t\t\t41", "the current renderer ABI must be version 41")

    loader = read(RENDERER / "RendererModule.cpp")
    require(
        loader,
        "moduleImport.version = RENDER_API_VERSION;",
        "the engine must advertise the current renderer ABI",
    )
    require(
        loader,
        "moduleExport->version != RENDER_API_VERSION",
        "the engine must reject a stale renderer module",
    )

    module = read(RENDERER / "RendererGLModule.cpp")
    require(
        module,
        "rgm_export.version = RENDER_API_VERSION;",
        "renderer modules must export the current ABI",
    )
    require(
        module,
        "moduleImport->version != RENDER_API_VERSION",
        "renderer modules must reject stale engine imports",
    )

    discovery = read(ROOT / "tools" / "build" / "meson_sources.py")
    assert_true(
        discovery.count('"renderer/*.cpp"') >= 3,
        "engine, OpenGL module, and Vulkan module discovery must all include FlatDiffuse.cpp",
    )


# upstream's Quake 4 game library sets the flat-diffuse colour (g_simpleItems
# styles 2 and 3, g_mpFlatOpponentWeapons) and its settings menu exposes them;
# Doom 3's game library and openD3's menus have neither, so only the renderer
# side, which custom content can still use, is checked here.


def main():
    tests = [
        test_upward_cyclic_soft_band_math_and_true_lightness,
        test_cpu_diffuse_gate_preserves_alpha_layers_and_excludes_view_weapons,
        test_gl_interactions_share_the_diffuse_only_lightness_lift,
        test_light_grid_uses_the_same_diffuse_only_sweep,
        test_vulkan_interactions_match_and_generated_payloads_exist,
        test_render_entity_render_demo_and_module_abi_are_versioned,
    ]

    for test in tests:
        test()

    print("renderer_mp_flat_items: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
