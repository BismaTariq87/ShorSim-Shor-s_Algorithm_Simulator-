"""Repeated-run evaluation (report section 11.1).  All numbers are *measured*
from real runs of this code - nothing is hard-coded or assumed.

Usage:  python evaluation.py --N 15 21 33 35 --runs 30 --shots 1024 --seed 7
"""
from __future__ import annotations

import argparse
import csv
import statistics
import time
import tracemalloc
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Sequence

import classical_utils as cu
from shor_core import ShorSolver


@dataclass
class TrialRecord:
    N: int
    run: int
    seed: int
    success: bool
    verified: bool
    attempts: int
    quantum_attempts: int
    period_recovered_attempts: int
    qubits: int
    depth: int
    total_ops: int
    seconds: float
    quantum_seconds: float
    factors: str


def run_trials(N: int, runs: int, shots: int, seed: int, backend: str = "builtin",
               teaching_mode: bool = True) -> List[TrialRecord]:
    out = []
    for i in range(runs):
        s = seed + i
        solver = ShorSolver(shots=shots, seed=s, backend=backend,
                            use_easy_cases=False, allow_lucky_gcd=not teaching_mode)
        t0 = time.perf_counter()
        res = solver.factor(N)
        dt = time.perf_counter() - t0
        q = [a for a in res.attempts if a.circuit is not None]
        rec = sum(1 for a in q if a.period and a.true_order and a.period == a.true_order)
        out.append(TrialRecord(
            N=N, run=i + 1, seed=s, success=res.success, verified=res.verified,
            attempts=res.n_attempts, quantum_attempts=len(q), period_recovered_attempts=rec,
            qubits=q[0].qubits if q else 0, depth=q[0].resources.get("depth", 0) if q else 0,
            total_ops=q[0].resources.get("total_ops", 0) if q else 0,
            seconds=dt, quantum_seconds=sum(a.quantum_seconds for a in q),
            factors="x".join(map(str, res.factors))))
    return out


def peak_memory_mb(N: int, shots: int, seed: int) -> float:
    tracemalloc.start()
    ShorSolver(shots=shots, seed=seed, use_easy_cases=False, allow_lucky_gcd=False).factor(N)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return peak / 2 ** 20


def summarize(records: Sequence[TrialRecord]) -> Dict[str, float]:
    n = len(records)
    qa = sum(r.quantum_attempts for r in records)
    pr = sum(r.period_recovered_attempts for r in records)
    return {
        "N": records[0].N,
        "runs": n,
        "success_rate_pct": 100.0 * sum(r.success and r.verified for r in records) / n,
        "period_recovery_rate_pct": 100.0 * pr / qa if qa else 0.0,
        "mean_attempts": statistics.mean(r.attempts for r in records),
        "max_attempts": max(r.attempts for r in records),
        "qubits": records[0].qubits,
        "depth": records[0].depth,
        "total_ops": records[0].total_ops,
        "mean_seconds": statistics.mean(r.seconds for r in records),
        "mean_quantum_seconds": statistics.mean(r.quantum_seconds for r in records),
        "statevector_MiB_theoretical": 16 * 2 ** records[0].qubits / 2 ** 20,
    }


