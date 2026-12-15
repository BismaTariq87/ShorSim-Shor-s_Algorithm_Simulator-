# Shor's Algorithm Simulator — Requirements Analysis & System Design

Derived from `Shors_Algorithm_Project_Report.docx`. Every requirement below maps to code and to a test.

---

## 1. Analysis of the source report

**What it asks for:** an *educational* application that simulates Shor's algorithm for small composites
(15, 21, then larger if the simulator allows), shows circuit / histogram / period / factors, validates results,
retries on failure, evaluates itself with *measured* statistics, and explains RSA / post-quantum implications.
Stack: Python, Qiskit, Qiskit Aer, Streamlit, Matplotlib.

**Gaps and issues found in the report (and how this project resolves them)**

| # | Finding | Resolution |
|---|---|---|
| G1 | No numbered requirements or acceptance criteria | Section 3 below (FR/NFR IDs, each tested) |
| G2 | Section numbering is inconsistent (Abstract = 1, Overview = 2 but its subsections are 1.1–1.6) | Renumber before submission |
| G3 | "Controlled modular exponentiation" not specified — full gate-level arithmetic needs ~2n+3 qubits and hundreds of gates even for N=15 | Oracle-level exact permutation unitaries per control qubit (as in IBM's textbook approach); stated openly as a limitation |
| G4 | No mention that **N = 2p never works** (a^(r/2) ≡ −1 for every coprime a), nor that the order may be a divisor-multiple issue (measured s/r with gcd(s,r)>1) | Handled: retry cap + clear failure message; `refine_period` tests multiples k·r and *verifies* a^(kr)=1 |
| G5 | "Success rate" undefined (with retries? per attempt?) | Defined in §7: factorization success (with retries), period-recovery rate (per quantum attempt), mean attempts |
| G6 | "Hardware mode" listed as a control but hardware is also "future work" | UI shows hardware as *not implemented* and refuses to run it; simulation is always labelled |
| G7 | Reference URLs point to `qiskit.qotlabs.org` | Could not be checked offline — **verify every URL before submitting** |
| G8 | Expected results are targets, not results | `evaluation.py` produces real CSVs/charts (§9); none are invented |

---

## 2. Stakeholders, users, scope

* **Users:** CS / SE / InfoSec students, quantum learners and educators, security researchers (report 4.3).
* **In scope:** N from 2 to 255 (≤ 24 simulated qubits), order-finding circuit, continued fractions, validation,
  retries, visualization, evaluation, RSA/PQC discussion, toy-RSA demo.
* **Out of scope (report 4.2):** breaking real keys, attacking real systems, physical hardware, claiming speed-up,
  production cryptography.

---

## 3. Requirements

### 3.1 Functional

| ID | Requirement | Priority | Implemented in | Verified by |
|---|---|---|---|---|
| FR-01 | Accept integer N>1; reject 0, 1, negatives, non-integers, empty, booleans, N above limit, each with a clear message | Must | `classical_utils.parse_and_validate`, `ShorSolver.factor` | `test_inputs.py` |
| FR-02 | Detect primes and report "no non-trivial factors" | Must | `is_prime`, `ShorSolver._split_recursive` | `test_prime_13` |
| FR-03 | Handle easy cases classically (even, perfect powers) and say so | Must | `easy_case` | `test_12_easy_case`, `test_prime_power` |
| FR-04 | Choose base a, 1<a<N; compute gcd(a,N); use a lucky gcd | Must | `choose_base`, `_split_once` | `test_classical.py` |
| FR-05 | Build the order-finding circuit (control reg 2n, work reg n, H, controlled-U^(2^k), inverse QFT, measure) | Must | `build_order_finding_circuit` | `test_quantum.py` |
| FR-06 | Simulate the circuit and return measurement counts for a chosen number of shots, reproducibly (seed) | Must | `StatevectorSimulator`, `run_builtin` | `test_sampling_reproducible`, `test_peaks_*` |
| FR-07 | Convert outcomes to candidate periods with continued fractions; **verify** a^r ≡ 1 before use | Must | `candidate_period`, `refine_period`, `_postprocess` | `test_period_validated_never_trusted` |
| FR-08 | Retry with a new base when r is odd, a^(r/2)≡±1, or gcd trivial; cap attempts; report failure clearly | Must | `extract_factors`, `_split_once` | `test_retry_logic_on_bad_base`, `test_known_failure_N_equals_2p` |
| FR-09 | Extract factors via gcd(a^(r/2)±1, N); verify non-trivial, each divides N, product = N | Must | `extract_factors`, `validate_factors` | `test_classical.py` |
| FR-10 | Return the complete prime factorization (recursing on composite cofactors) | Should | `_split_recursive` | `test_many_composites_match_trial_division` |
| FR-11 | Show N, a, candidate r, validity, factors, product check, attempts, timing, circuit resources | Must | `app.py`, `cli.py` | UI smoke test, CLI runs |
| FR-12 | Draw the circuit and the measurement histogram | Must | `draw_matplotlib`, `plot_histogram` | `test_drawings`, UI smoke test |
| FR-13 | Log per-run metrics: success, period recovery, attempts, qubits, depth, ops, time, memory | Must | `evaluation.py` | actual run → `results/` |
| FR-14 | Interactive UI with tabs Home / Factorization / Circuit / Measurement / Security / About (+ Evaluation) | Must | `app.py` | stub smoke test* |
| FR-15 | Controls: N, execution mode, shots, run; clearly distinguish simulation from hardware | Must | `app.py` sidebar | stub smoke test* |
| FR-16 | Security analysis: RSA link, toy-RSA break demo, scaling illustration, NIST PQC standards | Must | `rsa_demo.py`, Security tab | `TestRSADemo` |
| FR-17 | Optional Qiskit / Aer backend using the same circuit description | Should | `to_qiskit`, `run_qiskit` | `test_qiskit_backend_agrees`* |
| FR-18 | Command-line interface with the same pipeline | Should | `cli.py` | manual runs |
| FR-19 | Force first base a; "teaching mode" that only draws coprime bases | Could | `ShorSolver.factor(base=…)`, `allow_lucky_gcd=False` | `test_15_with_report_base` |

\* *Not executed in the build environment — see §10.*

### 3.2 Non-functional

| ID | Requirement | How it is met |
|---|---|---|
| NFR-01 Correctness | No result is reported unless verified mathematically | verification in `_postprocess`, `validate_factors`, `ShorResult.verified` |
| NFR-02 Reproducibility | Same seed → same run | seeded `random.Random` and `numpy.random.Generator` |
| NFR-03 Performance | N≤91 under ~1 s per run; N≤255 in ~10 s | measured (§9) |
| NFR-04 Resource safety | Never allocate > 2^24 amplitudes (~268 MB) | `MAX_TOTAL_QUBITS`, `MAX_N=255` |
| NFR-05 Honesty | UI/CLI always label SIMULATION; no speed-up claims; evaluation numbers measured | banners, `About` tab |
| NFR-06 Portability | Core runs with numpy + matplotlib only; Qiskit and Streamlit optional/UI-only | module layering |
| NFR-07 Maintainability | Modules match the report's Appendix A; type hints, docstrings; stdlib `unittest` | repo layout |
| NFR-08 Safety/ethics | Only toy keys (n≤255); no network, no key import | `rsa_demo.py` |

---

## 4. Use cases

| UC | Actor | Flow | Alternatives |
|---|---|---|---|
| UC-1 Factor N | Student | enters N → Run → sees factors, attempts, verification | invalid N → error; prime → "no factors"; failure → message |
| UC-2 Inspect the circuit | Student | Circuit tab → stages, resources, diagram | — |
| UC-3 Analyse measurements | Student/educator | Measurement tab → histogram, convergents, candidate r, retries | — |
| UC-4 Understand RSA risk | InfoSec student | Security tab → toy RSA → recover d → scaling chart → PQC table | pick primes too large → error |
| UC-5 Evaluate | Researcher | Evaluation tab or `evaluation.py` → CSV + charts | — |

---

## 5. Architecture

```
User ─► Presentation (app.py | cli.py)
              │
              ▼
        Application controller  shor_core.ShorSolver
         │          │                 │
         ▼          ▼                 ▼
 classical_utils  quantum_circuit   rsa_demo / visuals / evaluation
 (validate, gcd,   (circuit builder → backend:
  CF, factors)      NumPy state-vector  |  Qiskit Aer)
```

| Report component | Module / class |
|---|---|
| Presentation layer | `app.py`, `cli.py`, `visuals.py` |
| Input validator | `classical_utils.parse_and_validate` |
| Application controller | `shor_core.ShorSolver` |
| Classical engine | `classical_utils` |
| Quantum circuit builder | `quantum_circuit.build_order_finding_circuit` → `ShorCircuit` |
| Quantum simulator | `StatevectorSimulator` (built-in) / `run_qiskit` (optional) |
| Results dashboard | Streamlit tabs, CLI report |
| Evaluation module | `evaluation.py` |

**Data model** — `Attempt` (base, gcd, counts, candidate periods, validated r, a^(r/2), factors, resources, timings),
`ShorResult` (factors, method, attempts, message, `verified`), `ShorCircuit` (ops list + resource counts).

## 6. Algorithm design

1. **Registers.** n = ⌈log₂N⌉ work qubits (start |1⟩), t = 2n control qubits.
2. **Circuit.** X on work₀; H on every control qubit; for k=0..t−1 a controlled U^(2^k) with
   U|y⟩ = |a·y mod N⟩ (y<N) — implemented as the exact permutation by a^(2^k) mod N; inverse QFT
   (swaps, controlled-phase −π/2^(j−m), H); measure controls.
3. **State.** After the circuit, outcomes y concentrate near s·2^t/r. When r | 2^t the peaks are exact
   (N=15, a=2: y ∈ {0,64,128,192} with p = ¼ each — asserted in tests); otherwise they spread (N=21: r=6).
4. **Post-processing.** For each outcome y≠0: r₀ = denominator of the best fraction ≈ y/2^t with denominator < N
   (continued fractions via `limit_denominator`). Because gcd(s,r)>1 yields a *divisor* of r, small multiples
   k·r₀ are tried and the first with a^(k·r₀) ≡ 1 is accepted. Candidates vote by shot count; the smallest verified
   period is used.
5. **Factors.** r even, x=a^(r/2) mod N ∉ {1, N−1} → gcd(x−1,N), gcd(x+1,N); verify.
6. **Control flow.** Retry up to `max_attempts` with fresh bases; cofactors are split recursively.

**Exactness check:** the gate-level inverse QFT and the FFT shortcut used for speed agree to < 1e-12 (test).

**Failure cases handled:** odd r; a^(r/2)≡±1; no verifiable period (too few shots); N=2p; prime; even; perfect power.

## 7. Evaluation metrics (definitions)

* **Factorization success rate** = runs returning verified prime factors ÷ runs × 100 (retries allowed, ≤12 attempts).
* **Period-recovery rate** = quantum attempts whose validated period equals the true order ÷ quantum attempts × 100.
* **Mean attempts**, **qubits / depth / ops**, **time**, **memory** (theoretical 16·2^q bytes and measured tracemalloc peak).

## 8. User-interface design

Sidebar: N, execution mode (hardware option disabled), shots, max attempts, seed, forced base, teaching-mode and
shortcut toggles, Run. Tabs as in the report plus Evaluation. A permanent banner states that this is a simulation.

## 9. Measured results (this build, seed 7, 30 runs/N, 1024 shots, teaching mode, shortcuts off)

| N | qubits | depth | ops | factorization success | period recovery / attempt | mean attempts (max) | mean time |
|---|---|---|---|---|---|---|---|
| 15 | 12 | 26 | 65 | 100 % | 100 % | 1.03 (2) | < 1 ms |
| 21 | 15 | 32 | 91 | 100 % | 100 % | 1.83 (4) | ~6 ms |
| 33 | 18 | 38 | 121 | 100 % | 100 % | 1.93 (6) | ~80 ms |
| 35 | 18 | 38 | 121 | 100 % | 100 % | 1.27 (3) | ~60 ms |
| 55 | 18 | 38 | 121 | 100 % | 100 % | 1.30 (3) | ~50 ms |
| 91 | 21 | 44 | 155 | 100 % | 100 % | 1.43 (4) | ~0.6 s |

Shot sweep, N=21 (100 runs each): period recovery 65.9 % (1 shot) → 85.3 % (2) → 95.9 % (4) → 99.5 % (8) → 100 % (≥16).
Mean attempts fall from 2.73 to 1.88. Success stays 100 % because retries absorb bad shots/bases.
The ~1.0–1.9 mean attempts reflect *base* failures (odd r, a^(r/2)≡−1), not quantum noise — the simulation is ideal.
Timings are classical simulation cost (they grow ~8× per +3 qubits) and say nothing about quantum speed.
Files: `results/summary.csv`, `trials.csv`, `evaluation_summary.png`, `shots_sweep_N21.*`. Re-run to reproduce.

## 10. Verification status (read this)

| Component | Status in the build environment |
|---|---|
| classical_utils, quantum_circuit (built-in sim), shor_core, evaluation, rsa_demo, cli | **Executed and tested** — 44 tests, 43 pass, 1 skipped (Qiskit) |
| `app.py` (Streamlit) | Statically checked and run top-to-bottom against a **stub** Streamlit; **not** rendered in real Streamlit (not installable offline) |
| Qiskit/Aer export (`to_qiskit`, `run_qiskit`) | **Written but never run** — qiskit absent; the skipped test exercises it on your machine |
| Package version pins | numpy 2.5.4 / matplotlib 3.11.2 / Python 3.12.3 tested; Streamlit and Qiskit ranges are unpinned lower bounds — pin what you actually test on |

## 11. Risks

| Risk | Mitigation |
|---|---|
| Qiskit API drift | only x/h/cp/swap/UnitaryGate/measure used; built-in backend independent |
| Oracle-level arithmetic questioned by examiner | documented in §1 G3, About tab, README; offer Beauregard-style adder circuit as extension |
| Memory blow-up | hard qubit cap |
| Overclaiming | banners + wording; toy keys only |

## 12. Task allocation (from the report) → code

Phase 2 → `classical_utils.py`, `tests/test_classical.py` · Phase 3 → `quantum_circuit.py` ·
Phase 4 → continued fractions (`classical_utils`), `shor_core.py`, `app.py` ·
Phase 5 → `evaluation.py`, `results/` · Phase 6 → this document, README, security tab.
