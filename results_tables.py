"""Tables shared by results_overview.ipynb and export_results_snapshot.py (computed from stock-level files on Fulton)."""
import datetime as dt

import numpy as np
import polars as pl

SPECS = {"eis_only": ["expected_is_T60"], "eis_iv1m": ["expected_is_T60", "iv_1m"],
         "eis_iv1m_size": ["expected_is_T60", "iv_1m", "log_size"],
         "available_controls": ["expected_is_T60", "iv_1m", "log_size", "ret", "mom", "turnover"]}


def predskew_by_month(matches: pl.DataFrame) -> pl.DataFrame:
    """month, pearson, spearman, n: cross-sectional correlation of our E[is] with Boyer's posted forecast."""
    return (matches.group_by("month").agg(pl.corr("local_expected_is", "posted_expected_is").alias("pearson"),
                                          pl.corr("local_expected_is", "posted_expected_is", method="spearman").alias("spearman"),
                                          pl.len().alias("n")).sort("month"))


def market_excess(signal_file) -> pl.DataFrame:
    """Table 7 regressions with next-month return minus the Fama-French market return (%); same rules as
    run_expected_return_regressions.py. Returns term x model cells 'coef (NW t)'."""
    import statsmodels.api as sm
    import sf_quant.data as sfd
    from project_config import configure_data
    configure_data()
    d = pl.read_parquet(signal_file)
    ff = sfd.load_fama_french(d["month"].min(), d["month"].max().replace(day=28) + dt.timedelta(days=40))
    mkt = (ff.group_by(pl.col("date").dt.truncate("1mo").alias("ret_month"))
             .agg(((1 + pl.col("mkt_rf") + pl.col("rf")).product() - 1).alias("mkt")))
    d = (d.with_columns(pl.col("month").dt.offset_by("1mo").alias("ret_month"))
          .join(mkt, on="ret_month", how="left")
          .with_columns((pl.col("ret_next_pct") - 100 * pl.col("mkt")).alias("xret_next_pct")))
    rows = []
    for model, xs in SPECS.items():
        coefs = []
        for (month,), g in sorted(d.partition_by("month", as_dict=True).items()):
            req = ["xret_next_pct", *xs]
            obs = g.drop_nulls(req).filter(pl.all_horizontal([pl.col(c).is_finite() for c in req]))
            if obs.height < len(xs) + 50:
                continue
            X = sm.add_constant(obs.select(xs).to_numpy(), has_constant="add")
            if np.linalg.matrix_rank(X) < X.shape[1]:
                continue
            coefs.append(sm.OLS(obs["xret_next_pct"].to_numpy(), X).fit().params)
        B = np.array(coefs)
        for j, term in enumerate(["intercept", *xs]):
            x = B[:, j]
            t = sm.OLS(x, np.ones((len(x), 1))).fit(cov_type="HAC", cov_kwds={"maxlags": min(4, len(x) - 1),
                                                                             "use_correction": True}).tvalues[0]
            rows.append({"model": model, "term": term, "coef (NW t)": f"{x.mean():.3f} ({t:.2f})"})
    return pl.DataFrame(rows).pivot(on="model", index="term", values="coef (NW t)").select("term", *SPECS)
