"""Quantum circuit / simulator tests."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import classical_utils as cu
import quantum_circuit as qcm


class TestCircuit(unittest.TestCase):
    def test_register_sizes(self):
        c = qcm.build_order_finding_circuit(15, 2)
        self.assertEqual((c.n_work, c.n_control, c.n_qubits), (4, 8, 12))
        c = qcm.build_order_finding_circuit(21, 2)
        self.assertEqual((c.n_work, c.n_control), (5, 10))

    def test_rejects_non_coprime_base(self):
        with self.assertRaises(ValueError):
            qcm.build_order_finding_circuit(15, 3)

    def test_qubit_limit(self):
        with self.assertRaises(ValueError):
            qcm.build_order_finding_circuit(1000, 3)

    def test_resource_counts(self):
        r = qcm.build_order_finding_circuit(15, 2).resources()
        self.assertEqual(r["controlled_modmult_blocks"], 8)
        self.assertEqual(r["controlled_phase"], 8 * 7 // 2)
        self.assertEqual(r["swap"], 4)

    def test_gate_level_iqft_equals_fft(self):
        for N, a in ((15, 2), (21, 2), (15, 7)):
            c = qcm.build_order_finding_circuit(N, a)
            p1 = qcm.StatevectorSimulator(c, fast_iqft=True).probabilities()
            p2 = qcm.StatevectorSimulator(c, fast_iqft=False).probabilities()
            self.assertLess(np.abs(p1 - p2).max(), 1e-12)

    def test_probabilities_normalised(self):
        c = qcm.build_order_finding_circuit(21, 2)
        self.assertAlmostEqual(qcm.StatevectorSimulator(c).probabilities().sum(), 1.0, places=9)

    def test_peaks_at_multiples_of_2t_over_r(self):
        """For N=15, a=2 (r=4) all probability sits on y = s*2^t/4, s=0..3."""
        c = qcm.build_order_finding_circuit(15, 2)
        p = qcm.StatevectorSimulator(c).probabilities()
        peaks = {0, 64, 128, 192}
        self.assertAlmostEqual(sum(p[i] for i in peaks), 1.0, places=9)
        for i in peaks:
            self.assertAlmostEqual(p[i], 0.25, places=9)

    def test_order_not_dividing_2t_has_spread_peaks(self):
        """N=21, a=2 (r=6): the top outcomes must be near s*2^t/6."""
        c = qcm.build_order_finding_circuit(21, 2)
        p = qcm.StatevectorSimulator(c).probabilities()
        T = 2 ** c.n_control
        top = np.argsort(p)[::-1][:6]
        for y in top:
            dist = min(abs(y - s * T / 6) for s in range(6))
            self.assertLess(dist, 1.0)
        self.assertGreater(p[top].sum(), 0.75)

    def test_sampling_reproducible(self):
        c = qcm.build_order_finding_circuit(15, 2)
        a = qcm.run_builtin(c, 500, seed=5).counts
        b = qcm.run_builtin(c, 500, seed=5).counts
        self.assertEqual(a, b)
        self.assertEqual(sum(a.values()), 500)

    def test_drawings(self):
        c = qcm.build_order_finding_circuit(15, 2)
        self.assertIn("N=15", qcm.draw_text(c))
        fig = qcm.draw_matplotlib(c)
        self.assertIsNotNone(fig)

    @unittest.skipUnless(qcm.qiskit_available(), "qiskit / qiskit-aer not installed")
    def test_qiskit_backend_agrees(self):
        c = qcm.build_order_finding_circuit(15, 2)
        counts = qcm.run_qiskit(c, 1024, seed=3).counts
        self.assertEqual(set(counts) - {0, 64, 128, 192}, set())


if __name__ == "__main__":
    unittest.main()
