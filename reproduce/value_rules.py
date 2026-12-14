"""Validate the written decimal before rounding it to IEEE binary64."""

from decimal import Decimal, InvalidOperation
from math import isfinite
import re

GRAMMAR = re.compile(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def decimal_value(text, upper=None, name="Prediction"):
    if len(text) > 64 or not GRAMMAR.fullmatch(text):
        raise ValueError(name + ": use an ASCII decimal number of at most 64 characters")
    try:
        number = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(name + ": invalid decimal exponent") from exc
    if upper is not None and not 0 <= number <= upper:
        raise ValueError(f"{name} outside [0,{upper}]")
    value = float(text)
    if not isfinite(value) or abs(value) >= 1e100 or (value == 0.0 and not number.is_zero()):
        raise ValueError(name + ": unsafe magnitude")
    return value
