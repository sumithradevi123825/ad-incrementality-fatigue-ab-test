# Creative & Landing Page A/B Testing Analysis

Statistical evaluation of **588,101 unique users** (`14,597,182` impressions) from the Kaggle Marketing A/B Testing dataset (`marketing_AB.csv`), combining rigorous hypothesis testing, Minimum Detectable Effect (MDE) & power analysis, covariate-adjusted causal checks, creative fatigue modeling, and programmatic dayparting optimization.

---

## Project Structure

```text
ab-testing-analysis/
├── data/
│   └── marketing_AB.csv                  # 588,101-row dataset (Ad vs. PSA)
├── sql/
│   └── ab_testing_analysis.sql           # ANSI/SQLite queries for audit, z-test, fatigue & dayparting
├── src/
│   ├── run_analysis.py                   # Reproducible Python stats, SQL verification, CSVs & charts
│   └── build_excel.py                    # Generates live-formula 5-tab Excel workbook
├── outputs/
│   ├── Marketing_AB_Testing_Analysis.xlsx # 5-tab workbook (484 live formulas, 0 errors)
│   ├── 01_ab_test_significance_and_power.png
│   ├── 02_creative_fatigue_diminishing_returns.png
│   ├── 03_dayparting_heatmap_and_bidding.png
│   ├── analysis_summary.json
│   ├── sql_verification.txt
│   └── *.csv                             # Aggregated fatigue, MDE, day, hour & day×hour tables
├── Executive_Memo.md                     # 1-page executive summary & bidding recommendations
└── README.md
```

---

## Key Analytical Highlights

1. **Hypothesis Testing & Power Discipline**:
   - **Treatment (Ad)** CVR: `2.5547%` (`14,423 / 564,577`) vs. **Control (PSA)** CVR: `1.7854%` (`420 / 23,524`).
   - **Lift**: `+0.7692 pp` (`+43.09%` relative), two-proportion $z = 7.3701$, Pearson $\chi^2 = 54.3181$, $p = 1.71 \times 10^{-13}$.
   - **MDE**: At $\alpha=0.05$ and $80\%$ power, actual 96/4 split yields MDE = `0.2585 pp` (`+14.48%` rel.); a balanced 50/50 split reduces MDE to `0.0980 pp` (`+5.49%` rel.) or cuts required sample size by `85.0%`.
   - **Confounding Check**: Covariate imbalance across `total ads`, `most ads day`, and `most ads hour` does not explain the lift (Mantel-Haenszel OR = `1.4746`, stratified lift = `+0.771 pp`; Logistic G-computation ATE = `+0.757 pp`).
2. **Creative Fatigue & Frequency Cap (`125` ads/user)**:
   - `1–30` ads (`77.8%` of users) show no statistically significant incremental lift (`+0.010 pp`, $p = 0.874$).
   - `31–125` ads (`19.7%` of users) deliver `62.2%` of all conversions, peaking in yield at `76–100` ads (`17.61` conv / 10k imps) and peak CVR at `101–125` ads (`18.07%`).
   - `201+` ads (`1.0%` of users, `13.2%` of impressions) deliver zero incremental lift (`+0.074 pp`, $p = 0.974$). Capping at `125` reclaims `1,399,621` impressions (`9.99%`).
3. **Incremental Dayparting**:
   - **Scale up (`+25% to +35%`)**: Tuesday (`+1.60 pp`), Monday (`+1.07 pp`), Wednesday (`+0.96 pp`); Midday (`11–14h`, `+0.90 pp`) and Evening (`20–23h`, `+0.97 pp`).
   - **Trim (`-15% to -35%`)**: Thursday (`+0.14 pp`, n.s.), Sunday (`+0.40 pp`, n.s.), Late Afternoon (`15–19h`, organic PSA peak `2.48%` compresses incremental lift), and Overnight (`00–06h` bid floor).

---

## Reproducing the Analysis

```powershell
python src/run_analysis.py
python src/build_excel.py
```
