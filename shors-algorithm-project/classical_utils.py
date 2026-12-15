"""Classical helpers for Shor's algorithm: validation, number theory,
continued fractions and factor extraction.

Everything here is pure Python (no third-party packages) so it can be unit
tested in isolation (report phase 2 / task 2.1-2.3).
"""
from __future__ import annotations

import math
import random
from fractions import Fraction
from typing import Iterable, Optional, Tuple

MIN_N = 4  # smallest composite


class InputValidationError(ValueError):
    """Raised for inputs that are not valid for the factorization workflow."""


# --------------------------------------------------------------------------
# Input validation (report 9.1)
# --------------------------------------------------------------------------
def parse_and_validate(raw, max_n: Optional[int] = None) -> int:
    """Convert *raw* (str / int) to an int N > 1 or raise InputValidationError."""
    if isinstance(raw, bool):
        raise InputValidationError("Input must be an integer, not a boolean.")
    if isinstance(raw, float):
        if not raw.is_integer():
            raise InputValidationError(f"'{raw}' is not an integer.")
        raw = int(raw)
    if isinstance(raw, str):
        text = raw.strip()
        if text == "":
            raise InputValidationError("Input is empty. Enter an integer N > 1.")
        try:
            raw = int(text, 10)
        except ValueError:
            raise InputValidationError(f"'{text}' is not an integer.") from None
    if not isinstance(raw, int):
        raise InputValidationError(f"Unsupported input type: {type(raw).__name__}.")
    if raw < 2:
        raise InputValidationError(
            f"N must be greater than 1 (got {raw}); 0, 1 and negatives have no "
            "meaningful factorization here."
        )
    if max_n is not None and raw > max_n:
        raise InputValidationError(
            f"N = {raw} exceeds the supported simulator limit of {max_n}."
        )
    return raw


# --------------------------------------------------------------------------
# Number theory
# --------------------------------------------------------------------------
def gcd(a: int, b: int) -> int:
    """Euclid's algorithm (kept explicit for teaching; equals math.gcd)."""
    a, b = abs(a), abs(b)
    while b:
        a, b = b, a % b
    return a


def mod_pow(base: int, exp: int, mod: int) -> int:
    """Square-and-multiply modular exponentiation."""
    if mod == 1:
        return 0
    result, base = 1, base % mod
    while exp > 0:
        if exp & 1:
            result = (result * base) % mod
        base = (base * base) % mod
        exp >>= 1
    return result


