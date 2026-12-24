"""Pure functions for GTIN-8, GTIN-12, GTIN-13, and GTIN-14."""
from dataclasses import dataclass

CODE_LENGTHS = frozenset((8, 12, 13, 14))
PAYLOAD_LENGTHS = frozenset(n - 1 for n in CODE_LENGTHS)


def ascii_digits(value: str) -> bool:
    """Return true only for nonempty, literal ASCII decimal digits."""
    return bool(value) and all("0" <= char <= "9" for char in value)


def check_digit(payload: str) -> str:
    """Calculate the GS1 modulo-10 check digit from a GTIN body.

    Multiplication begins with weight 3 at the rightmost body digit.
    The input must have 7, 11, 12, or 13 ASCII digits.
    """
    if not ascii_digits(payload) or len(payload) not in PAYLOAD_LENGTHS:
        raise ValueError("body must contain 7, 11, 12 or 13 ASCII digits")
    total = sum(int(char) * (3 if i % 2 == 0 else 1)
                for i, char in enumerate(reversed(payload)))
    return str((-total) % 10)


@dataclass(frozen=True)
class Result:
    status: str
    issue: str
    gtin14: str
    expected_digit: str


def inspect_code(value: str) -> Result:
    """Check structure only; no validation of GS1 assignment or ownership."""
    if not ascii_digits(value):
        return Result("invalid", "non_ascii_digits", "", "")
    if len(value) not in CODE_LENGTHS:
        return Result("invalid", "unsupported_length", "", "")
    expected = check_digit(value[:-1])
    if value[-1] != expected:
        return Result("invalid", "check_digit_mismatch", "", expected)
    return Result("valid", "", value.zfill(14), expected)
