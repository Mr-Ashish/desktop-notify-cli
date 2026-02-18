from datetime import datetime
from unittest.mock import patch

from typer.testing import CliRunner

from notify_cli.main import app

runner = CliRunner()


def test_help_shows_root_description() -> None:
    # Updated to assert new project description (no longer boilerplate/monitor)
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Cross-platform notification CLI" in result.stdout


def test_demo_run_smoke() -> None:
    result = runner.invoke(app, ["demo", "run", "--total", "3", "--delay", "0"])
    assert result.exit_code == 0
    assert "Demo command finished" in result.stdout


def test_notify_sends_notification_and_prints_success() -> None:
    """Test the notify command with Plyer mocked.

    This simulation is essential for Docker/CI environments where OS-level
    notification backends (e.g., notify-send, DBus, WinRT) are unavailable.
    Mocking verifies the cross-platform logic and CLI behavior without
    depending on the host OS.
    """
    with patch("notify_cli.commands.notify.notification.notify") as mock_notify:
        result = runner.invoke(app, ["notify", "Hello from CLI!"])

    assert result.exit_code == 0
    # Verify Plyer was called with defaults (simulated notification)
    # Includes icon=None (default for --icon config option; only used in native notif)
    mock_notify.assert_called_once_with(
        title="CLI Notification",
        message="Hello from CLI!",
        timeout=10,
        app_icon=None,
    )
    # Terminal output always succeeds in test env
    assert "Notification sent: Hello from CLI!" in result.stdout


def test_notify_with_custom_options() -> None:
    """Test notify with custom title/timeout/icon, still mocked for simulation.

    Covers --icon config for notification image (Plyer app_icon); passed only
    to native notif (ignored in Docker fallback).
    """
    with patch("notify_cli.commands.notify.notification.notify") as mock_notify:
        result = runner.invoke(
            app,
            [
                "notify",
                "Custom msg",
                "--title",
                "Test Alert",
                "--timeout",
                "5",
                "--icon",
                "/path/to/icon.png",
            ],
        )

    assert result.exit_code == 0
    # Verify icon passed to Plyer (config feature); fallback not triggered in mock
    mock_notify.assert_called_once_with(
        title="Test Alert",
        message="Custom msg",
        timeout=5,
        # app_icon from --icon option (custom notification image)
        app_icon="/path/to/icon.png",
    )
    assert "Notification sent: Custom msg" in result.stdout


def test_notify_with_time_scheduling() -> None:
    """Test time-based notif (--in delay, --at time) with mocks for sleep/parse.

    Covers scheduling functionality; mocks time.sleep/datetime to avoid blocking
    long tests. --in '5m' etc. parsed; --at HH:MM calc delay. Simulates for
    Docker/tests.
    """
    # Test --in delay (simple parse to secs)
    with (
        patch("notify_cli.commands.notify.time.sleep") as mock_sleep,
        patch("notify_cli.commands.notify.notification.notify") as mock_notify,
    ):
        result = runner.invoke(app, ["notify", "Delayed msg", "--in", "10s"])

    assert result.exit_code == 0
    mock_sleep.assert_called_once_with(10)  # Parsed delay
    mock_notify.assert_called_once()  # Notif sent after
    assert "Scheduling notification in 10s" in result.stdout
    assert "Notification sent: Delayed msg" in result.stdout

    # Test --at (mock datetime.now for predictable delay calc)
    with (
        patch("notify_cli.commands.notify.datetime") as mock_dt,
        patch("notify_cli.commands.notify.time.sleep") as mock_sleep,
        patch("notify_cli.commands.notify.notification.notify") as mock_notify,
    ):
        # Mock now=13:00, target=14:00 → delay=3600s (today)
        mock_now = datetime(2023, 1, 1, 13, 0)
        mock_dt.now.return_value = mock_now
        # combine(now.date(), 14:00) - now = 3600s
        mock_dt.combine.return_value = datetime(2023, 1, 1, 14, 0)
        result = runner.invoke(app, ["notify", "Timed msg", "--at", "14:00"])

    assert result.exit_code == 0
    # Delay calc + sleep
    assert mock_sleep.call_args[0][0] == 3600
    assert "Scheduling" in result.stdout
    assert "Notification sent: Timed msg" in result.stdout
