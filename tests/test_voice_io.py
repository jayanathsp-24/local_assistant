"""Exercise the audio path without devices, model weights, or audio files."""

import io
import struct
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

import pytest

import config
import ears
import voice


@pytest.fixture
def capture(monkeypatch):
    stream = MagicMock()
    sd = MagicMock()
    sd.RawInputStream.return_value.__enter__.return_value = stream
    vad = Mock()
    monkeypatch.setitem(sys.modules, "sounddevice", sd)
    monkeypatch.setitem(sys.modules, "webrtcvad", vad)
    numpy = MagicMock()
    monkeypatch.setitem(sys.modules, "numpy", numpy)
    return sd, stream, vad.Vad.return_value, numpy


def frame(value):
    return struct.pack("=h", value) * 480


def test_preroll_silence_and_float_audio(capture):
    sd, stream, vad, numpy = capture
    flags = [False] * 10 + [True, False, True, False, False]
    vad.is_speech.side_effect = flags
    stream.read.side_effect = [(frame(i), False) for i in range(len(flags))]
    model = Mock()
    model.transcribe.return_value = (
        iter([SimpleNamespace(text=" hello "), SimpleNamespace(text=" world")]),
        None,
    )
    with (
        patch.object(ears, "_whisper", return_value=model),
        patch("builtins.open") as disk,
    ):
        assert ears.record_until_silence(silence_ms=60) == "hello world"
    sd.RawInputStream.assert_called_once_with(
        samplerate=16000, channels=1, dtype="int16", blocksize=480
    )
    assert sd.RawInputStream.return_value.__exit__.called
    expected_pcm = b"".join(frame(i) for i in range(2, 15))
    numpy.frombuffer.assert_called_once_with(expected_pcm, dtype=numpy.int16)
    cast = numpy.frombuffer.return_value.astype
    cast.assert_called_once_with(numpy.float32)
    normalize = cast.return_value.__itruediv__
    normalize.assert_called_once_with(32768.0)
    model.transcribe.assert_called_once_with(
        normalize.return_value, language="en", beam_size=1
    )
    disk.assert_not_called()


def test_no_speech_skips_model(capture):
    _, stream, vad, _ = capture
    vad.is_speech.return_value = False
    stream.read.return_value = (frame(0), False)
    with patch.object(ears, "_whisper") as whisper:
        assert ears.record_until_silence(wait_ms=60) == ""
    assert stream.read.call_count == 2
    whisper.assert_not_called()


def test_continuous_speech_is_bounded(capture):
    _, stream, vad, _ = capture
    vad.is_speech.return_value = True
    stream.read.return_value = (frame(1), False)
    with patch.object(ears, "_whisper") as whisper:
        whisper.return_value.transcribe.return_value = ([], None)
        ears.record_until_silence(max_seconds=0.09)
    assert stream.read.call_count == 3


@pytest.mark.parametrize("bad_frame", [(frame(0), True), (b"", False)])
def test_damaged_capture_is_discarded(capture, bad_frame):
    sd, stream, _, _ = capture
    stream.read.return_value = bad_frame
    with patch.object(ears, "_whisper") as whisper, pytest.raises(RuntimeError):
        ears.record_until_silence()
    whisper.assert_not_called()
    assert sd.RawInputStream.return_value.__exit__.called


def test_whisper_lazy_local_and_cached(monkeypatch):
    package = Mock()
    monkeypatch.setitem(sys.modules, "faster_whisper", package)
    ears._whisper.cache_clear()
    try:
        with (
            patch("pathlib.Path.is_file", return_value=False),
            pytest.raises(FileNotFoundError),
        ):
            ears._whisper()
        package.WhisperModel.assert_not_called()
        with patch("pathlib.Path.is_file", return_value=True):
            assert ears._whisper() is ears._whisper()
        package.WhisperModel.assert_called_once_with(
            str(config.WHISPER_DIR),
            device="cpu",
            compute_type="int8",
            cpu_threads=4,
            local_files_only=True,
        )
    finally:
        ears._whisper.cache_clear()


@pytest.mark.parametrize("failure", [None, "piper", "aplay"])
def test_playback_pipe_and_cleanup(failure):
    reader, writer = io.BytesIO(), io.BytesIO()

    def run(command, **kwargs):
        if command[0] == sys.executable:
            assert command == [
                sys.executable,
                "-m",
                "piper",
                "--model",
                str(config.PIPER_VOICE),
                "--output-raw",
            ]
            assert kwargs == {
                "input": b"hello",
                "stdout": writer,
                "timeout": config.TOOL_TIMEOUT,
                "check": True,
            }
            name = "piper"
        else:
            assert command == [
                "aplay",
                "-q",
                "-r",
                "22050",
                "-f",
                "S16_LE",
                "-t",
                "raw",
                "-",
            ]
            assert kwargs == {
                "stdin": reader,
                "timeout": config.TOOL_TIMEOUT,
                "check": True,
            }
            name = "aplay"
        if name == failure:
            raise subprocess.TimeoutExpired(command, config.TOOL_TIMEOUT)

    with (
        patch.object(voice.os, "pipe", return_value=(10, 11)),
        patch.object(voice.os, "fdopen", side_effect=[reader, writer]),
        patch.object(subprocess, "run", side_effect=run) as child,
        patch("builtins.open") as disk,
    ):
        if failure:
            with pytest.raises(subprocess.TimeoutExpired):
                voice.speak("hello")
        else:
            voice.speak("hello")
    assert child.call_count == 2
    assert reader.closed and writer.closed
    disk.assert_not_called()


def test_silent_reply_skips_playback():
    with patch.object(voice.os, "pipe") as pipe:
        voice.speak("  ")
    pipe.assert_not_called()
