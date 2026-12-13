"""M3 hard rules and lifecycle checks with no real tools, files or model loads."""

import ast
import logging
import os
import signal
import stat
import subprocess
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call, mock_open, patch

import pytest

import ears
import main
import voice
from tools import apps


@pytest.fixture
def audit():
    return Mock(spec=logging.Logger)


@pytest.fixture
def gate(monkeypatch):
    called = Mock(return_value="ok")

    def sample(value: str = "ready") -> str:
        return called(value)

    entry = {
        "fn": sample,
        "risk": "safe",
        "params": ["value"],
        "description": "Test action",
    }
    monkeypatch.setitem(main.TOOLS, "sample", entry)
    monkeypatch.setattr(main, "_deadline", lambda seconds: nullcontext())
    return entry, called


# Rule 1: offline flags precede all model calls; the text loop can exit without loading a model.
def test_text_startup_offline_and_private(audit):
    with (
        patch.dict(os.environ, {}),
        patch.object(os, "umask") as mask,
        patch.object(signal, "signal"),
        patch("builtins.input", side_effect=["test", EOFError]),
        patch.object(main, "handle") as handle,
        patch.object(main, "record_until_silence") as record,
    ):
        main._configure_runtime()
        main._command_loop(True, audit)
        assert os.environ["HF_HUB_OFFLINE"] == os.environ["TRANSFORMERS_OFFLINE"] == "1"
    mask.assert_called_once_with(0o077)
    handle.assert_called_once_with("test", [], audit)
    record.assert_not_called()


# Rule 2: tool and application allowlists.
def test_unknown_tool_and_unlisted_app(audit):
    with patch("subprocess.run") as run, patch.object(apps, "detached") as launch:
        with pytest.raises(ValueError):
            main.run_tool("invented", {}, audit)
        with pytest.raises(ValueError):
            main.run_tool("open_app", {"name": "bash"}, audit)
    run.assert_not_called()
    launch.assert_not_called()


# Rules 3 and 9: every process invocation in the gate and tools is bounded and shell-free.
def test_process_invocation_contract():
    root = Path(main.__file__).parent
    for path in [root / "main.py", *sorted((root / "tools").glob("*.py"))]:
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node, ast.Call) or not isinstance(
                node.func, ast.Attribute
            ):
                continue
            if (
                isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
            ):
                if node.func.attr == "run":
                    assert isinstance(node.args[0], (ast.List, ast.Name)), path
                    assert "timeout" in {k.arg for k in node.keywords}, path
                    assert "shell" not in {k.arg for k in node.keywords}, path
                else:
                    assert node.func.attr in {"CalledProcessError", "TimeoutExpired"}, (
                        path
                    )


# Rule 4: safe actions skip prompts; unknown risk levels fail closed.
def test_risk_levels(gate, audit):
    entry, called = gate
    with patch.object(main, "confirm") as confirm:
        assert main.run_tool("sample", {}, audit) == "ok"
        entry["risk"] = "typo"
        with pytest.raises(ValueError):
            main.run_tool("sample", {}, audit)
    called.assert_called_once_with("ready")
    confirm.assert_not_called()


# Rule 5: rejected arguments never reach confirmation or execution.
@pytest.mark.parametrize(
    "args", [{"other": "x"}, {"value": []}, {"value": 2}, {"value": "a" * 301}]
)
def test_reject_arguments(gate, audit, args):
    entry, called = gate
    entry["risk"] = "confirm"
    with patch.object(main, "confirm") as confirm, pytest.raises(ValueError):
        main.run_tool("sample", args, audit)
    called.assert_not_called()
    confirm.assert_not_called()


# Rule 6: explicit Yes only, default No and a twenty-second deadline.
@pytest.mark.parametrize(
    ("status", "accepted"), [(0, True), (1, False), (5, False), (-1, False)]
)
def test_zenity(status, accepted):
    with (
        patch.object(main.config, "CONFIRM_MODE", "dialog"),
        patch.object(main, "speak"),
        patch("subprocess.run", return_value=Mock(returncode=status)) as run,
    ):
        assert main.confirm("close_app", {"name": "calculator"}) is accepted
    command = run.call_args.args[0]
    assert command[:5] == [
        "zenity",
        "--question",
        "--default-cancel",
        "--no-markup",
        "--timeout=20",
    ]
    assert "calculator" in command[-1]
    assert run.call_args.kwargs["timeout"] == 20


