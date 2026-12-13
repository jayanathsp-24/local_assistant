"""Console stand-in for M4 speech output."""


def speak(text: str) -> None:
    """Display speech text without interpreting terminal control sequences."""
    print("".join(c if c.isprintable() or c == "\n" else " " for c in text))
