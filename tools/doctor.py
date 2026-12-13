"""Read-only diagnostics and fixed, confirmation-required maintenance actions."""

import os
import re
import subprocess
from pathlib import Path

from .files import _BLOCKED, _SECRET_SUFFIXES, home_path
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


def _output(cmd: list[str], timeout: int = 30) -> str:
    return subprocess.run(
        cmd, check=True, capture_output=True, text=True, timeout=timeout
    ).stdout.strip()


@tool(
    "biggest_folders",
    "List the largest folders under a visible home directory",
    ["path"],
)
def biggest_folders(path: str = "~") -> str:
    """Rank immediate subdirectories by allocated bytes on this filesystem."""
    folder = home_path(path)
    if not folder.is_dir():
        raise ValueError("Expected a directory")
    exclusions = [
        f"--exclude={pattern}"
        for pattern in [".*", *sorted(_BLOCKED), *("*" + s for s in _SECRET_SUFFIXES)]
    ]
    report = _output(
        ["du", "-x", "-B1", "--max-depth=1", *exclusions, "--", str(folder)],
        timeout=120,
    )
    rows = []
    for line in report.splitlines():
        size, sep, name = line.partition("\t")
        if (
            sep
            and size.isdecimal()
            and Path(name).parent == folder
            and Path(name) != folder
        ):
            rows.append((int(size), name))
    return (
        "\n".join(f"{size} B\t{name}" for size, name in sorted(rows, reverse=True)[:12])
        or "No subfolders."
    )


@tool("recent_errors", "Show system errors from this boot", [])
def recent_errors() -> str:
    """Read the latest error entries."""
    return (
        _output(["journalctl", "-p", "err", "-b", "--no-pager", "-n", "40"])[-3000:]
        or "No errors."
    )


@tool("previous_boot_errors", "Show errors from the previous boot", [])
def previous_boot_errors() -> str:
    """Read previous-boot error entries."""
    return (
        _output(["journalctl", "-p", "err", "-b", "-1", "--no-pager", "-n", "40"])[
            -3000:
        ]
        or "No errors."
    )


@tool("failed_services", "Show failed system services", [])
def failed_services() -> str:
    """Read failed unit names."""
    return (
        _output(["systemctl", "--failed", "--no-legend"])[:3000]
        or "No failed services."
    )


@tool("kernel_warnings", "Show kernel warnings from this boot", [])
def kernel_warnings() -> str:
    """Read recent kernel warnings."""
    return (
        _output(["journalctl", "-k", "-p", "warning", "-b", "--no-pager", "-n", "40"])[
            -3000:
        ]
        or "No warnings."
    )


@tool("crash_reports", "List available crash reports", [])
def crash_reports() -> str:
    """List report metadata."""
    return _output(["ls", "-lt", "/var/crash"])[:3000] or "No crash reports."


@tool("memory_status", "Show RAM and swap usage", [])
def memory_status() -> str:
    """Read the memory usage summary."""
    return _output(["free", "-h"])[:3000]


@tool("top_processes", "List the processes consuming the most memory", [])
def top_processes() -> str:
    """Return the header and up to seven processes."""
    report = _output(["ps", "-eo", "pid,comm,%cpu,%mem", "--sort=-%mem"])
    return "\n".join(report.splitlines()[:8])[:3000]


@tool("disk_health", "Check drive health using SMART", ["device"], risk="confirm")
def disk_health(device: str = "/dev/sda") -> str:
    """Request a SMART health report for a validated whole disk."""
    if (
        not isinstance(device, str)
        or len(device) > 300
        or not re.fullmatch(r"/dev/(sd[a-z]|nvme[0-9]+n[0-9]+|vd[a-z])", device)
    ):
        raise ValueError("Invalid disk device")
    report = subprocess.run(
        ["pkexec", "smartctl", "-H", device],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    # SMART uses exit bits to report failing disks as well as command errors.
    return f"SMART exit {report.returncode}: {(report.stdout + report.stderr).strip()[-2800:]}"


@tool(
    "apt_cleanup",
    "Remove unused packages and clear the package cache",
    [],
    risk="confirm",
)
def apt_cleanup() -> str:
    """Run the two fixed package maintenance commands in order."""
    _output(["pkexec", "apt-get", "autoremove", "-y"], timeout=300)
    _output(["pkexec", "apt-get", "clean"], timeout=60)
    return "Package cleanup completed."


@tool("vacuum_logs", "Shrink archived system logs to 200 MB", [], risk="confirm")
def vacuum_logs() -> str:
    """Vacuum archived journals to the fixed limit."""
    _output(["pkexec", "journalctl", "--vacuum-size=200M"])
    return "Journal vacuum completed."


@tool(
    "clear_user_cache",
    "Delete the contents of the user cache directory",
    [],
    risk="confirm",
)
def clear_user_cache() -> str:
    """Anchor deletion to the opened cache directory and stay on its filesystem."""
    cache = Path.home() / ".cache"
    fd = os.open(cache, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        # Pin the working directory even if the cache path is renamed or replaced.
        directory = f"/proc/self/fd/{fd}"
        before = subprocess.run(
            ["du", "-shx", "--", "."],
            cwd=directory,
            pass_fds=(fd,),
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        ).stdout.split()
        subprocess.run(
            ["find", ".", "-xdev", "-mindepth", "1", "-delete"],
            cwd=directory,
            pass_fds=(fd,),
            timeout=300,
            check=True,
        )
    finally:
        os.close(fd)
    return (
        f"Cleared the user cache. Prior size: {before[0]}."
        if before
        else "Cleared the user cache."
    )
