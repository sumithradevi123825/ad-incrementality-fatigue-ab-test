"""
Creative & Landing Page A/B Testing Analysis Pipeline
Dataset: Kaggle Marketing A/B Testing (marketing_AB.csv, 588,101 users)

Computes:
1. Data integrity, Sample Ratio & Covariate Balance audits
2. Overall A/B hypothesis testing (two-proportion z-test, Chi-square, Wilson CIs)
3. Minimum Detectable Effect (MDE) & Sample Size / Power matrices (96/4 vs 50/50)
4. Confounding check: Mantel-Haenszel stratification & Logistic G-computation ATE
5. Creative fatigue / diminishing returns across impression frequency buckets & cap waste
6. Dayparting efficiency (Day of Week, Time Block, Hour, Day x Hour) with Holm-Bonferroni adjustment
7. Verification of SQL queries against SQLite + export of CSV/JSON summaries & 3 executive charts
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import brentq
from sklearn.linear_model import LogisticRegression

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "marketing_AB.csv"
SQL_PATH = BASE_DIR / "sql" / "ab_testing_analysis.sql"
OUT_DIR = BASE_DIR / "outputs"

DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
Z_95 = stats.norm.ppf(0.975)

FREQ_BINS = [0, 5, 10, 20, 30, 50, 75, 100, 125, 150, 200, 300, 10_000]
FREQ_LABELS = [
    "01-05", "06-10", "11-20", "21-30", "31-50", "51-75",
    "76-100", "101-125", "126-150", "151-200", "201-300", "301+",
]

REGIME_BINS = [0, 30, 125, 200, 10_000]
REGIME_LABELS = ["01-30 (Sub-Threshold)", "31-125 (Sweet Spot)", "126-200 (Fatigue Onset)", "201+ (Saturated)"]


def wilson_ci(successes: int, trials: int, z: float = Z_95) -> tuple[float, float]:
    """Return 95% Wilson score confidence interval (low, high) for a binomial proportion."""
    if trials == 0:
        return (0.0, 0.0)
    p = successes / trials
    denom = 1.0 + (z ** 2) / trials
    center = (p + (z ** 2) / (2.0 * trials)) / denom
    half_width = (z / denom) * np.sqrt((p * (1.0 - p) / trials) + (z ** 2) / (4.0 * trials ** 2))
    return (max(0.0, center - half_width), min(1.0, center + half_width))


def holm_bonferroni(pvals: list[float]) -> list[float]:
    """Return Holm-Bonferroni adjusted p-values preserving original order."""
    m = len(pvals)
    indexed = sorted(enumerate(pvals), key=lambda x: (np.isnan(x[1]), x[1]))
    adj = [np.nan] * m
    prev_max = 0.0
    for rank, (orig_idx, p) in enumerate(indexed):
        if np.isnan(p):
            continue
        val = min(1.0, max(prev_max, p * (m - rank)))
        prev_max = val
        adj[orig_idx] = val
    return adj


def compare_proportions(
    ad_users: int,
    ad_conv: int,
    psa_users: int,
    psa_conv: int,
    ad_imps: int | None = None,
    psa_imps: int | None = None,
) -> dict:
    """Compute conversion rates, Wilson CIs, two-proportion z-test, chi-square, and yield metrics."""
    p_ad = ad_conv / ad_users if ad_users > 0 else np.nan
    p_psa = psa_conv / psa_users if psa_users > 0 else np.nan
    ad_lo, ad_hi = wilson_ci(ad_conv, ad_users)
    psa_lo, psa_hi = wilson_ci(psa_conv, psa_users)

    abs_lift = p_ad - p_psa
    rel_lift = abs_lift / p_psa if p_psa > 0 else np.nan

    # Unpooled SE for difference CI
    se_unpooled = np.sqrt(
        (p_ad * (1.0 - p_ad) / ad_users) + (p_psa * (1.0 - p_psa) / psa_users)
    ) if (ad_users > 0 and psa_users > 0) else np.nan
    lift_ci_lo = abs_lift - Z_95 * se_unpooled
    lift_ci_hi = abs_lift + Z_95 * se_unpooled

    # Pooled SE for two-proportion z-test
    p_pool = (ad_conv + psa_conv) / (ad_users + psa_users) if (ad_users + psa_users) > 0 else 0.0
    se_pool = np.sqrt(p_pool * (1.0 - p_pool) * (1.0 / ad_users + 1.0 / psa_users)) if (
        ad_users > 0 and psa_users > 0 and 0.0 < p_pool < 1.0
    ) else np.nan
    z_stat = abs_lift / se_pool if (se_pool and se_pool > 0) else np.nan
    p_val_z = float(2.0 * (1.0 - stats.norm.cdf(abs(z_stat)))) if not np.isnan(z_stat) else np.nan

    # Chi-square (only valid when all expected cells > 0)
    chi2_noyates, p_chi2_noyates = np.nan, np.nan
    chi2_yates, p_chi2_yates = np.nan, np.nan
    if ad_users > 0 and psa_users > 0 and (ad_conv + psa_conv) > 0 and ((ad_users - ad_conv) + (psa_users - psa_conv)) > 0:
        table = np.array([[ad_conv, ad_users - ad_conv], [psa_conv, psa_users - psa_conv]])
        chi2_noyates, p_chi2_noyates, _, _ = stats.chi2_contingency(table, correction=False)
        chi2_yates, p_chi2_yates, _, _ = stats.chi2_contingency(table, correction=True)

    # Impression yield metrics
    conv_per_10k_imp = (ad_conv / ad_imps * 10_000.0) if (ad_imps and ad_imps > 0) else np.nan
    inc_conv = abs_lift * ad_users if not np.isnan(abs_lift) else np.nan
    inc_conv_per_10k_imp = (inc_conv / ad_imps * 10_000.0) if (ad_imps and ad_imps > 0 and not np.isnan(inc_conv)) else np.nan

    return {
        "ad_users": int(ad_users),
        "ad_conv": int(ad_conv),
        "ad_cvr": float(p_ad),
        "ad_cvr_pct": float(p_ad * 100.0),
        "ad_ci_lo_pct": float(ad_lo * 100.0),
        "ad_ci_hi_pct": float(ad_hi * 100.0),
        "psa_users": int(psa_users),
        "psa_conv": int(psa_conv),
        "psa_cvr": float(p_psa),
        "psa_cvr_pct": float(p_psa * 100.0),
        "psa_ci_lo_pct": float(psa_lo * 100.0),
        "psa_ci_hi_pct": float(psa_hi * 100.0),
        "abs_lift_pp": float(abs_lift * 100.0),
        "lift_ci_lo_pp": float(lift_ci_lo * 100.0),
        "lift_ci_hi_pp": float(lift_ci_hi * 100.0),
        "rel_lift_pct": float(rel_lift * 100.0) if not np.isnan(rel_lift) else np.nan,
        "z_stat": float(z_stat) if not np.isnan(z_stat) else np.nan,
        "p_val_z": float(p_val_z) if not np.isnan(p_val_z) else np.nan,
        "chi2_noyates": float(chi2_noyates) if not np.isnan(chi2_noyates) else np.nan,
        "p_chi2_noyates": float(p_chi2_noyates) if not np.isnan(p_chi2_noyates) else np.nan,
        "chi2_yates": float(chi2_yates) if not np.isnan(chi2_yates) else np.nan,
        "p_chi2_yates": float(p_chi2_yates) if not np.isnan(p_chi2_yates) else np.nan,
        "ad_imps": int(ad_imps) if ad_imps is not None else 0,
        "psa_imps": int(psa_imps) if psa_imps is not None else 0,
        "conv_per_10k_imp": float(conv_per_10k_imp) if not np.isnan(conv_per_10k_imp) else np.nan,
        "inc_conv_est": float(inc_conv) if not np.isnan(inc_conv) else np.nan,
        "inc_conv_per_10k_imp": float(inc_conv_per_10k_imp) if not np.isnan(inc_conv_per_10k_imp) else np.nan,
    }


def exact_mde(n_ctrl: int, n_trt: int, p0: float, alpha: float = 0.05, power: float = 0.80) -> float:
    """Solve exact two-sided two-proportion Minimum Detectable Effect (absolute probability lift)."""
    z_alpha = stats.norm.ppf(1.0 - alpha / 2.0)

    def power_residual(delta: float) -> float:
        p1 = p0 + delta
        pb = (n_ctrl * p0 + n_trt * p1) / (n_ctrl + n_trt)
        se0 = np.sqrt(pb * (1.0 - pb) * (1.0 / n_ctrl + 1.0 / n_trt))
        se1 = np.sqrt(p0 * (1.0 - p0) / n_ctrl + p1 * (1.0 - p1) / n_trt)
        achieved = (1.0 - stats.norm.cdf((z_alpha * se0 - delta) / se1)) + stats.norm.cdf(
            (-z_alpha * se0 - delta) / se1
        )
        return achieved - power

    return float(brentq(power_residual, 1e-6, min(0.25, 0.99 - p0)))


def required_sample_size(p0: float, delta: float, trt_to_ctrl_ratio: float, alpha: float = 0.05, power: float = 0.80) -> tuple[float, float, float]:
    """Return (n_ctrl, n_trt, total_n) for two-proportion test under given allocation ratio k = n_trt / n_ctrl."""
    z_a = stats.norm.ppf(1.0 - alpha / 2.0)
    z_b = stats.norm.ppf(power)
    p1 = p0 + delta
    k = trt_to_ctrl_ratio
    p_bar = (p0 + k * p1) / (1.0 + k)
    se0_factor = np.sqrt(p_bar * (1.0 - p_bar) * (1.0 + 1.0 / k))
    se1_factor = np.sqrt(p0 * (1.0 - p0) + p1 * (1.0 - p1) / k)
    n_ctrl = ((z_a * se0_factor + z_b * se1_factor) / delta) ** 2
    n_trt = k * n_ctrl
    return (float(n_ctrl), float(n_trt), float(n_ctrl + n_trt))


def assign_time_block(hour: int) -> str:
    if hour < 7:
        return "00:00-06:59 (Overnight)"
    elif hour < 11:
        return "07:00-10:59 (Morning)"
    elif hour < 15:
        return "11:00-14:59 (Midday Peak)"
    elif hour < 20:
        return "15:00-19:59 (Late Afternoon)"
    return "20:00-23:59 (Evening Peak)"


def run_sql_verification(df: pd.DataFrame) -> str:
    """Load dataset into an in-memory SQLite DB and verify all SQL queries execute cleanly."""
    conn = sqlite3.connect(":memory:")
    sql_df = df.rename(
        columns={
            "Unnamed: 0": "row_id",
            "user id": "user_id",
            "test group": "test_group",
            "converted": "converted",
            "total ads": "total_ads",
            "most ads day": "most_ads_day",
            "most ads hour": "most_ads_hour",
        }
    ).copy()
    sql_df["converted"] = sql_df["converted"].astype(int)
    sql_df.to_sql("marketing_ab", conn, index=False, if_exists="replace")

    raw_sql = SQL_PATH.read_text(encoding="utf-8")
    statements = [s.strip() for s in raw_sql.split(";") if s.strip() and not all(line.strip().startswith("--") or not line.strip() for line in s.strip().splitlines())]
    outputs = []
    for idx, stmt in enumerate(statements, start=1):
        res = pd.read_sql_query(stmt, conn)
        outputs.append(f"--- SQL QUERY {idx} ({len(res)} rows) ---\n{res.to_string(index=False)}\n")
    conn.close()
    report = "\n".join(outputs)
    (OUT_DIR / "sql_verification.txt").write_text(report, encoding="utf-8")
    return report


def aggregate_by_dimension(df: pd.DataFrame, col: str, order: list) -> pd.DataFrame:
    """Compute uniform A/B comparison table across categories of a dimension with Holm-Bonferroni correction."""
    tot_ad_users = int((df["is_ad"] == 1).sum())
    tot_ad_imps = int(df.loc[df["is_ad"] == 1, "total ads"].sum())
    tot_ad_conv = int(df.loc[df["is_ad"] == 1, "conv"].sum())

    rows = []
    for key in order:
        sub = df[df[col] == key]
        s_ad = sub[sub["is_ad"] == 1]
        s_psa = sub[sub["is_ad"] == 0]
        res = compare_proportions(
            ad_users=len(s_ad),
            ad_conv=int(s_ad["conv"].sum()),
            psa_users=len(s_psa),
            psa_conv=int(s_psa["conv"].sum()),
            ad_imps=int(s_ad["total ads"].sum()),
            psa_imps=int(s_psa["total ads"].sum()),
        )
        res[col] = key
        res["ad_user_share_pct"] = res["ad_users"] / tot_ad_users * 100.0
        res["ad_imp_share_pct"] = res["ad_imps"] / tot_ad_imps * 100.0
        res["ad_conv_share_pct"] = res["ad_conv"] / tot_ad_conv * 100.0
        res["avg_ads_ad"] = float(s_ad["total ads"].mean()) if len(s_ad) else 0.0
        res["avg_ads_psa"] = float(s_psa["total ads"].mean()) if len(s_psa) else 0.0
        rows.append(res)

    out = pd.DataFrame(rows)
    out["p_val_holm"] = holm_bonferroni(out["p_val_z"].tolist())
    return out


def compute_balance_and_adjusted(df: pd.DataFrame) -> dict:
    """Assess covariate balance across arms and compute Mantel-Haenszel & Logistic G-computation ATE."""
    ad = df[df["is_ad"] == 1]
    psa = df[df["is_ad"] == 0]

    ks_stat, ks_p = stats.ks_2samp(ad["total ads"], psa["total ads"])
    mw_stat, mw_p = stats.mannwhitneyu(ad["total ads"], psa["total ads"])
    day_chi2, day_p, _, _ = stats.chi2_contingency(pd.crosstab(df["test group"], df["most ads day"]))
    hr_chi2, hr_p, _, _ = stats.chi2_contingency(pd.crosstab(df["test group"], df["most ads hour"]))

    # Mantel-Haenszel across freq_bin x most_ads_day
    num_or = den_or = w_rd_num = w_rd_den = 0.0
    for _, s in df.groupby(["freq_bin", "most ads day"], observed=False):
        a = int(((s["is_ad"] == 1) & (s["conv"] == 1)).sum())
        b = int(((s["is_ad"] == 1) & (s["conv"] == 0)).sum())
        c = int(((s["is_ad"] == 0) & (s["conv"] == 1)).sum())
        d = int(((s["is_ad"] == 0) & (s["conv"] == 0)).sum())
        n = a + b + c + d
        if n > 0 and (a + b) > 0 and (c + d) > 0:
            num_or += (a * d) / n
            den_or += (b * c) / n
            w = ((a + b) * (c + d)) / n
            w_rd_num += w * (a / (a + b) - c / (c + d))
            w_rd_den += w

    # Logistic Regression with log1p(total ads), day, hour dummies
    X = pd.get_dummies(
        df[["is_ad", "most ads day", "most ads hour"]].assign(
            log_ads=np.log1p(df["total ads"]),
            hour_cat=df["most ads hour"].astype(str),
        ).drop(columns=["most ads hour"]),
        drop_first=True,
    )
    lr = LogisticRegression(max_iter=500, C=1e6)
    lr.fit(X, df["conv"])
    coef_ad = float(lr.coef_[0][list(X.columns).index("is_ad")])
    X1 = X.copy()
    X1["is_ad"] = 1
    X0 = X.copy()
    X0["is_ad"] = 0
    g_ate = float((lr.predict_proba(X1)[:, 1] - lr.predict_proba(X0)[:, 1]).mean())

    return {
        "ks_total_ads_stat": float(ks_stat),
        "ks_total_ads_p": float(ks_p),
        "mw_total_ads_p": float(mw_p),
        "day_balance_chi2": float(day_chi2),
        "day_balance_p": float(day_p),
        "hour_balance_chi2": float(hr_chi2),
        "hour_balance_p": float(hr_p),
        "mh_odds_ratio": float(num_or / den_or),
        "mh_stratified_lift_pp": float(w_rd_num / w_rd_den * 100.0),
        "logistic_adjusted_or": float(np.exp(coef_ad)),
        "logistic_gcomp_ate_pp": float(g_ate * 100.0),
    }


def make_charts(
    overall: dict,
    mde_df: pd.DataFrame,
    freq_df: pd.DataFrame,
    cap_df: pd.DataFrame,
    day_df: pd.DataFrame,
    hour_df: pd.DataFrame,
    dh_pivot_cvr: pd.DataFrame,
    dh_pivot_users: pd.DataFrame,
) -> None:
    """Create 3 high-resolution publication-grade executive figures."""
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.edgecolor": "#CCCCCC",
            "axes.linewidth": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )

    navy = "#1B365D"
    teal = "#008080"
    slate = "#64748B"
    coral = "#D95F02"
    amber = "#E69F00"
    bg_light = "#F8FAFC"

    # ------------------------------------------------------------------
    # CHART 1: Overall A/B Significance & MDE / Sample Size Efficiency
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.4), dpi=300)
    fig.patch.set_facecolor("white")

    groups = ["Control (PSA)\nn = 23,524 (4.0%)", "Treatment (Ad)\nn = 564,577 (96.0%)"]
    cvrs = [overall["psa_cvr_pct"], overall["ad_cvr_pct"]]
    yerr_lo = [overall["psa_cvr_pct"] - overall["psa_ci_lo_pct"], overall["ad_cvr_pct"] - overall["ad_ci_lo_pct"]]
    yerr_hi = [overall["psa_ci_hi_pct"] - overall["psa_cvr_pct"], overall["ad_ci_hi_pct"] - overall["ad_cvr_pct"]]
    bars = ax1.bar(groups, cvrs, color=[slate, navy], width=0.52, edgecolor="none", zorder=3)
    ax1.errorbar(groups, cvrs, yerr=[yerr_lo, yerr_hi], fmt="none", ecolor="#111827", elinewidth=1.6, capsize=6, zorder=4)
    ax1.set_ylim(0, 3.25)
    ax1.set_ylabel("Conversion Rate (%)", fontsize=10.5, fontweight="bold", color="#1E293B")
    ax1.set_title("A. Conversion Rate & 95% Wilson CI (N = 588,101)", fontsize=11.5, fontweight="bold", pad=12, color=navy)
    ax1.grid(axis="y", linestyle="--", alpha=0.45, zorder=0)

    for bar, val, ci_hi in zip(bars, cvrs, yerr_hi):
        ax1.text(bar.get_x() + bar.get_width() / 2, val + ci_hi + 0.08, f"{val:.2f}%", ha="center", va="bottom", fontsize=11, fontweight="bold", color="#111827")

    # Lift annotation bracket
    ax1.annotate(
        f"+{overall['abs_lift_pp']:.2f} pp (+{overall['rel_lift_pct']:.1f}% rel. lift)\nz = {overall['z_stat']:.2f}, χ² = {overall['chi2_noyates']:.1f}\np = {overall['p_val_z']:.2e} (≪ 0.05)",
        xy=(1, overall["ad_cvr_pct"]),
        xytext=(0.45, 2.82),
        ha="center",
        fontsize=9.2,
        bbox=dict(boxstyle="round,pad=0.45", facecolor="#EEF4FF", edgecolor=navy, lw=1.0),
        arrowprops=dict(arrowstyle="->", color=navy, lw=1.2),
    )

    # Panel B: MDE curve across total sample size (96/4 vs 50/50)
    n_grid = np.logspace(np.log10(20_000), np.log10(700_000), 60)
    p0 = overall["psa_cvr"]
    mde_96_4 = [exact_mde(max(100, int(n * 0.04)), max(100, int(n * 0.96)), p0) / p0 * 100.0 for n in n_grid]
    mde_50_50 = [exact_mde(int(n * 0.50), int(n * 0.50), p0) / p0 * 100.0 for n in n_grid]

    ax2.plot(n_grid / 1000, mde_96_4, color=coral, lw=2.4, label="Actual 96% / 4% Split (Asymmetric)")
    ax2.plot(n_grid / 1000, mde_50_50, color=teal, lw=2.4, label="Balanced 50% / 50% Split (Optimal)")
    obs_mde_rel = exact_mde(overall["psa_users"], overall["ad_users"], p0) / p0 * 100.0
    bal_mde_rel = exact_mde(len(mde_df) if False else 294_050, 294_051, p0) / p0 * 100.0
    ax2.scatter([588.1], [obs_mde_rel], color=coral, s=70, zorder=5)
    ax2.scatter([588.1], [bal_mde_rel], color=teal, s=70, zorder=5)
    ax2.axhline(overall["rel_lift_pct"], color=navy, linestyle=":", lw=1.5, label=f"Observed Lift (+{overall['rel_lift_pct']:.1f}%)")
    ax2.annotate(f"96/4 @ 588K:\nMDE = {obs_mde_rel:.1f}%", xy=(588.1, obs_mde_rel), xytext=(410, 22), fontsize=8.8, fontweight="bold", color=coral, arrowprops=dict(arrowstyle="->", color=coral, lw=1))
    ax2.annotate(f"50/50 @ 588K:\nMDE = {bal_mde_rel:.1f}%", xy=(588.1, bal_mde_rel), xytext=(410, 8), fontsize=8.8, fontweight="bold", color=teal, arrowprops=dict(arrowstyle="->", color=teal, lw=1))

    ax2.set_xlabel("Total Experiment Sample Size (Thousands of Users)", fontsize=10.5, fontweight="bold", color="#1E293B")
    ax2.set_ylabel("Minimum Detectable Relative Lift (%)", fontsize=10.5, fontweight="bold", color="#1E293B")
    ax2.set_title("B. Statistical Power & MDE (α = 0.05, 80% Power)", fontsize=11.5, fontweight="bold", pad=12, color=navy)
    ax2.set_ylim(0, 50)
    ax2.grid(True, linestyle="--", alpha=0.45)
    ax2.legend(loc="upper right", fontsize=8.5, frameon=True, facecolor="white")

    fig.suptitle("Creative A/B Test: Statistical Significance & Experiment Sizing Discipline", fontsize=13.5, fontweight="bold", y=1.01, color="#0F172A")
    plt.tight_layout()
    fig.savefig(OUT_DIR / "01_ab_test_significance_and_power.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # CHART 2: Creative Fatigue & Diminishing Returns
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.6), dpi=300)
    fig.patch.set_facecolor("white")
    x = np.arange(len(freq_df))

    # Shaded regimes
    ax1.axvspan(-0.5, 3.5, color="#F1F5F9", alpha=0.85, zorder=0)
    ax1.axvspan(3.5, 7.5, color="#ECFDF5", alpha=0.85, zorder=0)
    ax1.axvspan(7.5, 11.5, color="#FEF2F2", alpha=0.75, zorder=0)

    ax1.plot(x, freq_df["ad_cvr_pct"], marker="o", lw=2.5, color=navy, label="Treatment (Ad) CVR %", zorder=4)
    ax1.fill_between(x, freq_df["ad_ci_lo_pct"], freq_df["ad_ci_hi_pct"], color=navy, alpha=0.14, zorder=3)
    ax1.plot(x, freq_df["psa_cvr_pct"], marker="s", lw=2.0, linestyle="--", color=slate, label="Control (PSA) CVR %", zorder=4)
    ax1.fill_between(x, freq_df["psa_ci_lo_pct"], freq_df["psa_ci_hi_pct"], color=slate, alpha=0.14, zorder=3)

    ax1.axvline(7.5, color=coral, linestyle="--", lw=1.6, zorder=5)
    ax1.text(1.5, 21.8, "Sub-Threshold\n(No Lift, p>0.12)", ha="center", fontsize=8.5, fontweight="bold", color="#475569")
    ax1.text(5.5, 21.8, "Sweet Spot (31–125)\n62.2% of Conversions", ha="center", fontsize=8.5, fontweight="bold", color="#065F46")
    ax1.text(9.5, 21.8, "Fatigue Zone (>125)\nLift Collapses", ha="center", fontsize=8.5, fontweight="bold", color="#991B1B")

    peak_idx = int(freq_df["ad_cvr_pct"].idxmax())
    ax1.annotate(
        f"Peak CVR: {freq_df.loc[peak_idx, 'ad_cvr_pct']:.1f}%\n(101–125 ads)",
        xy=(peak_idx, freq_df.loc[peak_idx, "ad_cvr_pct"]),
        xytext=(3.2, 16.2),
        fontsize=8.5,
        fontweight="bold",
        color=navy,
        arrowprops=dict(arrowstyle="->", color=navy, lw=1.1),
    )

    ax1.set_xticks(x)
    ax1.set_xticklabels(freq_df["freq_bucket"], rotation=35, ha="right", fontsize=8.8)
    ax1.set_ylabel("Conversion Rate (%)", fontsize=10.5, fontweight="bold", color="#1E293B")
    ax1.set_xlabel("Impression Frequency Bucket (Total Ads Seen)", fontsize=10.2, fontweight="bold", color="#1E293B")
    ax1.set_ylim(0, 24.2)
    ax1.set_title("A. Ad vs. PSA Conversion Curve by Impression Frequency", fontsize=11.5, fontweight="bold", pad=10, color=navy)
    ax1.grid(axis="y", linestyle="--", alpha=0.45)
    ax1.legend(loc="upper left", bbox_to_anchor=(0.01, 0.84), fontsize=8.5, frameon=True, facecolor="white")

    # Panel B: Incremental Lift (pp) & Conversion Yield per 10k Impressions
    bar_colors = [slate if p >= 0.05 else (teal if i <= 7 else coral) for i, p in enumerate(freq_df["p_val_z"])]
    bars = ax2.bar(x, freq_df["conv_per_10k_imp"], color=bar_colors, alpha=0.88, width=0.62, label="Total Conv / 10k Imps", zorder=3)
    ax2_twin = ax2.twinx()
    ax2_twin.plot(x, freq_df["abs_lift_pp"], color=navy, marker="D", lw=2.2, label="Incremental Lift (pp, Ad - PSA)", zorder=5)
    ax2_twin.axhline(0, color="#64748B", lw=0.9, linestyle=":")
    ax2_twin.set_ylabel("Incremental Lift vs. PSA (Percentage Points)", fontsize=10, fontweight="bold", color=navy)
    ax2_twin.set_ylim(-4, 11.5)
    ax2_twin.spines["top"].set_visible(False)

    ax2.axvline(7.5, color=coral, linestyle="--", lw=1.6, zorder=4)
    ax2.text(7.65, 19.3, "Recommended Cap = 125\nRecovers 1.40M Imps (10.0%)", fontsize=8.5, fontweight="bold", color=coral)

    for idx_b, val in enumerate(freq_df["conv_per_10k_imp"]):
        if idx_b in (0, 6, 7, 10, 11):
            y_pos = val - 1.6 if idx_b in (6, 7) else val + 0.4
            txt_c = "white" if idx_b in (6, 7) else "#1E293B"
            ax2.text(idx_b, y_pos, f"{val:.1f}", ha="center", va="bottom", fontsize=8.2, fontweight="bold", color=txt_c, zorder=6)

    ax2.set_xticks(x)
    ax2.set_xticklabels(freq_df["freq_bucket"], rotation=35, ha="right", fontsize=8.8)
    ax2.set_ylabel("Conversions per 10,000 Impressions", fontsize=10.5, fontweight="bold", color="#1E293B")
    ax2.set_xlabel("Impression Frequency Bucket (Total Ads Seen)", fontsize=10.2, fontweight="bold", color="#1E293B")
    ax2.set_ylim(0, 21.5)
    ax2.set_title("B. Impression Yield & Incremental Lift (Diminishing Returns)", fontsize=11.5, fontweight="bold", pad=10, color=navy)
    ax2.grid(axis="y", linestyle="--", alpha=0.45)

    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_twin.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8.3, frameon=True, facecolor="white")

    fig.suptitle("Creative Fatigue & Diminishing Returns: Optimal Frequency Window is 31–125 Ads", fontsize=13.5, fontweight="bold", y=1.01, color="#0F172A")
    plt.tight_layout()
    fig.savefig(OUT_DIR / "02_creative_fatigue_diminishing_returns.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ------------------------------------------------------------------
    # CHART 3: Dayparting (Day Lift vs Volume + Hour Profile + Day x Hour Heatmap)
    # ------------------------------------------------------------------
    fig = plt.figure(figsize=(15.5, 9.2), dpi=300)
    fig.patch.set_facecolor("white")
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.15], hspace=0.35, wspace=0.22)
    ax_d = fig.add_subplot(gs[0, 0])
    ax_h = fig.add_subplot(gs[0, 1])
    ax_hm = fig.add_subplot(gs[1, :])

    # Top-Left: Day of Week Incremental Lift vs Share
    xd = np.arange(len(day_df))
    d_colors = [teal if p < 0.01 else (amber if p < 0.05 else slate) for p in day_df["p_val_holm"]]
    bars_d = ax_d.bar(xd, day_df["abs_lift_pp"], color=d_colors, width=0.58, zorder=3)
    ax_d.axhline(overall["abs_lift_pp"], color=navy, linestyle="--", lw=1.2, zorder=1, label=f"Overall Avg Lift (+{overall['abs_lift_pp']:.2f} pp)")
    for b, row in zip(bars_d, day_df.itertuples()):
        sig_tag = "***" if row.p_val_holm < 0.001 else ("**" if row.p_val_holm < 0.01 else ("*" if row.p_val_holm < 0.05 else "n.s."))
        y_lbl = row.abs_lift_pp + 0.06 if row.abs_lift_pp < 0.70 or row.abs_lift_pp > 0.85 else row.abs_lift_pp + 0.12
        ax_d.text(
            b.get_x() + b.get_width() / 2, y_lbl,
            f"+{row.abs_lift_pp:.2f}pp\n({sig_tag}, {row.ad_user_share_pct:.1f}% vol)",
            ha="center", va="bottom", fontsize=7.6, fontweight="bold", color="#1E293B",
            bbox=dict(facecolor="white", alpha=0.82, edgecolor="none", pad=0.8), zorder=5
        )
    ax_d.set_xticks(xd)
    ax_d.set_xticklabels([d[:3] for d in day_df["most ads day"]], fontsize=9.5, fontweight="bold")
    ax_d.set_ylabel("Incremental Lift vs. PSA (pp)", fontsize=10, fontweight="bold")
    ax_d.set_ylim(0, 2.08)
    ax_d.set_title("A. Day-of-Week Incremental Lift (Holm-Adjusted Significance)", fontsize=11, fontweight="bold", color=navy)
    ax_d.grid(axis="y", linestyle="--", alpha=0.4)
    ax_d.legend(loc="upper right", fontsize=8.3, frameon=True)

    # Top-Right: Hour of Day (Ad CVR vs PSA CVR & Incremental Lift)
    hrs = hour_df["most ads hour"]
    ax_h.plot(hrs, hour_df["ad_cvr_pct"], marker="o", markersize=4.5, lw=2.2, color=navy, label="Ad CVR %")
    ax_h.plot(hrs, hour_df["psa_cvr_pct"], marker="s", markersize=4.0, lw=1.8, linestyle="--", color=slate, label="PSA Organic CVR %")
    ax_h.fill_between(hrs, hour_df["psa_cvr_pct"], hour_df["ad_cvr_pct"], where=(hour_df["ad_cvr_pct"] >= hour_df["psa_cvr_pct"]), color=teal, alpha=0.16, label="Incremental Ad Lift")
    ax_h.axvspan(11, 14, color="#ECFDF5", alpha=0.55, zorder=0)
    ax_h.axvspan(20, 22, color="#ECFDF5", alpha=0.55, zorder=0)
    ax_h.annotate("2 PM: +1.25 pp\n(p=0.0013)", xy=(14, hour_df.loc[14, "ad_cvr_pct"]), xytext=(9.5, 3.22), fontsize=8, fontweight="bold", color=teal, arrowprops=dict(arrowstyle="->", color=teal))
    ax_h.annotate("4 PM: High Organic PSA (2.81%)\nLift = +0.28 pp (n.s.)", xy=(16, hour_df.loc[16, "psa_cvr_pct"]), xytext=(15.3, 0.72), fontsize=8, fontweight="bold", color=coral, arrowprops=dict(arrowstyle="->", color=coral))
    ax_h.annotate("8 PM: +1.26 pp\n(p=0.017)", xy=(20, hour_df.loc[20, "ad_cvr_pct"]), xytext=(19.3, 3.25), fontsize=8, fontweight="bold", color=teal, arrowprops=dict(arrowstyle="->", color=teal))
    ax_h.set_xticks(range(0, 24, 2))
    ax_h.set_xlabel("Hour of Day (Most Ads Hour)", fontsize=9.8, fontweight="bold")
    ax_h.set_ylabel("Conversion Rate (%)", fontsize=10, fontweight="bold")
    ax_h.set_ylim(0, 3.65)
    ax_h.set_title("B. Hourly Ad vs. PSA Baseline (Separating Incremental Lift from Organic Peak)", fontsize=11, fontweight="bold", color=navy)
    ax_h.grid(True, linestyle="--", alpha=0.4)
    ax_h.legend(loc="upper left", fontsize=8.2, frameon=True)

    # Bottom: Day x Hour Ad Conversion Rate Heatmap (masking low-sample cells < 500 users visually)
    mat = dh_pivot_cvr.values * 100.0
    users_mat = dh_pivot_users.values
    masked_mat = np.ma.masked_where(users_mat < 500, mat)
    cmap = plt.get_cmap("YlGnBu").copy()
    cmap.set_bad(color="#E2E8F0")
    im = ax_hm.imshow(masked_mat, aspect="auto", cmap=cmap, vmin=0.4, vmax=4.6)
    ax_hm.set_yticks(np.arange(len(DAY_ORDER)))
    ax_hm.set_yticklabels(DAY_ORDER, fontsize=9.5, fontweight="bold")
    ax_hm.set_xticks(np.arange(24))
    ax_hm.set_xticklabels([f"{h:02d}" for h in range(24)], fontsize=8.8)
    ax_hm.set_xlabel("Hour of Day (00–23)", fontsize=10, fontweight="bold")
    ax_hm.set_title("C. Ad Conversion Rate (%) Heatmap by Day × Hour (Grey = Low Sample n < 500; Peaks: Tue 16h 4.56%, Mon 14h 4.49%, Sun 20h 4.37%)", fontsize=10.8, fontweight="bold", color=navy)
    for r in range(mat.shape[0]):
        for c in range(mat.shape[1]):
            val = mat[r, c]
            n_u = users_mat[r, c]
            if n_u < 500:
                ax_hm.text(c, r, f"{val:.1f}*", ha="center", va="center", fontsize=6.6, color="#64748B")
            else:
                txt_color = "white" if val > 2.85 else "#1E293B"
                ax_hm.text(c, r, f"{val:.1f}", ha="center", va="center", fontsize=7.0, color=txt_color, fontweight="bold" if val >= 3.5 else "normal")
    cbar = fig.colorbar(im, ax=ax_hm, fraction=0.015, pad=0.015)
    cbar.set_label("Ad CVR (%)", fontsize=9.5, fontweight="bold")

    fig.suptitle("Dayparting Bidding Intelligence: Bid Up Tue/Mon/Wed (11–14h & 20–22h); Trim Thu, Late-Afternoon Cannibalization & 00–06h", fontsize=13.5, fontweight="bold", y=0.98, color="#0F172A")
    fig.savefig(OUT_DIR / "03_dayparting_heatmap_and_bidding.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(DATA_PATH)
    df["conv"] = df["converted"].astype(int)
    df["is_ad"] = (df["test group"] == "ad").astype(int)
    df["freq_bin"] = pd.cut(df["total ads"], bins=FREQ_BINS, labels=FREQ_LABELS)
    df["regime"] = pd.cut(df["total ads"], bins=REGIME_BINS, labels=REGIME_LABELS)
    df["hr_block"] = df["most ads hour"].apply(assign_time_block)

    # 1. Verify SQL queries
    run_sql_verification(df)

    # 2. Overall A/B test stats
    ad = df[df["is_ad"] == 1]
    psa = df[df["is_ad"] == 0]
    overall = compare_proportions(
        ad_users=len(ad),
        ad_conv=int(ad["conv"].sum()),
        psa_users=len(psa),
        psa_conv=int(psa["conv"].sum()),
        ad_imps=int(ad["total ads"].sum()),
        psa_imps=int(psa["total ads"].sum()),
    )
    overall["total_rows"] = int(len(df))
    overall["unique_users"] = int(df["user id"].nunique())
    overall["null_count"] = int(df.isna().sum().sum())
    overall["ad_split_pct"] = float(len(ad) / len(df) * 100.0)
    overall["psa_split_pct"] = float(len(psa) / len(df) * 100.0)
    overall["ad_avg_ads"] = float(ad["total ads"].mean())
    overall["ad_median_ads"] = float(ad["total ads"].median())
    overall["psa_avg_ads"] = float(psa["total ads"].mean())
    overall["psa_median_ads"] = float(psa["total ads"].median())

    # MDE at 80% and 90% power
    p0 = overall["psa_cvr"]
    mde_80_actual = exact_mde(overall["psa_users"], overall["ad_users"], p0, alpha=0.05, power=0.80)
    mde_90_actual = exact_mde(overall["psa_users"], overall["ad_users"], p0, alpha=0.05, power=0.90)
    n_half = len(df) // 2
    mde_80_5050 = exact_mde(n_half, len(df) - n_half, p0, alpha=0.05, power=0.80)
    mde_90_5050 = exact_mde(n_half, len(df) - n_half, p0, alpha=0.05, power=0.90)

    # Post-hoc achieved power
    z_a = stats.norm.ppf(0.975)
    pb_obs = (overall["ad_conv"] + overall["psa_conv"]) / len(df)
    se0_obs = np.sqrt(pb_obs * (1.0 - pb_obs) * (1.0 / overall["ad_users"] + 1.0 / overall["psa_users"]))
    se1_obs = np.sqrt(overall["ad_cvr"] * (1.0 - overall["ad_cvr"]) / overall["ad_users"] + p0 * (1.0 - p0) / overall["psa_users"])
    delta_obs = overall["ad_cvr"] - p0
    achieved_power = float(1.0 - stats.norm.cdf((z_a * se0_obs - delta_obs) / se1_obs))

    overall["mde_80_actual_pp"] = float(mde_80_actual * 100.0)
    overall["mde_80_actual_rel_pct"] = float(mde_80_actual / p0 * 100.0)
    overall["mde_90_actual_pp"] = float(mde_90_actual * 100.0)
    overall["mde_90_actual_rel_pct"] = float(mde_90_actual / p0 * 100.0)
    overall["mde_80_5050_pp"] = float(mde_80_5050 * 100.0)
    overall["mde_80_5050_rel_pct"] = float(mde_80_5050 / p0 * 100.0)
    overall["mde_90_5050_pp"] = float(mde_90_5050 * 100.0)
    overall["mde_90_5050_rel_pct"] = float(mde_90_5050 / p0 * 100.0)
    overall["achieved_power"] = achieved_power

    # 3. MDE & Sample Size Matrix
    mde_rows = []
    for rel in [0.05, 0.10, mde_80_actual / p0, 0.20, 0.30, overall["ad_cvr"] / p0 - 1.0]:
        d = p0 * rel
        c50, t50, tot50 = required_sample_size(p0, d, 1.0)
        c96, t96, tot96 = required_sample_size(p0, d, 24.0)
        mde_rows.append(
            {
                "target_rel_lift_pct": round(rel * 100.0, 2),
                "target_abs_lift_pp": round(d * 100.0, 4),
                "n_per_arm_50_50": round(c50),
                "total_n_50_50": round(tot50),
                "n_psa_96_4": round(c96),
                "n_ad_96_4": round(t96),
                "total_n_96_4": round(tot96),
                "sample_savings_pct": round((1.0 - tot50 / tot96) * 100.0, 1),
            }
        )
    mde_df = pd.DataFrame(mde_rows)
    mde_df.to_csv(OUT_DIR / "mde_sample_size_matrix.csv", index=False)

    # 4. Covariate balance & adjusted effects
    balance = compute_balance_and_adjusted(df)

    # 5. Creative fatigue tables
    freq_df = aggregate_by_dimension(df, "freq_bin", FREQ_LABELS).rename(columns={"freq_bin": "freq_bucket"})
    freq_df.to_csv(OUT_DIR / "frequency_fatigue.csv", index=False)

    regime_df = aggregate_by_dimension(df, "regime", REGIME_LABELS)
    regime_df.to_csv(OUT_DIR / "frequency_regimes.csv", index=False)

    cap_rows = []
    tot_ad_imps = int(ad["total ads"].sum())
    tot_ad_users = len(ad)
    tot_ad_conv = int(ad["conv"].sum())
    for cap in [75, 100, 120, 125, 150, 200]:
        excess = int(np.maximum(0, ad["total ads"] - cap).sum())
        u_over = int((ad["total ads"] > cap).sum())
        c_over = int(ad.loc[ad["total ads"] > cap, "conv"].sum())
        cap_rows.append(
            {
                "freq_cap": cap,
                "users_above_cap": u_over,
                "pct_users_above_cap": round(u_over / tot_ad_users * 100.0, 2),
                "excess_impressions_saved": excess,
                "pct_total_imps_saved": round(excess / tot_ad_imps * 100.0, 2),
                "conversions_in_capped_users": c_over,
                "pct_total_conv_in_capped_users": round(c_over / tot_ad_conv * 100.0, 2),
            }
        )
    cap_df = pd.DataFrame(cap_rows)
    cap_df.to_csv(OUT_DIR / "frequency_cap_simulation.csv", index=False)

    # 6. Dayparting tables
    day_df = aggregate_by_dimension(df, "most ads day", DAY_ORDER)
    # Assign concrete bidding action based on lift & statistical significance
    def day_bid_tier(row):
        if row["abs_lift_pp"] >= 0.90 and row["p_val_holm"] < 0.01:
            return "+25% to +35% (Scale Up)"
        elif row["p_val_holm"] < 0.05:
            return "0% to -10% (Maintain / Cap Freq)"
        return "-25% to -35% (Pull Back)"

    day_df["bid_recommendation"] = day_df.apply(day_bid_tier, axis=1)
    day_df.to_csv(OUT_DIR / "dayparting_day.csv", index=False)

    block_order = [
        "00:00-06:59 (Overnight)",
        "07:00-10:59 (Morning)",
        "11:00-14:59 (Midday Peak)",
        "15:00-19:59 (Late Afternoon)",
        "20:00-23:59 (Evening Peak)",
    ]
    block_df = aggregate_by_dimension(df, "hr_block", block_order)
    block_df.to_csv(OUT_DIR / "dayparting_time_blocks.csv", index=False)

    hour_df = aggregate_by_dimension(df, "most ads hour", list(range(24)))
    hour_df.to_csv(OUT_DIR / "dayparting_hour.csv", index=False)

    # Day x Hour matrix
    dh_agg = df.groupby(["most ads day", "most ads hour"]).apply(
        lambda g: pd.Series(
            {
                "ad_users": int((g["is_ad"] == 1).sum()),
                "ad_conv": int(g.loc[g["is_ad"] == 1, "conv"].sum()),
                "ad_cvr": float(g.loc[g["is_ad"] == 1, "conv"].mean()),
                "psa_users": int((g["is_ad"] == 0).sum()),
                "psa_conv": int(g.loc[g["is_ad"] == 0, "conv"].sum()),
                "psa_cvr": float(g.loc[g["is_ad"] == 0, "conv"].mean()),
            }
        ),
        include_groups=False,
    ).reset_index()
    dh_agg["lift_pp"] = (dh_agg["ad_cvr"] - dh_agg["psa_cvr"]) * 100.0
    dh_agg.to_csv(OUT_DIR / "day_hour_matrix.csv", index=False)

    dh_pivot_cvr = (
        dh_agg.pivot(index="most ads day", columns="most ads hour", values="ad_cvr")
        .reindex(DAY_ORDER)
    )
    dh_pivot_users = (
        dh_agg.pivot(index="most ads day", columns="most ads hour", values="ad_users")
        .reindex(DAY_ORDER)
    )

    # 7. Conservative Budget Reallocation Scenario
    # Reallocate 1,399,621 excess impressions from Cap=125 + 50% of Thursday & Overnight (00-06) underperforming volume
    thu_row = day_df[day_df["most ads day"] == "Thursday"].iloc[0]
    mon_tue_wed = day_df[day_df["most ads day"].isin(["Monday", "Tuesday", "Wednesday"])]
    mtw_inc_per_10k = float(mon_tue_wed["inc_conv_est"].sum() / mon_tue_wed["ad_imps"].sum() * 10_000.0)
    thu_inc_per_10k = float(thu_row["inc_conv_per_10k_imp"])
    cap_125_excess = int(cap_df.loc[cap_df["freq_cap"] == 125, "excess_impressions_saved"].iloc[0])
    # Reallocating 1.40M zero/low-yield impressions above cap 125 into Mon-Wed peak daypart inventory (avg ~24.7 ads/user)
    est_inc_conv_from_cap_realloc = cap_125_excess / 10_000.0 * mtw_inc_per_10k
    # Shifting 35% of Thursday impressions (~0.64M imps at 0.61 inc conv/10k) to Tue/Mon/Wed (~4.82 inc conv/10k)
    thu_shift_imps = thu_row["ad_imps"] * 0.35
    est_inc_conv_from_day_shift = (thu_shift_imps / 10_000.0) * (mtw_inc_per_10k - thu_inc_per_10k)

    reallocation = {
        "cap_125_excess_imps": cap_125_excess,
        "mtw_inc_conv_per_10k_imp": round(mtw_inc_per_10k, 3),
        "thu_inc_conv_per_10k_imp": round(thu_inc_per_10k, 3),
        "est_gain_from_cap_125_realloc": round(est_inc_conv_from_cap_realloc, 1),
        "thu_35pct_shifted_imps": round(float(thu_shift_imps)),
        "est_gain_from_thu_to_mtw_shift": round(float(est_inc_conv_from_day_shift), 1),
    }

    summary = {
        "overall": overall,
        "balance_and_adjusted": balance,
        "reallocation_simulation": reallocation,
    }
    (OUT_DIR / "analysis_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # 8. Generate charts
    make_charts(overall, mde_df, freq_df, cap_df, day_df, hour_df, dh_pivot_cvr, dh_pivot_users)

    print("Analysis pipeline complete. Outputs written to:", OUT_DIR)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
