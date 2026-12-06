"""Why does a signal with IC ~0.03 earn nothing in the fund book? Diagnostics for one horizon T.

Signal level (needs build_signal.py output):
  1. anatomy       cross-sectional rank corr of the score with its ingredients; month-to-month persistence
  2. ic_decay      IC against the return k = 1, 2, 3, 6, 12 months ahead (how fast the signal dies)
  3. ic_buckets    IC inside size and 1-month-IVOL terciles (where the predictive power lives)
  4. signals       IC and quintile spreads for score, score_is (raw lagged skew), score_iv1m, score_ex_ivol
  5. beta_neutral  VW expected-skew spread with the short leg scaled to the long leg's beta

Book level (needs run_backtest.py output; every results/weights_T{T}_*.parquet found, variants included):
  6. books         turnover, gross leverage, ex-ante vs realized TE, gross/net IR, break-even cost
  7. by_quintile   where the active weight and the active return sit, by expected-skew quintile and size tercile
  8. attribution   active return = Barra factor part (X'h)'f + specific part h'e + other, split into style /
                   industry / country, with the biggest style bets (--no-attrib skips the exposure loads)

Writes results/diag_T{T}_<section>.csv and prints every table.

    python diagnostics.py --T 60
"""

import argparse
import datetime as dt
from pathlib import Path

import numpy as np
import polars as pl

import skew_lib as L

SIGNALS = ["score", "score_is", "score_iv1m", "score_ex_ivol"]


def show(title: str, df: pl.DataFrame, out: Path, name: str) -> None:
    print(f"\n=== {title} ===")
    print(df)
    df.write_csv(out / name)


