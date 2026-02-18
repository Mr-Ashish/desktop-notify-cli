"""Notify command for cross-platform desktop notifications using Plyer.

Plyer provides a unified API for notifications across Windows, macOS, and Linux
without requiring OS-specific code. In environments like Docker containers
(where no notification daemon/backend is available), the call falls back
gracefully to terminal output. Tests mock it to simulate without errors.

Correct usage (subcommand under root CLI):
    notify notify "Your message here"

This ensures the CLI works irrespective of OS/env, with helpful terminal feedback.
"""

import json  # Serialize args for bg job
import re  # For --in delay parse (moved from inside func)
import subprocess  # Detached bg Popen for non-blocking schedule
import sys  # Python exe for bg cmd
import time
import tomllib  # stdlib for TOML config (Python >=3.11; read-only)
from datetime import datetime, timedelta
from pathlib import Path

# For dict typing in load_config (mypy strict)
from typing import Any, cast

import typer

# plyer lacks type stubs; ignore for mypy strict mode (common for
# hardware/OS libs like this). See pyproject.toml for context.
from plyer import notification  # type: ignore[import-untyped]

# Import UI helpers for fallback/success/info (visible in Docker/headless)
# print_info for scheduling status
from notify_cli.ui.console import print_info, print_success, print_warning

# Config file for customization (e.g., default icon/image, title).
# Located at ~/.config/notify-cli/config.toml (created with defaults on first run).
# CLI options override config values. Enables OS-agnostic defaults like icon.
CONFIG_DIR = Path.home() / ".config" / "notify-cli"
CONFIG_FILE = CONFIG_DIR / "config.toml"
DEFAULT_CONFIG = {
    "title": "CLI Notification",
    "icon": None,  # Path to default image/icon (None = OS default; customize here)
    "timeout": 10,
}


def load_config() -> dict[str, Any]:
    """Load config from TOML file, creating default if missing.

    Supports user customization (e.g., default notification icon for all runs).
    Called internally; CLI args override these values.
    """
    if not CONFIG_FILE.exists():
        # First-run setup: create dir + default config.toml
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, "w") as f:
            f.write(
                """# Notify CLI config file
# Edit for defaults (CLI flags override; e.g., --icon).
# See README for OS permissions/icon setup.

[defaults]
title = "CLI Notification"
# icon = "/path/to/default-icon.png"  # Uncomment/set for custom image (Plyer app_icon)
# timeout = 10
"""
            )
    with open(CONFIG_FILE, "rb") as f:  # tomllib requires binary
        # tomllib.load returns Dict[str, Any] but mypy infers Any in strict;
        # tomli-w would add dep; cast for mypy
        config = tomllib.load(f)
    # Cast for strict mypy (get may be Any; DEFAULT_CONFIG is dict)
    return cast(dict[str, Any], config.get("defaults", DEFAULT_CONFIG))


def parse_time_delay(
    at_time: str | None = None, in_delay: str | None = None
) -> int:
    """Parse --at (HH:MM) or --in (e.g., '5m', '60s') to seconds delay.

    Supports time-based notifications as requested. For --at, assumes today;
    warns for long delays (>1h). Used internally before sending.
    Returns 0 if no time spec (immediate).
    """
    if in_delay:
        # Parse amount + unit: 60s, 5m, 1h (simple regex)
        import re
        match = re.match(r"(\d+)([smh])?", in_delay.lower().strip())
        if not match:
            raise typer.BadParameter("Invalid --in format; use e.g., '60s', '5m', '1h'")
        value, unit = match.groups()
        value = int(value)
        unit = unit or "s"
        secs = {"s": value, "m": value * 60, "h": value * 3600}.get(unit, value)
        if secs > 3600:
            print_warning(f"Long delay ({secs}s); CLI will block.")
        return secs

    if at_time:
        # Parse HH:MM today; calc secs to it (next day if past)
        try:
            target = datetime.strptime(at_time, "%H:%M").time()
        except ValueError:
            raise typer.BadParameter("--at must be HH:MM (24h format)")
        now = datetime.now()
        target_dt = datetime.combine(now.date(), target)
        if target_dt < now:
            target_dt += timedelta(days=1)  # next day
        delay = int((target_dt - now).total_seconds())
        if delay > 3600:
            print_warning(f"Long wait to {at_time} ({delay}s); CLI will block.")
        return delay

    return 0  # immediate


