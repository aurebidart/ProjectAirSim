# Unreal release tools

These tools provide the environment-independent part of the Project AirSim
release build. They are designed to be called by the release workflow in the
internal repository:

- `package_projectairsim_plugins.py` selects the repository's existing
  `build.sh package_plugin` or `build.cmd package_plugin` entrypoint and stages
  its output. It does not implement a second build path.
- `prepare_unreal_environment.py` installs those plugins into one Unreal
  project and updates its Project AirSim packaging configuration.
- `create_release_archive.py` creates the release ZIP, embedded build manifest,
  JSON sidecar, and SHA-256 sidecar.

The GitHub Actions workflow can build the latest `main`, `main_public`, or
`main_enterprise` from either the internal or public repository. Access to a
private source repository is supplied by the caller through an optional token;
credentials are never stored in these tools.

The current automated release targets are Linux and Windows with Unreal Engine
5.2. The packaging command validates the engine installed at `UE_ROOT` when
`--expected-ue-version 5.2` is supplied.

The workflow is both manually dispatchable and reusable. Its
`source_repository` defaults to `iamaisim/ProjectAirSim-internal`, and
`source_ref` accepts `main`, `main_public`, or `main_enterprise`. Each job
fetches the selected remote main immediately before invoking the platform's
existing build entrypoint. A reusable workflow caller must pass `SOURCE_TOKEN`
when its own `GITHUB_TOKEN` cannot read the selected private repository.
