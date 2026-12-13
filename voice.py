"""Stream local Piper synthesis directly to ALSA playback."""

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import BinaryIO

import config


def _play(reader: BinaryIO) -> None:
    with reader:
        subprocess.run(
            [
                "aplay",
                "-q",
                "-r",
                str(config.PIPER_RATE),
                "-f",
                "S16_LE",
                "-t",
                "raw",
                "-",
            ],
            stdin=reader,
            check=True,
            timeout=config.TOOL_TIMEOUT,
        )


def speak(text: str) -> None:
    """Synthesize text from stdin and play raw PCM through an anonymous pipe."""
    if not text.strip():
        return
    with ThreadPoolExecutor(max_workers=1) as worker:
        read_fd, write_fd = os.pipe()
        with os.fdopen(read_fd, "rb") as reader, os.fdopen(write_fd, "wb") as writer:
            playback = worker.submit(_play, reader)
            # The player must see EOF before we wait for it. It closes its end
            # independently so a failed player cannot leave Piper blocked.
            with writer:
                subprocess.run(
                    [
                        sys.executable,
                        "-m",
                        "piper",
                        "--model",
                        str(config.PIPER_VOICE),
                        "--output-raw",
                    ],
                    input=text.encode("utf-8"),
                    stdout=writer,
                    check=True,
                    timeout=config.TOOL_TIMEOUT,
                )
            playback.result()
