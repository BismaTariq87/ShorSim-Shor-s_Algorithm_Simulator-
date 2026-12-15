"""Streamlit interface for the Shor's-algorithm educational simulator.

Run:  streamlit run app.py
Tabs follow report section 10: Home, Factorization, Quantum Circuit,
Measurement Analysis, Security Analysis, About / References (+ Evaluation).
This is a SIMULATION for education - it never touches real keys or hardware.
"""
from __future__ import annotations

import csv
import platform
import sys
from pathlib import Path

import streamlit as st

import classical_utils as cu
import rsa_demo
from evaluation import make_charts, run_trials, summarize
from quantum_circuit import describe_stages, draw_matplotlib, draw_text, qiskit_available
from shor_core import DEFAULT_SHOTS, MAX_ATTEMPTS, MAX_N, ShorSolver
from visuals import plot_histogram, plot_scaling

st.set_page_config(page_title="Shor's Algorithm Simulator", page_icon="⚛️", layout="wide")

MODES = {"Built-in NumPy state-vector simulator": "builtin"}
if qiskit_available():
    MODES["Qiskit Aer simulator"] = "qiskit"


# ----------------------------------------------------------------------------
# Sidebar controls (report section 10: N, mode, shots, run button)
# ----------------------------------------------------------------------------
with st.sidebar:
    st.header("Controls")
    raw_n = st.text_input(f"Integer N to factor (2 – {MAX_N})", value="15")
    mode_label = st.selectbox("Execution mode", list(MODES) + ["Real quantum hardware (not implemented)"])
    shots = st.slider("Measurement shots", 16, 4096, DEFAULT_SHOTS, step=16)
    max_attempts = st.slider("Max attempts (retries)", 1, 20, MAX_ATTEMPTS)
    seed_txt = st.text_input("Random seed (blank = random)", value="")
    base_txt = st.text_input("Force first base a (optional)", value="")
    force_quantum = st.checkbox("Teaching mode: coprime bases only (always run the quantum step)", value=True)
    use_easy = st.checkbox("Use classical shortcuts (even / perfect power)", value=True)
    run = st.button("Run Shor's algorithm", type="primary")
    st.caption("⚠️ SIMULATION on a classical computer. No speed-up is claimed and nothing here "
               "can break real-world RSA keys.")
    if not qiskit_available():
        st.caption("Qiskit not installed → only the built-in simulator is offered "
                   "(`pip install -r requirements-qiskit.txt`).")

if mode_label not in MODES:
    st.sidebar.error("Real-hardware execution is a documented future enhancement and is not implemented. "
                     "Choose a simulator.")
    run = False

if run:
    problems = []
    seed = None
    if seed_txt.strip():
        try:
            seed = int(seed_txt)
        except ValueError:
            problems.append("Seed must be an integer.")
    base = None
    if base_txt.strip():
        try:
            base = int(base_txt)
        except ValueError:
            problems.append("Base a must be an integer.")
    if problems:
        for p in problems:
            st.sidebar.error(p)
    else:
        with st.spinner("Running simulation…"):
            solver = ShorSolver(shots=shots, max_attempts=max_attempts, backend=MODES[mode_label],
                                seed=seed, use_easy_cases=use_easy, allow_lucky_gcd=not force_quantum)
            st.session_state["result"] = solver.factor(raw_n, base=base)
            st.session_state["shots"] = shots

result = st.session_state.get("result")

st.title("⚛️ Shor's Algorithm — Simulation & Cryptographic Security Analysis")
st.info("Educational **simulation** on a classical computer (state-vector). It illustrates quantum order "
        "finding for tiny integers; it does not demonstrate quantum speed-up or break real RSA keys.")

tab_home, tab_fact, tab_circ, tab_meas, tab_sec, tab_eval, tab_about = st.tabs(
    ["Home", "Factorization", "Quantum Circuit", "Measurement Analysis",
     "Security Analysis", "Evaluation", "About / References"])


def quantum_attempts():
    return [a for a in (result.attempts if result else []) if a.circuit is not None]


