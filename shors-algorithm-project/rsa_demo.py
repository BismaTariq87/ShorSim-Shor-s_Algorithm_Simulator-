"""Toy-RSA demonstration for the Security Analysis tab (report sections 4.2, 13).

ONLY tiny textbook keys (N <= 255) are used, purely to show *why* an efficient
factoring algorithm breaks RSA.  This is not an attack tool: the simulator
cannot handle anything beyond toy sizes, and real RSA keys are out of scope.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional

import classical_utils as cu
from shor_core import ShorSolver


@dataclass
class ToyKey:
    p: int
    q: int
    n: int
    e: int
    d: int


def make_toy_key(p: int, q: int, e: Optional[int] = None) -> ToyKey:
    if not (cu.is_prime(p) and cu.is_prime(q)) or p == q:
        raise ValueError("p and q must be distinct primes")
    n, phi = p * q, (p - 1) * (q - 1)
    if e is None:
        e = next(c for c in (3, 5, 7, 11, 13, 17, 19, 23) if math.gcd(c, phi) == 1)
    if math.gcd(e, phi) != 1:
        raise ValueError("e must be coprime to phi(n)")
    return ToyKey(p, q, n, e, pow(e, -1, phi))


def encrypt(m: int, n: int, e: int) -> int:
    if not 0 <= m < n:
        raise ValueError(f"message must satisfy 0 <= m < n = {n}")
    return pow(m, e, n)


def decrypt(c: int, n: int, d: int) -> int:
    return pow(c, d, n)


def break_toy_rsa(n: int, e: int, ciphertext: int, seed: Optional[int] = 1, shots: int = 512) -> dict:
    """Recover the private key from the PUBLIC key (n, e) using the Shor simulator."""
    res = ShorSolver(shots=shots, seed=seed, use_easy_cases=False, allow_lucky_gcd=False).factor(n)
    if not res.success or len(res.factors) != 2:
        return {"recovered": False, "result": res}
    p, q = res.factors
    d = pow(e, -1, (p - 1) * (q - 1))
    return {"recovered": True, "p": p, "q": q, "d": d,
            "plaintext": decrypt(ciphertext, n, d), "result": res}


def scaling_table(bits: List[int] = (512, 1024, 2048, 3072, 4096)) -> List[dict]:
    """Asymptotic work estimates, constants and lower-order terms ignored.

    classical: general number field sieve  exp(1.923 (ln n)^(1/3) (ln ln n)^(2/3))
    quantum  : Shor, ~ (log2 n)^3 elementary gate operations
    These are *scaling illustrations*, not predictions of real running time.
    """
    rows = []
    for b in bits:
        ln_n = b * math.log(2)
        gnfs = 1.923 * ln_n ** (1 / 3) * math.log(ln_n) ** (2 / 3)      # natural-log exponent
        rows.append({
            "RSA modulus (bits)": b,
            "classical GNFS ~ 2^": round(gnfs / math.log(2), 1),
            "Shor gates ~ 2^": round(3 * math.log2(b), 1),
        })
    return rows


PQC_STANDARDS = [
    {"Standard": "FIPS 203 (ML-KEM)", "Purpose": "Key encapsulation / key establishment", "Replaces (quantum-vulnerable)": "RSA / (EC)DH key exchange"},
    {"Standard": "FIPS 204 (ML-DSA)", "Purpose": "Digital signatures", "Replaces (quantum-vulnerable)": "RSA / ECDSA signatures"},
    {"Standard": "FIPS 205 (SLH-DSA)", "Purpose": "Stateless hash-based signatures", "Replaces (quantum-vulnerable)": "RSA / ECDSA signatures (conservative alternative)"},
]
