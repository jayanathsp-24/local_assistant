"""Wake activation and signal contracts with simulated audio and callbacks."""

import signal
import sys
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call, patch

import numpy as np
import pytest

import main


def test_signal_handlers_and_restoration():
    state = main._Activation()
    with patch.object(signal, "signal", return_value=signal.SIG_DFL) as install:
        with main._user_signals(state):
            wake, pause = [entry.args[1] for entry in install.call_args_list]
            pause(signal.SIGUSR2, None)
            assert state.paused and not state.ready()
            wake(signal.SIGUSR1, None)
            assert state.ready()
            state.hotkey = False
            pause(signal.SIGUSR2, None)
            assert not state.paused and not state.ready()
        assert install.call_args_list == [
            call(signal.SIGUSR1, state.listen),
            call(signal.SIGUSR2, state.toggle_pause),
            call(signal.SIGUSR2, signal.SIG_DFL),
            call(signal.SIGUSR1, signal.SIG_DFL),
        ]


def test_text_mode_leaves_microphone_off():
    with patch.object(signal, "signal") as install, main._user_signals(None):
        assert install.call_args_list[:2] == [
            call(signal.SIGUSR1, signal.SIG_IGN),
            call(signal.SIGUSR2, signal.SIG_IGN),
        ]


def test_loads_configured_local_onnx_paths(monkeypatch):
    model = Mock()
    monkeypatch.setitem(sys.modules, "openwakeword.model", SimpleNamespace(Model=model))
    monkeypatch.setattr(main.config, "WAKE_WORD", "test_phrase")
    main._load_wake_model()
    directory = main.config.WAKE_MODEL_DIR
    model.assert_called_once_with(
        wakeword_model_paths=[str(directory / "test_phrase_v0.1.onnx")],
        melspec_onnx_model_path=str(directory / "melspectrogram.onnx"),
        embedding_onnx_model_path=str(directory / "embedding_model.onnx"),
    )


def test_pause_closes_stream_before_notification_and_resume_reopens(monkeypatch):
    state = main._Activation()
    events = []
    frame = np.zeros((1280, 1), dtype=np.int16)
    model = Mock()

    @contextmanager
    def stream(**kwargs):
        assert kwargs == {
            "samplerate": 16000,
            "channels": 1,
            "dtype": "int16",
            "blocksize": 1280,
        }
        events.append("open")
        try:
            yield SimpleNamespace(read_available=1280, read=lambda size: (frame, False))
        finally:
            events.append("closed")

    def predict(audio):
        assert audio.dtype == np.int16 and audio.shape == (1280,)
        if events.count("open") == 1:
            state.toggle_pause()
        return {"hey_jarvis_v0.1": 0.99}

    def idle(_):
        if state.paused:
            assert not state.ready()
            assert events[-1] == "Wake-word listening paused"
            state.toggle_pause()
        elif state.ready():
            state.stop.set()
        else:
            pytest.fail("Unexpected idle state")

    def notify(cmd, *, check, timeout):
        assert cmd[:2] == ["notify-send", "Assistant"] and check and timeout == 3
        events.append(cmd[-1])

    model.predict.side_effect = predict
    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace(InputStream=stream))
    with (
        patch.object(main, "_load_wake_model", return_value=model) as load,
        patch.object(state.stop, "wait", side_effect=idle),
        patch.object(main.subprocess, "run", side_effect=notify),
    ):
        main._wake_loop(state, Mock())
    load.assert_called_once_with()
    assert events == [
        "open",
        "closed",
        "Wake-word listening paused",
        "Wake-word listening resumed",
        "open",
        "closed",
    ]
    assert state.detected == 2


def test_hotkey_records_once_even_while_paused():
    state = main._Activation()
    state.toggle_pause()

    def trigger(_):
        if record.called:
            raise KeyboardInterrupt
        state.listen()

    def capture():
        assert state.paused and state.busy and state.microphone.locked()
        return "a request"

    with (
        patch.object(main, "record_until_silence", side_effect=capture) as record,
        patch.object(main, "speak"),
        patch.object(main, "handle") as handle,
        patch.object(main.time, "sleep", side_effect=trigger),
    ):
        audit = Mock()
        main._command_loop(False, audit, state)
    record.assert_called_once_with()
    handle.assert_called_once_with("a request", [], audit)
    assert not state.busy and not state.ready()


def test_worker_cleanup_on_exit():
    state = main._Activation()
    worker = MagicMock()
    with (
        patch.object(main.threading, "Thread", return_value=worker),
        pytest.raises(SystemExit),
        main._wake_worker(state, Mock()),
    ):
        worker.start.assert_called_once_with()
        main._stop()
    assert state.stop.is_set()
    worker.join.assert_called_once_with(timeout=5)
