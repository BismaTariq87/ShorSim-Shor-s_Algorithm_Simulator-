"""Command-line interface (works with only numpy + matplotlib installed).

Examples
  python cli.py 15
  python cli.py 21 --force-quantum --shots 2048 --seed 4 --draw circuit.png
  python cli.py 15 --base 2 --hist
  python cli.py --rsa-demo
"""
from __future__ import annotations

import argparse
import sys

from classical_utils import convergents
from quantum_circuit import describe_stages, draw_matplotlib, qiskit_available
from shor_core import MAX_N, ShorSolver


def text_histogram(counts, t, top=12, width=40):
    if not counts:
        return "(no measurements)"
    peak = max(counts.values())
    lines = []
    for y, c in sorted(counts.items(), key=lambda kv: -kv[1])[:top]:
        lines.append(f"  y={y:>6}  {y:0{t}b}  {c:>6}  " + "#" * max(1, round(width * c / peak)))
    return "\n".join(lines)


def run_rsa_demo():
    import rsa_demo as rd
    key = rd.make_toy_key(13, 17)
    msg = 42
    ct = rd.encrypt(msg, key.n, key.e)
    print(f"Toy RSA: public key (n={key.n}, e={key.e}); message {msg} -> ciphertext {ct}")
    out = rd.break_toy_rsa(key.n, key.e, ct, seed=1)
    if out["recovered"]:
        print(f"Shor simulator factored n = {out['p']} x {out['q']} -> private d = {out['d']} -> decrypted {out['plaintext']}")
    else:
        print("Could not factor n (increase attempts/shots).")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Shor's algorithm educational simulator")
    ap.add_argument("N", nargs="?", help=f"integer to factor (2..{MAX_N})")
    ap.add_argument("--shots", type=int, default=1024)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--base", type=int, default=None, help="force the first base a")
    ap.add_argument("--backend", choices=["builtin", "qiskit"], default="builtin")
    ap.add_argument("--force-quantum", action="store_true", help="only coprime bases (no lucky-gcd shortcut)")
    ap.add_argument("--no-easy", action="store_true", help="disable even/perfect-power shortcuts")
    ap.add_argument("--hist", action="store_true", help="print measurement histogram of each attempt")
    ap.add_argument("--draw", metavar="FILE.png", help="save the circuit diagram of the first quantum attempt")
    ap.add_argument("--rsa-demo", action="store_true")
    args = ap.parse_args(argv)

    if args.rsa_demo:
        run_rsa_demo()
        return 0
    if args.N is None:
        ap.error("N is required (or use --rsa-demo)")
    if args.backend == "qiskit" and not qiskit_available():
        print("Qiskit / qiskit-aer not installed; falling back is NOT done silently. "
              "Install requirements-qiskit.txt or use --backend builtin.", file=sys.stderr)
        return 2

    solver = ShorSolver(shots=args.shots, seed=args.seed, backend=args.backend,
                        use_easy_cases=not args.no_easy, allow_lucky_gcd=not args.force_quantum)
    res = solver.factor(args.N, base=args.base)
    print(f"Input N        : {args.N}")
    print(f"Mode           : SIMULATION on '{res.backend or 'n/a'}' (not real quantum hardware)")
    for note in res.notes:
        print("Note           :", note)
    first_circ = None
    for att in res.attempts:
        print(f"\nAttempt {att.index}: N={att.N}  a={att.a}  gcd(a,N)={att.gcd_a_N}  -> {att.status.upper()}  ({att.reason})")
        if att.circuit is not None:
            first_circ = first_circ or att.circuit
            r = att.resources
            print(f"  circuit: {r['qubits']} qubits, depth {r['depth']}, {r['total_ops']} ops "
                  f"({r['controlled_modmult_blocks']} controlled mod-mult blocks)")
            print(f"  candidate periods (verified, shots supporting): {att.candidate_periods}")
            print(f"  validated period r={att.period}  (classical reference order = {att.true_order})")
            if att.x is not None:
                print(f"  a^(r/2) mod N = {att.x};  factors: {att.factors}")
            print(f"  time: quantum-sim {att.quantum_seconds*1000:.1f} ms, classical {att.classical_seconds*1000:.1f} ms")
            if args.hist:
                print(text_histogram(att.counts, att.circuit.n_control))
    print()
    print("RESULT         :", res.message)
    if res.success:
        print("Verification   :", "PASSED (product of primes == N)" if res.verified else "FAILED")
    print(f"Attempts       : {res.n_attempts}    Total time: {res.total_seconds*1000:.1f} ms    Method: {res.method}")
    if args.draw and first_circ is not None:
        fig = draw_matplotlib(first_circ)
        fig.savefig(args.draw, dpi=130)
        print("Circuit figure :", args.draw)
    return 0 if (res.success or res.method == "prime") else 1


if __name__ == "__main__":
    sys.exit(main())