# ----------------------------------------------------------------------------
with tab_home:
    st.header("Overview")
    st.markdown(
        """
**Shor's algorithm** (Peter Shor, 1994) factors integers by reducing factoring to **order finding**:
for a random base *a* coprime to *N*, find the smallest *r* with *aʳ ≡ 1 (mod N)*.
A quantum circuit (superposition → controlled modular exponentiation → inverse QFT → measurement)
yields a phase ≈ *s/r*; continued fractions recover *r*; then *gcd(a^(r/2) ± 1, N)* gives the factors.

**Workflow implemented here**

1. Validate N, handle easy cases (even, prime, perfect power).
2. Pick base *a*; `gcd(a, N) > 1` already reveals a factor.
3. Build and simulate the order-finding circuit.
4. Continued fractions → candidate *r* → **verify** `aʳ mod N = 1`.
5. Retry if *r* is odd or *a^(r/2) ≡ ±1*.
6. Extract factors, verify `p × q = N`, log statistics.
"""
    )
    st.subheader("Worked example from the report: N = 15, a = 2")
    st.code("powers of 2 mod 15: 2, 4, 8, 1  → order r = 4 (even)\n"
            "2^(r/2) = 4 ≢ ±1 (mod 15)\n"
            "gcd(4−1, 15) = 3,  gcd(4+1, 15) = 5   →   15 = 3 × 5")
    st.write("Use the sidebar and press **Run** to try your own N (try 15 with base 2, 21, 35, 91, 143).")

# ----------------------------------------------------------------------------
with tab_fact:
    st.header("Factorization")
    if result is None:
        st.write("Enter N in the sidebar and press **Run Shor's algorithm**.")
    elif result.method == "invalid":
        st.error(result.message)
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("N", result.N)
        c2.metric("Method", result.method)
        c3.metric("Attempts", result.n_attempts)
        c4.metric("Total time (ms)", f"{result.total_seconds * 1000:.1f}")
        if result.success:
            st.success(f"**{result.message}**")
            prod = " × ".join(map(str, result.factors))
            st.write(f"Product check: {prod} = {result.N}")
            st.write("Verification: " + ("✅ every factor is prime and the product equals N" if result.verified else "❌ failed"))
        elif result.method == "prime":
            st.info(result.message)
        else:
            st.error(result.message)
        for note in result.notes:
            st.caption("ℹ️ " + note)
        if result.attempts:
            st.subheader("Attempts")
            st.dataframe([{
                "#": a.index, "N": a.N, "base a": a.a, "gcd(a,N)": a.gcd_a_N,
                "validated r": a.period, "reference order": a.true_order,
                "a^(r/2) mod N": a.x, "status": a.status, "reason": a.reason,
                "qubits": a.qubits,
                "quantum-sim ms": round(a.quantum_seconds * 1000, 1),
            } for a in result.attempts])
        st.caption(f"Backend: {result.backend or 'n/a'} (simulation, not hardware)")

# ----------------------------------------------------------------------------
with tab_circ:
    st.header("Quantum Circuit")
    qa = quantum_attempts()
    if not qa:
        st.write("Run a factorization that reaches the quantum step to see its circuit.")
    else:
        idx = st.selectbox("Attempt", range(len(qa)),
                           format_func=lambda i: f"#{qa[i].index}: N={qa[i].N}, a={qa[i].a}")
        att = qa[idx]
        st.pyplot(draw_matplotlib(att.circuit))
        st.subheader("Stages")
        st.code("\n".join(describe_stages(att.circuit)))
        st.subheader("Resources")
        st.dataframe([att.resources])
        st.caption("Each controlled-U^(2^k) is one exact modular-multiplication block (oracle-level), "
                   "not decomposed into adders/Toffolis — see About for this limitation.")
        with st.expander("Text diagram"):
            st.code(draw_text(att.circuit))

# ----------------------------------------------------------------------------
with tab_meas:
    st.header("Measurement Analysis")
    qa = quantum_attempts()
    if not qa:
        st.write("No quantum attempt to analyse yet.")
    else:
        idx = st.selectbox("Attempt ", range(len(qa)),
                           format_func=lambda i: f"#{qa[i].index}: N={qa[i].N}, a={qa[i].a} → {qa[i].status}",
                           key="meas_attempt")
        att = qa[idx]
        t = att.circuit.n_control
        st.pyplot(plot_histogram(att.counts, t, att.period))
        rows = []
        for y, c in sorted(att.counts.items(), key=lambda kv: -kv[1])[:15]:
            r0 = cu.candidate_period(y, t, att.N)
            rows.append({"y": y, "bitstring": format(y, f"0{t}b"), "shots": c,
                         "phase y/2^t": round(y / 2 ** t, 5),
                         "convergents": ", ".join(str(f) for f in cu.convergents(y, 2 ** t)[:5]) if y else "—",
                         "candidate r": r0,
                         "a^r mod N = 1 ?": (cu.verify_period(att.a, r0, att.N) if r0 else False)})
        st.subheader("Top outcomes → candidate periods")
        st.dataframe(rows)
        st.write(f"Verified candidate periods (shots supporting): `{att.candidate_periods}`  →  "
                 f"chosen r = **{att.period}** (classical reference order = {att.true_order}).")
        st.write(f"Status: **{att.status}** — {att.reason}")
        if result and result.n_attempts > 1:
            st.subheader("Retry history")
            st.dataframe([{"#": a.index, "a": a.a, "r": a.period, "status": a.status, "reason": a.reason}
                          for a in result.attempts])

