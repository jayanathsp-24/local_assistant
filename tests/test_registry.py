"""Exercise registration and validation without running system tools."""

import pytest

from tools import registry


@pytest.fixture
def echo(monkeypatch):
    monkeypatch.setattr(registry, "TOOLS", {})

    @registry.tool("echo", "Echo a value", ["value"])
    def echo_value(value):
        return str(value)

    return echo_value


def test_decorator_preserves_function_and_metadata(echo):
    assert registry.TOOLS["echo"] == {
        "fn": echo,
        "description": "Echo a value",
        "params": ["value"],
        "risk": "safe",
    }
    assert echo("hello") == "hello"


def test_confirm_registration(echo):
    registry.tool("confirmed_echo", "Ask first", ["value"], risk="confirm")(echo)
    assert registry.TOOLS["confirmed_echo"]["risk"] == "confirm"


@pytest.mark.parametrize("value", ["a" * 300, 42, 0.5])
def test_valid_args(echo, value):
    assert registry.validate_args(registry.TOOLS["echo"], {"value": value}) == {
        "value": value
    }


@pytest.mark.parametrize(
    "args",
    [
        {"unexpected": "ignored?"},
        {"value": ["nested"]},
        {"value": True},
        {"value": "a" * 301},
        {"value": 10**300},
        {"value": float("nan")},
        [],
    ],
)
def test_reject_invalid_args(echo, args):
    with pytest.raises(ValueError):
        registry.validate_args(registry.TOOLS["echo"], args)


@pytest.mark.parametrize(
    ("name", "params", "risk"),
    [
        ("echo", ["value"], "safe"),
        ("new", ["other"], "safe"),
        ("new", ["value"], "unsafe"),
    ],
)
def test_reject_invalid_registration(echo, name, params, risk):
    with pytest.raises(ValueError):
        registry.tool(name, "Echo", params, risk)(echo)
    assert list(registry.TOOLS) == ["echo"]
