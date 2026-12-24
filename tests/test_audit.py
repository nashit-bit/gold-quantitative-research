import csv
import tempfile
import unittest
from pathlib import Path

import numpy as np

from audit import (BASELINE_RISK, ROOT, bootstrap, circular_indices, equity_path,
                   load_returns, metrics, omit_best, path_stats)


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.months, cls.r = load_returns(ROOT / "data/returns.csv")

    def test_frozen_public_ledger(self):
        self.assertEqual(len(self.r), 3911)
        self.assertEqual((self.months[0], self.months[-1]), ("2010-06", "2026-06"))
        m = metrics(self.r, BASELINE_RISK)
        self.assertAlmostEqual(m["net_r"], 796.3292403069291, places=8)
        self.assertAlmostEqual(m["mean_r"], .20361269248451272, places=10)
        self.assertAlmostEqual(m["win_rate_pct"], 51.649194579391455, places=8)
        self.assertAlmostEqual(m["profit_factor"], 1.4477519673861885, places=8)
        self.assertAlmostEqual(m["max_drawdown_pct"], -19.14, places=2)
        self.assertAlmostEqual(m["cagr_pct"], 48.53, places=2)
        self.assertEqual(m["max_loss_streak"], 9)

    def test_omission_matches_report(self):
        result = metrics(omit_best(self.r, 41), BASELINE_RISK)
        self.assertEqual(result["trades"], 3870)
        self.assertAlmostEqual(result["net_r"], 396.09, places=2)
        self.assertAlmostEqual(result["max_drawdown_pct"], -29.05, places=2)
        self.assertAlmostEqual(metrics(omit_best(self.r, 100), BASELINE_RISK)["net_r"], 123.77, places=2)
        self.assertAlmostEqual(metrics(omit_best(self.r, 150), BASELINE_RISK)["net_r"], -35.55, places=2)

    def test_removal_retains_order_and_ties(self):
        r = np.array([2., -1., 2., 1.])
        np.testing.assert_array_equal(omit_best(r, 1), [-1, 2, 1])
        with self.assertRaises(ValueError):
            omit_best(r, 4)

    def test_drawdown_includes_starting_equity(self):
        r = np.array([-1., 2., -1.])
        np.testing.assert_allclose(equity_path(r, .1), [1, .9, 1.08, .972])
        self.assertAlmostEqual(metrics(r, .1)["max_drawdown_pct"], -10)

    def test_no_loss_profit_factor_is_undefined(self):
        self.assertIsNone(metrics(np.array([1., 0.]), .01)["profit_factor"])

    def test_insolvent_path_rejected(self):
        with self.assertRaises(ValueError):
            metrics(np.array([-2.]), .5)

    def test_invalid_schema_sequence_month_nonfinite(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ledger.csv"
            for raw in [
                "sequence,exit_month_utc,return_r,extra\n1,2020-01,1,x\n",
                "sequence,exit_month_utc,return_r\n2,2020-01,1\n",
                "sequence,exit_month_utc,return_r\n1,2020-13,1\n",
                "sequence,exit_month_utc,return_r\n1,2020-01,nan\n",
                "sequence,exit_month_utc,return_r\n1,2020-02,1\n2,2020-01,2\n",
            ]:
                p.write_text(raw)
                with self.assertRaises(ValueError):
                    load_returns(p)

    def test_circular_block_preserves_local_sequence(self):
        x = circular_indices(np.random.default_rng(12), 10, 7, 3)
        self.assertEqual(x.shape, (10, 7))
        self.assertTrue((x >= 0).all() and (x < 7).all())
        self.assertTrue(((x[:, 1] - x[:, 0]) % 7 == 1).all())
        self.assertTrue(((x[:, 2] - x[:, 1]) % 7 == 1).all())

    def test_vectorized_path_matches_single_path(self):
        r = np.array([-1., 2., -1.])
        cagr, dd = path_stats(r[None, :], .1)
        single = metrics(r, .1)
        self.assertAlmostEqual(cagr[0], single["cagr_pct"])
        self.assertAlmostEqual(dd[0], -single["max_drawdown_pct"])

    def test_bootstrap_is_seeded_and_bounded(self):
        a = bootstrap(self.r, BASELINE_RISK, 40, seed=123)
        b = bootstrap(self.r, BASELINE_RISK, 40, seed=123)
        self.assertEqual(a, b)
        for row in a:
            self.assertGreaterEqual(row["max_drawdown_p95_pct"], 0)
            self.assertLessEqual(row["max_drawdown_p95_pct"], 100)
            self.assertEqual(row["iterations"], 40)


if __name__ == "__main__":
    unittest.main()