def tercile(col: str) -> pl.Expr:
    rank = pl.col(col).rank("ordinal").over("month")
    return ((rank - 1) * 3 // pl.col(col).count().over("month") + 1).cast(pl.Int8)


def quintile(col: str) -> pl.Expr:
    rank = pl.col(col).rank("ordinal").over("month")
    return ((rank - 1) * 5 // pl.col(col).count().over("month") + 1).cast(pl.Int8)


def t_stat(s: pl.Series) -> float:
    s = s.drop_nulls().drop_nans()
    return round(s.mean() / s.std() * s.len() ** 0.5, 2) if s.len() > 2 else float("nan")


# ---------------------------------------------------------------- signal level

def anatomy(sig: pl.DataFrame) -> pl.DataFrame:
    s = sig.with_columns(pl.col("market_cap").log().alias("log_mcap"))
    rows = []
    for c in ["E_skew", "is", "iv", "iv_1m", "mom", "log_mcap", "predicted_beta", "score_is"]:
        r = s.drop_nulls(["score", c]).group_by("month").agg(pl.corr("score", c, method="spearman").alias("r"))["r"]
        rows.append({"ingredient": c, "mean_rank_corr_with_score": round(r.mean(), 3)})
    # persistence: rank corr of each score with its own value last month (low = high turnover)
    for c in ["score", "score_is", "score_iv1m"]:
        prev = s.select("barrid", pl.col("month").dt.offset_by("1mo"), pl.col(c).alias("_prev"))
        r = (s.select("barrid", "month", c).join(prev, on=["barrid", "month"])
             .drop_nulls().group_by("month").agg(pl.corr(c, "_prev", method="spearman").alias("r"))["r"])
        rows.append({"ingredient": f"{c} vs its own value at t-1", "mean_rank_corr_with_score": round(r.mean(), 3)})
    return pl.DataFrame(rows)


def ic_decay(sig: pl.DataFrame, panel: pl.DataFrame) -> pl.DataFrame:
    rows = []
    for k in [1, 2, 3, 6, 12]:
        fwd = panel.select("barrid", pl.col("month").dt.offset_by(f"-{k}mo"), pl.col("ret").alias("_fwd"))
        s = sig.join(fwd, on=["barrid", "month"], how="left")
        row = {"months_ahead": k}
        for c in ["score", "score_is"]:
            ic = s.drop_nulls([c, "_fwd"]).group_by("month").agg(pl.corr(c, "_fwd", method="spearman").alias("ic"))["ic"]
            row[f"{c}_ic"], row[f"{c}_t"] = round(ic.mean(), 4), t_stat(ic)
        rows.append(row)
    return pl.DataFrame(rows)


def ic_buckets(sig: pl.DataFrame) -> pl.DataFrame:
    s = sig.drop_nulls(["score", "ret_next", "market_cap", "iv_1m"]).with_columns(
        tercile("market_cap").alias("size_t"), tercile("iv_1m").alias("ivol_t"))
    rows = []
    for by, label in [("size_t", "size tercile (1 = small)"), ("ivol_t", "1m IVOL tercile (1 = low)")]:
        for b in [1, 2, 3]:
            g = s.filter(pl.col(by) == b)
            for c in ["score", "score_is"]:
                ic = g.drop_nulls(c).group_by("month").agg(pl.corr(c, "ret_next", method="spearman").alias("ic"))["ic"]
                rows.append({"bucket": label, "tercile": b, "signal": c, "mean_ic": round(ic.mean(), 4), "t": t_stat(ic),
                             "share_of_cap_%": round(100 * g["market_cap"].sum() / s["market_cap"].sum(), 1)})
    return pl.DataFrame(rows)


def signal_table(sig: pl.DataFrame, ff: pl.DataFrame) -> pl.DataFrame:
    rows = []
    for c in SIGNALS:
        st = L.ic_stats(L.monthly_ic(sig, c))
        neg = sig.with_columns((-pl.col(c)).alias("_neg"))  # quintile_sorts puts the LOW value in q1
        row = {"signal": c, "mean_ic": st["mean_ic"], "ic_t": st["t_stat"]}
        for vw in (True, False):
            q = L.quintile_sorts(neg, "_neg", value_weighted=vw)
            a = L.alpha_table(q, ff, ["spread"]).row(0, named=True)
            w = "VW" if vw else "EW"
            row |= {f"{w}_spread_%": a["mean_%"], f"{w}_t": a["t_mean"],
                    f"{w}_ff5mom_alpha_%": a["ff5_mom_alpha_%"], f"{w}_ff5mom_t": a["ff5_mom_t"]}
        rows.append(row)
    return pl.DataFrame(rows)


def beta_neutral_spread(sig: pl.DataFrame, ff: pl.DataFrame) -> pl.DataFrame:
    """VW q1 - (beta_q1 / beta_q5) * q5 on E_skew, betas = VW Barra predicted beta at t (known ex ante)."""
    s = sig.drop_nulls(["E_skew", "ret_next", "market_cap", "predicted_beta"]).with_columns(quintile("E_skew").alias("q"))
    vw = lambda c: (pl.col("market_cap") * pl.col(c)).sum() / pl.col("market_cap").sum()
    p = (s.filter(pl.col("q").is_in([1, 5])).group_by("month", "q").agg(vw("ret_next").alias("r"), vw("predicted_beta").alias("b"))
         .pivot(on="q", index="month", values=["r", "b"]).sort("month"))
    p = p.with_columns((pl.col("r_1") - pl.col("r_5")).alias("spread"),
                       (pl.col("r_1") - pl.col("b_1") / pl.col("b_5") * pl.col("r_5")).alias("spread_beta_neutral"),
                       pl.col("month").dt.offset_by("1mo"))
    tab = L.alpha_table(p.select("month", "spread", "spread_beta_neutral"), ff, ["spread", "spread_beta_neutral"])
    return tab.with_columns(pl.lit(round(p["b_1"].mean(), 2)).alias("avg_beta_q1"), pl.lit(round(p["b_5"].mean(), 2)).alias("avg_beta_q5"))


# ---------------------------------------------------------------- book level

def book_summary(tag: str, weights: pl.DataFrame, data: pl.DataFrame) -> dict:
    m = L.monthly_active(weights, data)
    g, n = m["gross"], m["net"]
    to = m["turnover"].mean()
    return {"book": tag, "months": m.height, "avg_turnover": round(to, 2), "avg_gross_lev": round(m["gross_lev"].mean(), 2),
            "exante_te_%": round(100 * m["active_risk"].mean(), 2), "realized_te_%": round(100 * g.std() * 12**0.5, 2),
            "gross_ann_%": round(100 * 12 * g.mean(), 2), "gross_IR": round(g.mean() / g.std() * 12**0.5, 2),
            "net_ann_%": round(100 * 12 * n.mean(), 2), "net_IR": round(n.mean() / n.std() * 12**0.5, 2),
            "breakeven_cost_bps": round(1e4 * g.mean() / to, 1) if to > 0 else None}


def by_bucket(tag: str, weights: pl.DataFrame, data: pl.DataFrame, sig: pl.DataFrame) -> pl.DataFrame:
    lab = (sig.drop_nulls(["E_skew", "market_cap"])
           .with_columns(quintile("E_skew").alias("eskew_q"), tercile("market_cap").alias("size_t"))
           .select(pl.col("month_end").alias("date"), "barrid", "eskew_q", "size_t"))
    w = (weights.join(data.select("date", "barrid", "ret_next"), on=["date", "barrid"], how="left")
         .join(lab, on=["date", "barrid"], how="left")
         .filter(pl.col("ret_next").is_not_null().any().over("date")))  # drop the unrealized last month
    out = []
    for by, label in [("eskew_q", "E_skew quintile (1 = low skew)"), ("size_t", "size tercile (1 = small)")]:
        t = (w.with_columns(pl.col(by).cast(pl.String).fill_null("unscored").alias("bucket"))
             .group_by("date", "bucket")
             .agg(pl.col("weight").sum().alias("net_h"), pl.col("weight").abs().sum().alias("abs_h"),
                  (pl.col("weight") * pl.col("ret_next").fill_null(0)).sum().alias("contrib"))
             .with_columns((pl.col("abs_h") / pl.col("abs_h").sum().over("date")).alias("gross_share"))
             .group_by("bucket")
             .agg((100 * pl.col("net_h").mean()).round(2).alias("avg_net_active_w_%"),
                  (100 * pl.col("gross_share").mean()).round(1).alias("share_of_gross_%"),
                  (1200 * pl.col("contrib").mean()).round(2).alias("return_contrib_ann_%"),
                  pl.col("contrib").map_batches(lambda s: pl.Series([t_stat(s)]), returns_scalar=True).alias("t"))
             .sort("bucket"))
        out.append(t.with_columns(pl.lit(tag).alias("book"), pl.lit(label).alias("grouping")))
    return pl.concat(out).select("book", "grouping", "bucket", pl.exclude("book", "grouping", "bucket"))


def attribution(books: dict[str, pl.DataFrame], data: pl.DataFrame, panel: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Per book and month: factor part sum_k (X'h)_k f_k(t+1), specific part sum_i h_i e_i(t+1) with e = sum of
    next month's daily Barra specific returns, other = gross - factor - specific (compounding, missing names)."""
    import sf_quant.data as sfd

    styles, sectors = set(sfd.get_factor_names("style")), set(sfd.get_factor_names("sector"))
    dates = sorted({d for w in books.values() for d in w["date"].unique().to_list()})
    first, last = min(dates), max(dates) + dt.timedelta(days=40)
    first, last = L.training_range(first, last)
    fr = sfd.load_factors(first, last)
    fnames = [c for c in fr.columns if c != "date"]
    f_m = (fr.group_by(pl.col("date").dt.truncate("1mo").alias("month"))
           .agg([(pl.col(c).truediv(100).fill_null(0).log1p().sum().exp() - 1) for c in fnames]))
    spec = panel.select("barrid", pl.col("month").dt.offset_by("-1mo"), pl.col("s1").alias("spec_next"))
    spec = (panel.select("barrid", "month", pl.col("month_end").alias("date")).join(spec, on=["barrid", "month"])
            .select("date", "barrid", "spec_next"))

    month_rows, exp_rows = [], []
    for i, d in enumerate(dates, 1):
        X = sfd.load_exposures_by_date(d)
        fac = [c for c in fnames if c in X.columns]
        nxt_month = (dt.date(d.year, d.month, 1) + dt.timedelta(days=32)).replace(day=1)
        frow = f_m.filter(pl.col("month") == nxt_month)
        if frow.is_empty():
            continue
        f = frow.select(fac).row(0)
        for tag, w in books.items():
            wd = w.filter(pl.col("date") == d)
            if wd.is_empty():
                continue
            j = wd.join(X.select("barrid", *fac), on="barrid", how="left").fill_null(0.0)
            xh = j.select([(pl.col("weight") * pl.col(c)).sum().alias(c) for c in fac]).row(0)
            contrib = dict(zip(fac, (e * r for e, r in zip(xh, f))))
            g = wd.join(data.select("date", "barrid", "ret_next"), on=["date", "barrid"], how="left")
            gross = float((g["weight"] * g["ret_next"].fill_null(0)).sum())
            sp = wd.join(spec, on=["date", "barrid"], how="left")
            specific = float((sp["weight"] * sp["spec_next"].fill_null(0)).sum())
            month_rows.append({"book": tag, "date": d, "gross": gross, "specific": specific,
                               "style": sum(v for k, v in contrib.items() if k in styles),
                               "industry": sum(v for k, v in contrib.items() if k in sectors),
                               "country": sum(v for k, v in contrib.items() if k not in styles and k not in sectors)})
            exp_rows += [{"book": tag, "date": d, "factor": k, "exposure": e, "contrib": contrib[k]}
                         for k, e in zip(fac, xh) if k in styles]
        if i % 24 == 0 or i == len(dates):
            print(f"  attribution: {i}/{len(dates)} dates", flush=True)

    m = pl.DataFrame(month_rows).with_columns(
        (pl.col("style") + pl.col("industry") + pl.col("country")).alias("factor_total"))
    m = m.with_columns((pl.col("gross") - pl.col("factor_total") - pl.col("specific")).alias("other"))
    parts = ["gross", "factor_total", "style", "industry", "country", "specific", "other"]
    summ = m.group_by("book").agg(
        *[(1200 * pl.col(c).mean()).round(2).alias(f"{c}_ann_%") for c in parts],
        *[pl.col(c).map_batches(lambda s: pl.Series([t_stat(s)]), returns_scalar=True).alias(f"{c}_t")
          for c in ["factor_total", "specific"]]).sort("book")
    bets = (pl.DataFrame(exp_rows).group_by("book", "factor")
            .agg(pl.col("exposure").mean().round(3).alias("avg_active_exposure"),
                 (1200 * pl.col("contrib").mean()).round(2).alias("contrib_ann_%"))
            .with_columns(pl.col("contrib_ann_%").abs().rank("ordinal", descending=True).over("book").alias("_r"))
            .filter(pl.col("_r") <= 8).drop("_r").sort("book", "contrib_ann_%"))
    return summ, bets


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--T", type=int, default=60)
    parser.add_argument("--resid", choices=L.RESIDS, default="barra", help="which signal (tag T{T} or T{T}_ff3)")
    parser.add_argument("--out", default=L.RESULTS_DIR)
    parser.add_argument("--no-attrib", action="store_true", help="skip the Barra factor attribution")
    args = parser.parse_args()
    out, T = Path(args.out), args.T
    tg = L.tag(T, args.resid)
    pl.Config.set_tbl_cols(20).set_tbl_width_chars(220).set_tbl_rows(60)

    sig = L.add_alt_scores(L.read_training_parquet(out / f"signal_{tg}.parquet"))
    panel = L.read_training_parquet(out / "panel.parquet")
    ff_path = out / "ff_monthly.parquet"
    ff = L.read_training_parquet(ff_path) if ff_path.exists() else None
    if ff is None or ff["month"].min() > sig["month"].min():
        ff = L.monthly_ff(sig["month_end"].min(), sig["month_end"].max() + dt.timedelta(days=40))
        ff.write_parquet(ff_path)

    p = f"diag_{tg}_"
    show("1. signal anatomy: rank corr with score (score = -z(E_skew)); persistence", anatomy(sig), out, p + "anatomy.csv")
    show("2. IC decay: return k months ahead", ic_decay(sig, panel), out, p + "ic_decay.csv")
    show("3. IC inside size / IVOL terciles", ic_buckets(sig), out, p + "ic_buckets.csv")
    show("4. alternative signals: IC and q1-q5 spreads (q1 = best score), % per month", signal_table(sig, ff), out, p + "signals.csv")
    show("5. VW expected-skew spread, raw vs beta-neutral, % per month", beta_neutral_spread(sig, ff), out, p + "beta_neutral.csv")

    others = [f"{tg}_{r}" for r in L.RESIDS if r != "barra"]  # keep T60_ff3_* books out of the T60 run
    books = {f.stem.removeprefix("weights_"): L.read_training_parquet(f) for f in sorted(out.glob(f"weights_{tg}_*.parquet"))
             if not any(f.stem.removeprefix("weights_").startswith(o) for o in others)}
    if not books:
        print(f"\nno results/weights_{tg}_*.parquet yet: run run_backtest.py for book diagnostics")
        return
    data = L.backtest_input(sig, panel)  # ret_next and benchmark per (date, barrid); identical for every variant
    show("6. book summary (annualized; break-even = gross return / turnover)",
         pl.DataFrame([book_summary(t, w, data) for t, w in books.items()]), out, p + "books.csv")
    show("7. where the active weight and return sit", pl.concat([by_bucket(t, w, data, sig) for t, w in books.items()]),
         out, p + "by_bucket.csv")
    if not args.no_attrib:
        summ, bets = attribution(books, data, panel)
        show("8a. attribution of gross active return, % per year", summ, out, p + "attribution.csv")
        show("8b. biggest style bets: average active exposure and return contribution", bets, out, p + "style_bets.csv")


if __name__ == "__main__":
    main()
