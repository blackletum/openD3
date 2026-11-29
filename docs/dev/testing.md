# Testing openD3

> **Development status:** openD3 has no release yet. This page lists the
> checks that pass against openD3 and how to run them. What has been played or
> looked at is in the [rebase record](doom3-rebase.md) under "Verified".

openD3 inherited about 790 test and validation scripts from openQ4 (some by
way of openPREY), renamed mechanically. On 29 November 2026 (roadmap QA-02)
each one was run against openD3 and either kept, adapted to openD3 and Doom 3,
or retired. A retired script was deleted; its reason is listed at the end of
this page. Nothing under `tools/tests/` or `tools/validation/` is left that
neither passes nor is listed here as pending.

## Running the checks

One entry point runs the passing set: `tools/validation/opend3_validate.py`.
Run it from the repository root.

```powershell
python tools/validation/opend3_validate.py checks
```

| Profile | What it runs | Needs |
| --- | --- | --- |
| `checks` | The source and contract checks. No build. | Python 3.11, and `clang++` (or `CXX`) for the checks that compile a C++ fixture |
| `push` | `checks`, then the native suite in `builddir-tests` (configure with `-Dbuild_native_tests=true`, compile, `meson test`). | The Windows build environment (`tools/build/meson_setup.ps1`) |
| `pr` | `checks`, a clean build of the native suite in `.tmp/validation/pr-builddir`, staging into `.install/` and the staged-package check. | As `push` |
| `runtime` | The runtime checks on the staged build in `.install/`. | A staged build and a Doom 3 install |

`--runtime` adds the runtime checks to `push` or `pr`. `--list` prints the
selected checks without running them, `--python-jobs N` sets how many run at
once (default: the CPU count), and `--python-shard K/N` runs one of N slices,
so a CI job can split them. `--skip-python-tests` and `--skip-build` leave a
part out. `validate_push.ps1`, `validate_push.sh`, `validate_pr.ps1` and
`validate_pr.sh` in `tools/validation/` run the `push` and `pr` profiles.

Any check also runs on its own: `python tools/tests/<name>.py`, with the
arguments the runner gives it (`--list` shows them). Checks put scratch files
under `.tmp/` and remove them.

The runtime checks find Doom 3 through `--basepath`, `$OPEND3_DOOM3_BASEPATH`
or the Steam library folders (`tools/tests/doom3_install.py`); they read the
install and never write to it. Neither opens a visible window: the dedicated
server has none, and the controller check runs one client with a hidden
window, no sound and no mouse.

`tools/tests/suite_inventory.py`, one of the checks, fails when a script under
`tools/tests/` or `tools/validation/` is neither in the runner, nor a helper or
fixture one of them uses, nor listed below as pending. A new test therefore
goes into `opend3_validate.py` (`python_checks` or `runtime_checks`) when it is
added.

<!-- PASSING -->

## Pending

These are not in the passing set and not retired:

<!-- PENDING -->

## Retired

Each retired script was deleted. The reasons fall into three kinds: the script
tested Quake 4 or Prey maps, assets or content; it tested upstream's
SDK-licensed game library, which openD3 does not have (openD3's game library
is id's GPL Doom 3 code); or it tested a feature, document or tool openD3
removed. Upstream's versions stay in openQ4's history.

<!-- RETIRED -->
