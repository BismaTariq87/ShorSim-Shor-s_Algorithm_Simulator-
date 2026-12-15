"""End-to-end tests of the full pipeline (report section 11 and phase 5)."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import classical_utils as cu
import rsa_demo
from shor_core import MAX_N, ShorSolver


def solve(N, **kw):
    kw.setdefault("seed", 11)
    return ShorSolver(**kw).factor(N)


class TestFactorization(unittest.TestCase):
    def test_15(self):
        r = solve(15, allow_lucky_gcd=False)
        self.assertTrue(r.success and r.verified)
        self.assertEqual(r.factors, [3, 5])
        self.assertEqual(r.method, "quantum")

    def test_15_with_report_base(self):
        r = ShorSolver(seed=11, allow_lucky_gcd=False, shots=512).factor(15, base=2)
        a = r.attempts[0]
        self.assertEqual((a.a, a.period, a.x, a.factors), (2, 4, 4, (3, 5)))

    def test_21(self):
        r = solve(21, allow_lucky_gcd=False)
        self.assertEqual(r.factors, [3, 7])
        self.assertTrue(r.verified)

    def test_12_easy_case(self):
        r = solve(12)
        self.assertEqual(r.factors, [2, 2, 3])
        self.assertEqual(r.method, "classical-easy-case")
        self.assertEqual(r.attempts, [])

    def test_prime_13(self):
        r = solve(13)
        self.assertFalse(r.success)
        self.assertEqual(r.method, "prime")
        self.assertEqual(r.factors, [13])
        self.assertIn("prime", r.message)

    def test_prime_power(self):
        self.assertEqual(solve(27).factors, [3, 3, 3])

    def test_known_failure_N_equals_2p(self):
        """N = 2p can never be split by Shor (a^(r/2) = -1 for every coprime a):
        the controller must give up cleanly with a clear message, not loop or lie."""
        r = ShorSolver(seed=1, max_attempts=4, use_easy_cases=False,
                       allow_lucky_gcd=False).factor(10)
        self.assertFalse(r.success)
        self.assertEqual(r.n_attempts, 4)
        self.assertTrue(all(a.status == "retry" for a in r.attempts))
        self.assertIn("No non-trivial factors", r.message)

    def test_period_validated_never_trusted(self):
        r = solve(21, allow_lucky_gcd=False)
        for a in r.attempts:
            if a.period:
                self.assertEqual(cu.mod_pow(a.a, a.period, a.N), 1)
                self.assertEqual(a.period, a.true_order)

    def test_many_composites_match_trial_division(self):
        sample = [4, 6, 8, 9, 10, 14, 15, 21, 22, 25, 26, 33, 35, 39, 45, 49, 51, 55, 57, 63,
                  65, 77, 85, 91, 95, 111, 119, 121, 133, 143]
        for N in sample:
            r = solve(N, shots=512)
            self.assertTrue(r.success, N)
            self.assertEqual(r.factors, sorted(cu.trial_factor(N)), N)
            self.assertTrue(r.verified, N)

    def test_largest_supported(self):
        N = 247  # 13 x 19, 24 qubits
        r = solve(N, shots=256, allow_lucky_gcd=False)
        self.assertEqual(r.factors, [13, 19])
        self.assertLessEqual(N, MAX_N)

    def test_retry_logic_on_bad_base(self):
        """a=14 mod 15 has r=2 but 14 = -1 -> must be rejected and retried."""
        r = ShorSolver(seed=0, allow_lucky_gcd=False).factor(15, base=14)
        self.assertEqual(r.attempts[0].status, "retry")
        self.assertIn("-1", r.attempts[0].reason)
        self.assertTrue(r.success)
        self.assertGreaterEqual(r.n_attempts, 2)

    def test_seed_reproducible(self):
        a = solve(35, allow_lucky_gcd=False)
        b = solve(35, allow_lucky_gcd=False)
        self.assertEqual([(x.a, x.period) for x in a.attempts], [(x.a, x.period) for x in b.attempts])


class TestRSADemo(unittest.TestCase):
    def test_toy_rsa_roundtrip(self):
        key = rsa_demo.make_toy_key(13, 17)
        ct = rsa_demo.encrypt(42, key.n, key.e)
        self.assertEqual(rsa_demo.decrypt(ct, key.n, key.d), 42)

    def test_shor_recovers_private_key(self):
        key = rsa_demo.make_toy_key(11, 19)
        ct = rsa_demo.encrypt(100, key.n, key.e)
        out = rsa_demo.break_toy_rsa(key.n, key.e, ct, seed=3)
        self.assertTrue(out["recovered"])
        self.assertEqual(out["d"], key.d)
        self.assertEqual(out["plaintext"], 100)

    def test_bad_keys_rejected(self):
        with self.assertRaises(ValueError):
            rsa_demo.make_toy_key(15, 17)
        with self.assertRaises(ValueError):
            rsa_demo.make_toy_key(7, 7)


if __name__ == "__main__":
    unittest.main()
