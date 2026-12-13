"""Local clock tool."""

from datetime import datetime

from .registry import tool


@tool("current_time", "Tell the current local date and time", [])
def current_time() -> str:
    """Return the local date and time to the nearest minute."""
    return datetime.now().strftime("%A, %d %B %Y, %H:%M")
