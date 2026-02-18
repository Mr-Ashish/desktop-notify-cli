"""Notify command for cross-platform desktop notifications using Plyer.

Plyer provides a unified API for notifications across Windows, macOS, and Linux
without requiring OS-specific code. In environments like Docker containers
(where no notification daemon is available), the function is mocked in tests
to simulate success without attempting real OS notifications.

Usage:
    website-monitor notify "Your message here"

This matches the requested 'notify "message"' CLI experience while
integrating with the existing website-monitor entrypoint.
"""

import typer

# plyer lacks type stubs; ignore for mypy strict mode (common for
# hardware/OS libs like this). See pyproject.toml for context.
from plyer import notification  # type: ignore[import-untyped]

from cli_boilerplate.ui.console import print_success


def notify(
    message: str = typer.Argument(..., help="The notification message to display."),
    title: str = typer.Option("CLI Notification", help="Title of the notification."),
    timeout: int = typer.Option(10, min=1, help="Notification timeout in seconds."),
) -> None:
    """Send a desktop notification irrespective of the OS.

    Plyer handles:
    - Windows: WinRT / legacy APIs
    - macOS: NSUserNotification
    - Linux: notify-send / DBus (requires libnotify-bin in real envs)

    For Docker/container testing (no X11/DBus/daemon), we rely on
    mocking in tests to simulate the notification without OS dependency.
    """
    # Cross-platform notification via Plyer
    # In Docker, this may fail silently if no backend; tests mock it
    notification.notify(
        title=title,
        message=message,
        timeout=timeout,
    )

    # Terminal feedback always visible (even in headless env)
    print_success(f"Notification sent: {message}")
