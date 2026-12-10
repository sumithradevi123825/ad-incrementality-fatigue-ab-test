"""
Build an executive-ready, live-formula Excel workbook for the Marketing A/B Testing Analysis.
Reads exported aggregated tables from outputs/ and generates:
  outputs/Marketing_AB_Testing_Analysis.xlsx
"""

from __future__ import annotations

import json
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = BASE_DIR / "outputs"
XLSX_PATH = OUT_DIR / "Marketing_AB_Testing_Analysis.xlsx"

NAVY = "1B365D"
DARK_SLATE = "0F172A"
TEAL = "0F766E"
LIGHT_BLUE = "EEF4FF"
LIGHT_GRAY = "F8FAFC"
BORDER_GRAY = "CBD5E1"
INPUT_BLUE = "1D4ED8"
RED_FILL = "FEE2E2"
GREEN_FILL = "DCFCE7"
AMBER_FILL = "FEF3C7"

FONT_TITLE = Font(name="Calibri", size=15, bold=True, color="FFFFFF")
FONT_SUBTITLE = Font(name="Calibri", size=10, italic=True, color="E2E8F0")
FONT_SEC = Font(name="Calibri", size=11.5, bold=True, color=NAVY)
FONT_HDR = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONT_DATA = Font(name="Calibri", size=10, color="1E293B")
FONT_BOLD = Font(name="Calibri", size=10, bold=True, color="0F172A")
FONT_INPUT = Font(name="Calibri", size=10, bold=False, color=INPUT_BLUE)
FONT_MUTED = Font(name="Calibri", size=9.5, italic=True, color="64748B")

FILL_NAVY = PatternFill("solid", fgColor=NAVY)
FILL_TEAL = PatternFill("solid", fgColor=TEAL)
FILL_SEC = PatternFill("solid", fgColor=LIGHT_BLUE)
FILL_ZEBRA = PatternFill("solid", fgColor=LIGHT_GRAY)
FILL_WHITE = PatternFill("solid", fgColor="FFFFFF")
FILL_GREEN = PatternFill("solid", fgColor=GREEN_FILL)
FILL_RED = PatternFill("solid", fgColor=RED_FILL)
FILL_AMBER = PatternFill("solid", fgColor=AMBER_FILL)

THIN_SIDE = Side(style="thin", color=BORDER_GRAY)
MED_NAVY = Side(style="medium", color=NAVY)
BORDER_CELL = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
BORDER_TOTAL = Border(top=THIN_SIDE, bottom=MED_NAVY, left=THIN_SIDE, right=THIN_SIDE)


def style_banner(ws, title: str, subtitle: str, max_col: int) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(1, 1, title)
    c1.font = FONT_TITLE
    c1.fill = FILL_NAVY
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    c2 = ws.cell(2, 1, subtitle)
    c2.font = FONT_SUBTITLE
    c2.fill = FILL_NAVY
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 26
    ws.row_dimensions[2].height = 18


def style_section_header(ws, row: int, text: str, max_col: int) -> None:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=max_col)
    c = ws.cell(row, 1, text)
    c.font = FONT_SEC
    c.fill = FILL_SEC
    c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[row].height = 22


def style_table_headers(ws, row: int, headers: list[str], fill=FILL_NAVY) -> None:
    ws.row_dimensions[row].height = 26
    for idx, h in enumerate(headers, start=1):
        c = ws.cell(row, idx, h)
        c.font = FONT_HDR
        c.fill = fill
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER_CELL


def autofit_columns(ws, min_w: int = 10, max_w: int = 34) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        longest = 0
        for cell in col:
            if cell.row <= 2:
                continue
            val = str(cell.value or "")
            if val.startswith("="):
                val = "123,456.78%"
            longest = max(longest, len(val))
        ws.column_dimensions[col_letter].width = max(min_w, min(max_w, longest + 3.5))