@pytest.mark.parametrize(
    "answer",
    [
        "no, don't do it",
        "yes, don't do it",
        "yes but cancel",
        "yes, actually no",
        "yesterday",
        "",
        "do not proceed",
    ],
)
def test_voice_veto(answer):
    assert not main._voice_yes(answer)


def test_voice_mode(gate):
    with (
        patch.object(main.config, "CONFIRM_MODE", "voice"),
        patch.object(main, "speak"),
        patch.object(main.time, "sleep"),
        patch.object(main, "record_until_silence", return_value="yes"),
        patch("subprocess.run") as run,
    ):
        assert main.confirm("close_app", {"name": "calculator"})
        run.assert_not_called()
        run.return_value.returncode = 1
        assert not main.confirm("shutdown", {})
        run.assert_called_once()


# Rule 7: check before prompting and immediately before dispatch.
@pytest.mark.parametrize(
    ("states", "prompts", "permitted"),
    [([True], 0, False), ([False, True], 1, False), ([False, False], 1, True)],
)
def test_locked_confirmation(gate, audit, states, prompts, permitted):
    entry, called = gate
    entry["risk"] = "confirm"
    with (
        patch.object(main, "screen_locked", side_effect=states),
        patch.object(main, "confirm", return_value=True) as confirm,
    ):
        if permitted:
            assert main.run_tool("sample", {}, audit) == "ok"
        else:
            with pytest.raises(PermissionError):
                main.run_tool("sample", {}, audit)
    assert confirm.call_count == prompts
    assert called.called == permitted
    if not permitted:
        assert any("DENIED" in c.args[0] for c in audit.info.call_args_list)


@pytest.mark.parametrize(
    ("session", "hint", "locked"),
    [
        ("2", "no", False),
        ("2", "yes", True),
        ("2", "unknown", True),
        ("2", "", True),
        ("", "no", True),
        ("--help", "no", True),
    ],
)
def test_lock_state(session, hint, locked):
    with (
        patch.object(os, "getuid", return_value=123),
        patch(
            "subprocess.run", side_effect=[Mock(stdout=session), Mock(stdout=hint)]
        ) as run,
    ):
        assert main.screen_locked() is locked
    assert all(
        c.kwargs["check"] and c.kwargs["timeout"] == 5 for c in run.call_args_list
    )


# Rule 8: neither untrusted output nor the tool-free summary enters history.
def test_history_is_sanitized(audit, gate):
    raw = "untrusted file content " * 9
    gate[1].return_value = raw
    history = []
    with (
        patch.object(
            main.brain, "decide_steps", return_value=[{"tool": "sample", "args": {}}]
        ),
        patch.object(main.brain, "summarize", return_value="summary") as summary,
        patch.object(main, "speak") as speak,
    ):
        main.handle("read diagnostics", history, audit)
    assert history == [
        {"role": "user", "content": "read diagnostics"},
        {"role": "assistant", "content": "sample"},
    ]
    summary.assert_called_once_with("read diagnostics", "sample", raw)
    speak.assert_called_once_with("summary")


# Rule 9: simulate delivery of the alarm while a tool is running.
def test_watchdog(audit, monkeypatch):
    alarm = Mock()

    def slow() -> str:
        alarm.call_args.args[1](None, None)
        pytest.fail("Execution continued after deadline")

    monkeypatch.setitem(
        main.TOOLS,
        "slow",
        {"fn": slow, "params": [], "risk": "safe", "description": "Slow"},
    )
    with (
        patch.object(signal, "signal", alarm),
        patch.object(signal, "setitimer") as timer,
        pytest.raises(main._DeadlineExpired),
    ):
        main.run_tool("slow", {}, audit)
    assert timer.call_args_list == [
        call(signal.ITIMER_REAL, main.config.TOOL_TIMEOUT),
        call(signal.ITIMER_REAL, 0),
    ]


# Rule 10: only the fixed privilege command executes after approval and device validation.
def test_privileged_command(audit, monkeypatch):
    monkeypatch.setattr(main, "_deadline", lambda seconds: nullcontext())
    with (
        patch.object(main, "screen_locked", return_value=False),
        patch.object(main, "confirm", return_value=True),
        patch(
            "subprocess.run", return_value=Mock(stdout="ok", stderr="", returncode=0)
        ) as run,
    ):
        with pytest.raises(ValueError):
            main.run_tool("disk_health", {"device": "/dev/sda; reboot"}, audit)
        run.assert_not_called()
        main.run_tool("disk_health", {"device": "/dev/sda"}, audit)
    assert run.call_args.args[0] == ["pkexec", "smartctl", "-H", "/dev/sda"]


