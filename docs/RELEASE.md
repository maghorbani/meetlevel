# Releasing MeetLevel

Releases are automated with [GitHub Actions](https://github.com/maghorbani/meetlevel/actions).

## How it works

| Workflow | Trigger | Output |
|----------|---------|--------|
| **CI** | Push / PR to `main` | Validates Python, imports, and builds a test `.deb` |
| **Release** | Push tag `v*` (e.g. `v1.0.0`) | GitHub Release with `.deb` + source `.tar.gz` |

## Cut a new release

1. Update version in `pyproject.toml` and `CHANGELOG.md`
2. Commit and push to `main`
3. Create and push a tag:

```bash
git tag -a v1.0.0 -m "MeetLevel 1.0.0"
git push origin v1.0.0
```

The **Release** workflow uploads:

- `meetlevel_<version>_amd64.deb` — installable on Ubuntu 24.04+
- `meetlevel-<version>.tar.gz` — source archive

## Install from release

```bash
sudo apt install ./meetlevel_1.0.0_amd64.deb
meetlevel
```

Runtime dependencies (`pipewire`, `swh-plugins`, GTK, etc.) are declared as package dependencies and installed by `apt`.

## Note on “executables”

MeetLevel is a Python + GTK + PipeWire app. It cannot run as a single static binary without the system audio stack. The `.deb` package installs `/usr/bin/meetlevel` and sets up a local venv under `/usr/lib/meetlevel` on first install.