def build_ztest_mde_tab(wb: openpyxl.Workbook, summary: dict, mde_df: pd.DataFrame) -> None:
    ws = wb.create_sheet("Z-Test & MDE")
    ws.views.sheetView[0].showGridLines = True
    style_banner(
        ws,
        "A/B Hypothesis Testing, Power & Minimum Detectable Effect (MDE) Model",
        "Blue text = observed inputs / parameters; Black text = live Excel statistical formulas (alpha = 0.05 two-sided)",
        8,
    )

    ov = summary["overall"]
    bal = summary["balance_and_adjusted"]

    # Section 1: Experiment Inputs & Core Z-Test / Chi-Square
    style_section_header(ws, 4, "1. Core A/B Test Inputs & Two-Proportion Statistical Tests", 8)
    style_table_headers(ws, 5, ["Metric / Parameter", "Treatment (Ad)", "Control (PSA)", "Formula / Notes", "Test Statistic", "Value", "Threshold / CI", "Conclusion"])

    # Row 6: Users
    ws.cell(6, 1, "Unique Users (n)").font = FONT_BOLD
    ws.cell(6, 2, ov["ad_users"]).number_format = "#,##0"
    ws.cell(6, 3, ov["psa_users"]).number_format = "#,##0"
    ws.cell(6, 2).font = FONT_INPUT
    ws.cell(6, 3).font = FONT_INPUT
    ws.cell(6, 4, "96.0% Ad / 4.0% PSA split (Total N = 588,101)").font = FONT_MUTED
    ws.cell(6, 5, "Pooled Proportion (p_pool)").font = FONT_DATA
    ws.cell(6, 6, "=(B7+C7)/(B6+C6)").number_format = "0.0000%"
    ws.cell(6, 7, "=(B6+C6)").number_format = "#,##0"
    ws.cell(6, 8, "Total N verified (0 nulls)")

    # Row 7: Conversions
    ws.cell(7, 1, "Conversions (x)").font = FONT_BOLD
    ws.cell(7, 2, ov["ad_conv"]).number_format = "#,##0"
    ws.cell(7, 3, ov["psa_conv"]).number_format = "#,##0"
    ws.cell(7, 2).font = FONT_INPUT
    ws.cell(7, 3).font = FONT_INPUT
    ws.cell(7, 4, "Total conversions = 14,843").font = FONT_MUTED
    ws.cell(7, 5, "Pooled Standard Error (SE)").font = FONT_DATA
    ws.cell(7, 6, "=SQRT(F6*(1-F6)*(1/B6+1/C6))").number_format = "0.000000"
    ws.cell(7, 7, "=SQRT(B8*(1-B8)/B6+C8*(1-C8)/C6)").number_format = "0.000000"
    ws.cell(7, 8, "Col F = Pooled SE; Col G = Unpooled SE")

    # Row 8: Conversion Rate
    ws.cell(8, 1, "Conversion Rate (CVR = x / n)").font = FONT_BOLD
    ws.cell(8, 2, "=B7/B6").number_format = "0.0000%"
    ws.cell(8, 3, "=C7/C6").number_format = "0.0000%"
    ws.cell(8, 4, "Baseline PSA = 1.7854% vs Ad = 2.5547%").font = FONT_MUTED
    ws.cell(8, 5, "Two-Proportion Z-Statistic").font = FONT_BOLD
    ws.cell(8, 6, "=(B8-C8)/F7").number_format = "0.0000"
    ws.cell(8, 7, "=NORM.S.INV(1-B11/2)").number_format = "0.0000"
    ws.cell(8, 8, '=IF(ABS(F8)>G8,"REJECT H0 (Significant)","Fail to Reject")')

    # Row 9: Absolute Lift
    ws.cell(9, 1, "Absolute Lift (pp)").font = FONT_BOLD
    ws.cell(9, 2, "=B8-C8").number_format = "+0.0000%;-0.0000%;0.0000%"
    ws.cell(9, 3, "0.00%").font = FONT_MUTED
    ws.cell(9, 4, "95% CI Lower / Upper in Cols F & G").font = FONT_MUTED
    ws.cell(9, 5, "Two-Sided P-Value (Z-test)").font = FONT_BOLD
    ws.cell(9, 6, "=2*(1-NORM.S.DIST(ABS(F8),TRUE))").number_format = "0.00E+00"
    ws.cell(9, 7, "=B11").number_format = "0.00%"
    ws.cell(9, 8, '=IF(F9<G9,"p << 0.05 (Highly Sig.)","Not Significant")')

    # Row 10: Relative Lift & Chi-Square
    ws.cell(10, 1, "Relative Lift (%)").font = FONT_BOLD
    ws.cell(10, 2, "=(B8-C8)/C8").number_format = "+0.00%;-0.00%;0.00%"
    ws.cell(10, 3, "0.00%").font = FONT_MUTED
    ws.cell(10, 4, "+43.09% relative uplift over PSA").font = FONT_MUTED
    ws.cell(10, 5, "Pearson Chi-Square (df = 1)").font = FONT_BOLD
    ws.cell(10, 6, "=F8^2").number_format = "0.0000"
    ws.cell(10, 7, "=CHISQ.DIST.RT(F10,1)").number_format = "0.00E+00"
    ws.cell(10, 8, '=IF(G10<B11,"Significant (Chi2 > 3.84)","NS")')

    # Row 11: Alpha & 95% Lift CI
    ws.cell(11, 1, "Significance Level (alpha)").font = FONT_BOLD
    ws.cell(11, 2, 0.05).number_format = "0.00"
    ws.cell(11, 2).font = FONT_INPUT
    ws.cell(11, 3, 0.80).number_format = "0.00"
    ws.cell(11, 3).font = FONT_INPUT
    ws.cell(11, 4, "Col B = alpha (0.05); Col C = target power (0.80)").font = FONT_MUTED
    ws.cell(11, 5, "95% CI of Abs Lift (Low / High)").font = FONT_BOLD
    ws.cell(11, 6, "=B9-NORM.S.INV(1-B11/2)*G7").number_format = "0.0000%"
    ws.cell(11, 7, "=B9+NORM.S.INV(1-B11/2)*G7").number_format = "0.0000%"
    ws.cell(11, 8, "CI excludes 0 (+0.60 pp to +0.94 pp)")

    for r in range(6, 12):
        for c in range(1, 9):
            ws.cell(r, c).border = BORDER_CELL
            if c in (2, 3, 6, 7) and r >= 6:
                ws.cell(r, c).alignment = Alignment(horizontal="right", vertical="center")
        ws.cell(r, 8).fill = FILL_GREEN if r in (8, 9, 10, 11) else FILL_WHITE

    # Section 2: 2x2 Contingency Table & CHISQ.TEST Verification
    style_section_header(ws, 13, "2. 2x2 Contingency Table (CHISQ.TEST Live Verification)", 8)
    style_table_headers(ws, 14, ["Group", "Observed Converted", "Observed Non-Converted", "Total Users", "Expected Converted", "Expected Non-Converted", "CHISQ.TEST p-value", "Covariate-Adjusted Check"])

    ws.cell(15, 1, "Treatment (Ad)").font = FONT_BOLD
    ws.cell(15, 2, "=B7").number_format = "#,##0"
    ws.cell(15, 3, "=B6-B7").number_format = "#,##0"
    ws.cell(15, 4, "=SUM(B15:C15)").number_format = "#,##0"
    ws.cell(15, 5, "=D15*$B$17/$D$17").number_format = "#,##0.0"
    ws.cell(15, 6, "=D15*$C$17/$D$17").number_format = "#,##0.0"
    ws.cell(15, 7, "=CHISQ.TEST(B15:C16,E15:F16)").number_format = "0.00E+00"
    ws.cell(15, 8, f"Mantel-Haenszel OR = {bal['mh_odds_ratio']:.4f}")

    ws.cell(16, 1, "Control (PSA)").font = FONT_BOLD
    ws.cell(16, 2, "=C7").number_format = "#,##0"
    ws.cell(16, 3, "=C6-C7").number_format = "#,##0"
    ws.cell(16, 4, "=SUM(B16:C16)").number_format = "#,##0"
    ws.cell(16, 5, "=D16*$B$17/$D$17").number_format = "#,##0.0"
    ws.cell(16, 6, "=D16*$C$17/$D$17").number_format = "#,##0.0"
    ws.cell(16, 7, "Matches Z^2 p-value").font = FONT_MUTED
    ws.cell(16, 8, f"MH Stratified Lift = +{bal['mh_stratified_lift_pp']:.3f} pp")

    ws.cell(17, 1, "Total").font = FONT_BOLD
    ws.cell(17, 2, "=SUM(B15:B16)").number_format = "#,##0"
    ws.cell(17, 3, "=SUM(C15:C16)").number_format = "#,##0"
    ws.cell(17, 4, "=SUM(D15:D16)").number_format = "#,##0"
    ws.cell(17, 5, "=SUM(E15:E16)").number_format = "#,##0.0"
    ws.cell(17, 6, "=SUM(F15:F16)").number_format = "#,##0.0"
    ws.cell(17, 7, "").font = FONT_MUTED
    ws.cell(17, 8, f"Logistic G-Comp ATE = +{bal['logistic_gcomp_ate_pp']:.3f} pp")

    for r in (15, 16, 17):
        for c in range(1, 9):
            ws.cell(r, c).border = BORDER_TOTAL if r == 17 else BORDER_CELL

    # Section 3: MDE & Allocation Efficiency (96/4 Actual vs 50/50 Optimal)
    style_section_header(ws, 19, "3. Minimum Detectable Effect (MDE) & Sample Size Design Discipline (96/4 vs. 50/50)", 8)
    style_table_headers(ws, 20, ["Allocation Scenario", "PSA Users (n_ctrl)", "Ad Users (n_trt)", "Total Users (N)", "Baseline CVR (p0)", "MDE Abs Lift (pp, 80% Pwr)", "MDE Rel Lift (%, 80% Pwr)", "Design Takeaway"])

    # Actual 96/4 row 21
    ws.cell(21, 1, "Actual Asymmetric Split (96% / 4%)").font = FONT_BOLD
    ws.cell(21, 2, "=C6").number_format = "#,##0"
    ws.cell(21, 3, "=B6").number_format = "#,##0"
    ws.cell(21, 4, "=B21+C21").number_format = "#,##0"
    ws.cell(21, 5, "=C8").number_format = "0.0000%"
    ws.cell(21, 6, "=(NORM.S.INV(1-$B$11/2)+NORM.S.INV($C$11))*SQRT(E21*(1-E21)*(1/B21+1/C21))").number_format = "0.0000%"
    ws.cell(21, 7, "=F21/E21").number_format = "0.00%"
    ws.cell(21, 8, "Normal approx 13.83% (exact solver 14.48%)")

    # Hypothetical 50/50 row 22
    ws.cell(22, 1, "Optimal Balanced Split (50% / 50%)").font = FONT_BOLD
    ws.cell(22, 2, "=INT(D21/2)").number_format = "#,##0"
    ws.cell(22, 3, "=D21-B22").number_format = "#,##0"
    ws.cell(22, 4, "=B22+C22").number_format = "#,##0"
    ws.cell(22, 5, "=C8").number_format = "0.0000%"
    ws.cell(22, 6, "=(NORM.S.INV(1-$B$11/2)+NORM.S.INV($C$11))*SQRT(E22*(1-E22)*(1/B22+1/C22))").number_format = "0.0000%"
    ws.cell(22, 7, "=F22/E22").number_format = "0.00%"
    ws.cell(22, 8, "2.6x tighter MDE at same N=588K!")

    for r in (21, 22):
        for c in range(1, 9):
            ws.cell(r, c).border = BORDER_CELL

    # Section 4: Required Sample Size Matrix
    style_section_header(ws, 24, "4. Required Sample Size by Target Lift (80% Power, alpha = 0.05): 50/50 vs. 96/4 Split", 8)
    style_table_headers(ws, 25, ["Target Relative Lift (%)", "Target Abs Lift (pp)", "50/50 Per-Arm N", "50/50 Total N", "96/4 PSA Arm N", "96/4 Ad Arm N", "96/4 Total N", "Sample Savings w/ 50/50"])

    for idx, row in mde_df.iterrows():
        r = 26 + idx
        ws.cell(r, 1, row["target_rel_lift_pct"] / 100.0).number_format = "0.00%"
        ws.cell(r, 1).font = FONT_INPUT
        ws.cell(r, 2, f"=A{r}*$C$8").number_format = "0.0000%"
        # Per-arm 50/50 formula (normal approx based on p0 & p1)
        ws.cell(r, 3, f"=ROUND(((NORM.S.INV(1-$B$11/2)*SQRT(2*(($C$8+($C$8+B{r}))/2)*(1-($C$8+($C$8+B{r}))/2))+NORM.S.INV($C$11)*SQRT($C$8*(1-$C$8)+($C$8+B{r})*(1-($C$8+B{r}))))/B{r})^2,0)").number_format = "#,##0"
        ws.cell(r, 4, f"=2*C{r}").number_format = "#,##0"
        # 96/4 split: k = 24
        ws.cell(r, 5, f"=ROUND(((NORM.S.INV(1-$B$11/2)*SQRT((($C$8+24*($C$8+B{r}))/25)*(1-($C$8+24*($C$8+B{r}))/25)*(1+1/24))+NORM.S.INV($C$11)*SQRT($C$8*(1-$C$8)+($C$8+B{r})*(1-($C$8+B{r}))/24))/B{r})^2,0)").number_format = "#,##0"
        ws.cell(r, 6, f"=24*E{r}").number_format = "#,##0"
        ws.cell(r, 7, f"=E{r}+F{r}").number_format = "#,##0"
        ws.cell(r, 8, f"=1-D{r}/G{r}").number_format = "0.0%"
        for c in range(1, 9):
            ws.cell(r, c).border = BORDER_CELL
            if r % 2 == 1:
                ws.cell(r, c).fill = FILL_ZEBRA

    ws.freeze_panes = "A6"
    autofit_columns(ws)


