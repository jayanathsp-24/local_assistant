"""Console stand-in for M4 speech input."""


def record_until_silence() -> str:
    """Read one line without recording audio."""
    return input("Listening (type a line): ").strip()