# Rule 11: owner-only file, append-only logging, and an audit entry on denial.
def test_private_log():
    stream = MagicMock()
    stream.__enter__.return_value = stream
    info = SimpleNamespace(st_mode=stat.S_IFREG | 0o644, st_uid=123, st_nlink=1)
    with (
        patch.object(Path, "mkdir"),
        patch.object(os, "getuid", return_value=123),
        patch.object(os, "open", side_effect=[10, 11]) as opened,
        patch.object(os, "fstat", return_value=info),
        patch.object(os, "fchmod") as chmod,
        patch.object(os, "close"),
        patch.object(os, "fdopen", return_value=stream),
        main.action_log() as audit,
    ):
        audit.info("REQUEST sample")
        assert "REQUEST sample" in stream.write.call_args.args[0]
        assert opened.call_args.args[0] == main.config.LOG_FILE
        assert opened.call_args.args[1] & os.O_NOFOLLOW
        assert opened.call_args.args[1] & os.O_APPEND
        chmod.assert_any_call(11, 0o600)


def test_denied_confirmation_is_logged(gate, audit):
    gate[0]["risk"] = "confirm"
    with (
        patch.object(main, "screen_locked", return_value=False),
        patch.object(main, "confirm", return_value=False),
        pytest.raises(PermissionError),
    ):
        main.run_tool("sample", {}, audit)
    gate[1].assert_not_called()
    assert [c.args[0].split()[0] for c in audit.info.call_args_list] == [
        "REQUEST",
        "DENIED",
    ]


# Rule 12: console stubs perform I/O in memory without audio files.
def test_console_stubs():
    with (
        patch("builtins.input", return_value="hello"),
        patch("builtins.print") as display,
        patch("builtins.open", mock_open()) as opened,
    ):
        voice.speak(ears.record_until_silence())
    display.assert_called_once_with("hello")
    opened.assert_not_called()


# Rule 13: missing utilities, unknown session or broken confirmation all deny execution.
@pytest.mark.parametrize(
    "error", [FileNotFoundError(), subprocess.TimeoutExpired("mock", 5)]
)
def test_verification_failure(error):
    with (
        patch.object(os, "getuid", return_value=123),
        patch("subprocess.run", side_effect=error),
        patch.object(main, "speak"),
    ):
        assert main.screen_locked()
        assert not main.confirm("close_app", {"name": "calculator"})


def test_missing_runtime_dir(monkeypatch):
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    with (
        patch.object(os, "open") as opened,
        pytest.raises(RuntimeError),
        main.pid_file(),
    ):
        pytest.fail("Started without runtime directory")
    opened.assert_not_called()


@pytest.mark.parametrize("busy", [True, False])
def test_pid_lifecycle(monkeypatch, busy):
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/run/user/123")
    info = SimpleNamespace(st_mode=stat.S_IFDIR | 0o700, st_uid=123, st_dev=1, st_ino=2)
    stream = MagicMock()
    with (
        patch.object(Path, "lstat", return_value=info),
        patch.object(Path, "exists", return_value=True),
        patch.object(Path, "unlink") as unlink,
        patch.object(os, "getuid", return_value=123),
        patch.object(os, "getpid", return_value=456),
        patch.object(os, "fstat", return_value=info),
        patch.object(main, "_private_file", return_value=nullcontext(stream)),
        patch.object(
            main.fcntl, "flock", side_effect=BlockingIOError if busy else None
        ),
    ):
        if busy:
            with pytest.raises(BlockingIOError), main.pid_file():
                pytest.fail("Duplicate instance started")
            unlink.assert_not_called()
            stream.write.assert_not_called()
        else:
            with main.pid_file():
                stream.write.assert_called_once_with("456")
                unlink.assert_not_called()
            unlink.assert_called_once_with()


def test_audit_write_failure_prevents_dispatch(gate):
    stream = Mock()
    stream.write.side_effect = OSError("log unavailable")
    logger = logging.getLogger("test.audit.failure")
    handler = main._AuditHandler(stream)
    with (
        patch.object(logger, "handlers", [handler]),
        patch.object(logger, "level", logging.INFO),
        pytest.raises(OSError, match="Cannot write action log"),
    ):
        main.run_tool("sample", {}, logger)
    gate[1].assert_not_called()


def test_unknown_confirm_mode_denies(gate):
    with (
        patch.object(main.config, "CONFIRM_MODE", "typo"),
        patch("subprocess.run") as run,
        patch.object(main, "record_until_silence") as read,
    ):
        assert not main.confirm("sample", {})
    run.assert_not_called()
    read.assert_not_called()
