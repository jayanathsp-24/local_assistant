"""Register allowlisted tools and validate their incoming arguments."""

import inspect
import math
from collections.abc import Callable
from typing import TypedDict, TypeVar


class Tool(TypedDict):
    """Metadata used to describe and dispatch a registered tool."""

    fn: Callable[..., str]
    description: str
    params: list[str]
    risk: str


TOOLS: dict[str, Tool] = {}
F = TypeVar("F", bound=Callable[..., str])


def tool(
    name: str, description: str, params: list[str], risk: str = "safe"
) -> Callable[[F], F]:
    """Register a function with its argument names and confirmation policy."""

    def register(fn: F) -> F:
        if name in TOOLS:
            raise ValueError(f"Tool already registered: {name}")
        if risk not in ("safe", "confirm"):
            raise ValueError("Unknown risk level")
        if list(inspect.signature(fn).parameters) != params:
            raise ValueError("Declared parameters must match the function signature")
        TOOLS[name] = {
            "fn": fn,
            "description": description,
            "params": params.copy(),
            "risk": risk,
        }
        return fn

    return register


def validate_args(tool: Tool, args: object) -> dict[str, str | int | float]:
    """Return validated keyword arguments or raise ValueError before dispatch."""
    if not isinstance(args, dict):
        raise ValueError("Arguments must be an object")  # noqa: TRY004 - uniform validation error
    for name, value in args.items():
        if name not in tool["params"]:
            raise ValueError("Unknown argument name")
        if type(value) not in (str, int, float):
            raise ValueError("Argument must be a string or number")
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("Number must be finite")
        if len(str(value)) > 300:
            raise ValueError("Argument exceeds 300 characters")
    return args.copy()


def validate_call(tool: Tool, args: object) -> dict[str, str | int | float]:
    """Check scalar limits, required parameters and exact argument types."""
    validated = validate_args(tool, args)
    signature = inspect.signature(tool["fn"])
    try:
        signature.bind(**validated)
    except TypeError as exc:
        raise ValueError("Missing tool argument") from exc
    for key, value in validated.items():
        if type(value) is not signature.parameters[key].annotation:
            raise ValueError("Incorrect tool argument type")
    return validated
