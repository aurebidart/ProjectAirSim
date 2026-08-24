#!/usr/bin/env python3
"""Build and stage the Project AirSim plugin with the repository build entrypoint."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
from pathlib import Path


PACKAGED_PLUGIN_DIR = Path("packages/projectairsim_ue_plugin")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--ue-root", type=Path, default=os.environ.get("UE_ROOT"))
    parser.add_argument("--expected-ue-version")
    return parser.parse_args()


def read_unreal_version(ue_root: Path) -> str:
    build_version = ue_root / "Engine" / "Build" / "Build.version"
    if not build_version.is_file():
        raise RuntimeError(f"Unreal Build.version is missing: {build_version}")
    data = json.loads(build_version.read_text(encoding="utf-8-sig"))
    return f"{data['MajorVersion']}.{data['MinorVersion']}"


def build_command(host_system: str) -> list[str]:
    if host_system == "Windows":
        return ["cmd.exe", "/d", "/s", "/c", "build.cmd package_plugin"]
    if host_system == "Linux":
        return ["bash", "build.sh", "package_plugin"]
    raise RuntimeError(f"Unsupported host operating system: {host_system}")


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    output_dir = args.output_dir.resolve()
    ue_root = args.ue_root.resolve() if args.ue_root else None

    if not repo_root.is_dir():
        raise RuntimeError(f"Repository directory does not exist: {repo_root}")
    if ue_root is None:
        raise RuntimeError("UE_ROOT or --ue-root is required.")

    actual_ue_version = read_unreal_version(ue_root)
    if (
        args.expected_ue_version
        and actual_ue_version != args.expected_ue_version
    ):
        raise RuntimeError(
            f"Expected Unreal {args.expected_ue_version} but found "
            f"{actual_ue_version} at {ue_root}."
        )

    if output_dir.exists():
        raise RuntimeError(f"Refusing to overwrite existing output: {output_dir}")

    host_system = platform.system()
    entrypoint = repo_root / ("build.cmd" if host_system == "Windows" else "build.sh")
    if not entrypoint.is_file():
        raise RuntimeError(f"Repository build entrypoint is missing: {entrypoint}")

    environment = os.environ.copy()
    environment["UE_ROOT"] = str(ue_root)
    subprocess.run(
        build_command(host_system),
        cwd=repo_root,
        env=environment,
        check=True,
    )

    packaged_plugins = repo_root / PACKAGED_PLUGIN_DIR
    if not packaged_plugins.is_dir():
        raise RuntimeError(
            "The package_plugin target did not create its expected output: "
            f"{packaged_plugins}"
        )
    shutil.copytree(packaged_plugins, output_dir)
    print(
        json.dumps(
            {
                "output": str(output_dir),
                "platform": host_system,
                "unreal_version": actual_ue_version,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