def build_fatigue_tab(wb: openpyxl.Workbook, freq_df: pd.DataFrame, cap_df: pd.DataFrame) -> None:
    ws = wb.create_sheet("Creative Fatigue & Cap")
    ws.views.sheetView[0].showGridLines = True
    style_banner(
        ws,
        "Creative Fatigue & Diminishing Returns Analysis by Impression Frequency",
        "Comparing Treatment (Ad) vs. Control (PSA) within matched frequency buckets isolates true incremental lift from user activity bias",
        13,
    )

    style_section_header(ws, 4, "1. Conversion Rate, Incremental Lift & Impression Yield Across 12 Frequency Tiers", 13)
    headers = [
        "Frequency Tier", "Ad Users", "Ad Conv", "Ad Imps", "PSA Users", "PSA Conv",
        "Ad CVR %", "PSA CVR %", "Inc. Lift (pp)", "Z-Stat", "P-Value", "Conv / 10k Imps", "Strategic Regime"
    ]
    style_table_headers(ws, 5, headers)

    for idx, row in freq_df.iterrows():
        r = 6 + idx
        ws.cell(r, 1, row["freq_bucket"]).font = FONT_BOLD
        ws.cell(r, 2, int(row["ad_users"])).number_format = "#,##0"
        ws.cell(r, 3, int(row["ad_conv"])).number_format = "#,##0"
        ws.cell(r, 4, int(row["ad_imps"])).number_format = "#,##0"
        ws.cell(r, 5, int(row["psa_users"])).number_format = "#,##0"
        ws.cell(r, 6, int(row["psa_conv"])).number_format = "#,##0"
        for ic in (2, 3, 4, 5, 6):
            ws.cell(r, ic).font = FONT_INPUT

        ws.cell(r, 7, f"=C{r}/B{r}").number_format = "0.00%"
        ws.cell(r, 8, f"=F{r}/E{r}").number_format = "0.00%"
        ws.cell(r, 9, f"=G{r}-H{r}").number_format = "+0.00%;-0.00%;0.00%"
        ws.cell(r, 10, f"=(G{r}-H{r})/SQRT(((C{r}+F{r})/(B{r}+E{r}))*(1-(C{r}+F{r})/(B{r}+E{r}))*(1/B{r}+1/E{r}))").number_format = "0.00"
        ws.cell(r, 11, f"=2*(1-NORM.S.DIST(ABS(J{r}),TRUE))").number_format = "0.0000"
        ws.cell(r, 12, f"=C{r}/D{r}*10000").number_format = "0.00"

        if idx <= 3:
            regime_txt = "Sub-Threshold (No Sig. Lift)"
            r_fill = FILL_ZEBRA
        elif idx <= 7:
            regime_txt = "Sweet Spot (High ROI)"
            r_fill = FILL_GREEN
        elif idx <= 9:
            regime_txt = "Fatigue Onset (Diminishing Yield)"
            r_fill = FILL_AMBER
        else:
            regime_txt = "Saturated / Waste (No Lift)"
            r_fill = FILL_RED
        ws.cell(r, 13, regime_txt).font = FONT_BOLD

        for c in range(1, 14):
            ws.cell(r, c).border = BORDER_CELL
            if c == 13:
                ws.cell(r, c).fill = r_fill
            elif r % 2 == 1:
                ws.cell(r, c).fill = FILL_ZEBRA

    # Total row 18
    ws.cell(18, 1, "TOTAL").font = FONT_BOLD
    for c, col_l in [(2, "B"), (3, "C"), (4, "D"), (5, "E"), (6, "F")]:
        ws.cell(18, c, f"=SUM({col_l}6:{col_l}17)").number_format = "#,##0"
        ws.cell(18, c).font = FONT_BOLD
    ws.cell(18, 7, "=C18/B18").number_format = "0.00%"
    ws.cell(18, 8, "=F18/E18").number_format = "0.00%"
    ws.cell(18, 9, "=G18-H18").number_format = "+0.00%;-0.00%;0.00%"
    ws.cell(18, 10, "=(G18-H18)/SQRT(((C18+F18)/(B18+E18))*(1-(C18+F18)/(B18+E18))*(1/B18+1/E18))").number_format = "0.00"
    ws.cell(18, 11, "=2*(1-NORM.S.DIST(ABS(J18),TRUE))").number_format = "0.00E+00"
    ws.cell(18, 12, "=C18/D18*10000").number_format = "0.00"
    ws.cell(18, 13, "Overall Benchmark").font = FONT_BOLD
    for c in range(1, 14):
        ws.cell(18, c).border = BORDER_TOTAL
        ws.cell(18, c).fill = FILL_SEC

    # Section 2: Frequency Cap Simulation Table
    style_section_header(ws, 20, "2. Frequency Cap Simulation: Excess Impressions Saved & Share of Spend Reclaimed", 8)
    style_table_headers(ws, 21, ["Frequency Cap", "Users > Cap", "% of Ad Users", "Excess Imps Above Cap", "% Total Ad Imps Saved", "Conv. in Users > Cap", "% Total Conv. (Users > Cap)", "Recommendation"])

    for idx, row in cap_df.iterrows():
        r = 22 + idx
        cap_v = int(row["freq_cap"])
        ws.cell(r, 1, cap_v).number_format = "#,##0"
        ws.cell(r, 1).font = FONT_INPUT
        ws.cell(r, 2, int(row["users_above_cap"])).number_format = "#,##0"
        ws.cell(r, 2).font = FONT_INPUT
        ws.cell(r, 3, f"=B{r}/$B$18").number_format = "0.00%"
        ws.cell(r, 4, int(row["excess_impressions_saved"])).number_format = "#,##0"
        ws.cell(r, 4).font = FONT_INPUT
        ws.cell(r, 5, f"=D{r}/$D$18").number_format = "0.00%"
        ws.cell(r, 6, int(row["conversions_in_capped_users"])).number_format = "#,##0"
        ws.cell(r, 6).font = FONT_INPUT
        ws.cell(r, 7, f"=F{r}/$C$18").number_format = "0.00%"
        rec = "RECOMMENDED HARD CAP (Peak Plateau)" if cap_v == 125 else ("Conservative Cap" if cap_v == 150 else ("Too Aggressive (Cuts Peak)" if cap_v < 120 else "Baseline / Too Loose"))
        ws.cell(r, 8, rec).font = FONT_BOLD if cap_v == 125 else FONT_DATA
        for c in range(1, 9):
            ws.cell(r, c).border = BORDER_CELL
            if cap_v == 125:
                ws.cell(r, c).fill = FILL_GREEN

    # Native openpyxl LineChart for Ad CVR vs PSA CVR
    chart = LineChart()
    chart.title = "Creative Fatigue Curve: Ad vs. PSA Conversion Rate by Frequency"
    chart.style = 10
    chart.y_axis.title = "Conversion Rate"
    chart.y_axis.number_format = "0.0%"
    chart.x_axis.title = "Impression Frequency Tier"
    data_ref = Reference(ws, min_col=7, max_col=8, min_row=5, max_row=17)
    cats_ref = Reference(ws, min_col=1, min_row=6, max_row=17)
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    chart.width = 18
    chart.height = 10
    ws.add_chart(chart, "A29")

    ws.freeze_panes = "A6"
    autofit_columns(ws)