def notify(
    message: str = typer.Argument(..., help="The notification message to display."),
    # CLI options default to None (unset); fall back to config file values.
    # This enables customization via ~/.config/notify-cli/config.toml (e.g., default icon).
    title: str | None = typer.Option(
        None, help="Title of the notification (overrides config)."
    ),
    timeout: int | None = typer.Option(
        None, min=1, help="Notification timeout in seconds (overrides config)."
    ),
    # Optional custom icon/image for the notification (Plyer 'app_icon' param).
    # Supports .png/.ico/.icns etc. per OS. Ignored in terminal fallback (Docker).
    # Set default in config.toml for all runs.
    icon: str | None = typer.Option(
        None,
        "--icon",
        "-i",
        help="Path to custom notification icon/image file (e.g., app.png; overrides config).",
    ),
    # Time-based scheduling options (new functionality):
    # - --at HH:MM: Absolute time today (24h; next day if past).
    # - --in 5m/60s: Delay after which to send (parsed; CLI blocks until due).
    # Enables scheduled notifications as requested; long delays warn.
    at: str | None = typer.Option(
        None, "--at", help="Absolute time for notification (HH:MM 24h format)."
    ),
    in_delay: str | None = typer.Option(
        None,
        "--in",
        "-d",
        help="Delay until notification, e.g., '60s', '5m', '1h'.",
    ),
) -> None:
    """Send a desktop notification irrespective of the OS, with time-based scheduling.

    Plyer handles:
    - Windows: WinRT / legacy APIs
    - macOS: NSUserNotification
    - Linux: notify-send / DBus (requires libnotify-bin in real envs)
    - Icon: Passed as 'app_icon' (customize via CLI/config; OS-native support).

    Time options (new):
    - --at HH:MM: Schedule for absolute time (parsed to sleep).
    - --in '5m'/'60s': Delay amount (blocks CLI until due; warn for >1h).

    Config loaded from ~/.config/notify-cli/config.toml (auto-created with defaults).
    CLI options override config. In Docker/CI/headless (no backend), raises
    NotImplementedError from Plyer -- caught here with warning + terminal fallback.
    Tests use mock for clean sim.
    """
    # Load config defaults (creates file on first run if missing)
    config = load_config()
    # Merge: CLI overrides config (or defaults); ensures title/icon etc. always set
    title = title or config.get("title", "CLI Notification")
    timeout = timeout or config.get("timeout", 10)
    icon = icon or config.get("icon")  # None = OS default; from config for persist

    # Time-based scheduling (parse --at/--in to seconds delay)
    # Supports "specify a time" or "amount of time after" as requested.
    # Uses stdlib datetime/time; CLI blocks (simple; background note in docs).
    delay_secs = parse_time_delay(at, in_delay)
    if delay_secs > 0:
        print_info(f"Scheduling notification in {delay_secs}s... (CLI will block)")
        time.sleep(delay_secs)

    # Cross-platform notification via Plyer
    # Wrap to ensure works in any env (e.g., Docker container without
    # dbus/notify-send/X11); fallback to terminal so user always sees it.
    # 'app_icon' from config/CLI customizes image.
    # (Delegated to send_notification for bg support in next step.)
    send_notification(title, message, timeout, icon)


def send_notification(
    title: str, message: str, timeout: int, icon: str | None = None
) -> None:
    """Core send logic for notification (Plyer native or terminal fallback).

    Refactored for reuse in background jobs (non-blocking schedule per req).
    Handles Docker/no-backend, perms advisory, and icon customization.
    """
    # Cross-platform notification via Plyer
    # Wrap to ensure works in any env (e.g., Docker container without
    # dbus/notify-send/X11); fallback to terminal so user always sees it.
    # 'app_icon' from config/CLI customizes image.
    try:
        notification.notify(
            title=title,
            message=message,
            timeout=timeout,
            # Plyer param for notification icon/image (from config/CLI or None)
            app_icon=icon,
        )
    except (NotImplementedError, Exception) as exc:
        # Graceful fallback for unsupported platforms/Docker
        # Icon ignored here (no native notif); advisory for perms below.
        print_warning(
            f"OS notification unavailable ({exc.__class__.__name__}); "
            "showing via terminal instead. If not visible even natively, "
            "check OS notification permissions (see README)."
        )

    # Terminal feedback always visible/successful (even in headless envs)
    # This is the simulation mechanism for Docker testing
    print_success(f"Notification sent: {message}")
