"""Media playback through playerctl."""

import subprocess

from .registry import tool


@tool("play_pause", "Toggle playback, or pause with action=pause", ["action"])
def play_pause(action: str = "toggle") -> str:
    """Pause explicitly or toggle playback when called without arguments."""
    if action == "pause":
        subprocess.run(["playerctl", "pause"], check=True, timeout=10)
        return "Playback paused."
    if action != "toggle":
        raise ValueError("Unknown playback action")
    subprocess.run(["playerctl", "play-pause"], check=True, timeout=10)
    return "Toggled playback."


@tool("next_track", "Skip to the next track", [])
def next_track() -> str:
    """Advance playback."""
    subprocess.run(["playerctl", "next"], check=True, timeout=10)
    return "Next track."


@tool("previous_track", "Go to the previous track", [])
def previous_track() -> str:
    """Return to the previous track."""
    subprocess.run(["playerctl", "previous"], check=True, timeout=10)
    return "Previous track."
