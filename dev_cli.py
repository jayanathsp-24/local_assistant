"""Typed M1 development interface."""

import json
import logging
import os
import subprocess

import config
from brain import decide_steps
from tools.registry import TOOLS, validate_args

logger = logging.getLogger(__name__)


def handle_line(line: str) -> None:
    """Display a decision and dispatch an allowlisted safe tool."""
    for choice in decide_steps(line):
        try:
            _dispatch(choice)
        except (
            FileNotFoundError,
            subprocess.CalledProcessError,
            subprocess.TimeoutExpired,
        ) as exc:
            name = choice["tool"]
            logger.warning("Tool failed: %s (%s)", name, type(exc).__name__)
            if isinstance(exc, FileNotFoundError):
                print(f"{name}: required program unavailable.")
            elif isinstance(exc, subprocess.TimeoutExpired):
                print(f"{name}: command timed out.")
            else:
                print(f"{name}: command exited with status {exc.returncode}.")


def _dispatch(choice: dict) -> None:
    name, args = choice["tool"], choice["args"]
    print(json.dumps(choice))
    if name == "chat":
        print(args["reply"])
        return
    entry = TOOLS[name]
    logger.info("Tool requested: %s", name)
    validated = validate_args(entry, args)
    if entry["risk"] != "safe":
        logger.info("DENIED %s", name)
        print("needs confirmation (not implemented yet)")
        return
    print(entry["fn"](**validated))


def main() -> None:
    """Read requests until EOF or keyboard interruption."""
    os.umask(0o077)
    config.LOG_FILE.parent.mkdir(exist_ok=True)
    logging.basicConfig(filename=config.LOG_FILE, level=logging.INFO)
    try:
        while True:
            line = input("> ").strip()
            if line:
                try:
                    handle_line(line)
                except (
                    ValueError,
                    TypeError,
                    KeyError,
                    IndexError,
                    RuntimeError,
                    OSError,
                    subprocess.SubprocessError,
                ) as exc:
                    logger.warning("Request failed: %s", type(exc).__name__)
                    print("Could not complete the request.")
    except (EOFError, KeyboardInterrupt):
        return


if __name__ == "__main__":
    main()
