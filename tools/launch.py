"""Launch a fixed command through the user's systemd manager."""

import os
import subprocess

_SESSION_ENV = (
    "DISPLAY",
    "WAYLAND_DISPLAY",
    "XAUTHORITY",
    "XDG_RUNTIME_DIR",
    "DBUS_SESSION_BUS_ADDRESS",
)


def detached(cmd: list[str]) -> None:
    """Submit a transient user service using an argument list from tool code."""
    if (
        not isinstance(cmd, list)
        or not cmd
        or not all(isinstance(arg, str) for arg in cmd)
    ):
        raise ValueError("Expected a nonempty list of strings")
    if not cmd[0] or cmd[0].startswith("-") or any("\0" in arg for arg in cmd):
        raise ValueError("Invalid command")
    env_args = [
        f"--setenv={key}={os.environ[key]}"
        for key in _SESSION_ENV
        if os.environ.get(key)
    ]
    subprocess.run(
        ["systemd-run", "--user", "--collect", "--quiet", *env_args, *cmd],
        check=True,
        timeout=10,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
