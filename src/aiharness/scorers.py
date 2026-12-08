"""Scorers map (output, expected) -> score in [0, 1]. Register new ones with @scorer."""

import json
import re
from collections.abc import Callable

Scorer = Callable[[str, str | None], float]
_REGISTRY: dict[str, Scorer] = {}


def scorer(name: str) -> Callable[[Scorer], Scorer]:
    def deco(fn: Scorer) -> Scorer:
        _REGISTRY[name] = fn
        return fn

    return deco


def get_scorer(name: str) -> Scorer:
    try:
        return _REGISTRY[name]
    except KeyError:
        raise ValueError(f"unknown scorer {name!r}; available: {sorted(_REGISTRY)}") from None


def available() -> list[str]:
    return sorted(_REGISTRY)


@scorer("exact_match")
def exact_match(output: str, expected: str | None) -> float:
    return float(output.strip().casefold() == (expected or "").strip().casefold())


@scorer("contains")
def contains(output: str, expected: str | None) -> float:
    return float((expected or "").casefold() in output.casefold())


@scorer("regex")
def regex(output: str, expected: str | None) -> float:
    return float(re.search(expected or "", output, re.IGNORECASE) is not None)


@scorer("numeric")
def numeric(output: str, expected: str | None) -> float:
    nums = re.findall(r"-?\d+(?:\.\d+)?", output)
    if not nums or expected is None:
        return 0.0
    return float(abs(float(nums[-1]) - float(expected)) < 1e-9)


@scorer("json_valid")
def json_valid(output: str, expected: str | None) -> float:
    """Valid JSON object; if `expected` is a comma-separated key list, all keys must exist."""
    try:
        obj = json.loads(output.strip())
    except json.JSONDecodeError:
        return 0.0
    if not isinstance(obj, dict):
        return 0.0
    keys = [k.strip() for k in (expected or "").split(",") if k.strip()]
    return float(all(k in obj for k in keys))
