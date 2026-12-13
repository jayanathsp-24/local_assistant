"""Read-only disk diagnostics."""

import subprocess

from .registry import tool


@tool("disk_usage", "Show used and available disk space per filesystem", [])
def disk_usage() -> str:
    """Read a bounded disk usage report from df."""
    result = subprocess.run(
        ["df", "-h", "-x", "tmpfs", "-x", "devtmpfs", "-x", "squashfs"],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    return result.stdout.strip()[:3000]
