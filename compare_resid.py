"""FF3 residuals (the paper's definition) vs Barra specific returns: same stocks, months and pipeline,
only the residual used for idiosyncratic skewness/vol changes. Needs signal/coefs for both
(build_signal.py --resid barra and --resid ff3).

  1. moments      median is, corr(is, iv), persistence corr(is_t, is_{t-T}) (paper Table 1 / 2 anchors)
  2. agreement    cross-sectional rank corr of the two definitions (is, iv, E_skew) on the same stock-months
  3. regression   adj R2, average coefficients and share of months with the paper's sign (Table 2 model 6)
  4. sorts        q1 - q5 on E_skew and on lagged is: VW/EW mean, FF3 and FF5+mom alpha (Table 3)
  5. ics          monthly rank IC of score and score_ex_ivol

Writes results/compare_resid_T{T}_sorts.csv and _ics.csv and prints every table.

    python compare_resid.py --T 60
"""

import argparse
import datetime as dt
from pathlib import Path

import polars as pl

import skew_lib as L

PAPER_SIGN = {"b_is": 1, "b_iv": 1, "b_mom": -1, "b_small": 1, "b_medium": 1}


def spearman_by_month(df: pl.DataFrame, a: str, b: str) -> float:
    return df.drop_nulls([a, b]).group_by("month").agg(pl.corr(a, b, method="spearman").alias("r"))["r"].mean()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--T", type=int, default=60)
    parser.add_argument("--out", default=L.RESULTS_DIR)
    args = parser.parse_args()
    out, T = Path(args.out), args.T
    pl.Config.set_tbl_cols(20).set_tbl_width_chars(220).set_tbl_rows(40)

    sigs = {r: L.add_alt_scores(L.read_training_parquet(out / f"signal_{L.tag(T, r)}.parquet")) for r in L.RESIDS}
    coefs = {r: L.read_training_parquet(out / f"coefs_{L.tag(T, r)}.parquet") for r in L.RESIDS}
    first = min(s["month_end"].min() for s in sigs.values())
    last = max(s["month_end"].max() for s in sigs.values()) + dt.timedelta(days=40)
    ff_path = out / "ff_monthly.parquet"
    ff = L.read_training_parquet(ff_path) if ff_path.exists() else None
    if ff is None or ff["month"].min() > min(s["month"].min() for s in sigs.values()):
        ff = L.monthly_ff(first, last)
        ff.write_parquet(ff_path)

    # common months only, so the comparison is not a sample-period difference
    months = set(sigs["barra"]["month"].unique()) & set(sigs["ff3"]["month"].unique())
    sigs = {r: s.filter(pl.col("month").is_in(list(months))) for r, s in sigs.items()}
    coefs = {r: c.filter(pl.col("month").is_in(list(months))) for r, c in coefs.items()}
    print(f"T={T}: {len(months)} common months, {min(months)} -> {max(months)}")

    rows = []
    for r, s in sigs.items():
        lag = s.select("barrid", pl.col("month").dt.offset_by(f"{T}mo"), pl.col("is").alias("is_lag"))
        sl = s.join(lag, on=["barrid", "month"], how="left")
        rows.append({"resid": r, "median_is": round(s["is"].median(), 3), "median_iv_daily": round(s["iv"].median(), 4),
                     "corr_is_iv": round(spearman_by_month(s, "is", "iv"), 3),
                     "persistence_is_t_vs_t-T": round(spearman_by_month(sl, "is", "is_lag"), 3),
                     "corr_E_skew_is": round(spearman_by_month(s, "E_skew", "is"), 3)})
    print("\n=== 1. moments (paper: median is 0.549, corr(is, iv) 0.356); rank corrs are monthly averages ===")
    print(pl.DataFrame(rows))

    both = sigs["barra"].select("month", "barrid", "is", "iv", "E_skew").join(
        sigs["ff3"].select("month", "barrid", "is", "iv", "E_skew"), on=["month", "barrid"], suffix="_ff3")
    print("\n=== 2. agreement between definitions (monthly rank corr, same stock-months) ===")
    print(pl.DataFrame([{"variable": c, "rank_corr": round(spearman_by_month(both, c, f"{c}_ff3"), 3)}
                        for c in ["is", "iv", "E_skew"]]))

    rows = []
    for r, c in coefs.items():
        row = {"resid": r, "months": c.height, "adj_r2": round(c["adj_r2"].mean(), 3)}
        for b, sign in PAPER_SIGN.items():
            row[b] = round(c[b].mean(), 4)
            row[f"{b}_paper_sign_%"] = round(100 * ((c[b] * sign) > 0).mean())
        rows.append(row)
    print("\n=== 3. skewness regression (paper Table 2 model 6: adj R2 0.152, signs is+ iv+ mom- small+ medium+) ===")
    print(pl.DataFrame(rows))

    rows = []
    for r, s in sigs.items():
        for model, col in [("expected_skew", "E_skew"), ("lagged_skew_only", "is")]:
            for vw in (True, False):
                a = L.alpha_table(L.quintile_sorts(s, col, value_weighted=vw), ff, ["spread"]).row(0, named=True)
                rows.append({"resid": r, "sort": model, "weight": "VW" if vw else "EW", "mean_%": a["mean_%"],
                             "t": a["t_mean"], "ff3_alpha_%": a["ff3_alpha_%"], "ff3_t": a["ff3_t"],
                             "ff5mom_alpha_%": a["ff5_mom_alpha_%"], "ff5mom_t": a["ff5_mom_t"]})
    sorts = pl.DataFrame(rows).sort("sort", "weight", "resid")
    print("\n=== 4. q1 - q5 spreads, % per month (paper VW expected skew: 0.67 raw, 1.00 FF3) ===")
    print(sorts)

    rows = []
    for r, s in sigs.items():
        for col in ["score", "score_ex_ivol", "score_is"]:
            st = L.ic_stats(L.monthly_ic(s, col))
            rows.append({"resid": r, "signal": col, **st})
    ics = pl.DataFrame(rows).sort("signal", "resid")
    print("\n=== 5. monthly rank IC ===")
    print(ics)

    sorts.with_columns(pl.lit("sort").alias("table")).write_csv(out / f"compare_resid_T{T}_sorts.csv")
    ics.write_csv(out / f"compare_resid_T{T}_ics.csv")


if __name__ == "__main__":
    main()
