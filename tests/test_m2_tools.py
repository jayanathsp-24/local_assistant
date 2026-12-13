"""Tool contracts exercised with process, filesystem and launcher calls mocked."""

import os
import stat
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from tools import apps, browser, doctor, files, system
from tools.registry import TOOLS, validate_args


@pytest.fixture
def run(monkeypatch):
    mock = Mock()
    mock.return_value.stdout = "report"
    mock.return_value.stderr = ""
    mock.return_value.returncode = 0
    monkeypatch.setattr("subprocess.run", mock)
    return mock


@pytest.mark.parametrize(
    ("name", "args", "cmd", "timeout"),
    [
        ("play_pause", {}, ["playerctl", "play-pause"], 10),
        ("next_track", {}, ["playerctl", "next"], 10),
        ("previous_track", {}, ["playerctl", "previous"], 10),
        (
            "set_volume",
            {"percent": 45},
            ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "45%"],
            10,
        ),
        ("set_brightness", {"percent": 55}, ["brightnessctl", "set", "55%"], 10),
        ("mute_toggle", {}, ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"], 10),
        ("lock_screen", {}, ["loginctl", "lock-session"], 10),
        ("take_screenshot", {}, ["gnome-screenshot"], 20),
        ("shutdown", {}, ["systemctl", "poweroff"], 10),
        ("reboot", {}, ["systemctl", "reboot"], 10),
        ("close_app", {"name": "brave"}, ["pkill", "-x", "brave"], 10),
        (
            "recent_errors",
            {},
            ["journalctl", "-p", "err", "-b", "--no-pager", "-n", "40"],
            30,
        ),
        (
            "previous_boot_errors",
            {},
            ["journalctl", "-p", "err", "-b", "-1", "--no-pager", "-n", "40"],
            30,
        ),
        ("failed_services", {}, ["systemctl", "--failed", "--no-legend"], 30),
        (
            "kernel_warnings",
            {},
            ["journalctl", "-k", "-p", "warning", "-b", "--no-pager", "-n", "40"],
            30,
        ),
        ("crash_reports", {}, ["ls", "-lt", "/var/crash"], 30),
        ("memory_status", {}, ["free", "-h"], 30),
        ("top_processes", {}, ["ps", "-eo", "pid,comm,%cpu,%mem", "--sort=-%mem"], 30),
        (
            "disk_health",
            {"device": "/dev/nvme0n1"},
            ["pkexec", "smartctl", "-H", "/dev/nvme0n1"],
            30,
        ),
        ("vacuum_logs", {}, ["pkexec", "journalctl", "--vacuum-size=200M"], 30),
    ],
)
def test_command(run, name, args, cmd, timeout):
    assert TOOLS[name]["fn"](**args)
    assert run.call_count == 1
    assert run.call_args.args == (cmd,)
    assert run.call_args.kwargs["timeout"] == timeout


@pytest.mark.parametrize("name", sorted(TOOLS))
@pytest.mark.parametrize("payload", [{"unexpected": "--help"}, ["--help"]])
def test_reject_invalid_arguments_before_dispatch(name, payload):
    with pytest.raises(ValueError):
        validate_args(TOOLS[name], payload)


def test_confirm_tools():
    assert {name for name, entry in TOOLS.items() if entry["risk"] == "confirm"} == {
        "close_app",
        "shutdown",
        "reboot",
        "disk_health",
        "apt_cleanup",
        "vacuum_logs",
        "clear_user_cache",
    }


def test_open_app():
    with (
        patch.object(apps.shutil, "which", return_value="/bin/brave-browser"),
        patch.object(apps, "detached") as start,
    ):
        assert apps.open_app(" Browser ") == "Opened Browser."
    start.assert_called_once_with(["brave-browser"])


@pytest.mark.parametrize("name", ["brave; reboot", "a" * 301])
@pytest.mark.parametrize("fn", [apps.open_app, apps.close_app])
def test_app_rejects_unknown(run, fn, name):
    with (
        patch.object(apps, "detached") as start,
        patch.object(apps.shutil, "which") as which,
        pytest.raises(ValueError),
    ):
        fn(name)
    which.assert_not_called()
    start.assert_not_called()
    run.assert_not_called()