def write_csv(path: Path, rows: Sequence[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def make_charts(summaries: Sequence[dict], out_dir: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out_dir.mkdir(parents=True, exist_ok=True)
    Ns = [str(int(s["N"])) for s in summaries]
    fig, axs = plt.subplots(1, 3, figsize=(13, 3.8))
    axs[0].bar(Ns, [s["success_rate_pct"] for s in summaries], color="#4c9be8", label="factorization")
    axs[0].plot(Ns, [s["period_recovery_rate_pct"] for s in summaries], "o-", color="#d9534f", label="period recovery / attempt")
    axs[0].set_ylim(0, 105); axs[0].set_ylabel("%"); axs[0].set_xlabel("N"); axs[0].legend(fontsize=7)
    axs[0].set_title("Success & period recovery")
    axs[1].bar(Ns, [s["mean_attempts"] for s in summaries], color="#f0ad4e")
    axs[1].set_title("Mean attempts (retries) per factorization"); axs[1].set_xlabel("N")
    axs[2].semilogy([s["qubits"] for s in summaries], [max(s["mean_seconds"], 1e-6) for s in summaries], "s-", color="#5cb85c")
    for s in summaries:
        axs[2].annotate(str(int(s["N"])), (s["qubits"], max(s["mean_seconds"], 1e-6)), fontsize=7, xytext=(3, 3), textcoords="offset points")
    axs[2].set_xlabel("simulated qubits"); axs[2].set_ylabel("mean seconds (log)")
    axs[2].set_title("Classical simulation cost (not quantum speed)")
    fig.tight_layout()
    path = out_dir / "evaluation_summary.png"
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def shots_sweep(N: int, shots_list: Sequence[int], runs: int, seed: int, out_dir: Path):
    """How many shots are needed?  Period recovery & success vs shot count."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = []
    for sh in shots_list:
        s = summarize(run_trials(N, runs, sh, seed))
        rows.append({"N": N, "shots": sh, "success_rate_pct": s["success_rate_pct"],
                     "period_recovery_rate_pct": s["period_recovery_rate_pct"],
                     "mean_attempts": s["mean_attempts"]})
        print(f"  shots={sh:>5}  success={s['success_rate_pct']:.1f}%  period-recovery={s['period_recovery_rate_pct']:.1f}%  "
              f"mean attempts={s['mean_attempts']:.2f}")
    write_csv(out_dir / f"shots_sweep_N{N}.csv", rows)
    fig, ax = plt.subplots(figsize=(5.5, 3.6))
    ax.semilogx([r["shots"] for r in rows], [r["period_recovery_rate_pct"] for r in rows], "o-", label="period recovery / attempt")
    ax.semilogx([r["shots"] for r in rows], [r["success_rate_pct"] for r in rows], "s--", label="factorization success")
    ax.set_xlabel("shots per attempt"); ax.set_ylabel("%"); ax.set_ylim(0, 105)
    ax.set_title(f"Effect of shot count (N={N}, {runs} runs each)"); ax.legend(fontsize=8)
    fig.tight_layout(); p = out_dir / f"shots_sweep_N{N}.png"; fig.savefig(p, dpi=130); plt.close(fig)
    return p


def main(argv=None):
    ap = argparse.ArgumentParser(description="Repeated-run evaluation of the Shor simulator")
    ap.add_argument("--N", type=int, nargs="+", default=[15, 21, 33, 35])
    ap.add_argument("--runs", type=int, default=30)
    ap.add_argument("--shots", type=int, default=1024)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--backend", default="builtin", choices=["builtin", "qiskit"])
    ap.add_argument("--out", default="results")
    ap.add_argument("--sweep-shots", type=int, nargs="*", default=None,
                    help="also run a shot-count sweep on the first N, e.g. --sweep-shots 1 2 4 8 16 64")
    args = ap.parse_args(argv)
    out = Path(args.out)
    all_records, summaries = [], []
    for N in args.N:
        recs = run_trials(N, args.runs, args.shots, args.seed, args.backend)
        s = summarize(recs)
        s["peak_python_mem_MiB_one_run"] = round(peak_memory_mb(N, args.shots, args.seed), 2)
        all_records += recs
        summaries.append(s)
        print(f"N={N:>4}  success={s['success_rate_pct']:.1f}%  period-recovery={s['period_recovery_rate_pct']:.1f}%  "
              f"mean attempts={s['mean_attempts']:.2f}  qubits={s['qubits']}  depth={s['depth']}  "
              f"mean time={s['mean_seconds']*1000:.1f} ms")
    write_csv(out / "trials.csv", [asdict(r) for r in all_records])
    write_csv(out / "summary.csv", summaries)
    chart = make_charts(summaries, out)
    print(f"\nWrote {out/'trials.csv'}, {out/'summary.csv'}, {chart}")
    if args.sweep_shots:
        print(f"\nShot sweep for N={args.N[0]}:")
        print("Wrote", shots_sweep(args.N[0], args.sweep_shots, max(args.runs, 100), args.seed, out))


if __name__ == "__main__":
    main()
