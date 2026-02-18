# Notify CLI

Cross-platform CLI for desktop notifications using Plyer, Typer, and Rich. Send notifications with `notify notify "message"` irrespective of OS (Windows/macOS/Linux), with polished terminal UX and simulation support for Docker/CI. Run `notify --help` for examples.

## Features

- Cross-platform desktop notifications via Plyer (unified API, no OS-specific code; graceful terminal fallback in Docker/headless; customize icon via `--icon`).
- Time-based scheduling: `--in '5m'` (delay) or `--at HH:MM` (absolute time) for future notifs.
- Rich terminal UX primitives (panels, tables, status output) for command feedback.
- Clean Typer command structure (e.g., `notify notify` for main, `demo` sub-group); help includes usage examples.
- uv-compatible project setup in `pyproject.toml` + test/lint/type-check defaults.

## Quick Start

1. Create and sync the environment:

```bash
uv sync --all-groups
```

   macOS/iOS backend (pyobjus) for Plyer is automatically installed via conditional
   in `pyproject.toml` (no manual steps). Linux/Windows/Docker use built-in
   fallback (no extra pkgs needed; see notes below).

2. Run the CLI help (includes usage examples):

```bash
uv run notify --help
```

3. Run the demo command with progress bar (shows Rich UI patterns):

```bash
uv run notify demo run --total 25 --delay 0.02
```

4. Send a cross-platform notification (uses Plyer; in Docker it simulates via test mocks/fallback but always prints success; customize icon with `--icon`):

```bash
uv run notify notify "Hello from the CLI!"
# With custom icon/image:
uv run notify notify "Hello" --icon /path/to/icon.png
# Time-based scheduling:
uv run notify notify "Reminder" --in 5m   # Delay
uv run notify notify "Future" --at 14:30  # Absolute time
```

Note: Use `notify notify "message"` for the main notification command (Typer subcommand structure). See `--help` for more examples.

## Run Without uv

You can install the CLI once and run `notify` directly.

### Option 1: Local virtualenv install (recommended)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
notify --help
notify demo run --total 25 --delay 0.02
# Send a notification (cross-platform via Plyer; note subcommand)
notify notify "Demo notification!"
# With custom icon:
notify notify "Demo" --icon /path/to/icon.png
# Time-based:
notify notify "Reminder" --in 5m
notify notify "Future" --at 14:30
```

   Note: macOS backend (pyobjus) auto-installed via conditional. For Linux/
   Windows/Docker (no native backend), we fallback to terminal output
   automatically (no extra install needed). See `notify.py` for details.

### Option 2: Global command with pipx

```bash
pipx install .
notify --help
```

## OS-Specific Configuration

For full native desktop notifications (Plyer backend; our terminal fallback always works as sim in Docker):

- **macOS**: Go to System Settings > Notifications > Allow notifications for your app/terminal (pyobjus backend auto-installed). If not visible, check perms.
- **Windows**: Settings > System > Notifications & actions > Enable for notify-cli (pywin32 handled). Advisory warning shown if blocked.
- **Linux**: Install pkgs (`sudo apt install libnotify-bin`) for notify-send/DBus; config via desktop env (e.g., GNOME). Fallback + warning if unavailable.
- **Docker/CI/Headless**: No perms/backend needed—falls back to terminal output automatically (with advisory warning for perms).

Custom icons (`--icon /path/to/app.png`) respect OS formats (.icns/macOS, .ico/Windows, .png/Linux). See [Plyer docs](https://plyer.readthedocs.io) for more.

## CLI Configuration File

Customize defaults (e.g., default icon/image for notifications) via `~/.config/notify-cli/config.toml` (auto-created on first `notify` run with defaults):

```toml
# Notify CLI config
# CLI options override these. Uncomment/edit as needed.

[defaults]
title = "CLI Notification"
# icon = "/path/to/default-icon.png"  # Sets default image/icon (Plyer app_icon)
# timeout = 10
```

- Persistent config for icon/customization across runs.
- If native notif not visible (e.g., perms issue), terminal warning + success message.

## Development Commands

```bash
uv run pytest
uv run ruff check .
uv run mypy src
```

## Project Layout

```text
src/
  notify_cli/
    main.py          # CLI entrypoint and command registration
    commands/
      demo.py        # Demo for Rich UI patterns
      notify.py      # Core: cross-platform notifications via Plyer + time scheduling (--in/--at)
    ui/
      console.py     # Shared Rich helpers
tests/
  test_cli.py        # Tests, including notify simulation for Docker
```

## Add a New Command

Follow the structure in `src/notify_cli/`:

- For subcommand groups (e.g., `demo`): Create module under `commands/`, define `typer.Typer()` app, register via `app.add_typer(...)` in `main.py`.
- For commands like `notify notify "message"` (note: Typer root uses subcommand; func in module with `typer.Argument`/`Option`, registered via `app.command(name="notify", ...)(func)` in `main.py`).

See `notify.py` for Plyer cross-OS example (with Docker simulation/fallback and mocks in tests) and `demo.py` for UI patterns. Help epilogs provide examples.

Always add tests in `tests/`. Run `uv run pytest` to verify.
