"""Offline assistant entry point and tool authorization gate."""

import argparse
import fcntl
import json
import logging
import os
import re
import signal
import stat
import subprocess
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TextIO

import brain
import config
from ears import record_until_silence
from tools.registry import TOOLS, validate_call
from voice import speak

_DIALOG_ONLY = frozenset(
    {
        "shutdown",
        "reboot",
        "apt_cleanup",
        "disk_health",
        "vacuum_logs",
        "clear_user_cache",
    }
)


@contextmanager
def _private_file(path: Path, flags: int) -> Iterator[TextIO]:
    fd = os.open(path, flags | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(
        fd, "a" if flags & os.O_APPEND else "r+", encoding="utf-8"
    ) as stream:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_nlink != 1
        ):
            raise PermissionError("Unsafe assistant file")
        os.fchmod(fd, 0o600)
        yield stream


@contextmanager
def pid_file() -> Iterator[None]:
    """Own an exclusive runtime PID file, recovering stale unlocked files."""
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime or not Path(runtime).is_absolute():
        raise RuntimeError("An absolute XDG_RUNTIME_DIR is required")
    directory = Path(runtime)
    info = directory.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
    ):
        raise PermissionError(
            "XDG_RUNTIME_DIR must be a private directory owned by this user"
        )
    path = directory / "assistant.pid"
    with _private_file(path, os.O_RDWR) as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not os.path.samestat(os.fstat(stream.fileno()), path.lstat()):
            raise RuntimeError("PID file changed during startup")
        try:
            stream.seek(0)
            stream.write(str(os.getpid()))
            stream.truncate()
            stream.flush()
            yield
        finally:
            if path.exists() and os.path.samestat(
                os.fstat(stream.fileno()), path.lstat()
            ):
                path.unlink()


class _AuditHandler(logging.StreamHandler):
    def handleError(self, record: logging.LogRecord) -> None:
        # Refuse dispatch if its audit record could not be written.
        raise OSError("Cannot write action log")


