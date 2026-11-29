#!/usr/bin/env python3
"""Keep active runtime diagnostics and artifacts branded as openD3."""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

# Upstream's name, spelled so that tools/build/rebrand_upstream.py leaves it
# alone: the forbidden strings are the upstream wording these sites replaced.
UPSTREAM = "open" + "Q4"
UPSTREAM_LOWER = UPSTREAM.lower()


CONTRACTS = {
    "src/framework/RenderDoc.cpp": {
        "required": (
            'captureTemplate.AppendPath( "opend3" );',
            "Launch openD3 through RenderDoc first",
        ),
        "forbidden": (
            f'captureTemplate.AppendPath( "{UPSTREAM_LOWER}" );',
            f"Launch {UPSTREAM} through RenderDoc first",
        ),
    },
    "src/framework/Session.cpp": {
        "required": (
            "stamped game payload/footer",
            "openD3 loads each map automatically",
            "openD3 map state assertion needs a non-empty expected map",
            "openD3 map state: map=%s",
            "openD3 map state mismatch: expected map=%s",
            "bakes openD3-compatible lightgrid metadata",
        ),
        "forbidden": (
            f"stamped {UPSTREAM} payload/footer",
            f"{UPSTREAM} loads each map automatically",
            f'"{UPSTREAM} map state',
            f"bakes {UPSTREAM}-compatible lightgrid metadata",
        ),
    },
    "src/renderer/draw_arb2.cpp": {
        "required": ("but openD3 keeps ARB2 because the legacy NV20 backend is not shipped",),
        "forbidden": (f"but {UPSTREAM} keeps ARB2 because the legacy NV20 backend is not shipped",),
    },
    "src/renderer/RenderSystem.cpp": {
        "required": ("but openD3 only ships the ARB2 backend",),
        "forbidden": (f"but {UPSTREAM} only ships the ARB2 backend",),
    },
    "src/renderer/RenderWorld_load.cpp": {
        "required": ("openD3 will prefer it before the classic proc world",),
        "forbidden": (f"{UPSTREAM} will prefer it before the classic proc world",),
    },
    "src/renderer/RenderWorld_lightgrid.cpp": {
        "required": ("previous openD3 bake through the runtime light-grid pass",),
        "forbidden": (f"previous {UPSTREAM} bake through the runtime light-grid pass",),
    },
    "src/sys/posix/posix_main.cpp": {
        "required": (
            '"%s/opend3-%u.lock"',
            "another openD3 instance is already running",
        ),
        "forbidden": (
            f'"%s/{UPSTREAM_LOWER}-%u.lock"',
            f"another {UPSTREAM} instance is already running",
        ),
    },
    "tools/build/prepare_macos_moltenvk.sh": {
        "required": (
            "above openD3's ${MOLTENVK_MAX_MINOS} deployment target",
            "until openD3's own macos_deployment_target moves off",
        ),
        "forbidden": (
            f"above {UPSTREAM}'s ${{MOLTENVK_MAX_MINOS}} deployment target",
            f"until {UPSTREAM}'s own macos_deployment_target moves off",
        ),
    },
}


def main() -> None:
    failures: list[str] = []

    for relative_path, contract in CONTRACTS.items():
        source = (ROOT / relative_path).read_text(encoding="utf-8")
        for expected in contract["required"]:
            if expected not in source:
                failures.append(f"{relative_path}: missing {expected!r}")
        for stale in contract["forbidden"]:
            if stale in source:
                failures.append(f"{relative_path}: stale runtime branding {stale!r}")

    if failures:
        raise SystemExit("Runtime-branding contract failed:\n  - " + "\n  - ".join(failures))

    print("openD3 runtime-branding checks passed")


if __name__ == "__main__":
    main()
