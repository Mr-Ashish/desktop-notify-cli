"""CLI entrypoint and command registration."""

from typing import Annotated

import typer

from notify_cli import __version__
from notify_cli.commands.demo import app as demo_app

# Import notify command function (single command, registered directly
# under root for the `notify "message"` UX)
from notify_cli.commands.notify import notify

app = typer.Typer(
    # Root help updated for notify-focused CLI
    help="Cross-platform notification CLI with polished terminal UX (Typer + Rich + Plyer).",
    no_args_is_help=True,
    add_completion=False,
    # Epilog adds usage examples to --help output, helping users
    # understand commands (e.g., correct `notify notify "msg"` for main action).
    # This addresses common Typer subcommand UX and guides for Docker/etc.
    # Includes --icon for notification image config.
    epilog="""
Examples:

  # Send desktop notification (works on any OS; falls back in Docker):
  $ notify notify "Hello from notify-cli!"

  # With custom options + icon/image (or set default in ~/.config/notify-cli/config.toml):
  $ notify notify "Task complete" --title "Success" --timeout 5 --icon /path/to/icon.png

  # Schedule notification (time-based):
  $ notify notify "Reminder" --in 5m   # Delay
  $ notify notify "Future" --at 14:30  # Absolute time

  # Run demo for UI patterns:
  $ notify demo run --total 10 --delay 0

See `notify notify --help`, `notify demo --help`, or README for config/OS/time.
""",
)


def version_callback(value: bool) -> None:
    if value:
        # Version echo updated to match new project/binary name
        typer.echo(f"notify-cli {__version__}")
        raise typer.Exit()


@app.callback()
def main_callback(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            help="Show version and exit.",
            callback=version_callback,
            is_eager=True,
        ),
    ] = False,
) -> None:
    """Root command group for all CLI commands."""
    _ = version


app.add_typer(demo_app, name="demo")

# Register the notify command directly under the root app. This creates a
# subcommand (`notify notify "message"`) under the `notify` binary.
# (Root-level Typer apps always use subcommands for multi-cmd CLIs like this.)
# Epilog adds specific examples to `notify notify --help`.
# Using app.command()(func) registers the function (which uses typer.Argument/Option)
# as a command without needing a Typer subgroup.
app.command(
    name="notify",
    help="Send cross-platform desktop notifications using Plyer.",
    # Examples in subcommand help for user guidance (includes --icon config)
    epilog="""
Examples:

  $ notify notify "Hello from notify-cli!"

  # Customize notification image/icon (Plyer app_icon; or set default in config.toml):
  $ notify notify "Alert" --title "Warning" --timeout 3 --icon /path/to/icon.png

  # Time-based (schedule):
  $ notify notify "Reminder" --in 5m
  $ notify notify "Future alert" --at 14:30
""",
)(notify)


def main() -> None:
    """Console script entrypoint."""
    app()


if __name__ == "__main__":
    main()
