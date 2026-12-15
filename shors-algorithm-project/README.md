# Shor's Algorithm — Simulation & Cryptographic Security Analysis

Educational simulator for quantum order finding / integer factorization (N ≤ 255), with circuit and histogram
visualization, retries and verification, measured evaluation, and a toy-RSA security demo.
**It is a classical simulation; it does not show quantum speed-up and cannot break real RSA keys.**

## Quick start

```bash
pip install -r requirements.txt            # numpy, matplotlib, streamlit
streamlit run app.py                        # interactive UI
python cli.py 15 --force-quantum --hist     # command line (needs only numpy + matplotlib)
python cli.py 15 --base 2 --draw circuit.png
python cli.py --rsa-demo
python evaluation.py --N 15 21 33 35 --runs 30 --sweep-shots 1 2 4 8 16 64
./run_tests.sh                              # 44 unit tests (stdlib unittest)

pip install -r requirements-qiskit.txt      # optional: run the same circuit on Qiskit Aer
python cli.py 21 --backend qiskit
```

## Layout

| File | Role |
|---|---|
| `app.py` | Streamlit UI (7 tabs) |
| `cli.py` | Command-line interface |
| `shor_core.py` | Controller: attempts, retries, recursion, verification |
| `quantum_circuit.py` | Circuit builder, NumPy simulator, Qiskit export, drawings |
| `classical_utils.py` | Validation, gcd, modular arithmetic, continued fractions, factor extraction |
| `rsa_demo.py` | Toy RSA, key recovery, scaling table, NIST PQC table |
| `evaluation.py` | Repeated trials, CSV logs, charts |
| `visuals.py` | Histogram and scaling plots |
| `tests/` | Input, classical, quantum, end-to-end tests |
| `results/` | Real measurements produced by `evaluation.py` |
| `docs/REQUIREMENTS_AND_DESIGN.md` | Analysis, requirements, design, traceability, results |

## Honest limitations

* Controlled modular exponentiation is an exact permutation unitary per control qubit (oracle level), not an
  adder/Toffoli network, so "gate counts" count those blocks.
* Largest supported input: 255 (24 qubits, ~7 s, ~270 MB per state-vector).
* Streamlit UI and Qiskit backend were not run in the environment where this was built; run `./run_tests.sh`
  and `streamlit run app.py` on your machine first (see design doc §10).
* Hardware execution and noise models are not implemented (future work in the report).
