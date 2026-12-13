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
        dev_cli, "decide", return_value={"tool": "test_tool", "args": {}}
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
            dev_cli, "decide", return_value={"tool": "test_tool", "args": {"extra": 1}}
        ),
        pytest.raises(ValueError),
    ):
        dev_cli.handle_line("run test")
    fn.assert_not_called()
