"""Algorithm controller (report 9.2): orchestrates validation, classical
pre-processing, quantum order finding, post-processing, retries and
verification.  The UI, CLI, tests and evaluation all call `ShorSolver`.
"""
from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from math import gcd as _gcd
from typing import Dict, List, Optional

import classical_utils as cu
from quantum_circuit import (ShorCircuit, build_order_finding_circuit, run_circuit)

MAX_N = 255            # n_work <= 8  ->  <= 24 qubits (see quantum_circuit.MAX_TOTAL_QUBITS)
DEFAULT_SHOTS = 1024
MAX_ATTEMPTS = 12


@dataclass
class Attempt:
    index: int
    N: int
    a: int
    gcd_a_N: int
    status: str = "pending"          # success | retry | lucky-gcd | failed
    reason: str = ""
    counts: Dict[int, int] = field(default_factory=dict)
    candidate_periods: Dict[int, int] = field(default_factory=dict)  # r -> shots supporting it
    period: Optional[int] = None     # validated order
    true_order: Optional[int] = None  # classical reference (for evaluation only)
    x: Optional[int] = None          # a^(r/2) mod N
    factors: Optional[tuple] = None
    qubits: int = 0
    resources: Dict[str, int] = field(default_factory=dict)
    quantum_seconds: float = 0.0
    classical_seconds: float = 0.0
    circuit: Optional[ShorCircuit] = None


@dataclass
class ShorResult:
    N: int
    success: bool
    factors: List[int] = field(default_factory=list)       # complete prime factorization
    split: Optional[tuple] = None                           # the (p, q) found at top level
    method: str = ""        # "invalid" | "prime" | "classical-easy-case" | "quantum" | "lucky-gcd"
    message: str = ""
    attempts: List[Attempt] = field(default_factory=list)
    total_seconds: float = 0.0
    backend: str = ""
    notes: List[str] = field(default_factory=list)

    @property
    def n_attempts(self) -> int:
        return len(self.attempts)

    @property
    def verified(self) -> bool:
        if not self.success or not self.factors:
            return False
        prod = 1
        for f in self.factors:
            prod *= f
        return prod == self.N and all(cu.is_prime(f) for f in self.factors) and len(self.factors) >= 2


