"""Local paths and resource limits for the assistant."""

import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
MODELS = BASE / "models"
MODEL_TIER = "3b"  # Set to "1.5b" for the low-memory model.
MODEL_PATH = (
    MODELS
    / {
        "3b": "qwen2.5-3b-instruct-q4_k_m.gguf",
        "1.5b": "qwen2.5-1.5b-instruct-q4_k_m.gguf",
    }[MODEL_TIER]
)

N_THREADS = int(os.environ.get("ASSISTANT_THREADS", max(1, (os.cpu_count() or 2) // 2)))
if N_THREADS < 1:
    raise ValueError("ASSISTANT_THREADS must be a positive integer")
N_CTX = 2048
N_BATCH = 256
USE_MMAP = True
USE_MLOCK = False

WHISPER_DIR = MODELS / "whisper-base.en"
WHISPER_COMPUTE_TYPE = "int8"
WHISPER_THREADS = 4
PIPER_VOICE = MODELS / "piper/en/en_US/lessac/medium/en_US-lessac-medium.onnx"
PIPER_RATE = 22050
SAMPLE_RATE = 16000
WAKE_MODEL_DIR = MODELS / "openwakeword"
WAKE_WORD = "hey_jarvis"
WAKE_THRESHOLD = 0.6

BROWSER = "brave-browser"
LOG_FILE = BASE / "logs/actions.log"
CONFIRM_MODE = "dialog"
TOOL_TIMEOUT = 60
