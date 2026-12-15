"""In-memory speech capture and local English transcription."""

from collections import deque
from functools import lru_cache

import config

_FRAME_MS = 30
_FRAME_SAMPLES = config.SAMPLE_RATE * _FRAME_MS // 1000


@lru_cache(maxsize=1)
def _whisper():
    # Without a local tokenizer, faster-whisper may try a pretrained fallback.
    if not (config.WHISPER_DIR / "tokenizer.json").is_file():
        raise FileNotFoundError("Local Whisper tokenizer is missing")
    from faster_whisper import WhisperModel

    return WhisperModel(
        str(config.WHISPER_DIR),
        device="cpu",
        compute_type=config.WHISPER_COMPUTE_TYPE,
        cpu_threads=config.WHISPER_THREADS,
        local_files_only=True,
    )


def record_until_silence(
    max_seconds: float = 12, silence_ms: int = 900, wait_ms: int = 4000
) -> str:
    """Record one bounded utterance, returning empty text if speech never starts."""
    import sounddevice as sd
    import webrtcvad

    vad = webrtcvad.Vad(2)
    preroll = deque(maxlen=8)
    pcm = bytearray()
    quiet_ms = 0
    with sd.RawInputStream(
        samplerate=config.SAMPLE_RATE,
        channels=1,
        dtype="int16",
        blocksize=_FRAME_SAMPLES,
    ) as stream:
        for index in range(int(max_seconds * 1000 / _FRAME_MS)):
            data, overflow = stream.read(_FRAME_SAMPLES)
            if overflow or len(data) != 2 * _FRAME_SAMPLES:
                raise RuntimeError(
                    "Microphone dropped audio; please repeat the request"
                )
            frame = bytes(data)
            speech = vad.is_speech(frame, config.SAMPLE_RATE)
            if not pcm:
                if not speech:
                    preroll.append(frame)
                    if (index + 1) * _FRAME_MS >= wait_ms:
                        return ""
                    continue
                pcm.extend(b"".join(preroll))
                preroll.clear()
            pcm.extend(frame)
            quiet_ms = 0 if speech else quiet_ms + _FRAME_MS
            if quiet_ms >= silence_ms:
                break
    if not pcm:
        return ""
    import numpy as np

    audio = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    audio /= 32768.0
    del pcm
    segments, _ = _whisper().transcribe(audio, language="en", beam_size=1)
    return " ".join(
        segment.text.strip() for segment in segments if segment.text.strip()
    )