def test_terminal_cannot_be_closed(run):
    with pytest.raises(ValueError):
        apps.close_app("terminal")
    run.assert_not_called()


@pytest.mark.parametrize(
    ("fn", "args", "flags"),
    [
        (
            browser.web_search,
            ("a & b",),
            ["--new-tab", "https://search.brave.com/search?q=a+%26+b"],
        ),
        (browser.new_brave_window, (), ["--new-window"]),
        (browser.private_brave_window, (), ["--incognito"]),
    ],
)
def test_browser(fn, args, flags):
    with patch.object(browser, "detached") as start:
        assert fn(*args)
    start.assert_called_once_with(["brave-browser", *flags])


@pytest.mark.parametrize("query", ["", "x" * 301, 3, "a\nb"])
def test_invalid_search(query):
    with patch.object(browser, "detached") as start, pytest.raises(ValueError):
        browser.web_search(query)
    start.assert_not_called()


@pytest.mark.parametrize("fn", [system.set_volume, system.set_brightness])
@pytest.mark.parametrize("value", [True, "5; reboot", 23.5])
def test_bad_percent(run, fn, value):
    with pytest.raises(ValueError):
        fn(value)
    run.assert_not_called()


def test_battery():
    capacity = Mock()
    capacity.read_text.return_value = "84\n"
    with patch.object(Path, "glob", return_value=[capacity]):
        assert system.battery_status() == "Battery is at 84 percent."


@pytest.fixture
def fake_home(monkeypatch):
    home = Path("/home/test")
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setattr(Path, "is_symlink", lambda self: False)
    return home


def test_open_path(fake_home):
    with (
        patch.object(
            Path, "lstat", return_value=SimpleNamespace(st_mode=stat.S_IFREG | 0o600)
        ),
        patch.object(files, "detached") as start,
    ):
        assert files.open_path("~/notes.txt")
    start.assert_called_once_with(["xdg-open", str(fake_home / "notes.txt")])


@pytest.mark.parametrize(
    "path",
    [
        "/etc/passwd",
        "../etc/passwd",
        "~/.ssh/id_rsa",
        "~/.gnupg",
        "~/.password-store",
        "~/snap/brave/profile",
        "~/.env",
    ],
)
def test_private_path(fake_home, path):
    with patch.object(files, "detached") as start, pytest.raises(ValueError):
        files.open_path(path)
    start.assert_not_called()


@pytest.mark.parametrize(("name", "mode"), [("run", 0o755), ("link.desktop", 0o600)])
def test_executable_path(fake_home, name, mode):
    with (
        patch.object(
            Path, "lstat", return_value=SimpleNamespace(st_mode=stat.S_IFREG | mode)
        ),
        patch.object(files, "detached") as start,
        pytest.raises(ValueError),
    ):
        files.open_path(name)
    start.assert_not_called()


def test_find_prunes_before_descent(fake_home):
    dirs = [".ssh", "snap", "Documents"]
    with (
        patch.object(os, "walk", return_value=[(fake_home, dirs, ["meeting.txt"])]),
        patch.object(
            Path, "lstat", return_value=SimpleNamespace(st_mode=stat.S_IFREG | 0o600)
        ),
    ):
        assert files.find_file("meeting") == str(fake_home / "meeting.txt")
    assert dirs == ["Documents"]


@pytest.mark.parametrize("name", ["../note", ".ssh", "x" * 301])
def test_find_rejects_unsafe_query(name):
    with patch.object(os, "walk") as walk, pytest.raises(ValueError):
        files.find_file(name)
    walk.assert_not_called()


