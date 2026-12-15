"""Input-validation tests (report section 11 table)."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from classical_utils import InputValidationError, parse_and_validate
from shor_core import MAX_N, ShorSolver


class TestValidation(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_and_validate("15"), 15)
        self.assertEqual(parse_and_validate(" 21 "), 21)
        self.assertEqual(parse_and_validate(15.0), 15)

    def test_rejects_zero_one_negative(self):
        for bad in (0, 1, -7, "0", "1", "-3"):
            with self.assertRaises(InputValidationError, msg=repr(bad)):
                parse_and_validate(bad)

    def test_rejects_non_integer(self):
        for bad in ("abc", "15.5", "", "  ", None, 3.7, True, [15], "1e3"):
            with self.assertRaises(InputValidationError, msg=repr(bad)):
                parse_and_validate(bad)

    def test_limit(self):
        with self.assertRaises(InputValidationError):
            parse_and_validate(MAX_N + 1, max_n=MAX_N)

    def test_solver_reports_errors_cleanly(self):
        for bad in (1, 0, "abc", "15.5", MAX_N + 1):
            r = ShorSolver(seed=0).factor(bad)
            self.assertFalse(r.success)
            self.assertEqual(r.method, "invalid")
            self.assertTrue(r.message)
            self.assertEqual(r.attempts, [])


if __name__ == "__main__":
    unittest.main()