def build_dayparting_tab(wb: openpyxl.Workbook, day_df: pd.DataFrame, block_df: pd.DataFrame, hour_df: pd.DataFrame) -> None:
    ws = wb.create_sheet("Dayparting & Bidding")
    ws.views.sheetView[0].showGridLines = True
    style_banner(
        ws,
        "Dayparting Efficiency & Programmatic Bid Multiplier Recommendations",
        "Bidding weights optimize incremental lift vs. PSA rather than raw CVR to prevent paying for organic conversions",
        12,
    )

    # Section 1: Day of Week
    style_section_header(ws, 4, "1. Day-of-Week Performance & Bid Multiplier Schedule", 12)
    d_headers = [
        "Day of Week", "Ad Users", "Ad Conv", "PSA Users", "PSA Conv",
        "Ad CVR %", "PSA CVR %", "Inc. Lift (pp)", "Z-Stat", "P-Value (Raw)", "Traffic Share %", "Recommended Bid Action"
    ]
    style_table_headers(ws, 5, d_headers)

    for idx, row in day_df.iterrows():
        r = 6 + idx
        ws.cell(r, 1, row["most ads day"]).font = FONT_BOLD
        ws.cell(r, 2, int(row["ad_users"])).number_format = "#,##0"
        ws.cell(r, 3, int(row["ad_conv"])).number_format = "#,##0"
        ws.cell(r, 4, int(row["psa_users"])).number_format = "#,##0"
        ws.cell(r, 5, int(row["psa_conv"])).number_format = "#,##0"
        for ic in (2, 3, 4, 5):
            ws.cell(r, ic).font = FONT_INPUT
        ws.cell(r, 6, f"=C{r}/B{r}").number_format = "0.00%"
        ws.cell(r, 7, f"=E{r}/D{r}").number_format = "0.00%"
        ws.cell(r, 8, f"=F{r}-G{r}").number_format = "+0.00%;-0.00%;0.00%"
        ws.cell(r, 9, f"=(F{r}-G{r})/SQRT(((C{r}+E{r})/(B{r}+D{r}))*(1-(C{r}+E{r})/(B{r}+D{r}))*(1/B{r}+1/D{r}))").number_format = "0.00"
        ws.cell(r, 10, f"=2*(1-NORM.S.DIST(ABS(I{r}),TRUE))").number_format = "0.0000"
        ws.cell(r, 11, f"=B{r}/$B$13").number_format = "0.0%"
        ws.cell(r, 12, row["bid_recommendation"]).font = FONT_BOLD
        for c in range(1, 13):
            ws.cell(r, c).border = BORDER_CELL
            if c == 12:
                if "Scale Up" in row["bid_recommendation"]:
                    ws.cell(r, c).fill = FILL_GREEN
                elif "Pull Back" in row["bid_recommendation"]:
                    ws.cell(r, c).fill = FILL_RED
                else:
                    ws.cell(r, c).fill = FILL_AMBER

    # Total row 13
    ws.cell(13, 1, "TOTAL").font = FONT_BOLD
    for c, col_l in [(2, "B"), (3, "C"), (4, "D"), (5, "E")]:
        ws.cell(13, c, f"=SUM({col_l}6:{col_l}12)").number_format = "#,##0"
        ws.cell(13, c).font = FONT_BOLD
    ws.cell(13, 6, "=C13/B13").number_format = "0.00%"
    ws.cell(13, 7, "=E13/D13").number_format = "0.00%"
    ws.cell(13, 8, "=F13-G13").number_format = "+0.00%;-0.00%;0.00%"
    ws.cell(13, 9, "=(F13-G13)/SQRT(((C13+E13)/(B13+D13))*(1-(C13+E13)/(B13+D13))*(1/B13+1/D13))").number_format = "0.00"
    ws.cell(13, 10, "=2*(1-NORM.S.DIST(ABS(I13),TRUE))").number_format = "0.00E+00"
    ws.cell(13, 11, "=SUM(K6:K12)").number_format = "0.0%"
    ws.cell(13, 12, "Reallocate Thu/Fri -> Tue/Mon/Wed").font = FONT_BOLD
    for c in range(1, 13):
        ws.cell(13, c).border = BORDER_TOTAL
        ws.cell(13, c).fill = FILL_SEC

    # Section 2: Time Blocks
    style_section_header(ws, 15, "2. Intraday Time-Block Performance (Separating Incremental Lift from Organic Peaks)", 12)
    style_table_headers(ws, 16, ["Time Block", "Ad Users", "Ad Conv", "PSA Users", "PSA Conv", "Ad CVR %", "PSA CVR %", "Inc. Lift (pp)", "Z-Stat", "P-Value", "Traffic Share %", "Bid Strategy"])

    block_recs = {
        "00:00-06:59 (Overnight)": "-40% Bid Floor (Tiny PSA base; low intent)",
        "07:00-10:59 (Morning)": "+10% to +15% (Strong Rel. Lift +75%)",
        "11:00-14:59 (Midday Peak)": "+25% to +30% (Core Volume + Highest Z=5.12)",
        "15:00-19:59 (Late Afternoon)": "-15% Trim (High Organic PSA 2.48% Cannibalization)",
        "20:00-23:59 (Evening Peak)": "+25% (High CVR 2.76% + Strong Lift +0.97 pp)",
    }
    for idx, row in block_df.iterrows():
        r = 17 + idx
        ws.cell(r, 1, row["hr_block"]).font = FONT_BOLD
        ws.cell(r, 2, int(row["ad_users"])).number_format = "#,##0"
        ws.cell(r, 3, int(row["ad_conv"])).number_format = "#,##0"
        ws.cell(r, 4, int(row["psa_users"])).number_format = "#,##0"
        ws.cell(r, 5, int(row["psa_conv"])).number_format = "#,##0"
        for ic in (2, 3, 4, 5):
            ws.cell(r, ic).font = FONT_INPUT
        ws.cell(r, 6, f"=C{r}/B{r}").number_format = "0.00%"
        ws.cell(r, 7, f"=E{r}/D{r}").number_format = "0.00%"
        ws.cell(r, 8, f"=F{r}-G{r}").number_format = "+0.00%;-0.00%;0.00%"
        ws.cell(r, 9, f"=(F{r}-G{r})/SQRT(((C{r}+E{r})/(B{r}+D{r}))*(1-(C{r}+E{r})/(B{r}+D{r}))*(1/B{r}+1/D{r}))").number_format = "0.00"
        ws.cell(r, 10, f"=2*(1-NORM.S.DIST(ABS(I{r}),TRUE))").number_format = "0.0000"
        ws.cell(r, 11, f"=B{r}/$B$13").number_format = "0.0%"
        ws.cell(r, 12, block_recs[row["hr_block"]]).font = FONT_BOLD
        for c in range(1, 13):
            ws.cell(r, c).border = BORDER_CELL

    # Section 3: 24-Hour Granular Table
    style_section_header(ws, 23, "3. Hourly Granular Breakdown (Hours 00 - 23)", 12)
    style_table_headers(ws, 24, ["Hour", "Ad Users", "Ad Conv", "PSA Users", "PSA Conv", "Ad CVR %", "PSA CVR %", "Inc. Lift (pp)", "Z-Stat", "P-Value", "Traffic Share %", "Conv / 10k Imps"])

    for idx, row in hour_df.iterrows():
        r = 25 + idx
        ws.cell(r, 1, int(row["most ads hour"])).number_format = "00"
        ws.cell(r, 2, int(row["ad_users"])).number_format = "#,##0"
        ws.cell(r, 3, int(row["ad_conv"])).number_format = "#,##0"
        ws.cell(r, 4, int(row["psa_users"])).number_format = "#,##0"
        ws.cell(r, 5, int(row["psa_conv"])).number_format = "#,##0"
        for ic in (2, 3, 4, 5):
            ws.cell(r, ic).font = FONT_INPUT
        ws.cell(r, 6, f"=C{r}/B{r}").number_format = "0.00%"
        ws.cell(r, 7, f"=E{r}/D{r}").number_format = "0.00%"
        ws.cell(r, 8, f"=F{r}-G{r}").number_format = "+0.00%;-0.00%;0.00%"
        ws.cell(r, 9, f'=IFERROR((F{r}-G{r})/SQRT(((C{r}+E{r})/(B{r}+D{r}))*(1-(C{r}+E{r})/(B{r}+D{r}))*(1/B{r}+1/D{r})),0)').number_format = "0.00"
        ws.cell(r, 10, f'=IF(I{r}=0,1,2*(1-NORM.S.DIST(ABS(I{r}),TRUE)))').number_format = "0.0000"
        ws.cell(r, 11, f"=B{r}/$B$13").number_format = "0.0%"
        ws.cell(r, 12, round(float(row["conv_per_10k_imp"]), 2)).number_format = "0.00"
        ws.cell(r, 12).font = FONT_INPUT
        for c in range(1, 13):
            ws.cell(r, c).border = BORDER_CELL
            if r % 2 == 1:
                ws.cell(r, c).fill = FILL_ZEBRA

    # Native BarChart for Day of Week Incremental Lift
    chart = BarChart()
    chart.type = "col"
    chart.title = "Day-of-Week Incremental Lift vs. PSA (pp)"
    chart.y_axis.number_format = "0.00%"
    chart.y_axis.title = "Incremental Lift (pp)"
    data_ref = Reference(ws, min_col=8, max_col=8, min_row=5, max_row=12)
    cats_ref = Reference(ws, min_col=1, min_row=6, max_row=12)
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    chart.legend = None
    chart.width = 16
    chart.height = 9
    ws.add_chart(chart, "A50")

    ws.freeze_panes = "A6"
    autofit_columns(ws)


