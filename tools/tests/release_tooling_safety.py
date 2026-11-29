#!/usr/bin/env python3
"""Regression checks for release/version/docs tooling safety."""

from __future__ import annotations

import importlib.util
import argparse
import io
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import uuid
import zlib
from zipfile import ZipFile
from pathlib import Path
from types import ModuleType


ROOT = Path(__file__).resolve().parents[2]
BUILD_DIR = ROOT / "tools" / "build"
WORK_BASE = ROOT / ".tmp" / "release-tooling-safety-test"


def make_work_root() -> Path:
    return WORK_BASE / f"{os.getpid()}-{uuid.uuid4().hex}"


WORK = make_work_root()


def load_module(name: str, path: Path) -> ModuleType:
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise AssertionError(f"could not load module from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


CHANGELOG = load_module("release_changelog_under_test", BUILD_DIR / "generate_release_changelog.py")
DOCS = load_module("release_docs_under_test", BUILD_DIR / "generate_release_docs.py")
INSTALLER = load_module("windows_installer_under_test", BUILD_DIR / "build_windows_installer.py")
RELEASE_VERSION = load_module("release_version_under_test", BUILD_DIR / "opend3_release_version.py")
LINUX_RELEASE_ARTIFACTS = load_module(
    "linux_release_artifacts_under_test",
    BUILD_DIR / "verify_linux_release_artifacts.py",
)
SOURCE_PROVENANCE = load_module(
    "release_source_provenance_under_test",
    BUILD_DIR / "verify_release_source_provenance.py",
)
RELEASE_ASSET_SET = load_module(
    "release_asset_set_under_test",
    BUILD_DIR / "verify_release_asset_set.py",
)
SYNC_ICONS = load_module("sync_icons_under_test", BUILD_DIR / "sync_icons.py")
VERSION = load_module("opend3_version_under_test", BUILD_DIR / "opend3_version.py")
DOC_LINKS = load_module("docs_link_integrity_under_test", ROOT / "tools" / "tests" / "docs_link_integrity.py")


def write_file(path: Path, text: str = "data\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_symlink(target: Path, link: Path, *, target_is_directory: bool = False) -> bool:
    try:
        os.symlink(target, link, target_is_directory=target_is_directory)
    except (OSError, NotImplementedError):
        return False
    return True


def run(command: list[str], cwd: Path) -> str:
    completed = subprocess.run(
        command,
        cwd=cwd,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return completed.stdout.strip()


def git(repo: Path, *args: str) -> str:
    return run(["git", *args], repo)


def make_git_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q")
    git(path, "config", "user.email", "opend3-tests@example.invalid")
    git(path, "config", "user.name", "openD3 Tests")
    return path


def commit_file(repo: Path, name: str, text: str, subject: str) -> None:
    write_file(repo / name, text)
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", subject)


def expect_runtime_error(callback, text: str, label: str) -> None:
    try:
        callback()
    except RuntimeError as exc:
        if text not in str(exc):
            raise AssertionError(f"{label} raised {exc!r}, expected text {text!r}") from exc
        return
    raise AssertionError(f"{label} unexpectedly succeeded")


def expect_system_exit(callback, text: str, label: str) -> None:
    try:
        callback()
    except SystemExit as exc:
        if text not in str(exc):
            raise AssertionError(f"{label} raised {exc!r}, expected text {text!r}") from exc
        return
    raise AssertionError(f"{label} unexpectedly succeeded")


def expect_file_not_found(callback, text: str, label: str) -> None:
    try:
        callback()
    except FileNotFoundError as exc:
        if text not in str(exc):
            raise AssertionError(f"{label} raised {exc!r}, expected text {text!r}") from exc
        return
    raise AssertionError(f"{label} unexpectedly succeeded")


def expect_exception(callback, exception_type: type[BaseException], text: str, label: str) -> None:
    try:
        callback()
    except exception_type as exc:
        if text not in str(exc):
            raise AssertionError(f"{label} raised {exc!r}, expected text {text!r}") from exc
        return
    raise AssertionError(f"{label} unexpectedly succeeded")


def validate_changelog_git_context_and_limits() -> None:
    repo = make_git_repo(WORK / "release-repo")
    commit_file(repo, "file.txt", "one\n", "first")
    git(repo, "tag", "v0.1.001")
    commit_file(repo, "file.txt", "two\n", "second")
    git(repo, "tag", "v0.1.003")
    commit_file(repo, "file.txt", "three\n", "third")
    git(repo, "tag", "v0.2.000")
    commit_file(repo, "file.txt", "four\n", "fourth")

    top_level = CHANGELOG.run_git(repo, ["rev-parse", "--show-toplevel"])
    if Path(top_level).resolve() != repo.resolve():
        raise AssertionError("release changelog git helper ignored source_root")

    previous = CHANGELOG.find_previous_release_tag(repo, "v0.1.003")
    if previous != "v0.1.001":
        raise AssertionError(f"previous release tag should ignore newer tags, got {previous!r}")

    commits = CHANGELOG.collect_commits(repo, "v0.1.001..HEAD", 1)
    if len(commits) != 1:
        raise AssertionError(f"collect_commits did not enforce max_count for ranges: {len(commits)}")

    if CHANGELOG.collect_commits(repo, "v0.1.001..HEAD", 0):
        raise AssertionError("collect_commits should return no commits for max_count=0")


def validate_changelog_input_and_markdown_safety() -> None:
    expect_runtime_error(
        lambda: CHANGELOG.validate_repo_slug("owner/repo/extra"),
        "GitHub repository slug",
        "repository slug validation",
    )
    expect_runtime_error(
        lambda: CHANGELOG.validate_optional_https_url("http://example.invalid/run", "workflow run URL"),
        "https URL",
        "workflow URL validation",
    )
    expect_runtime_error(
        lambda: CHANGELOG.validate_optional_https_url("https://example.invalid/run) injected", "workflow run URL"),
        "unsafe in generated Markdown",
        "workflow URL markdown injection validation",
    )
    expect_runtime_error(
        lambda: CHANGELOG.validate_release_tag("release|bad"),
        "release tag",
        "release tag validation",
    )
    expect_runtime_error(
        lambda: CHANGELOG.validate_version_tag("0.1.010/bad"),
        "version tag",
        "version tag validation",
    )

    escaped = CHANGELOG.escape_markdown_inline("[link](javascript:alert(1)) | *bold*")
    for token in ("\\[link\\]", "\\(javascript:alert\\(1\\)\\)", "\\|", "\\*bold\\*"):
        if token not in escaped:
            raise AssertionError(f"markdown escape missed {token!r}: {escaped!r}")

    header = CHANGELOG.build_release_header(
        version="0.1.010",
        version_tag="0.1.010",
        release_tag="v0.1.010",
        release_scale="patch",
        release_reason="safe | injected\nnext row",
        repo_url="https://github.com/themuffinator/openQ4",
        head_sha="0123456789abcdef",
        generated_at="2026-06-23 00:00 UTC",
        run_id="run | id",
        run_url="https://github.com/themuffinator/openQ4/actions/runs/1",
        previous_tag="v0.1.009",
    )
    rendered = "\n".join(header)
    if "safe | injected" in rendered or "run | id" in rendered:
        raise AssertionError(f"release header did not escape table/link text:\n{rendered}")
    if "safe \\| injected next row" not in rendered or "run \\| id" not in rendered:
        raise AssertionError(f"release header lost escaped text:\n{rendered}")

    release_notes_body = CHANGELOG.sanitize_release_notes_override(
        "# openD3 0.9.0 Release Notes\n\n## Highlights\n\n- Item\n",
        "0.9.0",
        "v0.9.0",
    )
    if release_notes_body != "## Highlights\n\n- Item":
        raise AssertionError(
            "release notes title should be removed before the generated header: "
            f"{release_notes_body!r}"
        )

    expect_exception(
        lambda: CHANGELOG.non_negative_int("-1"),
        argparse.ArgumentTypeError,
        "non-negative integer",
        "negative max commits",
    )
    expect_exception(
        lambda: CHANGELOG.non_negative_int("-1"),
        argparse.ArgumentTypeError,
        "non-negative integer",
        "negative max highlights",
    )


def validate_changelog_output_and_override_guards() -> None:
    output_root = WORK / "changelog-output"
    outside = WORK / "changelog-outside.md"
    write_file(outside, "outside\n")
    output_link = output_root / "release.md"
    output_link.parent.mkdir(parents=True, exist_ok=True)
    if make_symlink(outside, output_link):
        expect_runtime_error(
            lambda: CHANGELOG.validate_output_path(output_link),
            "through symlink",
            "release changelog output symlink guard",
        )

    parent_target = WORK / "changelog-parent-target"
    parent_target.mkdir(parents=True, exist_ok=True)
    parent_link = WORK / "changelog-parent-link"
    if make_symlink(parent_target, parent_link, target_is_directory=True):
        expect_runtime_error(
            lambda: CHANGELOG.validate_output_path(parent_link / "release.md"),
            "symlinked directory",
            "release changelog output parent symlink guard",
        )

    notes_root = WORK / "changelog-notes-source"
    release_notes_target = WORK / "external-release-notes.md"
    write_file(release_notes_target, "# external\n")
    release_notes_link = notes_root / "docs" / "dev" / "releases" / "v0.1.010.md"
    release_notes_link.parent.mkdir(parents=True, exist_ok=True)
    if make_symlink(release_notes_target, release_notes_link):
        expect_runtime_error(
            lambda: CHANGELOG.find_tracked_release_notes(notes_root, "v0.1.010", "0.1.010"),
            "must not be a symlink",
            "tracked release notes symlink guard",
        )


def validate_withdrawn_release_selection() -> None:
    repo = make_git_repo(WORK / "withdrawn-release-repo")
    commit_file(repo, "meson.build", "project('openD3', version: '0.13.2')\n", "released")
    git(repo, "tag", "v0.13.2")
    commit_file(repo, "file.txt", "withdrawn\n", "withdrawn candidate")
    git(repo, "tag", "v0.14.000")
    git(repo, "tag", "v0.14.0")
    commit_file(repo, "file.txt", "development\n", "continue development")

    if VERSION.read_base_version(repo, "") != "0.13.2":
        raise AssertionError("development version selected a withdrawn tag")
    latest = RELEASE_VERSION.find_latest_release_tag(repo)
    if latest is None or latest[0] != "v0.13.2":
        raise AssertionError("manual release baseline selected a withdrawn tag")
    if CHANGELOG.find_previous_release_tag(repo, "v0.15.000") != "v0.13.2":
        raise AssertionError("changelog omitted changes covered only by a withdrawn release")

    command = [sys.executable, str(BUILD_DIR / "opend3_release_version.py"), "--source-root", str(repo)]
    patch = run(command + ["--bump-mode", "patch"], repo)
    minor = run(command + ["--bump-mode", "minor"], repo)
    if "latest_release_tag=v0.13.2\n" not in patch or "release_tag=v0.13.003\n" not in patch:
        raise AssertionError("patch selection did not start at the available release")
    if "release_tag=v0.14.001\n" not in minor or "Skipped withdrawn version" not in minor:
        raise AssertionError("minor selection would reuse the withdrawn version")
    for text in ("0.14.0", "0.14.000"):
        expect_system_exit(
            lambda: RELEASE_VERSION.validate_version_override(
                RELEASE_VERSION.parse_version(text), RELEASE_VERSION.parse_version("0.13.2"), latest
            ),
            "is withdrawn",
            "withdrawn override",
        )
        output = repo / f"notes-{text}.md"
        expect_system_exit(
            lambda: CHANGELOG.main([
                "generate_release_changelog.py", "--source-root", str(repo),
                "--version", text, "--version-tag", text, "--release-tag", f"v{text}",
                "--repo", "owner/repo", "--output", str(output),
            ]),
            "is withdrawn",
            "withdrawn notes publication",
        )
        if output.exists():
            raise AssertionError("withdrawn release notes were generated")

    git(repo, "tag", "v0.15.000")
    if VERSION.read_base_version(repo, "") != "0.15.000":
        raise AssertionError("withdrawal policy capped future valid releases")
    if RELEASE_VERSION.find_latest_release_tag(repo)[0] != "v0.15.000":
        raise AssertionError("manual release selection ignored a future valid release")


def validate_opend3_version_iteration() -> None:
    expect_system_exit(
        lambda: VERSION.resolve_auto_iteration_date("20260231"),
        "real UTC calendar date",
        "invalid auto iteration date",
    )

    original_run_git = VERSION.run_git
    VERSION.run_git = lambda _root, *_args: "\n".join(
        [
            "dev-0.1.010-dev.20260623.1",
            "dev-0.1.010-dev.20260623.10",
            "dev-0.1.010-dev.20260623.2",
            "dev-0.1.010-dev.20260623.preview",
        ]
    )
    try:
        iteration = VERSION.compute_auto_iteration(Path("."), "0.1.010", "dev", "20260623")
    finally:
        VERSION.run_git = original_run_git

    if iteration != "20260623.11":
        raise AssertionError(f"auto iteration should follow the highest suffix, got {iteration!r}")


def validate_version_header_build_refresh_contract() -> None:
    meson_text = (ROOT / "meson.build").read_text(encoding="utf-8")
    for token in (
        "generated_version_header = custom_target(",
        "output: ['opend3_version_generated.h', 'opend3_build_id_generated.h'],",
        "'--header-out', '@OUTPUT0@',",
        "'--build-id-header-out', '@OUTPUT1@',",
        "build_always_stale: true",
        "build_by_default: true",
        "opend3_engine_sources += [opend3_paks_generated_header, generated_version_header]",
        "game_sources += [savegame_compat_header, generated_version_header]",
        "game_d3xp_sources = files(game_d3xp_absolute_paths) + [savegame_compat_header, generated_version_header]",
        "opend3_dedicated_sources += [opend3_paks_generated_header, generated_version_header]",
    ):
        if token not in meson_text:
            raise AssertionError(f"version header build-refresh contract is missing {token!r}")

    for token in (
        "'--header-out', generated_version_header_path,",
        "'--build-id-header-out', generated_build_id_header_path,",
    ):
        if token not in meson_text:
            raise AssertionError(f"configure-time version header bootstrap is missing {token!r}")

    # The Git SHA, dirty flag and commit count change with every commit, so
    # they live in their own header. If a header that nearly every translation
    # unit includes pulls them in, every commit (and the first edit after one)
    # recompiles the whole tree.
    build_id_header = "opend3_build_id_generated.h"
    volatile_headers = (build_id_header, "BuildVersion.h", "AutoVersion.h")
    for shared in (
        "src/framework/licensee.h",
        "src/idlib/precompiled.h",
        "src/game/Game_local.h",
        "src/d3xp/Game_local.h",
    ):
        includes = [
            line for line in (ROOT / shared).read_text(encoding="latin-1").splitlines()
            if line.lstrip().startswith("#include")
        ]
        for line in includes:
            if any(header in line for header in volatile_headers):
                raise AssertionError(f"{shared} includes per-commit version data: {line.strip()}")

    header_dir = WORK / "version-header-split"
    header_dir.mkdir(parents=True, exist_ok=True)
    stable = header_dir / "opend3_version_generated.h"
    build_id = header_dir / build_id_header
    subprocess.run(
        [
            sys.executable, str(BUILD_DIR / "opend3_version.py"), "--source-root", str(ROOT),
            "--header-out", str(stable), "--build-id-header-out", str(build_id),
        ],
        check=True, capture_output=True, text=True,
    )
    stable_text = stable.read_text(encoding="utf-8")
    for macro in (
        "OPEND3_VERSION ", "OPEND3_VERSION_TAG", "OPEND3_VERSION_DATE",
        "OPEND3_PRODUCT_VERSION_FULL", "OPEND3_VERSION_RESOURCE_", "OPEND3_VERSION_GIT_",
        "OPEND3_VERSION_COMMIT_COUNT",
    ):
        if macro in stable_text:
            raise AssertionError(f"release-version header carries per-commit macro {macro.strip()}")
    build_id_text = build_id.read_text(encoding="utf-8")
    for token in ('#include "opend3_version_generated.h"', "OPEND3_VERSION_GIT_SHA", "OPEND3_VERSION_RESOURCE_BUILD"):
        if token not in build_id_text:
            raise AssertionError(f"build-id header is missing {token}")


def validate_release_build_history() -> None:
    root = WORK / "version-history"
    source = root / "source"
    source.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(source)], check=True)
    for index in range(3):
        write_file(source / "revision.txt", str(index))
        subprocess.run(["git", "-C", str(source), "add", "revision.txt"], check=True)
        subprocess.run([
            "git", "-C", str(source), "-c", "user.name=Release Test",
            "-c", "user.email=release-test@example.invalid", "commit", "-qm", str(index),
        ], check=True)
    command = [
        sys.executable, str(BUILD_DIR / "opend3_version.py"),
        "--base-version", "0.13.1", "--track", "stable", "--source-root",
    ]
    full = subprocess.run(command + [str(source)], capture_output=True, text=True, check=True)
    if "resource_build=3\n" not in full.stdout:
        raise AssertionError("stable savegame build number must reflect complete engine history")
    shallow = root / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", source.as_uri(), str(shallow)], check=True)
    header = root / "rejected-version.h"
    rejected = subprocess.run(
        command + [str(shallow), "--header-out", str(header)], capture_output=True, text=True,
    )
    if rejected.returncode == 0 or "complete Git history" not in rejected.stderr or header.exists():
        raise AssertionError("shallow stable builds must fail before writing unusable save metadata")


def validate_release_version_floor_and_docs_classification() -> None:
    current = RELEASE_VERSION.parse_version("0.1.011")
    lower = RELEASE_VERSION.parse_version("0.1.010")
    latest = ("v0.1.012", RELEASE_VERSION.parse_version("0.1.012"))

    expect_system_exit(
        lambda: RELEASE_VERSION.validate_version_override(lower, current, None),
        "must not be lower than the configured project version",
        "version override current floor",
    )
    expect_system_exit(
        lambda: RELEASE_VERSION.validate_version_override(current, current, latest),
        "must not be lower than the latest published release",
        "version override latest floor",
    )

    category, weight, is_major = RELEASE_VERSION.classify_path("docs/user/getting-started.md")
    if (category, weight, is_major) != ("docs", 0, False):
        raise AssertionError(f"docs/user path was not classified as docs-only: {(category, weight, is_major)!r}")
    category, weight, is_major = RELEASE_VERSION.classify_path("assets/docs/img/banner.png")
    if (category, weight, is_major) != ("docs", 0, False):
        raise AssertionError(f"docs asset path was not classified as docs-only: {(category, weight, is_major)!r}")
    category, weight, is_major = RELEASE_VERSION.classify_path("assets/icons/doom3.ico")
    if (category, weight, is_major) != ("packaging", 2, False):
        raise AssertionError(f"packaged icon path was not classified as packaging: {(category, weight, is_major)!r}")
    category, weight, is_major = RELEASE_VERSION.classify_path("assets/linux/openD3-steamdeck.in")
    if (category, weight, is_major) != ("platform", 2, False):
        raise AssertionError(f"Linux launcher asset path was not classified as platform: {(category, weight, is_major)!r}")

    scale, reason, score = RELEASE_VERSION.analyze_change_scale(
        ["docs/user/getting-started.md"],
        commit_count=1,
        additions=10,
        deletions=0,
    )
    if (scale, score) != ("patch", 0) or "Only documentation" not in reason:
        raise AssertionError(f"docs/user-only change should stay docs-only, got {(scale, reason, score)!r}")

    scale, reason, score = RELEASE_VERSION.analyze_change_scale(
        ["assets/icons/quake4.ico"],
        commit_count=1,
        additions=1,
        deletions=1,
    )
    if (scale, score) != ("patch", 2) or "Only documentation" in reason:
        raise AssertionError(f"packaged asset change should not be docs-only, got {(scale, reason, score)!r}")


def validate_release_docs_output_guard() -> None:
    source_root = WORK / "docs-source"
    write_file(source_root / "README.md", "# Docs\n\nBody\n")

    expect_runtime_error(
        lambda: DOCS.validate_output_root(source_root, source_root),
        "source root",
        "docs output source root guard",
    )
    expect_runtime_error(
        lambda: DOCS.validate_output_root(source_root, source_root.parent),
        "parent directories",
        "docs output parent guard",
    )
    expect_runtime_error(
        lambda: DOCS.validate_output_root(source_root, source_root / "docs/user"),
        "source-controlled",
        "docs output source-controlled guard",
    )

    DOCS.validate_output_root(source_root, source_root / ".tmp" / "docs")
    DOCS.validate_output_root(source_root, source_root / "builddir-ci-linux" / "docs")

    output_file = source_root / ".tmp" / "docs-file"
    write_file(output_file, "not a directory\n")
    expect_runtime_error(
        lambda: DOCS.validate_output_root(source_root, output_file),
        "not a directory",
        "docs output file guard",
    )

    output_target = source_root / ".tmp" / "docs-target"
    output_target.mkdir(parents=True, exist_ok=True)
    output_link = source_root / ".tmp" / "docs-link"
    if make_symlink(output_target, output_link, target_is_directory=True):
        expect_runtime_error(
            lambda: DOCS.validate_output_root(source_root, output_link),
            "symlinked output",
            "docs symlinked output guard",
        )

    source_target = WORK / "docs-source-target"
    source_target.mkdir(parents=True, exist_ok=True)
    source_link = WORK / "docs-source-link"
    if make_symlink(source_target, source_link, target_is_directory=True):
        expect_runtime_error(
            lambda: DOCS.validate_source_root(source_link),
            "source root must not be a symlink",
            "docs symlinked source root guard",
        )


def validate_release_docs_layout() -> None:
    source_root = WORK / "docs-layout-source"
    legacy_user_root = "docs" + "-user"
    legacy_dev_root = "docs" + "-dev"
    write_file(source_root / "README.md", "# Docs\n\nProject docs.\n")
    write_file(source_root / "LICENSING.md", "# Licensing\n\nComponent terms.\n")
    write_file(source_root / "docs" / "user" / "getting-started.md", "# Getting Started\n\nUser guide.\n")
    write_file(source_root / "docs" / "dev" / "platform-support.md", "# Platform Support\n\nDeveloper guide.\n")
    write_file(source_root / "docs" / "dev" / "roadmap.md", "# openD3 development roadmap\n\nActive plan.\n")
    write_file(source_root / "docs" / "dev" / "proposals" / "renderer.md", "# Renderer Proposal\n\nResearch.\n")
    write_file(source_root / "docs" / "dev" / "archive" / "2026-10-18" / "README.md", "# Planning archive\n\nHistorical plans.\n")
    write_file(source_root / "docs" / "dev" / "archive" / "2026-10-18" / "plans" / "renderer.md", "# Old renderer plan\n\nSuperseded.\n")
    write_file(source_root / legacy_user_root / "legacy.md", "# Old User Path\n\nIgnored.\n")
    write_file(source_root / legacy_dev_root / "legacy.md", "# Old Dev Path\n\nIgnored.\n")

    sources = {relative.as_posix() for relative in DOCS.collect_doc_sources(source_root)}
    expected = {
        "README.md",
        "LICENSING.md",
        "docs/user/getting-started.md",
        "docs/dev/platform-support.md",
        "docs/dev/roadmap.md",
        "docs/dev/proposals/renderer.md",
        "docs/dev/archive/2026-10-18/README.md",
        "docs/dev/archive/2026-10-18/plans/renderer.md",
    }
    missing = expected - sources
    if missing:
        raise AssertionError(f"release docs did not collect new docs layout entries: {sorted(missing)!r}")
    unexpected_legacy = {f"{legacy_user_root}/legacy.md", f"{legacy_dev_root}/legacy.md"} & sources
    if unexpected_legacy:
        raise AssertionError(f"release docs still collect legacy docs layout entries: {sorted(unexpected_legacy)!r}")

    classifications = {
        "README.md": "Project",
        "docs/user/getting-started.md": "User Guides",
        "docs/dev/platform-support.md": "Developer Guides",
        "docs/dev/roadmap.md": "Developer Guides",
        "docs/dev/proposals/renderer.md": "Research and Proposals",
        "docs/dev/archive/2026-10-18/README.md": "Planning Archive",
        "docs/dev/archive/2026-10-18/plans/renderer.md": "Planning Archive",
    }
    for relative, expected_group in classifications.items():
        group = DOCS.classify_group(Path(relative))
        if group != expected_group:
            raise AssertionError(f"{relative} classified as {group!r}, expected {expected_group!r}")

    specs = DOCS.build_doc_specs(source_root)
    developer_docs = [spec for spec in specs if spec.group == "Developer Guides"]
    if developer_docs[0].source_relative != Path("docs/dev/roadmap.md") or developer_docs[0].nav_title != "Development roadmap":
        raise AssertionError("the active development roadmap must lead developer navigation")
    sidebar = DOCS.render_sidebar(specs, Path("index.html"))
    if "<h3>Planning Archive</h3>" not in sidebar:
        raise AssertionError("archived plans need their own sidebar group")
    index = DOCS.render_index_page(specs, "1.2.3", "Windows", "x64")
    for button in (
        '<a class="button" href="docs/user/getting-started.html">Getting Started</a>',
        '<a class="button" href="docs/dev/doom3-rebase.html">Rebase Record</a>',
    ):
        if button not in index:
            raise AssertionError(f"the documentation portal needs its prominent link {button!r}")
    if "Historical plans and proposals, superseded by the development roadmap." not in index:
        raise AssertionError("the planning archive must be clearly labelled historical")


def validate_release_docs_symlink_and_link_guards() -> None:
    source_root = WORK / "docs-symlink-source"
    target = WORK / "docs-symlink-target.md"
    write_file(target, "# Leaked\n\nOutside content.\n")
    readme_link = source_root / "README.md"
    readme_link.parent.mkdir(parents=True, exist_ok=True)
    if make_symlink(target, readme_link):
        expect_runtime_error(
            lambda: DOCS.collect_doc_sources(source_root),
            "symlinked documentation source",
            "root documentation source symlink guard",
        )

    nested_root = WORK / "docs-nested-symlink-source"
    write_file(nested_root / "README.md", "# Docs\n\nBody\n")
    nested_link = nested_root / "docs" / "user" / "linked.md"
    nested_link.parent.mkdir(parents=True, exist_ok=True)
    if make_symlink(target, nested_link):
        expect_runtime_error(
            lambda: DOCS.collect_doc_sources(nested_root),
            "symlinked documentation source",
            "nested documentation source symlink guard",
        )

    asset_root = WORK / "docs-assets" / "img"
    asset_dest = WORK / "docs-assets-out"
    write_file(asset_root / "safe.png", "not really an image\n")
    asset_link = asset_root / "leak.png"
    if make_symlink(target, asset_link):
        expect_runtime_error(
            lambda: DOCS.copy_docs_asset_tree(asset_root, asset_dest),
            "symlinked documentation asset",
            "documentation asset symlink guard",
        )

    auxiliary_root = WORK / "docs-auxiliary-source"
    auxiliary_link = auxiliary_root / "LICENSE"
    auxiliary_link.parent.mkdir(parents=True, exist_ok=True)
    if make_symlink(target, auxiliary_link):
        expect_runtime_error(
            lambda: DOCS.copy_docs_auxiliary_file(auxiliary_root, Path("LICENSE"), WORK / "docs-auxiliary-out" / "LICENSE"),
            "symlinked documentation auxiliary file",
            "documentation auxiliary symlink guard",
        )

    prepared = DOCS.prepare_markdown(
        "[bad](javascript:alert(1)) "
        "![inline](data:text/html,evil) "
        "[file](file:///tmp/leak) "
        "[ok](https://example.invalid/docs)"
    )
    for unsafe in ("javascript:", "data:text", "file:///"):
        if unsafe in prepared:
            raise AssertionError(f"unsafe generated-docs URI scheme survived rewrite: {prepared!r}")
    if "[ok](https://example.invalid/docs)" not in prepared:
        raise AssertionError(f"safe HTTPS link was not preserved: {prepared!r}")
    prepared = DOCS.prepare_markdown(
        "[![Licence](https://example.invalid/badge.svg)](LICENSING.md) "
        "[Game sources](src/game/)", source_relative=Path('README.md'),
        rendered_sources={'readme.md','licensing.md'})
    assert '](LICENSING.html)' in prepared
    assert 'https://github.com/themuffinator/openD3/tree/main/src/game' in prepared


def validate_docs_link_integrity_work_roots() -> None:
    first = DOC_LINKS.make_work_root()
    second = DOC_LINKS.make_work_root()
    expected_parent = ROOT / ".tmp" / "docs-link-integrity"
    if first == second:
        raise AssertionError(f"docs link integrity work roots are not unique: {first}")
    if first.parent != expected_parent or second.parent != expected_parent:
        raise AssertionError(f"docs link integrity work roots are outside the expected temp root: {first}, {second}")
    if str(os.getpid()) not in first.name or str(os.getpid()) not in second.name:
        raise AssertionError(f"docs link integrity work roots do not include the process id: {first}, {second}")


def validate_docs_link_integrity_local_link_guards() -> None:
    source_root = WORK / "docs-link-integrity-source"
    outside = WORK / "outside-doc.md"
    write_file(outside, "# Outside\n")
    write_file(source_root / "README.md", "[outside](../outside-doc.md)\n")

    expect_exception(
        lambda: DOC_LINKS.validate_markdown_links_for_sources([source_root / "README.md"], source_root),
        AssertionError,
        "escapes documentation root",
        "docs link integrity escaped local Markdown link",
    )

    symlink_source_root = WORK / "docs-link-integrity-symlink-source"
    write_file(symlink_source_root / "README.md", "# Root\n")
    symlinked_doc = symlink_source_root / "docs" / "user" / "linked.md"
    symlinked_doc.parent.mkdir(parents=True, exist_ok=True)
    if make_symlink(outside, symlinked_doc):
        expect_exception(
            lambda: DOC_LINKS.markdown_sources(symlink_source_root),
            AssertionError,
            "symlinked Markdown source",
            "docs link integrity symlinked Markdown source",
        )

    symlinked_text = symlink_source_root / "docs" / "user" / "linked.txt"
    if make_symlink(outside, symlinked_text):
        expect_exception(
            lambda: DOC_LINKS.iter_text_files(symlink_source_root),
            AssertionError,
            "must not be a symlink",
            "docs link integrity symlinked text source",
        )


def validate_icon_sync_symlink_guards() -> None:
    icon_root = WORK / "icon-sync"
    target = icon_root / "real.ico"
    link = icon_root / "doom3.ico"
    write_file(target, "ico\n")
    if make_symlink(target, link):
        expect_file_not_found(
            lambda: SYNC_ICONS.ensure_file(link, "ICO icon"),
            "must not be a symlink",
            "sync_icons required file symlink guard",
        )

    png_target = icon_root / "real.png"
    png_link = icon_root / "prey_1024.png"
    write_file(png_target, "png\n")
    if make_symlink(png_target, png_link):
        expect_file_not_found(
            lambda: SYNC_ICONS.highest_png_source(icon_root),
            "must not be a symlink",
            "sync_icons PNG source symlink guard",
        )

    output_target = icon_root / "output-target.png"
    output_link = icon_root / "prey_16.png"
    write_file(output_target, "outside\n")
    if make_symlink(output_target, output_link):
        expect_runtime_error(
            lambda: SYNC_ICONS.ensure_writable_icon_output(output_link),
            "must not be a symlink",
            "sync_icons generated output symlink guard",
        )


def validate_windows_installer_payload_requirements() -> None:
    package_dir = WORK / "installer-package"
    required = [
        "openD3-client_x64.exe",
        "openD3-client_x64.pdb",
        "openD3-ded_x64.exe",
        "openD3-ded_x64.pdb",
        "openD3-updater_x64.exe",
        "README.html",
        "LICENSE",
        "LICENSING.md",
        "LICENSES/PREY-SDK-EULA.rtf",
        "docs/index.html",
        "baseod3/mod.json",
        *(f"baseod3/{name}" for name in INSTALLER.OPEND3_PACK_NAMES),
        "baseod3/game_x64.pdb",
    ]
    for relative in required:
        write_file(package_dir / relative)

    expect_file_not_found(
        lambda: INSTALLER.validate_package_dir(package_dir, "x64"),
        "OpenAL32.dll",
        "installer missing OpenAL runtime",
    )
    write_file(package_dir / "OpenAL32.dll")
    expect_file_not_found(
        lambda: INSTALLER.validate_package_dir(package_dir, "x64"),
        "game_x64.dll",
        "installer missing game module DLL",
    )
    write_file(package_dir / "baseod3" / "game_x64.dll")
    INSTALLER.validate_package_dir(package_dir, "x64")


def validate_windows_installer_symlink_guards() -> None:
    package_dir = WORK / "installer-symlink-package"
    required = [
        "openD3-client_x64.exe",
        "openD3-client_x64.pdb",
        "openD3-ded_x64.exe",
        "openD3-ded_x64.pdb",
        "openD3-updater_x64.exe",
        "OpenAL32.dll",
        "README.html",
        "LICENSE",
        "LICENSING.md",
        "LICENSES/PREY-SDK-EULA.rtf",
        "docs/index.html",
        "baseod3/mod.json",
        *(f"baseod3/{name}" for name in INSTALLER.OPEND3_PACK_NAMES),
        "baseod3/game_x64.dll",
        "baseod3/game_x64.pdb",
    ]
    for relative in required:
        write_file(package_dir / relative)

    real_client = package_dir / "real-client.exe"
    write_file(real_client, "client\n")
    (package_dir / "openD3-client_x64.exe").unlink()
    if make_symlink(real_client, package_dir / "openD3-client_x64.exe"):
        expect_file_not_found(
            lambda: INSTALLER.validate_package_dir(package_dir, "x64"),
            "must not be symlinks",
            "installer payload symlink guard",
        )

    output_dir = WORK / "installer-output"
    script_path = output_dir / "opend3-0.1.010-windows-x64-setup.iss"
    installer_path = output_dir / "opend3-0.1.010-windows-x64-setup.exe"
    outside = WORK / "installer-output-outside.iss"
    write_file(outside, "outside\n")
    script_path.parent.mkdir(parents=True, exist_ok=True)
    if make_symlink(outside, script_path):
        expect_runtime_error(
            lambda: INSTALLER.validate_output_paths(output_dir, script_path, installer_path),
            "through symlink",
            "installer script output symlink guard",
        )

    output_target = WORK / "installer-output-target"
    output_target.mkdir(parents=True, exist_ok=True)
    output_link = WORK / "installer-output-link"
    if make_symlink(output_target, output_link, target_is_directory=True):
        expect_runtime_error(
            lambda: INSTALLER.validate_output_paths(
                output_link,
                output_link / "opend3-0.1.010-windows-x64-setup.iss",
                output_link / "opend3-0.1.010-windows-x64-setup.exe",
            ),
            "must not be a symlink",
            "installer output directory symlink guard",
        )

    package_target = WORK / "installer-package-target"
    package_target.mkdir(parents=True, exist_ok=True)
    package_link = WORK / "installer-package-link"
    if make_symlink(package_target, package_link, target_is_directory=True):
        expect_file_not_found(
            lambda: INSTALLER.require_directory_arg(package_link, "package directory", must_exist=True),
            "must not be a symlink",
            "installer raw package directory symlink guard",
        )

    asset_target = WORK / "installer-template-target.iss"
    asset_link = WORK / "installer-template-link.iss"
    write_file(asset_target, "; template\n")
    if make_symlink(asset_target, asset_link):
        expect_file_not_found(
            lambda: INSTALLER.require_regular_file(asset_link, "installer template"),
            "must not be a symlink",
            "installer template symlink guard",
        )


def validate_windows_installer_input_escaping() -> None:
    expect_exception(
        lambda: INSTALLER.validate_version("0.1/bad"),
        ValueError,
        "dotted numeric",
        "installer version validation",
    )
    expect_exception(
        lambda: INSTALLER.validate_filename_token("../escape", "version tag"),
        ValueError,
        "file-name-safe",
        "installer version tag validation",
    )

    rendered = INSTALLER.render_installer_script(
        '#define PackageSource "@@PACKAGE_SOURCE@@"\n@@OUTPUT_BASENAME@@\n',
        package_dir=Path('C:/release/opend3 "quoted"'),
        output_dir=Path("C:/out"),
        version="0.1.010",
        version_tag="0.1.010",
        arch="x64",
        setup_icon_file=Path("C:/icons/doom3.ico"),
    )
    expected_source = INSTALLER.inno_string_contents(Path('C:/release/opend3 "quoted"'))
    if f'#define PackageSource "{expected_source}"' not in rendered:
        raise AssertionError(f"installer PackageSource was not escaped for Inno Setup:\n{rendered}")


def validate_discord_release_download_suffixes() -> None:
    announcer = (ROOT / ".github" / "scripts" / "announce-release-discord.mjs").read_text(encoding="utf-8")
    for suffix in (
        "macos-arm64-opengl.dmg",
        "macos-arm64-metal.dmg",
        "macos-arm64-opengl-unsigned.tar.gz",
        "macos-arm64-metal-unsigned.tar.gz",
    ):
        if suffix not in announcer:
            raise AssertionError(f"Discord release announcer is missing macOS download suffix {suffix!r}")
    for token in (
        '["linux-arm64.tar.xz", "Linux ARM64"]',
        'findAssetBySuffix(assets, "linux-arm64-preview.tar.xz")',
        'markdownLink("Linux ARM64 preview", linuxArm64PreviewAsset.browser_download_url)',
        "validateDiscordWebhookUrl",
        "validateGitHubRepoSlug",
        "validateHttpsUrl",
        "DISCORD_WEBHOOK_URL must point at a Discord webhook API path",
        "contains characters that are unsafe in Discord Markdown",
        "new Set([\"discord.com\", \"discordapp.com\"])",
        "new Set([\"github.com\"])",
    ):
        if token not in announcer:
            raise AssertionError(f"Discord release announcer is missing validation token {token!r}")


def validate_release_source_provenance_verifier() -> None:
    root = WORK / "source-provenance"
    project = make_git_repo(root / "openD3")
    gamelibs = make_git_repo(root / "openD3-GameLibs")
    commit_file(project, ".gitignore", ".tmp/\n", "project source")
    commit_file(gamelibs, "game-source.txt", "game\n", "game source")
    project_sha = git(project, "rev-parse", "HEAD")
    gamelibs_sha = git(gamelibs, "rev-parse", "HEAD")
    manifest_path = project / "builddir" / ".tmp" / "opend3_gamelibs_stage" / "opend3_gamelibs_stage_manifest.json"
    manifest = {
        "format": 1,
        "projectGitCommit": project_sha,
        "projectGitDirty": False,
        "gameLibsGitCommit": gamelibs_sha,
        "gameLibsGitDirty": False,
        "fileCount": 0,
        "files": [],
    }
    write_file(manifest_path, json.dumps(manifest) + "\n")

    SOURCE_PROVENANCE.verify_release_source_provenance(
        project,
        gamelibs,
        manifest_path,
        project_sha,
        gamelibs_sha,
    )
    expect_runtime_error(
        lambda: SOURCE_PROVENANCE.verify_release_source_provenance(
            project,
            gamelibs,
            manifest_path,
            "0" * 40,
            gamelibs_sha,
        ),
        "does not match expected release commit",
        "mismatched checked-out project SHA",
    )

    manifest["gameLibsGitCommit"] = "f" * 40
    write_file(manifest_path, json.dumps(manifest) + "\n")
    expect_runtime_error(
        lambda: SOURCE_PROVENANCE.verify_release_source_provenance(
            project,
            gamelibs,
            manifest_path,
            project_sha,
            gamelibs_sha,
        ),
        "staged openD3-GameLibs commit",
        "mismatched staged GameLibs SHA",
    )

    manifest["gameLibsGitCommit"] = gamelibs_sha
    write_file(manifest_path, json.dumps(manifest) + "\n")
    write_file(gamelibs / "game-source.txt", "dirty\n")
    expect_runtime_error(
        lambda: SOURCE_PROVENANCE.verify_release_source_provenance(
            project,
            gamelibs,
            manifest_path,
            project_sha,
            gamelibs_sha,
        ),
        "checkout is dirty",
        "dirty checked-out GameLibs source",
    )


def validate_linux_release_artifact_helper_contracts() -> None:
    root = WORK / "linux-release-artifacts"
    root.mkdir(parents=True, exist_ok=True)
    for diagnostic_library in ("libasan.so.8", "libubsan.so.1", "libclang_rt.tsan-x86_64.so"):
        if LINUX_RELEASE_ARTIFACTS.FORBIDDEN_DIAGNOSTIC_LIB_RE.search(diagnostic_library) is None:
            raise AssertionError(f"diagnostic dependency was not rejected: {diagnostic_library}")

    binary_path = root / "openD3-ded_x64"
    binary_path.write_bytes(b"synthetic ELF fixture")
    original_readelf_output = LINUX_RELEASE_ARTIFACTS.staged_validator.readelf_output
    original_which = LINUX_RELEASE_ARTIFACTS.shutil.which
    original_run = LINUX_RELEASE_ARTIFACTS.subprocess.run
    dynamic_section = ""

    def fake_readelf_output(path: Path, args: list[str], source_root: Path) -> str:
        if path != binary_path or args != ["-W", "-d"] or source_root != root:
            raise AssertionError("unexpected release dependency readelf request")
        return dynamic_section

    def fake_which(program: str) -> str | None:
        return "/usr/bin/ldd" if program == "ldd" else original_which(program)

    def fake_run(command, **kwargs):
        if command != ["/usr/bin/ldd", "-r", str(binary_path)]:
            raise AssertionError(f"unexpected release dependency command: {command!r}")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    try:
        LINUX_RELEASE_ARTIFACTS.staged_validator.readelf_output = fake_readelf_output
        LINUX_RELEASE_ARTIFACTS.shutil.which = fake_which
        LINUX_RELEASE_ARTIFACTS.subprocess.run = fake_run
        dynamic_section = """
 0x0000000000000001 (NEEDED)             Shared library: [ld-linux-x86-64.so.2]
 0x0000000000000001 (NEEDED)             Shared library: [libc.so.6]
"""
        LINUX_RELEASE_ARTIFACTS.validate_linux_dependency_contract(
            root,
            [(binary_path, "x64", False)],
        )

        dynamic_section = """
 0x0000000000000001 (NEEDED)             Shared library: [ld-linux-aarch64.so.1]
 0x0000000000000001 (NEEDED)             Shared library: [libc.so.6]
"""
        expect_runtime_error(
            lambda: LINUX_RELEASE_ARTIFACTS.validate_linux_dependency_contract(
                root,
                [(binary_path, "x64", False)],
            ),
            "ld-linux-aarch64.so.1",
            "cross-architecture release loader dependency",
        )
    finally:
        LINUX_RELEASE_ARTIFACTS.staged_validator.readelf_output = original_readelf_output
        LINUX_RELEASE_ARTIFACTS.shutil.which = original_which
        LINUX_RELEASE_ARTIFACTS.subprocess.run = original_run

    filename = "openD3-client_x64.debug"
    crc = 0x12345678
    encoded_name = filename.encode("ascii") + b"\0"
    padded_name = encoded_name + b"\0" * ((4 - len(encoded_name) % 4) % 4)
    parsed_filename, parsed_crc = LINUX_RELEASE_ARTIFACTS.parse_gnu_debuglink_section(
        padded_name + crc.to_bytes(4, byteorder="little"), "little"
    )
    if (parsed_filename, parsed_crc) != (filename, crc):
        raise AssertionError("GNU debuglink parser did not preserve filename/CRC")
    expect_runtime_error(
        lambda: LINUX_RELEASE_ARTIFACTS.parse_gnu_debuglink_section(
            b"../escape.debug\0\0" + crc.to_bytes(4, byteorder="little"), "little"
        ),
        "unsafe filename",
        "unsafe GNU debuglink filename",
    )

    build_id_bytes = bytes.fromhex("0123456789abcdef0123456789abcdef01234567")
    build_id_note = (
        (4).to_bytes(4, "little")
        + len(build_id_bytes).to_bytes(4, "little")
        + (3).to_bytes(4, "little")
        + b"GNU\0"
        + build_id_bytes
    )
    if LINUX_RELEASE_ARTIFACTS.parse_gnu_build_id_note(build_id_note, "little") != build_id_bytes.hex():
        raise AssertionError("GNU build-ID parser did not preserve the note description")

    debug_file = root / filename
    debug_file.write_bytes(b"detached symbols\0\xff")
    expected_crc = zlib.crc32(debug_file.read_bytes()) & 0xFFFFFFFF
    if LINUX_RELEASE_ARTIFACTS.gnu_debuglink_crc32(debug_file) != expected_crc:
        raise AssertionError("GNU debuglink CRC helper disagrees with zlib CRC32")

    package_name = "opend3-1.2.3-linux-x64"
    archive_path = root / f"{package_name}.tar.xz"
    payload = b"version metadata\n"
    with tarfile.open(archive_path, "w:xz") as archive:
        info = tarfile.TarInfo(f"{package_name}/VERSION.txt")
        info.size = len(payload)
        info.mode = 0o644
        archive.addfile(info, io.BytesIO(payload))
    extracted = LINUX_RELEASE_ARTIFACTS.extract_linux_runtime_archive(
        archive_path, root / "valid-extract"
    )
    if (extracted / "VERSION.txt").read_bytes() != payload:
        raise AssertionError("bounded Linux archive extractor changed regular-file bytes")

    unsafe_archive = root / "opend3-1.2.4-linux-x64.tar.xz"
    with tarfile.open(unsafe_archive, "w:xz") as archive:
        info = tarfile.TarInfo("opend3-1.2.4-linux-x64/../escape")
        info.size = len(payload)
        info.mode = 0o644
        archive.addfile(info, io.BytesIO(payload))
    expect_runtime_error(
        lambda: LINUX_RELEASE_ARTIFACTS.extract_linux_runtime_archive(
            unsafe_archive, root / "unsafe-extract"
        ),
        "escapes its root",
        "Linux runtime archive traversal",
    )
    if (root / "escape").exists():
        raise AssertionError("unsafe Linux archive extraction wrote outside its isolated root")


def validate_release_game_layer_helpers() -> None:
    """Retired layer artifacts cannot become release runtime requirements."""
    runtime_root = WORK / "linux-layer-runtime"
    runtime_root.mkdir(parents=True, exist_ok=True)
    baseline = LINUX_RELEASE_ARTIFACTS.expected_runtime_binaries(runtime_root, "x64")
    layer_dir = runtime_root / "q4xbase"
    write_file(layer_dir / "game-sp_x64.so")
    write_file(layer_dir / "game_x64.so")
    write_file(layer_dir / "mod.json", '{"layer":"awakening"}\n')
    assert LINUX_RELEASE_ARTIFACTS.packaged_layer_dirs(runtime_root) == []
    assert LINUX_RELEASE_ARTIFACTS.expected_runtime_binaries(runtime_root, "x64") == baseline

def validate_release_asset_set_helper_contracts() -> None:
    root = WORK / "release-asset-set"
    artifact_dir = root / "artifacts"
    artifact_dir.mkdir(parents=True)
    expected = [
        "opend3-1.2.3-linux-x64.tar.xz",
        "opend3-1.2.3-linux-arm64.tar.xz",
        "opend3-1.2.3-windows-x64.zip",
        "opend3-1.2.3-macos-arm64-metal-unsigned.tar.gz",
        "opend3-1.2.3-android-arm64-experimental.apk",
        "opend3-1.2.3-android-dependency-sources.tar.xz",
    ]
    def write_archive(path: Path) -> None:
        payload = b"verified runtime fixture\n"
        if path.suffix in {".zip", ".apk"}:
            with ZipFile(path, "w") as archive:
                archive.writestr("runtime.txt", payload)
        else:
            mode = "w:gz" if path.name.endswith(".tar.gz") else "w:xz"
            with tarfile.open(path, mode) as archive:
                member = tarfile.TarInfo("runtime.txt")
                member.size = len(payload)
                archive.addfile(member, io.BytesIO(payload))
    for name in expected:
        write_archive(artifact_dir / name)

    verified = RELEASE_ASSET_SET.verify_asset_set(artifact_dir, expected)
    if verified != tuple(expected):
        raise AssertionError("release asset whitelist changed its approved ordering")
    published = [
        {"name": name, "size": (artifact_dir / name).stat().st_size,
         "digest": "sha256:" + hashlib.sha256((artifact_dir / name).read_bytes()).hexdigest()}
        for name in expected
    ]
    RELEASE_ASSET_SET.verify_published_assets(artifact_dir, verified, published)
    published[0]["digest"] = "sha256:" + "0" * 64
    expect_runtime_error(
        lambda: RELEASE_ASSET_SET.verify_published_assets(artifact_dir, verified, published),
        "size/SHA-256 mismatch", "wrong uploaded bytes with the same filename and size",
    )
    for name in expected:
        path = artifact_dir / name
        intact = path.read_bytes()
        path.write_bytes(intact[:-8])
        expect_runtime_error(
            lambda: RELEASE_ASSET_SET.verify_asset_set(artifact_dir, expected),
            "truncated or corrupt", "truncated archive/footer before release upload",
        )
        path.write_bytes(intact)
    manifest = root / "approved-assets.txt"
    RELEASE_ASSET_SET.write_asset_manifest(manifest, verified)
    if manifest.read_text(encoding="utf-8").splitlines() != expected:
        raise AssertionError("release asset manifest does not contain the exact whitelist")
    expect_runtime_error(
        lambda: RELEASE_ASSET_SET.write_asset_manifest(manifest, verified),
        "must not already exist",
        "existing release asset manifest output",
    )

    extra = artifact_dir / "opend3-1.2.3-unapproved.txt"
    write_file(extra)
    expect_runtime_error(
        lambda: RELEASE_ASSET_SET.verify_asset_set(artifact_dir, expected),
        "unexpected:",
        "unexpected release artifact",
    )
    extra.unlink()

    missing = artifact_dir / expected[0]
    missing.unlink()
    expect_runtime_error(
        lambda: RELEASE_ASSET_SET.verify_asset_set(artifact_dir, expected),
        "missing:",
        "missing approved release artifact",
    )
    write_archive(missing)

    directory_entry = artifact_dir / "opend3-1.2.3-unapproved-directory"
    directory_entry.mkdir()
    expect_runtime_error(
        lambda: RELEASE_ASSET_SET.verify_asset_set(artifact_dir, expected),
        "non-regular:",
        "release artifact directory entry",
    )
    directory_entry.rmdir()

    symlink = artifact_dir / "opend3-1.2.3-unapproved-link"
    if make_symlink(artifact_dir / expected[0], symlink):
        expect_runtime_error(
            lambda: RELEASE_ASSET_SET.verify_asset_set(artifact_dir, expected),
            "non-regular:",
            "symlinked release artifact",
        )
        symlink.unlink()

    expect_runtime_error(
        lambda: RELEASE_ASSET_SET.verify_asset_set(artifact_dir, expected + [expected[0]]),
        "duplicate names",
        "duplicate release artifact whitelist entry",
    )
    expect_runtime_error(
        lambda: RELEASE_ASSET_SET.verify_asset_set(
            artifact_dir, ["../opend3-escape.tar.xz"]
        ),
        "unsafe expected release artifact name",
        "path-like release artifact whitelist entry",
    )


def main() -> None:
    shutil.rmtree(WORK, ignore_errors=True)
    try:
        validate_changelog_git_context_and_limits()
        validate_changelog_input_and_markdown_safety()
        validate_changelog_output_and_override_guards()
        validate_withdrawn_release_selection()
        validate_opend3_version_iteration()
        validate_version_header_build_refresh_contract()
        validate_release_build_history()
        validate_release_version_floor_and_docs_classification()
        validate_release_docs_output_guard()
        validate_release_docs_layout()
        validate_release_docs_symlink_and_link_guards()
        validate_docs_link_integrity_work_roots()
        validate_docs_link_integrity_local_link_guards()
        validate_icon_sync_symlink_guards()
        validate_windows_installer_payload_requirements()
        validate_windows_installer_symlink_guards()
        validate_windows_installer_input_escaping()
        validate_discord_release_download_suffixes()
        validate_release_source_provenance_verifier()
        validate_linux_release_artifact_helper_contracts()
        validate_release_game_layer_helpers()
        validate_release_asset_set_helper_contracts()
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
    print("release_tooling_safety: ok")


if __name__ == "__main__":
    main()