# ----------------------------------------------------------------------------
with tab_sec:
    st.header("Security Analysis")
    st.markdown(
        """
**RSA** rests on the difficulty of factoring `n = p·q`. Knowing p and q gives φ(n) and hence the private
exponent `d = e⁻¹ mod φ(n)`. Shor's algorithm also solves the discrete-logarithm problem, which underlies
Diffie–Hellman and elliptic-curve cryptography. The threat needs a large, **fault-tolerant** quantum computer;
a 4–8-bit simulator demo says nothing about breaking today's 2048-bit keys.
"""
    )
    st.subheader("Toy-RSA demonstration (tiny keys only)")
    primes = [p for p in range(5, 50) if cu.is_prime(p)]
    c1, c2, c3 = st.columns(3)
    p = c1.selectbox("prime p", primes, index=primes.index(13))
    q = c2.selectbox("prime q", primes, index=primes.index(17))
    msg = c3.number_input("message m", min_value=0, value=42, step=1)
    if st.button("Encrypt, then recover the private key with the Shor simulator"):
        try:
            key = rsa_demo.make_toy_key(p, q)
            if key.n > MAX_N:
                st.error(f"n = {key.n} exceeds the simulator limit {MAX_N}; pick smaller primes.")
            else:
                ct = rsa_demo.encrypt(int(msg), key.n, key.e)
                st.write(f"Public key (n={key.n}, e={key.e}); ciphertext = {ct}")
                out = rsa_demo.break_toy_rsa(key.n, key.e, ct, seed=1)
                if out["recovered"]:
                    st.success(f"Shor simulator factored n = {out['p']} × {out['q']} → "
                               f"private d = {out['d']} → decrypted message = {out['plaintext']}")
                else:
                    st.warning("Could not factor n in the allowed attempts.")
        except ValueError as e:
            st.error(str(e))
    st.subheader("Why large keys are (currently) safe, and why migration still matters")
    rows = rsa_demo.scaling_table()
    st.pyplot(plot_scaling(rows))
    st.dataframe(rows)
    st.caption("Asymptotic scaling only (constants, error correction and hardware overheads ignored).")
    st.subheader("Post-quantum cryptography (NIST)")
    st.dataframe(rsa_demo.PQC_STANDARDS)
    st.markdown("Organizations plan **crypto-agility** and migration now because data encrypted today can be "
                "harvested and decrypted later (“harvest now, decrypt later”).")

# ----------------------------------------------------------------------------
with tab_eval:
    st.header("Evaluation (measured, not assumed)")
    cols = st.columns(3)
    ns = cols[0].multiselect("N values", [15, 21, 33, 35, 55, 77, 91], default=[15, 21, 35])
    runs = cols[1].slider("runs per N", 5, 50, 20)
    ev_shots = cols[2].select_slider("shots", [64, 256, 1024], value=256)
    if st.button("Run evaluation") and ns:
        with st.spinner("Running repeated trials…"):
            sums = [summarize(run_trials(n, runs, ev_shots, seed=7)) for n in ns]
        st.dataframe(sums)
        out_dir = Path("results") / "ui"
        st.image(str(make_charts(sums, out_dir)))
    saved = Path("results/summary.csv")
    if saved.exists():
        st.subheader("Last saved command-line evaluation (results/summary.csv)")
        with open(saved) as f:
            st.dataframe(list(csv.DictReader(f)))
        img = Path("results/evaluation_summary.png")
        if img.exists():
            st.image(str(img))

# ----------------------------------------------------------------------------
with tab_about:
    st.header("About / References")
    st.markdown(
        f"""
**Limitations (honest scope)**

* State-vector simulation: memory doubles per qubit; supported range here is N ≤ {MAX_N} (≤ 24 qubits).
* Controlled modular exponentiation is implemented as exact permutation unitaries (oracle level), not as
  Toffoli/adder networks; reported gate counts therefore count these blocks.
* Simulator timings are **classical** costs and must not be read as quantum performance.
* Real-hardware execution and noise models are future work.

**Environment:** Python {sys.version.split()[0]} on {platform.system()}, Qiskit available: {qiskit_available()}

**References**

1. P. W. Shor (1994), *Algorithms for quantum computation: discrete logarithms and factoring*, FOCS, 124–134. https://doi.org/10.1109/SFCS.1994.365700
2. IBM Quantum, Shor's algorithm tutorial (Qiskit).
3. IBM Quantum, *Fundamentals of Quantum Algorithms: Phase Estimation and Factoring*.
4. NIST, Post-Quantum Cryptography — https://www.nist.gov/pqc
5. NIST FIPS 203 (ML-KEM), FIPS 204 (ML-DSA), FIPS 205 (SLH-DSA).
"""
    )
