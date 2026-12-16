# ShorSim

ShorSim is a classical simulator of Shor's quantum factoring algorithm for small integers (2 to 255). It takes a number, builds the order-finding circuit, simulates it, turns the measurements into a period with continued fractions, checks every result mathematically, retries with a new base when a base fails, and returns verified prime factors. A Streamlit dashboard and a command-line tool show the circuit, the measurement histogram and the reasoning behind each attempt. A toy-RSA demonstration and a security analysis connect the algorithm to post-quantum cryptography. Everything runs locally: there is no network access, no account and no key import.

![Python 3.11 | 3.12](https://img.shields.io/badge/python-3.11%20|%203.12-blue)
![Tests: 44](https://img.shields.io/badge/tests-44%20(43%20run%2C%201%20optional)-brightgreen)
![Simulation only](https://img.shields.io/badge/mode-classical%20simulation-orange)

> **ShorSim is a simulation.** It runs on a classical computer, shows no quantum speed-up and cannot break real RSA keys.

## Screenshots

Factorization result — N = 15 splits into 3 × 5 in one attempt, and verification passes.


<details>
<summary>Show Factorization Result (N = 15)</summary>

![Factorization result](shors-algorithm-project/results/Factorization%20result.jpeg)

![Factorization result](shors-algorithm-project/results/Factorization%20result..jpeg)

</details>

Measurement histogram — two equal peaks at s × 256 / 2, giving period r = 2.

<details>
<summary>Show Measurement Histogram</summary>

![Measurement histogram](shors-algorithm-project/results/Measurement%20histogram.jpeg)

![Measurement histogram 1](shors-algorithm-project/results/Measurement%20histogram1.jpeg)

</details>

Order-finding circuit — 12 qubits for N = 15: Hadamard layer, controlled modular multiplications, inverse QFT, measurement.

<details>
<summary>Show Order-Finding Circuit</summary>

![Order-finding circuit](shors-algorithm-project/results/Order-findingcircuit.jpeg)

</details>

Command-line output — same pipeline as the dashboard, showing saved evaluation from results/summary.csv with success rate and mean attempts.

<details>
<summary>Show Command-line output</summary>

![Command-line output](shors-algorithm-project/results/Command-lineoutput.jpeg)

![Command-line output](shors-algorithm-project/results/Command-lineoutput1.jpeg)

</details>

Scaling illustration — classical GNFS vs Shor's algorithm: why large keys are currently safe, but migration still matters.

<details>
<summary>Show Scaling Illustration</summary>

![Scaling illustration](shors-algorithm-project/results/Scalingillustration.jpeg)

</details>

## How it works

1. **Validate** the input. Reject 0, 1, negatives, text, decimals, empty input and anything above 255, each with a readable message.
2. **Handle easy cases classically.** Primes, even numbers and perfect powers never reach the quantum step, and the program says so.
3. **Choose a base** `a`. If `gcd(a, N) > 1` a factor is found by luck. Teaching mode skips this shortcut so the quantum step always runs.
4. **Build the circuit.** A work register of `n = ceil(log2 N)` qubits starts in `|1>`. A control register of `t = 2n` qubits goes into superposition, applies controlled modular multiplications, and passes through an inverse Quantum Fourier Transform before measurement.
5. **Simulate** the circuit with an exact NumPy state-vector simulator (or Qiskit Aer, if installed) and sample the measurements with a seed, so runs are repeatable.
6. **Recover the period.** Each measurement `y` gives the fraction `y / 2^t`. Continued fractions turn it into a candidate period, small multiples are tested, and a candidate is accepted only if `a^r mod N = 1`.
7. **Extract the factors.** If `r` is odd or `a^(r/2)` is `1` or `-1` (mod N), the attempt is rejected and a new base is tried. Otherwise `gcd(a^(r/2) ± 1, N)` gives the factors.
8. **Verify and finish.** Composite parts are split again. The answer is marked verified only when every factor is prime and the product equals N.

| N | Work qubits | Control qubits | Total qubits | Depth | Operations | State vector |
|---|---|---|---|---|---|---|
| 15 | 4 | 8 | 12 | 26 | 65 | 0.06 MiB |
| 21 | 5 | 10 | 15 | 32 | 91 | 0.5 MiB |
| 35 | 6 | 12 | 18 | 38 | 121 | 4 MiB |
| 91 | 7 | 14 | 21 | 44 | 155 | 32 MiB |
| 247 | 8 | 16 | 24 | 50 | 193 | 256 MiB |

Each controlled modular multiplication counts as one operation (see [Limitations](#limitations-and-safe-use)).

## Features

- Full order-finding pipeline with exact state-vector simulation of up to 24 qubits.
- Retry logic with a stated reason for every rejected attempt (odd period, `a^(r/2) = 1`, `a^(r/2) = -1`).
- Verification at every step: period check, divisibility, product check and primality of each factor.
- Seeded, repeatable runs; optional forced first base; configurable shots and attempt limit.
- Streamlit dashboard with seven tabs and a command-line tool that runs the same pipeline.
- Circuit drawing and measurement histograms with the recovered phase and period.
- Evaluation module that repeats trials, writes CSV files and draws charts.
- Toy-RSA demonstration: encrypt, factor the public modulus with the simulator, derive the private key, decrypt.
- Optional Qiskit Aer backend that runs the same operation list.

### Dashboard tabs

| Tab | What it shows |
|---|---|
| Home | Overview, workflow and a worked N = 15 example |
| Factorization | Method, attempts, time, factors, product check and the table of attempts |
| Quantum Circuit | Circuit figure, stage descriptions, resource table and text diagram |
| Measurement Analysis | Histogram, phase `y/2^t`, convergents, candidate periods and retry history |
| Security Analysis | RSA background, toy-RSA demonstration, scaling chart and NIST standards |
| Evaluation | Run repeated trials and view saved results |
| About / References | Limitations, environment and references |

## Scope

- Inputs are integers from 2 to 255. The simulator stops at 24 qubits (about 268 MB of state vector).
- RSA keys are toy-sized (for example n = 221). The program never loads real keys or touches a network.
- Hardware execution and noise models are not implemented. The dashboard lists real hardware as unavailable and refuses to run it.

## Quick start

You need Python 3.11 or 3.12. The command-line tool, tests and evaluation need only NumPy and Matplotlib; Streamlit is needed for the dashboard.

### Windows

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

### macOS and Linux

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Open http://localhost:8501 in a browser. Stop the server with `Ctrl+C`.

### Optional: Qiskit Aer backend

```bash
pip install -r requirements-qiskit.txt
python cli.py 21 --backend qiskit
```

If Qiskit is missing, the tool reports it and exits. It does not fall back silently.

## Commands

| Command | Purpose |
|---|---|
| `streamlit run app.py` | Start the dashboard |
| `python cli.py 15` | Factor a number from the command line |
| `python cli.py 15 --base 2 --force-quantum --hist` | Force the first base, require the quantum step, print the histogram |
| `python cli.py 15 --base 2 --draw circuit.png` | Save the circuit diagram of the first quantum attempt |
| `python cli.py --rsa-demo` | Run the toy-RSA demonstration |
| `python evaluation.py --N 15 21 33 35 --runs 30 --sweep-shots 1 2 4 8 16 64` | Repeat trials, write CSV files and charts, and sweep the number of shots |
| `./run_tests.sh` | Run the test suite |

## Example scenarios

| Command | Result | What it shows |
|---|---|---|
| `python cli.py 15 --base 2 --force-quantum` | `15 = 3 x 5`, r = 4 | The textbook case: peaks at 0, 64, 128, 192 and a clean split |
| `python cli.py 15 --base 14 --force-quantum` | First attempt rejected, then success | The period is found (r = 2), but `a^(r/2) = -1 (mod N)`, so a new base is tried |
| `python cli.py 21 --force-quantum` | `21 = 3 x 7`, r = 6 | Peaks are spread because 6 does not divide 2^10, yet continued fractions still recover r |
| `python cli.py 12` | `12 = 2 x 2 x 3`, 0 attempts | Even numbers are handled classically |
| `python cli.py 27` | `27 = 3 x 3 x 3`, 0 attempts | Perfect powers are detected classically |
| `python cli.py 13` | "13 is prime" | Primes have no non-trivial factors |
| `python cli.py 10 --force-quantum --no-easy` | Every attempt rejected | N = 2p can never be split by the quantum step |
| `python cli.py 300` | "exceeds the supported simulator limit of 255" | Input validation |
| `python cli.py abc` | "'abc' is not an integer." | Input validation |

## Results

All numbers come from running the code in `results/` (30 runs per N, 1024 shots, seed 7, teaching mode with classical shortcuts off, at most 12 attempts).

| N | Qubits | Depth | Ops | Factorization success | Period recovery per attempt | Mean attempts (max) |
|---|---|---|---|---|---|---|
| 15 | 12 | 26 | 65 | 100% | 100% | 1.03 (2) |
| 21 | 15 | 32 | 91 | 100% | 100% | 1.83 (4) |
| 33 | 18 | 38 | 121 | 100% | 100% | 1.93 (6) |
| 35 | 18 | 38 | 121 | 100% | 100% | 1.27 (3) |

- Retries come from unlucky bases (odd order or `a^(r/2) = -1`), not from the quantum step, because the simulation is ideal.
- Simulation time grows by roughly 8x for every 3 extra qubits. That is the cost of simulating on a classical computer, not a statement about quantum hardware.
- For N = 21, a single shot recovers the correct period about 66% of the time and 16 shots are enough to reach 100%. Success stays at 100% because failed attempts are repeated with a new base.

Raw data: `results/summary.csv`, `results/trials.csv`, `results/shots_sweep_N15.csv`, `results/shots_sweep_N21.csv`.

## Security analysis

The Security Analysis tab and `python cli.py --rsa-demo` show the link to RSA on a toy key: with p = 13 and q = 17 (n = 221), a message is encrypted with the public key, the simulator factors n from the public key alone, the private exponent is computed, and the message is decrypted correctly.

The scaling table in the dashboard shows growth rates only (constants, error correction and hardware overheads are ignored). Real RSA-2048 would need a large, fault-tolerant quantum computer, which does not exist today.

Post-quantum standards listed in the dashboard:

| Standard | Purpose | Replaces (quantum-vulnerable) |
|---|---|---|
| FIPS 203 (ML-KEM) | Key establishment | RSA and (EC)DH key exchange |
| FIPS 204 (ML-DSA) | Digital signatures | RSA and ECDSA signatures |
| FIPS 205 (SLH-DSA) | Hash-based signatures | RSA and ECDSA signatures |

## Configuration

Settings are command-line flags and dashboard sidebar controls.

| Setting | Default | Meaning |
|---|---|---|
| `N` | none | Integer to factor (2 to 255) |
| `--shots` / Measurement shots | 1024 | Measurements per attempt (dashboard range 16 to 4096) |
| Max attempts | 12 | Retry limit before reporting failure |
| `--seed` / Random seed | random | An integer repeats the same bases, measurements and result |
| `--base` / Force first base | none | Choose the first base `a` |
| `--force-quantum` / Teaching mode | off | Use only coprime bases so the quantum step always runs |
| `--no-easy` / Classical shortcuts | shortcuts on | Switch off the even-number and perfect-power shortcuts |
| `--backend` / Execution mode | `builtin` | `builtin` (NumPy) or `qiskit` (Aer, if installed) |
| `--hist` | off | Print the measurement histogram of each attempt |
| `--draw FILE.png` | off | Save the circuit diagram |

Fixed limits live in `shor_core.py` (`MAX_N = 255`) and `quantum_circuit.py` (`MAX_TOTAL_QUBITS = 24`).

## Project structure

```
app.py                Streamlit dashboard (7 tabs)
cli.py                Command-line interface
shor_core.py          Controller: attempts, retries, recursion, verification
quantum_circuit.py    Circuit builder, NumPy simulator, Qiskit export, drawings
classical_utils.py    Validation, gcd, modular arithmetic, continued fractions, factor extraction
rsa_demo.py           Toy RSA, key recovery, scaling table, NIST standards
evaluation.py         Repeated trials, CSV logs, charts
visuals.py            Histogram and scaling plots
run_tests.sh          Runs the test suite with the standard library only
requirements.txt      numpy, matplotlib, streamlit
requirements-qiskit.txt   Optional: qiskit, qiskit-aer
tests/                Input, classical, quantum and end-to-end tests
results/              Measured CSV files and charts from evaluation.py
docs/                 Requirements and design document
report/               Project report
```

## Run tests

```bash
./run_tests.sh
# or
python -m unittest discover -s tests -v
```

The suite has 44 tests in four files and uses only the standard library. 43 run by default; the Qiskit comparison is skipped unless Qiskit is installed. The tests cover input validation, number-theory helpers, circuit structure, the inverse-QFT shortcut against the gate-by-gate version, repeatable sampling, end-to-end factorization (including 247, the largest supported input), failure for N = 2p, and the toy-RSA round trip.

## Limitations and safe use

- Educational simulation only; it demonstrates the algorithm, not quantum speed-up, and cannot attack real keys.
- Modular exponentiation is built as an exact permutation per control qubit, not from adders and Toffoli gates, so reported operation counts treat each block as one operation.
- The quantum computer is ideal: no noise or errors are modelled.
- N = 2p cannot be split by the quantum step, so the program reports failure after the attempt limit.
- Memory doubles with every qubit, which sets the limit of N ≤ 255.
- Timings are classical simulation costs and depend on the machine.
- The built-in simulator is the tested reference. The Qiskit backend is optional, and its comparison test runs only when Qiskit is installed.
- Use only toy numbers and toy keys.

## Third-party components and license

Built with [NumPy](https://numpy.org/), [Matplotlib](https://matplotlib.org/) and [Streamlit](https://streamlit.io/), plus optional [Qiskit](https://www.ibm.com/quantum/qiskit) and Qiskit Aer. Each keeps its own license.

This repository does not yet include a project license file. Add one before publishing if you want to grant reuse permission.
