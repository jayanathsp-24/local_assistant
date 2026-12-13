"""Check M1 dispatch without starting the interactive loop."""

from unittest.mock import Mock, patch

import pytest

import dev_cli


@pytest.mark.parametrize("risk", ["safe", "confirm"])
def test_dispatch(monkeypatch, capsys, risk):
    fn = Mock(return_value="done")
    entry = {"fn": fn, "params": [], "risk": risk, "description": "Test"}
    monkeypatch.setitem(dev_cli.TOOLS, "test_tool", entry)
    with patch.object(
        dev_cli, "decide_steps", return_value=[{"tool": "test_tool", "args": {}}]
    ):
        dev_cli.handle_line("run test")
    output = capsys.readouterr().out.splitlines()
    assert "test_tool" in output[0]
    if risk == "confirm":
        assert output[1] == "needs confirmation (not implemented yet)"
        fn.assert_not_called()
    else:
        assert output[1] == "done"
        fn.assert_called_once_with()


def test_invalid_args_prevent_execution(monkeypatch):
    fn = Mock()
    monkeypatch.setitem(
        dev_cli.TOOLS, "test_tool", {"fn": fn, "params": [], "risk": "safe"}
    )
    with (
        patch.object(
            dev_cli,
            "decide_steps",
            return_value=[{"tool": "test_tool", "args": {"extra": 1}}],
        ),
        pytest.raises(ValueError),
    ):
        dev_cli.handle_line("run test")
    fn.assert_not_called()


def test_pause_and_set_volume():
    with patch("subprocess.run") as run:
        dev_cli.handle_line("Pause the music and set volume to 30.")
    assert [call.args[0] for call in run.call_args_list] == [
        ["playerctl", "pause"],
        ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "30%"],
    ]


def test_volume_still_runs_if_player_unavailable(capsys):
    with patch("subprocess.run", side_effect=[FileNotFoundError(), Mock()]):
        dev_cli.handle_line("pause music and set the volume to 30 percent")
    output = capsys.readouterr().out
    assert "play_pause: required program unavailable" in output
    assert "Volume set to 30 percent" in output


def test_open_calculator_uses_local_app():
    with (
        patch("tools.apps.shutil.which", return_value="/usr/bin/gnome-calculator"),
        patch("tools.apps.detached") as launch,
        patch("tools.browser.detached") as browser,
    ):
        dev_cli.handle_line("Open calculator")
    launch.assert_called_once_with(["gnome-calculator"])
    browser.assert_not_called()