def build_day_hour_matrix_tab(wb: openpyxl.Workbook, dh_df: pd.DataFrame) -> None:
    ws = wb.create_sheet("Day x Hour Matrix")
    ws.views.sheetView[0].showGridLines = True
    style_banner(
        ws,
        "Day x Hour Conversion & Incremental Lift Matrix (7 x 24 = 168 Windows)",
        "Color-scaled heatmaps across Monday-Sunday and Hours 00-23; grey italic entries indicate low sample cells (n_ad < 500)",
        26,
    )

    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    cvr_piv = dh_df.pivot(index="most ads day", columns="most ads hour", values="ad_cvr").reindex(days)
    users_piv = dh_df.pivot(index="most ads day", columns="most ads hour", values="ad_users").reindex(days)
    lift_piv = dh_df.pivot(index="most ads day", columns="most ads hour", values="lift_pp").reindex(days)

    # Matrix 1: Ad CVR %
    style_section_header(ws, 4, "1. Treatment (Ad) Conversion Rate (%) by Day x Hour", 26)
    headers = ["Day \\ Hour"] + [f"{h:02d}:00" for h in range(24)] + ["Row Avg"]
    style_table_headers(ws, 5, headers)
    for i, d in enumerate(days):
        r = 6 + i
        ws.cell(r, 1, d).font = FONT_BOLD
        ws.cell(r, 1).border = BORDER_CELL
        for h in range(24):
            c = 2 + h
            val = float(cvr_piv.loc[d, h])
            n_u = int(users_piv.loc[d, h])
            cell = ws.cell(r, c, val)
            cell.number_format = "0.0%"
            cell.border = BORDER_CELL
            cell.font = FONT_MUTED if n_u < 500 else FONT_DATA
        avg_c = ws.cell(r, 26, f"=AVERAGE(B{r}:Y{r})")
        avg_c.number_format = "0.00%"
        avg_c.font = FONT_BOLD
        avg_c.border = BORDER_CELL

    ws.conditional_formatting.add(
        "B6:Y12",
        ColorScaleRule(
            start_type="min", start_color="FEF9C3",
            mid_type="percentile", mid_value=50, mid_color="A7F3D0",
            end_type="max", end_color="0F766E",
        ),
    )

    # Matrix 2: Incremental Lift (pp)
    style_section_header(ws, 14, "2. Incremental Lift vs. PSA (Percentage Points) by Day x Hour", 26)
    style_table_headers(ws, 15, headers, fill=FILL_TEAL)
    for i, d in enumerate(days):
        r = 16 + i
        ws.cell(r, 1, d).font = FONT_BOLD
        ws.cell(r, 1).border = BORDER_CELL
        for h in range(24):
            c = 2 + h
            val = float(lift_piv.loc[d, h]) / 100.0
            n_u = int(users_piv.loc[d, h])
            cell = ws.cell(r, c, val)
            cell.number_format = "+0.0%;-0.0%;0.0%"
            cell.border = BORDER_CELL
            cell.font = FONT_MUTED if n_u < 500 else FONT_DATA
        avg_c = ws.cell(r, 26, f"=AVERAGE(B{r}:Y{r})")
        avg_c.number_format = "+0.00%;-0.00%;0.00%"
        avg_c.font = FONT_BOLD
        avg_c.border = BORDER_CELL

    # Matrix 3: Ad User Volume
    style_section_header(ws, 24, "3. Treatment (Ad) User Volume by Day x Hour", 26)
    headers_v = ["Day \\ Hour"] + [f"{h:02d}:00" for h in range(24)] + ["Day Total"]
    style_table_headers(ws, 25, headers_v)
    for i, d in enumerate(days):
        r = 26 + i
        ws.cell(r, 1, d).font = FONT_BOLD
        ws.cell(r, 1).border = BORDER_CELL
        for h in range(24):
            c = 2 + h
            cell = ws.cell(r, c, int(users_piv.loc[d, h]))
            cell.number_format = "#,##0"
            cell.border = BORDER_CELL
            cell.font = FONT_DATA
        tot_c = ws.cell(r, 26, f"=SUM(B{r}:Y{r})")
        tot_c.number_format = "#,##0"
        tot_c.font = FONT_BOLD
        tot_c.border = BORDER_CELL

    ws.cell(33, 1, "Hour Total").font = FONT_BOLD
    ws.cell(33, 1).border = BORDER_TOTAL
    for h in range(24):
        c = 2 + h
        col_l = get_column_letter(c)
        cell = ws.cell(33, c, f"=SUM({col_l}26:{col_l}32)")
        cell.number_format = "#,##0"
        cell.font = FONT_BOLD
        cell.border = BORDER_TOTAL
    grand = ws.cell(33, 26, "=SUM(Z26:Z32)")
    grand.number_format = "#,##0"
    grand.font = FONT_BOLD
    grand.border = BORDER_TOTAL

    ws.freeze_panes = "B6"
    ws.column_dimensions["A"].width = 14
    for h in range(24):
        ws.column_dimensions[get_column_letter(2 + h)].width = 7.8
    ws.column_dimensions["Z"].width = 11.5


