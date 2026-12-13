"""File discovery and opening within the visible user home tree."""

import os
import stat
from pathlib import Path

from .launch import detached
from .registry import tool

_BLOCKED = frozenset(
    {
        "snap",
        "user data",
        "bravesoftware",
        "chromium",
        "firefox",
        "passwords",
        "password-store",
    }
)
_EXEC_SUFFIXES = frozenset(
    {".desktop", ".sh", ".run", ".appimage", ".exe", ".bat", ".cmd"}
)
_SECRET_SUFFIXES = (".pem", ".key", ".kdbx", ".kdb", ".p12", ".pfx")


def _visible(name: str) -> bool:
    return (
        not name.startswith(".")
        and name.casefold() not in _BLOCKED
        and not name.casefold().endswith(_SECRET_SUFFIXES)
    )


def home_path(path: str) -> Path:
    """Resolve a visible existing path under home without traversing symlinks."""
    if (
        not isinstance(path, str)
        or not path.strip()
        or len(path) > 300
        or not path.isprintable()
    ):
        raise ValueError("Invalid path")
    home = Path.home()
    if path == "~":
        return home
    candidate = home / path.removeprefix("~/")
    relative = candidate.relative_to(home)
    current = home
    for part in relative.parts:
        if not _visible(part):
            raise ValueError("Private or unsafe path")
        current /= part
        if current.is_symlink():
            raise ValueError("Symlink paths are disabled")
    return current


def _openable(path: Path) -> bool:
    mode = path.lstat().st_mode
    return stat.S_ISDIR(mode) or (
        stat.S_ISREG(mode)
        and not mode & 0o111
        and path.suffix.lower() not in _EXEC_SUFFIXES
    )


@tool("find_file", "Find visible files or folders in home by name", ["name"])
def find_file(name: str) -> str:
    """Return up to ten literal name matches, pruning private directories."""
    if (
        not isinstance(name, str)
        or not name.strip()
        or len(name) > 300
        or not name.isprintable()
        or "/" in name
        or not _visible(name)
    ):
        raise ValueError("Invalid file name")
    hits = []
    for root, dirs, files in os.walk(Path.home(), followlinks=False):
        base = Path(root)
        dirs[:] = [d for d in dirs if _visible(d) and not (base / d).is_symlink()]
        for entry in dirs + files:
            if name.casefold() not in entry.casefold() or not _visible(entry):
                continue
            path = base / entry
            try:
                if _openable(path):
                    hits.append(str(path))
            except OSError:
                continue
            if len(hits) == 10:
                return "\n".join(hits)
    return "\n".join(hits) or "No matches."


@tool("open_path", "Open a visible home file or folder", ["path"])
def open_path(path: str) -> str:
    """Open a regular non-executable file or directory."""
    target = home_path(path)
    if not _openable(target):
        raise ValueError("Only folders and non-executable files may be opened")
    detached(["xdg-open", str(target)])
    return f"Opened {target}."
