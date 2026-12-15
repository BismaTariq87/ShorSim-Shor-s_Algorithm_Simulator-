"""Quantum order-finding circuit: construction, built-in simulation, Qiskit export.

Design
------
* The circuit is described once, backend-independently, as a list of `Op`s
  (class `ShorCircuit`).  The same description feeds
    - the built-in NumPy state-vector simulator (always available), and
    - a Qiskit / Qiskit-Aer export (optional dependency).
* Registers: control register of t = 2n qubits, work register of n = ceil(log2 N)
  qubits, initialised to |1>.  Qubit k of the control register drives
  controlled-U^(2^k), with U|y> = |a*y mod N> for y < N (identity for y >= N).
* IMPORTANT (honest scope): each controlled-U^(2^k) is built as an exact
  permutation unitary on the work register (an "oracle-level" modular
  multiplication, the same approach used in the IBM/Qiskit textbook Shor
  tutorials).  It is *not* decomposed into elementary Toffoli/adder gates, so
  gate counts for those blocks are reported as blocks, not as elementary gates.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

import numpy as np

from classical_utils import gcd, mod_pow

MAX_TOTAL_QUBITS = 24  # state-vector memory guard (2**24 amplitudes ~ 268 MB)


# --------------------------------------------------------------------------
# Circuit description
# --------------------------------------------------------------------------
@dataclass
class Op:
    name: str                 # "x" | "h" | "cp" | "swap" | "cu" | "measure"
    qubits: tuple             # global qubit indices (control qubits 0..t-1, work t..t+n-1)
    param: float = 0.0        # angle for cp
    mult: int = 0             # multiplier a^(2^k) mod N for "cu"
    tag: str = ""             # "init" | "superposition" | "modexp" | "iqft" | "measure"


@dataclass
class ShorCircuit:
    N: int
    a: int
    n_work: int
    n_control: int
    ops: List[Op] = field(default_factory=list)

    # ---- resources -------------------------------------------------------
    @property
    def n_qubits(self) -> int:
        return self.n_work + self.n_control

    def gate_counts(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for op in self.ops:
            counts[op.name] = counts.get(op.name, 0) + 1
        return counts

    def depth(self) -> int:
        """Logical depth of the op list (each op occupies all its qubits)."""
        level = [0] * self.n_qubits
        for op in self.ops:
            qs = op.qubits  # for "cu": control qubit + all work qubits
            d = max(level[q] for q in qs) + 1
            for q in qs:
                level[q] = d
        return max(level) if level else 0

    def resources(self) -> Dict[str, int]:
        c = self.gate_counts()
        return {
            "qubits": self.n_qubits,
            "control_qubits": self.n_control,
            "work_qubits": self.n_work,
            "total_ops": len(self.ops),
            "depth": self.depth(),
            "controlled_modmult_blocks": c.get("cu", 0),
            "hadamard": c.get("h", 0),
            "controlled_phase": c.get("cp", 0),
            "swap": c.get("swap", 0),
        }


def build_order_finding_circuit(N: int, a: int, n_control: Optional[int] = None) -> ShorCircuit:
    """Construct the phase-estimation circuit for the order of a mod N."""
    if gcd(a, N) != 1:
        raise ValueError("a must be coprime to N for order finding")
    n = max(1, math.ceil(math.log2(N)))
    t = 2 * n if n_control is None else n_control
    if n + t > MAX_TOTAL_QUBITS:
        raise ValueError(
            f"Circuit needs {n + t} qubits, above the simulator limit of {MAX_TOTAL_QUBITS}."
        )
    qc = ShorCircuit(N=N, a=a, n_work=n, n_control=t)
    work = list(range(t, t + n))
    # work register <- |1>
    qc.ops.append(Op("x", (work[0],), tag="init"))
    # uniform superposition on control register
    for k in range(t):
        qc.ops.append(Op("h", (k,), tag="superposition"))
    # controlled modular multiplications: U^(2^k) |y> = |a^(2^k) y mod N>
    for k in range(t):
        qc.ops.append(Op("cu", (k, *work), mult=mod_pow(a, 2 ** k, N), tag="modexp"))
    # inverse QFT on the control register (textbook form, with swaps)
    for q in range(t // 2):
        qc.ops.append(Op("swap", (q, t - q - 1), tag="iqft"))
    for j in range(t):
        for m in range(j):
            qc.ops.append(Op("cp", (m, j), param=-math.pi / 2 ** (j - m), tag="iqft"))
        qc.ops.append(Op("h", (j,), tag="iqft"))
    # measure control register
    for k in range(t):
        qc.ops.append(Op("measure", (k,), tag="measure"))
    return qc


# --------------------------------------------------------------------------
# Built-in state-vector simulator
# --------------------------------------------------------------------------
def _perm_for_multiplier(mult: int, N: int, n_work: int) -> np.ndarray:
    """inv[y'] = y such that y' = mult*y mod N (identity beyond N-1)."""
    dim = 2 ** n_work
    perm = np.arange(dim)
    for y in range(N):
        perm[y] = (mult * y) % N
    inv = np.empty(dim, dtype=np.int64)
    inv[perm] = np.arange(dim)
    return inv


class StatevectorSimulator:
    """Exact simulator specialised to the Shor layout.

    State is a matrix M[y, c]: y = work-register value, c = control-register
    value (qubit 0 = least-significant bit of c).  This keeps controlled
    permutations and control-register gates cheap.
    """

    def __init__(self, circuit: ShorCircuit, fast_iqft: bool = True):
        self.qc = circuit
        self.fast_iqft = fast_iqft
        self.t = circuit.n_control
        self.n = circuit.n_work
        self.M = np.zeros((2 ** self.n, 2 ** self.t), dtype=np.complex128)
        self.M[0, 0] = 1.0

    # ---- primitive gates -----------------------------------------------
    def _x_work0(self):
        self.M = self.M[np.arange(2 ** self.n) ^ 1, :]

    def _h(self, k: int):
        V = self.M.reshape(2 ** self.n, 2 ** (self.t - k - 1), 2, 2 ** k)
        a = V[:, :, 0, :].copy()
        b = V[:, :, 1, :].copy()
        V[:, :, 0, :] = (a + b) / math.sqrt(2)
        V[:, :, 1, :] = (a - b) / math.sqrt(2)

    def _cp(self, c: int, tq: int, theta: float):
        cols = np.arange(2 ** self.t)
        mask = ((cols >> c) & 1) & ((cols >> tq) & 1)
        self.M[:, mask.astype(bool)] *= np.exp(1j * theta)

    def _swap(self, a: int, b: int):
        cols = np.arange(2 ** self.t)
        ba, bb = (cols >> a) & 1, (cols >> b) & 1
        perm = cols ^ ((ba ^ bb) * ((1 << a) | (1 << b)))
        self.M = self.M[:, perm]

    def _cu(self, k: int, mult: int):
        inv = _perm_for_multiplier(mult, self.qc.N, self.n)
        V = self.M.reshape(2 ** self.n, 2 ** (self.t - k - 1), 2, 2 ** k)
        V[:, :, 1, :] = V[inv, :, 1, :]

    def _iqft_fft(self):
        # |x> -> 2^{-t/2} sum_y exp(-2 pi i x y / 2^t) |y>  (exactly the gate sequence)
        self.M = np.fft.fft(self.M, axis=1, norm="ortho")

    # ---- run -----------------------------------------------------------
    def run_unitary_part(self) -> np.ndarray:
        """Execute all gates (everything except measurement); return M."""
        iqft_done = False
        for op in self.qc.ops:
            if op.name == "x":
                self._x_work0()
            elif op.name == "cu":
                self._cu(op.qubits[0], op.mult)
            elif op.tag == "iqft" and self.fast_iqft:
                if not iqft_done:          # whole iQFT block == one FFT
                    self._iqft_fft()
                    iqft_done = True
            elif op.name == "h":
                self._h(op.qubits[0])
            elif op.name == "cp":
                self._cp(op.qubits[0], op.qubits[1], op.param)
            elif op.name == "swap":
                self._swap(*op.qubits)
        return self.M

    def probabilities(self) -> np.ndarray:
        """Exact probability of each control-register outcome."""
        M = self.run_unitary_part()
        return (np.abs(M) ** 2).sum(axis=0)


def sample_counts(probs: np.ndarray, shots: int, rng: np.random.Generator) -> Dict[int, int]:
    probs = probs / probs.sum()
    draws = rng.multinomial(shots, probs)
    return {int(i): int(c) for i, c in enumerate(draws) if c > 0}


@dataclass
class QuantumRun:
    counts: Dict[int, int]            # outcome integer -> shots
    probabilities: Optional[np.ndarray]
    circuit: ShorCircuit
    backend: str
    seconds: float


def run_builtin(circuit: ShorCircuit, shots: int, seed: Optional[int] = None,
                fast_iqft: bool = True) -> QuantumRun:
    t0 = time.perf_counter()
    sim = StatevectorSimulator(circuit, fast_iqft=fast_iqft)
    probs = sim.probabilities()
    rng = np.random.default_rng(seed)
    counts = sample_counts(probs, shots, rng)
    return QuantumRun(counts, probs, circuit, "Built-in NumPy state-vector", time.perf_counter() - t0)


# --------------------------------------------------------------------------
# Optional Qiskit / Aer backend
# --------------------------------------------------------------------------
def qiskit_available() -> bool:
    try:
        import qiskit  # noqa: F401
        import qiskit_aer  # noqa: F401
        return True
    except Exception:
        return False


def to_qiskit(circuit: ShorCircuit):
    """Convert a ShorCircuit into a qiskit.QuantumCircuit (needs qiskit).

    Only stable gates (x, h, cp, swap, unitary) are used.  Each controlled
    modular multiplier is one exact (2^(n+1) x 2^(n+1)) UnitaryGate.
    """
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
    from qiskit.circuit.library import UnitaryGate

    t, n, N = circuit.n_control, circuit.n_work, circuit.N
    ctrl, work = QuantumRegister(t, "ctrl"), QuantumRegister(n, "work")
    creg = ClassicalRegister(t, "c")
    qc = QuantumCircuit(ctrl, work, creg)
    q = list(ctrl) + list(work)          # global index -> qiskit qubit
    for op in circuit.ops:
        if op.name == "x":
            qc.x(q[op.qubits[0]])
        elif op.name == "h":
            qc.h(q[op.qubits[0]])
        elif op.name == "cp":
            qc.cp(op.param, q[op.qubits[0]], q[op.qubits[1]])
        elif op.name == "swap":
            qc.swap(q[op.qubits[0]], q[op.qubits[1]])
        elif op.name == "cu":
            dim = 2 ** n
            P = np.zeros((dim, dim))
            for y in range(dim):
                P[(op.mult * y) % N if y < N else y, y] = 1.0
            U = np.eye(2 * dim)               # local index = ctrl*2^n + y  (ctrl = MSB)
            U[dim:, dim:] = P
            qargs = [q[x] for x in op.qubits[1:]] + [q[op.qubits[0]]]
            qc.append(UnitaryGate(U, label=f"{op.mult}*y mod {N}"), qargs)
        elif op.name == "measure":
            qc.measure(q[op.qubits[0]], creg[op.qubits[0]])
    return qc


def run_qiskit(circuit: ShorCircuit, shots: int, seed: Optional[int] = None) -> QuantumRun:
    from qiskit import transpile
    from qiskit_aer import AerSimulator

    t0 = time.perf_counter()
    qc = to_qiskit(circuit)
    sim = AerSimulator(seed_simulator=seed) if seed is not None else AerSimulator()
    tqc = transpile(qc, sim, optimization_level=0)
    result = sim.run(tqc, shots=shots).result()
    counts = {int(k.replace(" ", ""), 2): int(v) for k, v in result.get_counts().items()}
    return QuantumRun(counts, None, circuit, "Qiskit Aer", time.perf_counter() - t0)


def run_circuit(circuit: ShorCircuit, shots: int, seed: Optional[int] = None,
                backend: str = "builtin") -> QuantumRun:
    if backend == "qiskit":
        if not qiskit_available():
            raise RuntimeError("Qiskit / qiskit-aer are not installed (pip install -r requirements-qiskit.txt).")
        return run_qiskit(circuit, shots, seed)
    return run_builtin(circuit, shots, seed)


# --------------------------------------------------------------------------
# Drawing (block diagram, readable for any size) - text and matplotlib
# --------------------------------------------------------------------------
def describe_stages(circuit: ShorCircuit) -> List[str]:
    t, n = circuit.n_control, circuit.n_work
    return [
        f"1. Init      : work register ({n} qubits) <- |1>",
        f"2. Superpos. : H on all {t} control qubits",
        f"3. Mod-exp   : controlled-U^(2^k), k=0..{t-1}; U|y> = |{circuit.a}*y mod {circuit.N}>",
        f"4. Inverse QFT on the {t} control qubits (H, controlled-phase, SWAP)",
        f"5. Measure   : {t} control qubits -> outcome y; phase estimate y/2^{t} ~ s/r",
    ]


def draw_text(circuit: ShorCircuit) -> str:
    t, n = circuit.n_control, circuit.n_work
    lines = [f"Shor order-finding circuit  N={circuit.N}, a={circuit.a}  ({circuit.n_qubits} qubits)", ""]
    w = len(str(t - 1)) + 1
    for k in range(t):
        lines.append(f"c{k:<{w}}|0>-[H]-" + "--" * k + f"-*({mod_pow(circuit.a, 2**k, circuit.N)}*y)--" + "[iQFT]-[M]")
    lines.append(f"w{'':<{w}}|1>=======[ y -> m*y mod {circuit.N} ]=======  ({n} qubits)")
    lines += ["", *describe_stages(circuit)]
    return "\n".join(lines)


def draw_matplotlib(circuit: ShorCircuit):
    """Block-style circuit figure (control qubits, work register, iQFT box)."""
    import matplotlib
    matplotlib.use("Agg", force=False)
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    t, n = circuit.n_control, circuit.n_work
    fig_h = max(3.5, 0.45 * (t + 2))
    fig, ax = plt.subplots(figsize=(max(9, 0.55 * t + 7), fig_h))
    ax.set_xlim(0, t + 6)
    ax.set_ylim(-1.6, t + 1.1)
    ax.axis("off")
    y_of = lambda k: t - 1 - k + 1.0           # q0 at the top
    work_y = -0.6
    for k in range(t):
        ax.plot([0, t + 6], [y_of(k)] * 2, color="#888", lw=1)
        ax.text(-0.1, y_of(k), f"c{k}", ha="right", va="center", fontsize=8)
    ax.plot([0, t + 6], [work_y] * 2, color="#444", lw=2.5)
    ax.text(-0.1, work_y, f"work\n({n}q)", ha="right", va="center", fontsize=8)
    ax.text(0.45, work_y + 0.25, "|1>", fontsize=8)
    for k in range(t):                          # Hadamards
        ax.add_patch(Rectangle((0.8, y_of(k) - 0.3), 0.6, 0.6, fc="#cfe8ff", ec="k"))
        ax.text(1.1, y_of(k), "H", ha="center", va="center", fontsize=8)
    xs = np.linspace(2.0, 2.0 + 0.95 * (t - 1), t) if t > 1 else [2.0]
    for k, x in enumerate(xs):
        ax.plot([x, x], [y_of(k), work_y + 0.3], color="k", lw=1)
        ax.plot([x], [y_of(k)], "ko", ms=5)
        ax.add_patch(Rectangle((x - 0.42, work_y - 0.3), 0.84, 0.6, fc="#ffe0b3", ec="k"))
        ax.text(x, work_y, f"U$^{{2^{{{k}}}}}$", ha="center", va="center", fontsize=8)
    xq = xs[-1] + 0.9
    ax.add_patch(Rectangle((xq, y_of(t - 1) - 0.4), 1.2, y_of(0) - y_of(t - 1) + 0.8, fc="#d9f2d9", ec="k"))
    ax.text(xq + 0.6, (y_of(0) + y_of(t - 1)) / 2, "QFT$^{-1}$", ha="center", va="center", fontsize=9, rotation=90)
    xm = xq + 1.7
    for k in range(t):
        ax.add_patch(Rectangle((xm, y_of(k) - 0.28), 0.55, 0.56, fc="#f4d6d6", ec="k"))
        ax.text(xm + 0.27, y_of(k), "M", ha="center", va="center", fontsize=8)
    ax.set_xlim(-1.0, xm + 1.0)
    ax.text(xs[0] - 0.4, work_y - 0.95, f"U|y> = |{circuit.a}*y mod {circuit.N}>  (U^(2^k) multiplies by {circuit.a}^(2^k) mod {circuit.N})", fontsize=8)
    ax.set_title(f"Order-finding circuit for N={circuit.N}, a={circuit.a} "
                 f"({circuit.n_qubits} qubits)", fontsize=10)
    fig.tight_layout()
    return fig
