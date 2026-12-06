"""Training-boundary regressions using synthetic data only."""

import datetime as dt
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import polars as pl

import project_config as C


class TrainingBoundaryTests(unittest.TestCase):
    def test_auxiliary_factor_request_stops_before_holdout(self):
        import skew_lib as L
        import sf_quant.data as sfd

        dates = [dt.date(2019, 12, 30), dt.date(2019, 12, 31)]
        ff = pl.DataFrame({"date": dates, **{c: [0.0, 0.0] for c in
                            ("mkt_rf", "smb", "hml", "rmw", "cma", "rf")}})
        factors = pl.DataFrame({"date": dates, "MOMENTUM": [0.0, 0.0]})
        with patch.object(sfd, "load_fama_french", return_value=ff) as load_ff, \
             patch.object(sfd, "get_factor_names", return_value=["MOMENTUM"]), \
             patch.object(sfd, "load_factors", return_value=factors) as load_factors:
            L.monthly_ff(dates[0], dt.date(2020, 2, 9))
        self.assertEqual(load_ff.call_args.args, (dates[0], C.TRAIN_END))
        self.assertEqual(load_factors.call_args.args, (dates[0], C.TRAIN_END))

    def test_cache_excludes_holdout_and_its_forward_labels(self):
        frame = pl.DataFrame({
            "month": [dt.date(1999, 12, 1), dt.date(2000, 1, 1),
                      dt.date(2019, 11, 1), dt.date(2019, 12, 1), dt.date(2020, 1, 1)],
            "ret_next": [0.1, 0.2, 0.3, 99.0, 88.0],
        })
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.parquet"
            frame.write_parquet(path)
            actual = C.read_training_parquet(path)
        self.assertEqual(actual["month"].to_list(), [dt.date(2000, 1, 1),
                         dt.date(2019, 11, 1), dt.date(2019, 12, 1)])
        self.assertEqual(actual["ret_next"].to_list(), [0.2, 0.3, None])

    def test_holdout_only_request_rejected(self):
        with self.assertRaises(ValueError):
            C.training_range(dt.date(2020, 1, 1), dt.date(2025, 12, 31))


if __name__ == "__main__":
    unittest.main()