def is_prime(n: int) -> bool:
    """Deterministic Miller-Rabin, correct for all n < 3.3e24."""
    if n < 2:
        return False
    small = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small:
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in small:
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def integer_root(n: int, k: int) -> int:
    """floor(n ** (1/k)) using integer arithmetic only."""
    if n < 2:
        return n
    lo, hi = 1, 1 << (n.bit_length() // k + 1)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if mid ** k <= n:
            lo = mid
        else:
            hi = mid - 1
    return lo


def perfect_power(n: int) -> Optional[Tuple[int, int]]:
    """Return (base, exponent) with base**exponent == n and exponent >= 2, else None."""
    for k in range(2, n.bit_length() + 1):
        r = integer_root(n, k)
        if r < 2:
            break
        if r ** k == n:
            return r, k
    return None


def multiplicative_order(a: int, n: int, limit: Optional[int] = None) -> Optional[int]:
    """Smallest r >= 1 with a**r = 1 (mod n); None if gcd(a, n) != 1 or limit hit.

    Classical brute force - used only as a *reference* to verify the quantum result.
    """
    if gcd(a, n) != 1:
        return None
    limit = n if limit is None else limit
    x = a % n
    for r in range(1, limit + 1):
        if x == 1:
            return r
        x = (x * a) % n
    return None


def trial_factor(n: int) -> list[int]:
    """Complete prime factorization by trial division (reference / small cofactors)."""
    out, p = [], 2
    while p * p <= n:
        while n % p == 0:
            out.append(p)
            n //= p
        p += 1 if p == 2 else 2
    if n > 1:
        out.append(n)
    return out


def easy_case(n: int) -> Optional[Tuple[str, int, int]]:
    """Detect cases that do not need a quantum computer (report step 2).

    Returns (reason, p, q) with p*q == n and 1 < p, q < n, or None.
    reason in {"even", "perfect power"}.  Primes are handled by is_prime().
    """
    if n % 2 == 0 and n > 2:
        return "even", 2, n // 2
    pp = perfect_power(n)
    if pp:
        base, exp = pp
        return "perfect power", base, n // base
    return None


def choose_base(n: int, rng: random.Random, exclude: Iterable[int] = (),
                coprime_only: bool = False) -> int:
    """Random a with 1 < a < n, avoiding values in *exclude* when possible.
    With coprime_only=True only bases with gcd(a, n) = 1 are drawn, so the
    quantum step always runs (teaching mode)."""
    exclude = set(exclude)
    ok = (lambda a: gcd(a, n) == 1) if coprime_only else (lambda a: True)
    pool = [a for a in range(2, n) if a not in exclude and ok(a)]
    if not pool:
        pool = [a for a in range(2, n) if ok(a)] or list(range(2, n))
    return rng.choice(pool)


# --------------------------------------------------------------------------
# Continued fractions / period recovery (report 9.4, task 4.1)
# --------------------------------------------------------------------------
def candidate_period(measured: int, n_control: int, n: int) -> Optional[int]:
    """Best denominator r < n of the fraction measured / 2**n_control.

    Uses Fraction.limit_denominator which is built on the continued-fraction
    expansion, so the result is a convergent / semi-convergent of y/2^t.
    Returns None for measured == 0 (no information).
    """
    if measured == 0:
        return None
    frac = Fraction(measured, 2 ** n_control).limit_denominator(n - 1)
    r = frac.denominator
    return r if r > 0 else None


def convergents(numer: int, denom: int) -> list[Fraction]:
    """All continued-fraction convergents of numer/denom (for the UI/teaching)."""
    out, h0, h1, k0, k1 = [], 0, 1, 1, 0
    a, b = numer, denom
    while b:
        q = a // b
        a, b = b, a - q * b
        h0, h1 = h1, q * h1 + h0
        k0, k1 = k1, q * k1 + k0
        out.append(Fraction(h1, k1))
    return out


def verify_period(a: int, r: int, n: int) -> bool:
    """True iff r >= 1 and a**r = 1 (mod n)."""
    return r is not None and r >= 1 and mod_pow(a, r, n) == 1


def refine_period(a: int, r: int, n: int, max_multiple: int = 6) -> Optional[int]:
    """Given a candidate r that may be a *divisor* of the true order, try small
    multiples k*r until a**(k*r) = 1.  The first hit is verified, never assumed."""
    if r is None:
        return None
    for k in range(1, max_multiple + 1):
        if verify_period(a, k * r, n):
            return k * r
    return None


def extract_factors(a: int, r: int, n: int) -> Tuple[Optional[Tuple[int, int]], str]:
    """Steps 7-9 of the workflow.

    Returns ((p, q), "ok") on success or (None, reason) otherwise.
    """
    if r is None or r < 1:
        return None, "no valid period"
    if r % 2 == 1:
        return None, "period r is odd"
    x = mod_pow(a, r // 2, n)
    if x == 1:
        return None, "a^(r/2) = 1 (mod N)"
    if x == n - 1:
        return None, "a^(r/2) = -1 (mod N)"
    p, q = gcd(x - 1, n), gcd(x + 1, n)
    for f in (p, q):
        if 1 < f < n and n % f == 0:
            g = n // f
            return (min(f, g), max(f, g)), "ok"
    return None, "gcd gave only trivial factors"


def validate_factors(n: int, factors: Iterable[int]) -> bool:
    """Every factor divides n, is non-trivial, and the product equals n."""
    fs = list(factors)
    if len(fs) < 2:
        return False
    prod = 1
    for f in fs:
        if f < 2 or n % f:
            return False
        prod *= f
    return prod == n
