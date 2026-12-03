"""Tiny assertion helpers for tutorial checks (they raise AssertionError with a readable message)."""

from __future__ import annotations


def true(cond, msg: str = "check failed") -> None:
    if not bool(cond):
        raise AssertionError(msg)


def between(x, lo, hi) -> None:
    if x is None or not (lo <= float(x) <= hi):
        raise AssertionError(f"{x} not in [{lo}, {hi}]")


def close(x, target, tol) -> None:
    if x is None or abs(float(x) - float(target)) > tol:
        raise AssertionError(f"{x} not within {tol} of {target}")


def has(container, *keys) -> None:
    missing = [k for k in keys if k not in container]
    if missing:
        raise AssertionError(f"missing {missing} in {list(container)[:20]}")


def less(x, hi) -> None:
    if x is None or not float(x) < hi:
        raise AssertionError(f"{x} is not < {hi}")


def greater(x, lo) -> None:
    if x is None or not float(x) > lo:
        raise AssertionError(f"{x} is not > {lo}")
