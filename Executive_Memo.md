# Executive Memo: Creative A/B Testing, Frequency Capping & Dayparting Optimization

**To:** VP of Growth & Performance Marketing  
**From:** Growth Analytics  
**Subject:** Campaign Incrementality Validated (+43.1% Lift); Immediate Frequency Cap (125) & Dayparting Reallocation  

---

### Executive Summary
Across **588,101 unique users** (`14.60M` impressions; 96% Ad / 4% PSA holdout), paid creative drives a **statistically significant +0.77 percentage-point (+43.1% relative) conversion lift** over the PSA control (**2.55% vs. 1.79%**, $z = 7.37$, $\chi^2 = 54.32$, $p = 1.71 \times 10^{-13}$). Covariate-adjusted modeling (Mantel-Haenszel & logistic G-computation) confirms this lift is causal rather than an artifact of exposure or day/hour imbalances.

However, **~10.0% of ad impressions (`1.40M`) are wasted above the saturation point (`125+` impressions)**, and current bidding over-indexes on **Thursday/Sunday** and **late-afternoon organic peaks (15:00–19:59)** where ads largely cannibalize organic demand. Enforcing a **125-impression cap** and rebalancing daypart bids can reclaim **`2.04M` low-yield impressions** for an estimated **`~954` incremental conversions (+22% above current incremental baseline)** at zero extra media spend.

---

### 1. Statistical Rigor, Power & Experiment Design Audit
| Metric / Test | Control (PSA) | Treatment (Ad) | Lift / Result | Statistical Verdict |
|---|---:|---:|---:|---|
| Users ($n$) / Share | 23,524 (4.00%) | 564,577 (96.00%) | $N = 588,101$ | Zero nulls; zero duplicate user IDs |
| Conversion Rate (95% Wilson CI) | 1.79% `[1.62%, 1.96%]` | 2.55% `[2.51%, 2.60%]` | **+0.77 pp (+43.09%)** | Unpooled 95% CI: `[+0.60 pp, +0.94 pp]` |
| Significance (Z-test / $\chi^2$) | — | — | $z = 7.37$, $\chi^2 = 54.32$ | **$p = 1.71 \times 10^{-13}$ ($\ll 0.05$)**; Power > 99.99% |
| Adjusted Causal Check | — | — | MH OR = `1.475` / ATE = `+0.76 pp` | Survives `total_ads` / day / hour adjustment |
| MDE ($\alpha=0.05$, 80% Power) | — | — | **0.258 pp (+14.48% rel.)** | 50/50 split tightens MDE to **+5.49%** (or **-85% sample**) |

**Experimentation Mandate:** The asymmetric 96/4 split constrained statistical power to the small PSA cell (`23,524`). Switching future holdouts to **50/50 (or 85/15 minimum)** cuts required sample size by **~85%** for a 14.5% MDE and unlocks detection of subtle **5–6% relative lifts** at current traffic.

---

### 2. Creative Fatigue & Frequency Capping (`total_ads`)
Comparing Ad vs. PSA within matched impression buckets isolates true incremental lift from heavy-user activity bias:
* **1–30 Ads (Sub-Threshold):** `77.8%` of users (`32.7%` of impressions) deliver **no significant lift** (`0.69%` vs. `0.68%`, $p = 0.874$).
* **31–125 Ads (Sweet Spot):** `19.7%` of users (`44.3%` of impressions) generate **`62.2%` of all conversions** (`8,968`). Incremental efficiency peaks at **76–100 ads** (`+8.39 pp` lift, **17.61 conversions / 10k impressions**), and absolute CVR peaks at **101–125 ads** (`18.07%` Ad vs. `9.37%` PSA).
* **126+ Ads (Fatigue & Saturation):** Yield drops 44% by `151–200` (`9.91` / 10k imps). At **`201+` ads** (`1.0%` of users burning `13.2%` of total impressions), **incremental lift disappears completely** (`15.58%` Ad vs. `15.50%` PSA, `+0.07 pp`, $p = 0.974$; `4.80` conv / 10k imps).

---

### 3. Dayparting & Bidding Recommendations (Budget-Neutral Reallocation)
| Lever | Target Segment | Empirical Signal (Holm-Adj. Significance) | Exact Action / Bid Rule | Est. Impact |
|---|---|---|---|---|
| **Frequency Cap** | Users `> 125` impressions (`2.58%` of users) | Zero lift past `200+`; peak CVR plateau at `101–125` | **Hard cap at 125 ads/user**; rotate creative at **75 ads** | Reclaims **`1.40M` imps (10.0%)** → **`~680` inc. conv.** in Mon–Wed slots |
| **Scale Days** | **Tuesday, Monday, Wednesday** | **Tue +1.60 pp** ($p=4.6\times10^{-6}$, lowest share `13.2%`); **Mon +1.07 pp**; **Wed +0.96 pp** | **+25% to +35% bid multiplier** (prioritize Tue scale-up) | Captures `4.86` inc. conv. / 10k imps (vs. `0.61` Thu) |
| **Trim Days** | **Thursday & Sunday** (`28.6%` vol.); **Friday** (`15.7%` vol.) | **Thu +0.14 pp** ($p=0.55$, n.s.); **Sun +0.40 pp** ($p=0.31$, n.s.); Fri over-indexed (`26.7` avg ads) | **-25% to -35%** on Thu/Sun (keep Sun `20–21h` at `0%`); **-10%** on Fri | Shifting 35% of Thu (`644K` imps) → **`~274` inc. conv.** |
| **Intraday Bids** | **11:00–14:59** & **20:00–23:59** vs. **15:00–19:59** & **00:00–06:59** | **11–14h** `+0.90 pp` ($z=5.12$) & **20–23h** `+0.97 pp` ($z=3.57$); **15–19h** raw CVR `2.89%` masks `2.48%` PSA baseline (`+0.41 pp`, `16h` $p=0.52$) | **+25% to +30%** during `11–14h` & `20–23h`; **+10%** `07–10h`; **-15%** `15–19h` (except Tue `15h`); **-40% floor** `00–06h` | Stops paying for high-intent organic conversions at 4–7 PM |
