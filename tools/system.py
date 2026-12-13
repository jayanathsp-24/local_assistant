"""Local clock tool."""

import subprocess
from datetime import datetime
from pathlib import Path

from .registry import tool


@tool("current_time", "Tell the current local date and time", [])
def current_time() -> str:
    """Return the local date and time to the nearest minute."""
    return datetime.now().strftime("%A, %d %B %Y, %H:%M")


def _percent(percent: int, minimum: int) -> int:
    if type(percent) is not int or len(str(percent)) > 300:
        raise ValueError("Expected an integer percentage")
    return max(minimum, min(100, percent))


def _run_audio(pactl_args: list[str], wpctl_args: list[str]) -> None:
    try:
        subprocess.run(["pactl", *pactl_args], check=True, timeout=10)
    except FileNotFoundError:
        subprocess.run(["wpctl", *wpctl_args], check=True, timeout=10)


@tool("set_volume", "Set the volume from 0 to 100 percent", ["percent"])
def set_volume(percent: int) -> str:
    """Set the default sink volume."""
    value = _percent(percent, 0)
    _run_audio(
        ["set-sink-volume", "@DEFAULT_SINK@", f"{value}%"],
        ["set-volume", "@DEFAULT_AUDIO_SINK@", f"{value}%"],
    )
    return f"Volume set to {value} percent."


@tool("mute_toggle", "Mute or unmute the speakers", [])
def mute_toggle() -> str:
    """Toggle the default sink mute state."""
    _run_audio(
        ["set-sink-mute", "@DEFAULT_SINK@", "toggle"],
        ["set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"],
    )
    return "Toggled mute."


@tool("set_brightness", "Set brightness from 1 to 100 percent", ["percent"])
def set_brightness(percent: int) -> str:
    """Set display brightness."""
    value = _percent(percent, 1)
    subprocess.run(["brightnessctl", "set", f"{value}%"], check=True, timeout=10)
    return f"Brightness set to {value} percent."


@tool("battery_status", "Report battery charge", [])
def battery_status() -> str:
    """Read the first battery capacity from sysfs."""
    for capacity in Path("/sys/class/power_supply").glob("BAT*/capacity"):
        value = int(capacity.read_text().strip())
        if not 0 <= value <= 100:
            raise ValueError("Invalid battery capacity")
        return f"Battery is at {value} percent."
    return "No battery found."


@tool("lock_screen", "Lock the screen", [])
def lock_screen() -> str:
    """Lock the session."""
    subprocess.run(["loginctl", "lock-session"], check=True, timeout=10)
    return "Locked."


@tool("take_screenshot", "Take a screenshot", [])
def take_screenshot() -> str:
    """Capture the screen if the optional desktop utility is present."""
    try:
        subprocess.run(["gnome-screenshot"], check=True, timeout=20)
    except FileNotFoundError:
        return "Screenshot utility is unavailable."
    return "Screenshot taken."


@tool("shutdown", "Shut down the computer", [], risk="confirm")
def shutdown() -> str:
    """Request power off."""
    subprocess.run(["systemctl", "poweroff"], check=True, timeout=10)
    return "Shutting down."


@tool("reboot", "Restart the computer", [], risk="confirm")
def reboot() -> str:
    """Request reboot."""
    subprocess.run(["systemctl", "reboot"], check=True, timeout=10)
    return "Restarting."