def build_executive_summary_tab(wb: openpyxl.Workbook, summary: dict) -> None:
    ws = wb.active
    ws.title = "Executive Summary"
    ws.views.sheetView[0].showGridLines = True
    style_banner(
        ws,
        "Creative & Landing Page A/B Testing Analysis — Executive Summary",
        "Dataset: Kaggle marketing_AB.csv (588,101 unique users | 14.6M impressions) | Live-linked to statistical model tabs",
        6,
    )

    bal = summary["balance_and_adjusted"]
    realloc = summary["reallocation_simulation"]

    # Section 1: Headline KPI Summary (Live cross-sheet links)
    style_section_header(ws, 4, "1. Experiment Headline Scorecard (Live Links to 'Z-Test & MDE')", 6)
    style_table_headers(ws, 5, ["Metric", "Value", "Benchmark / Detail", "Statistical Status", "Interpretation", "Tab Source"])

    kpis = [
        ("Total Experiment Users", "='Z-Test & MDE'!G6", "#,##0", "564,577 Ad / 23,524 PSA", "96% / 4% Split", "Zero nulls, zero duplicates", "Z-Test & MDE"),
        ("Control (PSA) Baseline CVR", "='Z-Test & MDE'!C8", "0.00%", "95% Wilson CI: 1.62% - 1.96%", "Baseline", "Organic conversion without ad", "Z-Test & MDE"),
        ("Treatment (Ad) CVR", "='Z-Test & MDE'!B8", "0.00%", "95% Wilson CI: 2.51% - 2.60%", "14,423 Conv.", "Strong creative/LP engagement", "Z-Test & MDE"),
        ("Absolute Lift (pp)", "='Z-Test & MDE'!B9", "+0.00%;-0.00%;0.00%", "95% CI: +0.60 pp to +0.94 pp", "p = 1.71e-13", "Z = 7.37, Chi2 = 54.32 (p << 0.05)", "Z-Test & MDE"),
        ("Relative Conversion Lift", "='Z-Test & MDE'!B10", "+0.0%;-0.0%;0.0%", f"MH Adj. OR = {bal['mh_odds_ratio']:.2f}", f"G-ATE +{bal['logistic_gcomp_ate_pp']:.2f}pp", "Holds after controlling for freq/day/hr", "Z-Test & MDE"),
        ("Actual MDE (80% Power, 96/4)", "='Z-Test & MDE'!G21", "0.0%", "Exact solver: 14.48% rel (0.26 pp)", "Power > 99.9%", "50/50 split cuts MDE to 5.4% (or -85% N)", "Z-Test & MDE"),
    ]
    for idx, (m, fml, fmt, bench, stat, interp, src) in enumerate(kpis):
        r = 6 + idx
        ws.cell(r, 1, m).font = FONT_BOLD
        c_val = ws.cell(r, 2, fml)
        c_val.number_format = fmt
        c_val.font = FONT_BOLD
        c_val.alignment = Alignment(horizontal="right", vertical="center")
        ws.cell(r, 3, bench).font = FONT_DATA
        ws.cell(r, 4, stat).font = FONT_BOLD
        ws.cell(r, 4).fill = FILL_GREEN if idx >= 3 else FILL_WHITE
        ws.cell(r, 5, interp).font = FONT_DATA
        ws.cell(r, 6, src).font = FONT_MUTED
        for c in range(1, 7):
            ws.cell(r, c).border = BORDER_CELL

    # Section 2: Creative Fatigue & Frequency Cap Findings
    style_section_header(ws, 13, "2. Creative Fatigue & Frequency Cap Insights (Live Links to 'Creative Fatigue & Cap')", 6)
    style_table_headers(ws, 14, ["Frequency Regime", "Ad Users", "Ad Imps", "Ad CVR %", "Inc. Lift vs. PSA", "Key Takeaway"])

    regimes = [
        ("01-30 Ads (Sub-Threshold)", "=SUM('Creative Fatigue & Cap'!B6:B9)", "=SUM('Creative Fatigue & Cap'!D6:D9)", "=SUM('Creative Fatigue & Cap'!C6:C9)/B15", "77.8% of users, 32.7% imps; NO sig. lift (+0.01 pp, p=0.87)"),
        ("31-125 Ads (Sweet Spot)", "=SUM('Creative Fatigue & Cap'!B10:B13)", "=SUM('Creative Fatigue & Cap'!D10:D13)", "=SUM('Creative Fatigue & Cap'!C10:C13)/B16", "19.7% of users generate 62.2% of conversions; peak efficiency 76-100 (17.6/10k)"),
        ("126-200 Ads (Fatigue Onset)", "=SUM('Creative Fatigue & Cap'!B14:B15)", "=SUM('Creative Fatigue & Cap'!D14:D15)", "=SUM('Creative Fatigue & Cap'!C14:C15)/B17", "CVR declines from 18.1% peak; yield drops 39% to 11.2/10k imps"),
        ("201+ Ads (Full Saturation)", "=SUM('Creative Fatigue & Cap'!B16:B17)", "=SUM('Creative Fatigue & Cap'!D16:D17)", "=SUM('Creative Fatigue & Cap'!C16:C17)/B18", "13.2% of imps burned on 1.0% users; ZERO lift (+0.07 pp, p=0.97)"),
    ]
    lifts_expr = [
        "=SUM('Creative Fatigue & Cap'!C6:C9)/SUM('Creative Fatigue & Cap'!B6:B9)-SUM('Creative Fatigue & Cap'!F6:F9)/SUM('Creative Fatigue & Cap'!E6:E9)",
        "=SUM('Creative Fatigue & Cap'!C10:C13)/SUM('Creative Fatigue & Cap'!B10:B13)-SUM('Creative Fatigue & Cap'!F10:F13)/SUM('Creative Fatigue & Cap'!E10:E13)",
        "=SUM('Creative Fatigue & Cap'!C14:C15)/SUM('Creative Fatigue & Cap'!B14:B15)-SUM('Creative Fatigue & Cap'!F14:F15)/SUM('Creative Fatigue & Cap'!E14:E15)",
        "=SUM('Creative Fatigue & Cap'!C16:C17)/SUM('Creative Fatigue & Cap'!B16:B17)-SUM('Creative Fatigue & Cap'!F16:F17)/SUM('Creative Fatigue & Cap'!E16:E17)",
    ]
    for idx, ((name, fu, fi, fcvr, note), flift) in enumerate(zip(regimes, lifts_expr)):
        r = 15 + idx
        ws.cell(r, 1, name).font = FONT_BOLD
        ws.cell(r, 2, fu).number_format = "#,##0"
        ws.cell(r, 3, fi).number_format = "#,##0"
        ws.cell(r, 4, fcvr).number_format = "0.00%"
        ws.cell(r, 5, flift).number_format = "+0.00%;-0.00%;0.00%"
        ws.cell(r, 6, note).font = FONT_DATA
        for c in range(1, 7):
            ws.cell(r, c).border = BORDER_CELL
            if idx == 1:
                ws.cell(r, c).fill = FILL_GREEN
            elif idx == 3:
                ws.cell(r, c).fill = FILL_RED

    # Section 3: Exact Budget & Bidding Recommendations
    style_section_header(ws, 20, "3. Actionable Budget, Bidding & Experimentation Recommendations", 6)
    style_table_headers(ws, 21, ["Lever", "Exact Rule / Target", "Scope Affected", "Impressions Reclaimed / Shifted", "Expected Impact", "Implementation Priority"])

    recs = [
        ("1. Hard Frequency Cap", "Cap at 125 ads / user (rotate creative @ 75)", "2.58% of users (14,583)", f"{realloc['cap_125_excess_imps']:,} imps (9.99%)", f"+{realloc['est_gain_from_cap_125_realloc']:.0f} est. incremental conversions if redeployed to Mon-Wed", "P0 - Immediate"),
        ("2. Day-of-Week Bid Modifiers", "Tue/Mon/Wed +25% to +35%; Fri/Sat 0% to -10%; Thu/Sun -25% to -35%", "Thu & Sun = 28.6% traffic (NS lift)", f"~{realloc['thu_35pct_shifted_imps']:,} imps (35% of Thu)", f"+{realloc['est_gain_from_thu_to_mtw_shift']:.0f} est. incremental conversions from Thu -> Mon-Wed shift", "P0 - Immediate"),
        ("3. Intraday Bid Modifiers", "11-14h & 20-23h +25% to +30%; 15-19h -15% (organic peak); 00-06h -40%", "15-19h = 30.2% imps (high PSA 2.48%)", "Eliminates organic cannibalization + overnight floor", "Higher true iROAS / lower blended CPA", "P1 - Week 1"),
        ("4. A/B Test Allocation", "Use 50/50 randomization (10-15% holdout min) instead of 96/4", "All future creative/LP tests", "85.0% sample savings at 14.5% MDE", "Detects 5.5% rel. lift vs 14.5% at same N=588K", "P1 - Experiment Ops"),
    ]
    for idx, row_vals in enumerate(recs):
        r = 22 + idx
        for c, val in enumerate(row_vals, start=1):
            cell = ws.cell(r, c, val)
            cell.font = FONT_BOLD if c in (1, 6) else FONT_DATA
            cell.border = BORDER_CELL
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.row_dimensions[r].height = 30

    ws.freeze_panes = "A6"
    autofit_columns(ws, min_w=14, max_w=46)


def main() -> None:
    summary = json.loads((OUT_DIR / "analysis_summary.json").read_text(encoding="utf-8"))
    mde_df = pd.read_csv(OUT_DIR / "mde_sample_size_matrix.csv")
    freq_df = pd.read_csv(OUT_DIR / "frequency_fatigue.csv")
    cap_df = pd.read_csv(OUT_DIR / "frequency_cap_simulation.csv")
    day_df = pd.read_csv(OUT_DIR / "dayparting_day.csv")
    block_df = pd.read_csv(OUT_DIR / "dayparting_time_blocks.csv")
    hour_df = pd.read_csv(OUT_DIR / "dayparting_hour.csv")
    dh_df = pd.read_csv(OUT_DIR / "day_hour_matrix.csv")

    wb = openpyxl.Workbook()
    build_executive_summary_tab(wb, summary)
    build_ztest_mde_tab(wb, summary, mde_df)
    build_fatigue_tab(wb, freq_df, cap_df)
    build_dayparting_tab(wb, day_df, block_df, hour_df)
    build_day_hour_matrix_tab(wb, dh_df)

    wb.save(XLSX_PATH)
    print("Excel workbook created:", XLSX_PATH)


if __name__ == "__main__":
    main()
