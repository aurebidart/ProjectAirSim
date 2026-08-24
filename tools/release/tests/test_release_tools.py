import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock


TOOLS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS_DIR))

import package_projectairsim_plugins  # noqa: E402


class ReleaseToolsTests(unittest.TestCase):
    def test_platform_build_commands_use_existing_entrypoints(self) -> None:
        self.assertEqual(
            package_projectairsim_plugins.build_command("Linux"),
            ["bash", "build.sh", "package_plugin"],
        )
        self.assertEqual(
            package_projectairsim_plugins.build_command("Windows"),
            ["cmd.exe", "/d", "/s", "/c", "build.cmd package_plugin"],
        )

    def test_package_plugins_delegates_to_repository_build(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            repository = root / "repository"
            ue_root = root / "UE_5.2"
            output = root / "staged-plugin"
            repository.mkdir()
            (repository / "build.sh").write_text(
                "#!/usr/bin/env bash\n"
                "set -euo pipefail\n"
                "test \"$1\" = package_plugin\n"
                "output=packages/projectairsim_ue_plugin/Plugins/ProjectAirSim\n"
                "mkdir -p \"$output\"\n"
                "printf '{}\\n' > \"$output/ProjectAirSim.uplugin\"\n",
                encoding="utf-8",
            )
            build_version = ue_root / "Engine" / "Build" / "Build.version"
            build_version.parent.mkdir(parents=True)
            build_version.write_text(
                json.dumps({"MajorVersion": 5, "MinorVersion": 2}),
                encoding="utf-8",
            )

            arguments = [
                "package_projectairsim_plugins.py",
                "--repo-root",
                str(repository),
                "--output-dir",
                str(output),
                "--ue-root",
                str(ue_root),
                "--expected-ue-version",
                "5.2",
            ]
            with mock.patch.object(sys, "argv", arguments), mock.patch.object(
                package_projectairsim_plugins.platform,
                "system",
                return_value="Linux",
            ):
                self.assertEqual(package_projectairsim_plugins.main(), 0)

            self.assertTrue(
                (
                    output
                    / "Plugins"
                    / "ProjectAirSim"
                    / "ProjectAirSim.uplugin"
                ).is_file()
            )

    def test_package_plugins_delegates_to_build_cmd_on_windows(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            repository = root / "repository"
            ue_root = root / "UE_5.2"
            output = root / "staged-plugin"
            repository.mkdir()
            (repository / "build.cmd").write_text("@exit /b 0\n", encoding="utf-8")
            build_version = ue_root / "Engine" / "Build" / "Build.version"
            build_version.parent.mkdir(parents=True)
            build_version.write_text(
                json.dumps({"MajorVersion": 5, "MinorVersion": 2}),
                encoding="utf-8",
            )

            def create_build_output(*_args: object, **_kwargs: object) -> None:
                plugin = (
                    repository
                    / "packages"
                    / "projectairsim_ue_plugin"
                    / "Plugins"
                    / "ProjectAirSim"
                )
                plugin.mkdir(parents=True)
                (plugin / "ProjectAirSim.uplugin").write_text(
                    "{}", encoding="utf-8"
                )

            arguments = [
                "package_projectairsim_plugins.py",
                "--repo-root",
                str(repository),
                "--output-dir",
                str(output),
                "--ue-root",
                str(ue_root),
                "--expected-ue-version",
                "5.2",
            ]
            with mock.patch.object(sys, "argv", arguments), mock.patch.object(
                package_projectairsim_plugins.platform,
                "system",
                return_value="Windows",
            ), mock.patch.object(
                package_projectairsim_plugins.subprocess,
                "run",
                side_effect=create_build_output,
            ) as run:
                self.assertEqual(package_projectairsim_plugins.main(), 0)

            self.assertEqual(
                run.call_args.args[0],
                ["cmd.exe", "/d", "/s", "/c", "build.cmd package_plugin"],
            )
            self.assertTrue(
                (
                    output
                    / "Plugins"
                    / "ProjectAirSim"
                    / "ProjectAirSim.uplugin"
                ).is_file()
            )

    def test_prepare_environment_and_create_archive(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            project = root / "Example"
            plugins = root / "PluginSource"
            project.mkdir()
            (project / "Example.uproject").write_text(
                json.dumps({"FileVersion": 3}), encoding="utf-8"
            )
            for name in ("ProjectAirSim", "Drone", "Rover"):
                plugin = plugins / name
                plugin.mkdir(parents=True)
                (plugin / f"{name}.uplugin").write_text("{}", encoding="utf-8")

            subprocess.run(
                [
                    sys.executable,
                    str(TOOLS_DIR / "prepare_unreal_environment.py"),
                    "--project-dir",
                    str(project),
                    "--plugin-source",
                    str(plugins),
                    "--target-platform",
                    "Linux",
                ],
                check=True,
            )
            uproject = json.loads(
                (project / "Example.uproject").read_text(encoding="utf-8")
            )
            self.assertEqual(uproject["TargetPlatforms"], ["Linux"])
            self.assertEqual(
                {entry["Name"] for entry in uproject["Plugins"]},
                {"ProjectAirSim", "Drone", "Rover"},
            )
            self.assertIn(
                "GlobalDefaultGameMode=/Script/ProjectAirSim.ProjectAirSimGameMode",
                (project / "Config" / "DefaultEngine.ini").read_text(
                    encoding="utf-8"
                ),
            )

            packaged = root / "Packaged"
            packaged.mkdir()
            (packaged / "Example.sh").write_text("#!/bin/sh\n", encoding="utf-8")
            output = root / "ProjectAirSim-v-test-Example-Linux.zip"
            subprocess.run(
                [
                    sys.executable,
                    str(TOOLS_DIR / "create_release_archive.py"),
                    "--source-dir",
                    str(packaged),
                    "--output",
                    str(output),
                    "--source-tag",
                    "v-test",
                    "--source-sha",
                    "a" * 40,
                    "--component",
                    "Example",
                    "--platform",
                    "Linux",
                    "--unreal-version",
                    "5.2",
                    "--required-name",
                    "Example.sh",
                ],
                check=True,
            )
            self.assertTrue(output.with_suffix(".zip.manifest.json").is_file())
            self.assertTrue(output.with_suffix(".zip.sha256").is_file())
            with zipfile.ZipFile(output) as archive:
                self.assertIn("Example.sh", archive.namelist())
                self.assertIn("build-manifest.json", archive.namelist())


if __name__ == "__main__":
    unittest.main()
