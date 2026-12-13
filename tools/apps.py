"""Allowlisted application controls."""

import shutil
import subprocess
from types import MappingProxyType

from .launch import detached
from .registry import tool

APPS = MappingProxyType(
    {
        "brave": ("brave-browser", "brave"),
        "browser": ("brave-browser", "brave"),
        "files": ("nautilus", "nautilus"),
        "calculator": ("gnome-calculator", "gnome-calculato"),
        "text editor": ("gedit", "gedit"),
        "terminal": ("gnome-terminal", None),
    }
)


def _app(name: str) -> tuple[str, str | None]:
    if not isinstance(name, str) or len(name) > 300 or name.strip().lower() not in APPS:
        raise ValueError("Unknown application")
    return APPS[name.strip().lower()]


@tool("open_app", "Open an allowlisted application", ["name"])
def open_app(name: str) -> str:
    """Start a known application when installed."""
    command, _ = _app(name)
    if not shutil.which(command):
        return "Application is unavailable."
    detached([command])
    return f"Opened {name.strip()}."


@tool("close_app", "Close an allowlisted application", ["name"], risk="confirm")
def close_app(name: str) -> str:
    """Close by its fixed process name."""
    _, process = _app(name)
    if process is None:
        raise ValueError("Closing this application is disabled")
    result = subprocess.run(["pkill", "-x", process], timeout=10, check=False)
    if result.returncode == 1:
        return "No matching process."
    result.check_returncode()
    return "Closed."