@contextmanager
def action_log() -> Iterator[logging.Logger]:
    """Open the private action log before accepting requests."""
    path = config.LOG_FILE
    path.parent.mkdir(mode=0o700, exist_ok=True)
    directory = os.open(path.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fchmod(directory, 0o700)
        with _private_file(path, os.O_WRONLY | os.O_APPEND) as stream:
            logger = logging.Logger("assistant.actions", logging.INFO)  # noqa: LOG001 - private, non-propagating audit stream
            handler = _AuditHandler(stream)
            handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
            logger.addHandler(handler)
            yield logger
    finally:
        os.close(directory)


class _DeadlineExpired(Exception):
    """Interrupt tools even when they handle filesystem errors internally."""


@contextmanager
def _deadline(seconds: int) -> Iterator[None]:
    """Interrupt synchronous work on the main thread when its deadline expires."""

    def expired(*_: object) -> None:
        raise _DeadlineExpired("Assistant deadline expired")

    if seconds <= 0:
        raise ValueError("A positive timeout is required")
    previous = signal.signal(signal.SIGALRM, expired)
    try:
        signal.setitimer(signal.ITIMER_REAL, seconds)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def screen_locked() -> bool:
    """Accept only an explicit unlocked result for the graphical session."""
    try:
        session = subprocess.run(
            ["loginctl", "show-user", str(os.getuid()), "-p", "Display", "--value"],
            timeout=5,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", session):
            return True
        hint = subprocess.run(
            ["loginctl", "show-session", session, "-p", "LockedHint", "--value"],
            timeout=5,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        return hint != "no"
    except (OSError, ValueError, subprocess.SubprocessError):
        return True


def _voice_yes(text: str) -> bool:
    # A complete affirmative prevents negations and quoted or ambiguous replies.
    return text.lower().strip().rstrip(".!") in {
        "yes",
        "yes please",
        "yeah",
        "yep",
        "confirm",
        "proceed",
    }


def confirm(name: str, args: dict) -> bool:
    """Require explicit approval, using a dialog for privileged or destructive actions."""
    summary = f"{name}: {TOOLS[name]['description']}\nArguments: {json.dumps(args, ensure_ascii=True)}"
    try:
        if config.CONFIRM_MODE not in {"voice", "dialog"}:
            return False
        if config.CONFIRM_MODE == "voice" and name not in _DIALOG_ONLY:
            speak(summary + "\nSay yes or no.")
            time.sleep(1)
            with _deadline(5):
                return _voice_yes(record_until_silence())
        speak("Please confirm on your screen.")
        result = subprocess.run(
            [
                "zenity",
                "--question",
                "--default-cancel",
                "--no-markup",
                "--timeout=20",
                "--title=Assistant needs confirmation",
                f"--text={summary}",
            ],
            timeout=20,
            check=False,
        )
        return result.returncode == 0
    except Exception:  # noqa: BLE001 - every confirmation failure is a denial
        return False


def run_tool(name: str, args: object, audit: logging.Logger) -> str:
    """Validate, authorize and execute a single registered action."""
    entry = TOOLS.get(name)
    audit.info("REQUEST %r", name)
    if entry is None or entry["risk"] not in {"safe", "confirm"}:
        audit.info("DENIED %r unknown tool or risk", name)
        raise ValueError("Unknown tool or risk level")
    try:
        validated = validate_call(entry, args)
    except ValueError:
        audit.info("DENIED %s invalid arguments", name)
        raise
    if entry["risk"] == "confirm" and (
        screen_locked() or not confirm(name, validated) or screen_locked()
    ):
        audit.info("DENIED %s confirmation or lock check", name)
        raise PermissionError(
            "Cancelled: approval or an unlocked session could not be verified."
        )
    audit.info("RUN %s", name)
    try:
        with _deadline(config.TOOL_TIMEOUT):
            result = entry["fn"](**validated)
    except Exception as exc:
        audit.info("FAILED %s %s", name, type(exc).__name__)
        raise
    audit.info("DONE %s", name)
    return result


def handle(text: str, history: list[dict[str, str]], audit: logging.Logger) -> None:
    """Process a request and retain only user words and registered tool names."""
    choices = brain.decide_steps(text, history)
    history.append({"role": "user", "content": text})
    for choice in choices:
        if (
            not isinstance(choice, dict)
            or choice.keys() != {"tool", "args"}
            or not isinstance(choice["tool"], str)
        ):
            raise ValueError("Malformed decision")
        name, args = choice["tool"], choice["args"]
        if name == "chat":
            if (
                not isinstance(args, dict)
                or args.keys() != {"reply"}
                or not isinstance(args["reply"], str)
                or len(args["reply"]) > 300
            ):
                raise ValueError("Invalid chat reply")
            speak(args["reply"])
            continue
        result = run_tool(name, args, audit)
        history.append({"role": "assistant", "content": name})
        del history[:-6]
        speak(result if len(result) < 120 else brain.summarize(text, name, result))


class _Activation:
    """Keep signal handlers free of locks, device I/O and subprocess calls."""

    def __init__(self) -> None:
        self.hotkey = False
        self.pause_changes = 0
        self.detected: int | None = None
        self.busy = False
        self.stop = threading.Event()
        self.microphone = threading.Lock()

    @property
    def paused(self) -> bool:
        return bool(self.pause_changes % 2)

    def listen(self, *_: object) -> None:
        if not self.busy:
            self.hotkey = True

    def toggle_pause(self, *_: object) -> None:
        self.pause_changes += 1

    def ready(self) -> bool:
        return self.hotkey or (not self.paused and self.detected == self.pause_changes)


@contextmanager
def _user_signals(state: _Activation | None) -> Iterator[None]:
    # Install before publishing the PID. Text mode has no wake microphone.
    previous = signal.signal(signal.SIGUSR1, state.listen if state else signal.SIG_IGN)
    try:
        previous_pause = signal.signal(
            signal.SIGUSR2, state.toggle_pause if state else signal.SIG_IGN
        )
        try:
            yield
        finally:
            signal.signal(signal.SIGUSR2, previous_pause)
    finally:
        signal.signal(signal.SIGUSR1, previous)


def _load_wake_model():
    from openwakeword.model import Model

    directory = config.WAKE_MODEL_DIR
    return Model(
        wakeword_model_paths=[str(directory / f"{config.WAKE_WORD}_v0.1.onnx")],
        melspec_onnx_model_path=str(directory / "melspectrogram.onnx"),
        embedding_onnx_model_path=str(directory / "embedding_model.onnx"),
    )


def _notify_pause(paused: bool, audit: logging.Logger) -> None:
    message = "Wake-word listening paused" if paused else "Wake-word listening resumed"
    try:
        subprocess.run(["notify-send", "Assistant", message], check=True, timeout=3)
    except (OSError, subprocess.SubprocessError) as exc:
        audit.warning("Pause notification failed: %s", type(exc).__name__)


def _listen_for_wake(state: _Activation, model, generation: int) -> None:
    import sounddevice as sd

    with state.microphone:

        def listening() -> bool:
            return (
                not state.stop.is_set()
                and not state.busy
                and not state.ready()
                and state.pause_changes == generation
                and not state.paused
            )

        if not listening():
            return
        model.reset()
        with sd.InputStream(
            samplerate=config.SAMPLE_RATE, channels=1, dtype="int16", blocksize=1280
        ) as stream:
            while listening():
                if stream.read_available < 1280:
                    state.stop.wait(0.02)
                    continue
                frame, overflow = stream.read(1280)
                if overflow:
                    model.reset()
                    continue
                scores = model.predict(frame.reshape(-1))
                if (
                    listening()
                    and max(scores.values(), default=0) > config.WAKE_THRESHOLD
                ):
                    state.detected = generation
                    return


def _wake_loop(state: _Activation, audit: logging.Logger) -> None:
    model = None
    failed = False
    generation = 0
    while not state.stop.is_set():
        if generation != state.pause_changes:
            generation = state.pause_changes
            _notify_pause(bool(generation % 2), audit)
            failed = False
        if failed or state.paused or state.busy or state.ready():
            state.stop.wait(0.05)
            continue
        try:
            if model is None:
                model = _load_wake_model()
            _listen_for_wake(state, model, generation)
        except Exception as exc:  # noqa: BLE001 - keep hotkey activation available after device/model errors
            audit.warning("Wake listener unavailable: %s", type(exc).__name__)
            failed = True


@contextmanager
def _wake_worker(state: _Activation, audit: logging.Logger) -> Iterator[None]:
    worker = threading.Thread(
        target=_wake_loop, args=(state, audit), name="wake-word", daemon=True
    )
    worker.start()
    try:
        yield
    finally:
        state.stop.set()
        worker.join(timeout=5)


def _stop(*_: object) -> None:
    raise SystemExit(0)


def main() -> None:
    """Run the assistant with hotkey and wake-word activation or typed input."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text", action="store_true", help="Read typed commands")
    options = parser.parse_args()
    _configure_runtime()
    state = None if options.text else _Activation()
    with _user_signals(state), pid_file(), action_log() as audit:
        if state is None:
            _command_loop(True, audit)
        else:
            with _wake_worker(state, audit):
                _command_loop(False, audit, state)


def _configure_runtime() -> None:
    os.umask(0o077)
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    signal.signal(signal.SIGTERM, _stop)


def _command_loop(
    text_mode: bool, audit: logging.Logger, state: _Activation | None = None
) -> None:
    history: list[dict[str, str]] = []
    while True:
        try:
            if text_mode:
                text = input("> ").strip()
            else:
                assert state is not None
                if not state.ready():
                    time.sleep(0.05)
                    continue
                state.busy = True
                state.hotkey = False
                state.detected = None
                # Wait until the wake stream has exited before opening the recorder.
                with state.microphone:
                    speak("Yes?")
                    text = record_until_silence().strip()
            if text:
                handle(text, history, audit)
        except (KeyboardInterrupt, EOFError):
            return
        except PermissionError:
            speak("Request refused. Permission or confirmation was unavailable.")
        except (_DeadlineExpired, TimeoutError, subprocess.TimeoutExpired):
            speak("The action timed out. Check its state before retrying.")
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            RuntimeError,
            subprocess.SubprocessError,
        ) as exc:
            audit.warning("Request failed: %s", type(exc).__name__)
            speak("Could not complete the request.")
        finally:
            if state is not None:
                state.busy = False
            del history[:-6]


if __name__ == "__main__":
    main()
