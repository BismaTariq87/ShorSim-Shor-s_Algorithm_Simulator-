"""Classical helper tests (report tasks 2.1-2.3)."""
import math, os, random, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import classical_utils as cu


class TestNumberTheory(unittest.TestCase):
    def test_gcd_matches_math(self):
        rng = random.Random(1)
        for _ in range(300):
            a, b = rng.randint(0, 10**6), rng.randint(0, 10**6)
            self.assertEqual(cu.gcd(a, b), math.gcd(a, b))

    def test_mod_pow_matches_pow(self):
        rng = random.Random(2)
        for _ in range(300):
            b, e, m = rng.randint(0, 999), rng.randint(0, 999), rng.randint(1, 999)
            self.assertEqual(cu.mod_pow(b, e, m), pow(b, e, m))

    def test_is_prime_matches_trial(self):
        for n in range(0, 2000):
            ref = n > 1 and all(n % d for d in range(2, int(n**0.5) + 1))
            self.assertEqual(cu.is_prime(n), ref, n)

    def test_order_report_example(self):
        self.assertEqual(cu.multiplicative_order(2, 15), 4)      # report section 1.4
        self.assertIsNone(cu.multiplicative_order(3, 15))         # gcd != 1

    def test_perfect_power(self):
        self.assertEqual(cu.perfect_power(27), (3, 3))
        self.assertEqual(cu.perfect_power(49), (7, 2))
        self.assertIsNone(cu.perfect_power(15))
        self.assertIsNone(cu.perfect_power(2))

    def test_easy_cases(self):
        self.assertEqual(cu.easy_case(12)[0], "even")
        self.assertEqual(cu.easy_case(9)[0], "perfect power")
        self.assertIsNone(cu.easy_case(15))

    def test_choose_base_coprime(self):
        rng = random.Random(0)
        for _ in range(50):
            self.assertEqual(math.gcd(cu.choose_base(21, rng, coprime_only=True), 21), 1)


class TestPostProcessing(unittest.TestCase):
    def test_extract_factors_report_example(self):
        self.assertEqual(cu.extract_factors(2, 4, 15), ((3, 5), "ok"))

    def test_extract_failure_modes(self):
        self.assertEqual(cu.extract_factors(2, 3, 7)[1], "period r is odd")
        self.assertEqual(cu.extract_factors(14, 2, 15)[1], "a^(r/2) = -1 (mod N)")
        self.assertEqual(cu.extract_factors(2, None, 15)[0], None)

    def test_candidate_period(self):
        self.assertEqual(cu.candidate_period(64, 8, 15), 4)      # 64/256 = 1/4
        self.assertEqual(cu.candidate_period(192, 8, 15), 4)     # 3/4
        self.assertIsNone(cu.candidate_period(0, 8, 15))

    def test_refine_period_finds_multiple(self):
        # y/2^t = 1/2 for true order 4 -> candidate 2, refine -> 4
        self.assertEqual(cu.refine_period(2, 2, 15), 4)

    def test_convergents_end_at_fraction(self):
        from fractions import Fraction
        self.assertEqual(cu.convergents(192, 256)[-1], Fraction(3, 4))

    def test_validate_factors(self):
        self.assertTrue(cu.validate_factors(15, [3, 5]))
        self.assertFalse(cu.validate_factors(15, [1, 15]))
        self.assertFalse(cu.validate_factors(15, [3, 4]))
        self.assertFalse(cu.validate_factors(15, [15]))


if __name__ == "__main__":
    unittest.main()
