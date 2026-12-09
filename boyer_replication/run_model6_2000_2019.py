"""Andy's model-6 (Barra-sector) quintile backtest extended to 2000-2019 formation months.

Same code and coefficients as run_expected_return_regressions.py + run_quintile_backtest.py; only the formation
window ends 2019-11 instead of 2005-11. Writes to results/model6_2000_2019/ so the paper-window outputs in
results/ are untouched. Months where the model-6 regression was not estimable are still missing.
"""
import datetime as dt
import shutil
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent))
import run_expected_return_regressions as R
import run_quintile_backtest as Q
from build_initial_regressions import OUT
from project_config import configure_data

NEW = OUT / "model6_2000_2019"

if __name__ == "__main__":
    configure_data()
    NEW.mkdir(parents=True, exist_ok=True)
    shutil.copy(OUT / "monthly_coefficients_barra_common_sectors.csv", NEW)   # predict_skew reads it from R.OUT
    R.OUT, R.START, R.END = NEW, dt.date(2000, 1, 1), dt.date(2019, 11, 1)
    R.run()
    Q.OUT, Q.SIGNAL_FILE = NEW, NEW / "expected_skew_next_month_returns.parquet"
    Q.main()