def test_biggest_folders(fake_home, run):
    run.return_value.stdout = "3\t/home/test/a\n9\t/home/test/b\n12\t/home/test"
    with patch.object(Path, "is_dir", return_value=True):
        assert doctor.biggest_folders() == "9 B\t/home/test/b\n3 B\t/home/test/a"
    cmd = run.call_args.args[0]
    assert cmd[:4] == ["du", "-x", "-B1", "--max-depth=1"]
    assert "--exclude=.*" in cmd
    assert cmd[-2:] == ["--", str(fake_home)]
    assert run.call_args.kwargs["timeout"] == 120


@pytest.mark.parametrize("path", ["/etc", "~/.ssh"])
def test_biggest_folders_rejects_unsafe_target(fake_home, run, path):
    with pytest.raises(ValueError):
        doctor.biggest_folders(path)
    run.assert_not_called()


@pytest.mark.parametrize("device", ["/dev/sda; ls", "/dev/sda\n", "/dev/sda1", 123])
def test_disk_health_rejects_bad_device(run, device):
    with pytest.raises(ValueError):
        doctor.disk_health(device)
    run.assert_not_called()


def test_apt_cleanup(run):
    assert doctor.apt_cleanup()
    assert [(c.args[0], c.kwargs["timeout"]) for c in run.call_args_list] == [
        (["pkexec", "apt-get", "autoremove", "-y"], 300),
        (["pkexec", "apt-get", "clean"], 60),
    ]


def test_clear_cache(fake_home, run):
    with (
        patch.object(os, "open", return_value=42) as opened,
        patch.object(os, "close") as closed,
    ):
        assert doctor.clear_user_cache()
    opened.assert_called_once_with(
        fake_home / ".cache", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    )
    closed.assert_called_once_with(42)
    assert run.call_count == 2
    assert run.call_args_list[0].args == (["du", "-shx", "--", "."],)
    assert run.call_args_list[0].kwargs["timeout"] == 30
    run.assert_called_with(
        ["find", ".", "-xdev", "-mindepth", "1", "-delete"],
        cwd="/proc/self/fd/42",
        pass_fds=(42,),
        timeout=300,
        check=True,
    )


def test_cache_refuses_symlink(fake_home, run):
    with patch.object(os, "open", side_effect=OSError), pytest.raises(OSError):
        doctor.clear_user_cache()
    run.assert_not_called()


def test_package_cleanup_stops_after_failure(run):
    run.side_effect = subprocess.CalledProcessError(1, "mock")
    with pytest.raises(subprocess.CalledProcessError):
        doctor.apt_cleanup()
    assert run.call_count == 1


def test_cache_releases_directory_on_failure(fake_home, run):
    run.side_effect = subprocess.TimeoutExpired("mock", 30)
    with (
        patch.object(os, "open", return_value=42),
        patch.object(os, "close") as close,
        pytest.raises(subprocess.TimeoutExpired),
    ):
        doctor.clear_user_cache()
    close.assert_called_once_with(42)
    assert run.call_count == 1


def test_missing_screenshot_utility(run):
    run.side_effect = FileNotFoundError
    assert "unavailable" in system.take_screenshot()


def test_symlink_parent_refused(fake_home):
    with (
        patch.object(Path, "is_symlink", return_value=True),
        patch.object(files, "detached") as start,
        pytest.raises(ValueError),
    ):
        files.open_path("link/notes.txt")
    start.assert_not_called()


@pytest.mark.parametrize(
    ("fn", "args", "expected"),
    [
        (
            system.set_volume,
            (30,),
            ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "30%"],
        ),
        (
            system.mute_toggle,
            (),
            ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"],
        ),
    ],
)
def test_wpctl_when_pactl_is_missing(run, fn, args, expected):
    run.side_effect = [FileNotFoundError(), Mock()]
    assert fn(*args)
    assert run.call_count == 2
    run.assert_called_with(expected, check=True, timeout=10)


def test_failed_mute_does_not_toggle_twice(run):
    run.side_effect = subprocess.CalledProcessError(1, "pactl")
    with pytest.raises(subprocess.CalledProcessError):
        system.mute_toggle()
    assert run.call_count == 1