class ShorSolver:
    def __init__(self, shots: int = DEFAULT_SHOTS, max_attempts: int = MAX_ATTEMPTS,
                 backend: str = "builtin", seed: Optional[int] = None,
                 use_easy_cases: bool = True, allow_lucky_gcd: bool = True):
        self.shots = shots
        self.max_attempts = max_attempts
        self.backend = backend
        self.seed = seed
        self.rng = random.Random(seed)
        self.use_easy_cases = use_easy_cases
        self.allow_lucky_gcd = allow_lucky_gcd
        self._qseed = seed

    # ------------------------------------------------------------------
    def factor(self, raw_N, base: Optional[int] = None) -> ShorResult:
        """Factor N completely.  *base* optionally forces the first base `a`."""
        t0 = time.perf_counter()
        try:
            N = cu.parse_and_validate(raw_N, max_n=MAX_N)
        except cu.InputValidationError as e:
            return ShorResult(N=0, success=False, method="invalid", message=str(e))
        res = ShorResult(N=N, success=False, backend=self.backend)
        parts = self._split_recursive(N, res, base)
        if parts is None:
            res.message = (f"No non-trivial factors found after {res.n_attempts} attempt(s). "
                           "Increase shots/attempts or choose another base.")
        else:
            res.factors = sorted(parts)
            if len(parts) == 1:
                res.success = False          # prime: run completed, nothing to factor
                res.method = "prime"
                res.message = f"{N} is prime: it has no non-trivial factors."
            else:
                res.success = True
                res.message = f"{N} = " + " x ".join(map(str, res.factors))
                if res.split is None:
                    res.split = (res.factors[0], N // res.factors[0])
        res.total_seconds = time.perf_counter() - t0
        return res

    # ------------------------------------------------------------------
    def _split_recursive(self, n: int, res: ShorResult, base: Optional[int]) -> Optional[List[int]]:
        """Return the full list of prime factors of n (or None on failure)."""
        if cu.is_prime(n):
            if n == res.N:
                res.method = "prime"
            return [n]
        pair = self._split_once(n, res, base if n == res.N else None)
        if pair is None:
            return None
        if n == res.N:
            res.split = tuple(sorted(pair))
        out: List[int] = []
        for part in pair:
            sub = self._split_recursive(part, res, None)
            if sub is None:
                return None
            out += sub
        return out

    def _split_once(self, n: int, res: ShorResult, forced_base: Optional[int]) -> Optional[tuple]:
        """Find one non-trivial split n = p*q (quantum when needed)."""
        top = n == res.N
        if self.use_easy_cases:
            easy = cu.easy_case(n)
            if easy:
                reason, p, q = easy
                if top:
                    res.method = "classical-easy-case"
                    res.notes.append(f"Easy case ({reason}): {n} = {p} x {q} - no quantum step needed.")
                else:
                    res.notes.append(f"Cofactor {n}: easy case ({reason}) -> {p} x {q}.")
                return p, q
        tried: List[int] = []
        for _ in range(self.max_attempts):
            coprime = not self.allow_lucky_gcd      # "force quantum" teaching mode
            a = forced_base if (forced_base and not tried) else cu.choose_base(n, self.rng, tried, coprime)
            if not (1 < a < n):
                a = cu.choose_base(n, self.rng, tried, coprime)
            tried.append(a)
            att = Attempt(index=len(res.attempts) + 1, N=n, a=a, gcd_a_N=_gcd(a, n))
            res.attempts.append(att)
            # step 4: lucky gcd
            if att.gcd_a_N > 1 and self.allow_lucky_gcd:
                att.status, att.factors = "lucky-gcd", (att.gcd_a_N, n // att.gcd_a_N)
                att.reason = f"gcd({a}, {n}) = {att.gcd_a_N} > 1: factor found classically"
                if top and not res.method:
                    res.method = "lucky-gcd"
                return att.factors
            if att.gcd_a_N > 1:
                att.status, att.reason = "retry", "gcd(a, N) > 1 and shortcut disabled"
                continue
            # step 5: quantum order finding
            tc = time.perf_counter()
            circ = build_order_finding_circuit(n, a)
            att.circuit, att.qubits, att.resources = circ, circ.n_qubits, circ.resources()
            qseed = None if self._qseed is None else self._qseed + len(res.attempts)
            run = run_circuit(circ, self.shots, qseed, self.backend)
            att.counts, att.quantum_seconds = run.counts, run.seconds
            res.backend = run.backend
            att.true_order = cu.multiplicative_order(a, n)     # reference only
            # step 6: continued fractions + verification
            self._postprocess(att, n, a, circ.n_control)
            att.classical_seconds = (time.perf_counter() - tc) - att.quantum_seconds
            # steps 7-9: factor extraction
            pair, why = cu.extract_factors(a, att.period, n) if att.period else (None, att.reason)
            if pair and cu.validate_factors(n, pair):
                att.status, att.factors, att.reason = "success", pair, "valid non-trivial factors"
                att.x = cu.mod_pow(a, att.period // 2, n)
                if top and (not res.method or res.method == "prime"):
                    res.method = "quantum"
                return pair
            att.status, att.reason = "retry", why
            if att.period and att.period % 2 == 0:
                att.x = cu.mod_pow(a, att.period // 2, n)
        return None

    @staticmethod
    def _postprocess(att: Attempt, n: int, a: int, t: int) -> None:
        """Measurement outcomes -> verified period (never trusted unverified)."""
        support: Dict[int, int] = {}
        for y, c in sorted(att.counts.items(), key=lambda kv: -kv[1]):
            r0 = cu.candidate_period(y, t, n)
            r = cu.refine_period(a, r0, n) if r0 else None   # r0 may be a divisor of the true order
            if r:
                support[r] = support.get(r, 0) + c
        att.candidate_periods = dict(sorted(support.items(), key=lambda kv: -kv[1]))
        if not support:
            att.period, att.reason = None, "no measurement gave a verifiable period"
            return
        # combine: if several verified candidates exist, their lcm is also a multiple
        # of the order; choose the smallest verified r (true order divides all of them).
        cands = sorted(support)
        best = min(cands)
        for r in cands:
            if cu.verify_period(a, r, n) and r < best:
                best = r
        att.period = best
