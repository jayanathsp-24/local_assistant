"""M1 tool contracts, with every external call replaced."""

from datetime import datetime
from unittest.mock import patch

import pytest

from config import BROWSER
from tools import browser, doctor, launch, system
from tools.registry import TOOLS, validate_args


@pytest.mark.parametrize(
    "url,expected",
    [
        ("example.org", "https://example.org"),
        ("http://example.org/a?q=x", "http://example.org/a?q=x"),
        ("https://[::1]:8080/", "https://[::1]:8080/"),
    ],
)
def test_open_url(url, expected):
    with patch.object(browser, "detached") as start:
        assert expected in browser.open_url(url)
    start.assert_called_once_with([BROWSER, "--new-tab", expected])


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "javascript:alert(1)",
        "example.org\n",
        "-example.org",
        "https://-example.org",
        "https://",
        "https://example.org:bad",
        "a" * 301,
        3,
    ],
)
def test_bad_url_never_launches(url):
    with patch.object(browser, "detached") as start, pytest.raises(ValueError):
        browser.open_url(url)
    start.assert_not_called()


def test_detached():
    with (
        patch.dict(launch.os.environ, {"DISPLAY": ":1"}, clear=True),
        patch.object(launch.subprocess, "run") as run,
    ):
        launch.detached(["brave-browser", "--new-tab", "https://example.org"])
    run.assert_called_once_with(
        [
            "systemd-run",
            "--user",
            "--collect",
            "--quiet",
            "--setenv=DISPLAY=:1",
            "brave-browser",
            "--new-tab",
            "https://example.org",
        ],
        check=True,
        timeout=10,
        stdout=launch.subprocess.DEVNULL,
        stderr=launch.subprocess.DEVNULL,
    )


@pytest.mark.parametrize(
    "cmd", ["brave-browser", [], ["brave-browser", 3], ["--scope"]]
)
def test_bad_launcher_args(cmd):
    with patch.object(launch.subprocess, "run") as run, pytest.raises(ValueError):
        launch.detached(cmd)
    run.assert_not_called()


def test_current_time():
    instant = datetime(2026, 12, 13, 9, 5)
    with patch.object(system, "datetime") as clock:
        clock.now.return_value = instant
        assert system.current_time() == instant.strftime("%A, %d %B %Y, %H:%M")


def test_disk_usage():
    with patch.object(doctor.subprocess, "run") as run:
        run.return_value.stdout = "Filesystem Size Used Avail\n/example 10G 2G 8G\n"
        assert doctor.disk_usage() == run.return_value.stdout.strip()
    run.assert_called_once_with(
        ["df", "-h", "-x", "tmpfs", "-x", "devtmpfs", "-x", "squashfs"],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )


@pytest.mark.parametrize("name", ["current_time", "disk_usage"])
@pytest.mark.parametrize("args", [{"flags": "--help"}, ["unexpected"]])
def test_no_arg_tools_reject_input(name, args):
    with pytest.raises(ValueError):
        validate_args(TOOLS[name], args)
