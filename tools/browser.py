"""Open validated web addresses in Brave."""

import re
from urllib.parse import urlsplit

from config import BROWSER

from .launch import detached
from .registry import tool


@tool("open_url", "Open an HTTP or HTTPS address in a new Brave tab", ["url"])
def open_url(url: str) -> str:
    """Open a web address, defaulting a bare hostname to HTTPS."""
    if not isinstance(url, str) or not 1 <= len(url) <= 300:
        raise ValueError("Expected a web address of up to 300 characters")
    if re.search(r"[\s\x00-\x1f\x7f\\]", url) or url.startswith(("-", "/")):
        raise ValueError("Invalid web address")
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", url):
        url = "https://" + url
    parts = urlsplit(url)
    if (
        parts.scheme not in {"http", "https"}
        or not parts.hostname
        or parts.hostname.startswith("-")
        or parts.username is not None
    ):
        raise ValueError("Expected an HTTP or HTTPS address with a host")
    # Accessing port also checks its syntax and range.
    _ = parts.port
    detached([BROWSER, "--new-tab", url])
    return f"Opened {url} in a new tab."
