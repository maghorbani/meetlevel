# Contributing to MeetLevel

Thank you for your interest in contributing. This document explains how to get set up, what we expect from changes, and how to submit them.

## Code of conduct

Be respectful and constructive. We follow the [Contributor Covenant](CODE_OF_CONDUCT.md).

## Before you start

1. Check existing [issues](https://github.com/maghorbani/meetlevel/issues) to avoid duplicate work.
2. For large changes (new audio pipeline, major UI rewrite), open an issue first to discuss the approach.

## Development setup

### System dependencies (Ubuntu 24.04+)

```bash
sudo apt-get install -y \
  pipewire pipewire-pulse wireplumber swh-plugins \
  python3-venv python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
```

### Python environment

```bash
git clone https://github.com/maghorbani/meetlevel.git
cd meetlevel
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
./bin/meetlevel
```

`--system-site-packages` is required so the venv can use system `gi` (PyGObject) bindings for GTK4.

## What to contribute

- Bug fixes for routing, PipeWire filter chain, or UI
- Preset tuning with measurable before/after loudness data
- Support for additional meeting apps in auto-route patterns
- Documentation improvements
- Translations (UI strings in `voice_eq/app.py`)

## Contribution requirements

All pull requests must meet the following:

### Scope and quality

- **One logical change per PR** — avoid mixing unrelated fixes and features.
- **Minimal diff** — follow existing style; do not refactor unrelated code.
- **Works on PipeWire** — test on Ubuntu 24.04 or another PipeWire-based distro.
- **No secrets or personal data** — never commit `.env`, tokens, or credentials.

### Audio and privacy

- **Never commit voice recordings, meeting audio, or test videos.**
- Do not add `.wav`, `.mkv`, `.mp3`, or similar files to the repository.
- Use the local `analysis/` directory for offline tests; it is gitignored.
- If you share test results, use synthetic tones or publicly licensed sample audio only.

### Documentation

- Update **README.md** or **docs/** if behavior, install steps, or dependencies change.
- Add an entry to **CHANGELOG.md** under `[Unreleased]` for user-visible changes.

### Commits

- Write clear commit messages in the imperative mood (`Add preamp stage`, `Fix stream restore on stop`).
- Reference issue numbers when applicable (`Fixes #42`).

### Testing checklist

Before submitting, confirm:

- [ ] `./bin/meetlevel` launches without errors
- [ ] Turn on → virtual sink appears (`wpctl status` shows "MeetLevel")
- [ ] Connecting a stream (e.g. VLC) routes audio through MeetLevel
- [ ] Turn off restores streams and removes the filter
- [ ] Preset change restarts the filter without leaving orphan processes
- [ ] No personal audio files are staged in `git status`

## Pull request process

1. Fork the repository and create a branch from `main`.
2. Make your changes and run the testing checklist above.
3. Open a pull request with:
   - **Summary** — what changed and why
   - **Test plan** — steps you ran to verify
   - **Screenshots** — if UI changed
4. Address review feedback.
5. Maintainers squash-merge or merge depending on commit history.

## Reporting bugs

Use the [bug report template](.github/ISSUE_TEMPLATE/bug_report.yml) and include:

- Distro and PipeWire version (`pipewire --version`)
- Steps to reproduce
- Expected vs actual behavior
- Relevant logs from `~/.cache/meetlevel/filter-chain.log`

Do **not** attach recordings of your voice or meetings.

## License

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE).
