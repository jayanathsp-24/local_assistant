"""Manual microphone, Whisper and speaker check."""

from ears import record_until_silence
from voice import speak


def main() -> None:
    """Capture one utterance, display its transcript and read it back."""
    print("Speak now, then pause.")
    transcript = record_until_silence()
    print(transcript or "(No speech detected.)")
    if transcript:
        speak(transcript)


if __name__ == "__main__":
    main()
