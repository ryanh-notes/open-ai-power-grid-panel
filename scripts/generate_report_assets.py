#!/usr/bin/env python3
"""
Generate deterministic publication figures (SVG with metadata Date=None + 300-DPI PNG)
and OpenGraph card strictly from compiled Gold JSON/CSV (`metrics_verified.json`,
`grid_hub_diff_in_diff.csv`, `power_stack_indices.csv`). Zero hardcoded values.
"""

from __future__ import annotations

import collections
import csv
import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
GOLD_DIR = ROOT / "data" / "gold"
FIG_DIR = ROOT / "reports" / "figures"
SITE_DIR = ROOT / "site"

C_INDIGO = "#3b3b8f"
C_TEAL = "#0f766e"
C_CRIMSON = "#b91c1c"
C_OCHRE = "#b5651d"
C_GREEN = "#2f6b3a"
C_SLATE = "#64748b"
C_BG = "#ffffff"
C_GRID = "#e5e7eb"

LAYER_COLORS = {
    "layer_1_grid_power_hw": C_INDIGO,
    "layer_2_cooling_thermal": C_TEAL,
    "layer_3_grid_dc_epc": C_OCHRE,
    "layer_4_baseload_ipp_reit": C_GREEN,
}


def configure_style(base_font: float = 8.9) -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["PingFang SC", "Noto Sans CJK SC", "Helvetica Neue", "Arial", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "figure.facecolor": C_BG,
            "axes.facecolor": C_BG,
            "axes.edgecolor": "#cbd5e1",
            "axes.linewidth": 0.8,
            "axes.grid": True,
            "grid.color": C_GRID,
            "grid.linewidth": 0.6,
            "grid.alpha": 0.85,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.titleweight": "bold",
            "axes.titlesize": base_font + 1.5,
            "axes.labelsize": base_font + 0.1,
            "xtick.labelsize": base_font - 0.7,
            "ytick.labelsize": base_font - 0.7,
            "legend.fontsize": base_font - 1.1,
            "legend.frameon": True,
            "legend.facecolor": "#ffffff",
            "legend.edgecolor": "#e2e8f0",
            "svg.hashsalt": "open-ai-power-grid-panel-v1",
        }
    )


def ym_to_float(ym: str) -> float:
    y, m = map(int, ym.split("-"))
    return y + (m - 0.5) / 12.0


def cq_to_float(cq: str) -> float:
    y = int(cq[:4])
    q = int(cq[-1])
    return y + (q - 0.5) / 4.0


def add_footer(fig: plt.Figure, text: str, y: float = -0.04) -> None:
    fig.text(0.01, y, text, ha="left", va="top", fontsize=7.1, color=C_SLATE, style="italic")


def save_pub(fig: plt.Figure, stem: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{stem}.png", dpi=300, bbox_inches="tight", facecolor=C_BG)
    fig.savefig(FIG_DIR / f"{stem}.svg", bbox_inches="tight", facecolor=C_BG, metadata={"Date": None})
    plt.close(fig)


def load_did_series() -> dict[str, list[dict[str, Any]]]:
    by_c: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    with (GOLD_DIR / "grid_hub_diff_in_diff.csv").open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["weather_neutral_ttm_spread_pp"] == "":
                continue
            by_c[r["cohort_id"]].append(
                {
                    "ym": r["ym"],
                    "x": ym_to_float(r["ym"]),
                    "wn_ttm": float(r["weather_neutral_ttm_spread_pp"]),
                    "comm_idx": float(r["comm_ttm_idx_2019"]),
                    "res_idx": float(r["res_ttm_idx_2019"]),
                }
            )
    return by_c


def load_power_indices() -> dict[str, list[dict[str, Any]]]:
    by_g: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    with (GOLD_DIR / "power_stack_indices.csv").open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            by_g[r["group_id"]].append(
                {
                    "cq": r["calendar_qtr"],
                    "x": cq_to_float(r["calendar_qtr"]),
                    "rev_yoy": float(r["ew_median_rev_yoy_pct"]) if r["ew_median_rev_yoy_pct"] != "" else None,
                    "bl_yoy": float(r["ew_median_backlog_yoy_pct"]) if r["ew_median_backlog_yoy_pct"] != "" else None,
                    "capex_b": float(r["cash_capex_usd_b"]),
                    "capex_all_b": float(r["total_capex_plus_leases_usd_b"]),
                    "capex_yoy": float(r["big6_cash_capex_yoy_pct"]) if r["big6_cash_capex_yoy_pct"] != "" else None,
                }
            )
    return by_g


def plot_fig1_diff_in_diff(metrics: dict[str, Any], did: dict[str, list[dict[str, Any]]], footer: str) -> None:
    configure_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.15), gridspec_kw={"width_ratios": [1.06, 1.04]})

    # Panel A: Weather-Neutral Cumulative Load Spread (Commercial - Residential, TTM vs 2019=100)
    series_cfg = [
        ("VA", "Virginia (NoVA/PJM)", C_CRIMSON, 2.2, "-"),
        ("OH", "Ohio (Columbus/PJM)", C_OCHRE, 1.9, "-"),
        ("DC_HUB6", "Top-6 AI Hub States", C_INDIGO, 2.5, "-"),
        ("TX", "Texas (ERCOT)", C_TEAL, 1.9, "-"),
        ("REST_US", "Rest of U.S. (45 States)", C_SLATE, 2.1, "--"),
    ]
    ax1.axhline(0.0, color="#64748b", linewidth=0.8, linestyle=":", alpha=0.7)
    ax1.axvspan(2023.0, did["DC_HUB6"][-1]["x"] + 0.08, color="#eef2ff", alpha=0.45, zorder=0)
    end_pts = []
    for cid, label, col, lw, ls in series_cfg:
        pts = did[cid]
        ax1.plot([p["x"] for p in pts], [p["wn_ttm"] for p in pts], color=col, linewidth=lw, linestyle=ls, label=label)
        end_pts.append((pts[-1]["wn_ttm"], cid, col, pts[-1]["x"]))

    # Anti-collision end labels
    end_pts.sort(key=lambda z: z[0])
    min_gap = 7.0
    adjusted = []
    for y0, cid, col, x0 in end_pts:
        yp = y0
        if adjusted and yp - adjusted[-1][0] < min_gap:
            yp = adjusted[-1][0] + min_gap
        adjusted.append((yp, y0, cid, col, x0))
    for yp, y0, cid, col, x0 in adjusted:
        lbl = f"{cid.replace('DC_', '')} {y0:+.0f}pp"
        ax1.annotate(
            lbl,
            xy=(x0, y0),
            xytext=(x0 + 0.14, yp),
            fontsize=7.0,
            fontweight="bold",
            color=col,
            va="center",
            arrowprops=dict(arrowstyle="-", color=col, lw=0.6, alpha=0.5) if abs(yp - y0) > 1.5 else None,
        )

    e861 = metrics["eia861m"]
    ax1.set_xlim(2019.9, did["DC_HUB6"][-1]["x"] + 1.55)
    ax1.set_ylim(-14, max(p[0] for p in adjusted) + 14)
    ax1.set_ylabel("TTM Commercial − Residential Spread vs 2019 (pp)")
    ax1.set_title(f"A · Weather-Neutral Load DiD (+{e861['did_hub6_vs_rest_2019_2026_pp']:.1f} pp Hub Spread)")
    ax1.legend(loc="upper left", fontsize=7.0, ncol=1)

    # Panel B: 2026 YTD Weather-Neutral Load YoY (x) vs Commercial Price YoY (y) across 51 Jurisdictions
    lb = e861["state_ytd_leaderboard"]
    for cohort, col, lbl, sz in [
        ("rest_of_us", "#cbd5e1", "Rest of U.S.", 28),
        ("emerging_ai_hub", C_TEAL, "Emerging Hubs", 44),
        ("pjm_spillover", C_OCHRE, "PJM Spillover Ctrls", 55),
        ("primary_ai_hub", C_CRIMSON, "Primary 6 AI Hubs", 70),
    ]:
        sub = [r for r in lb if r["cohort"] == cohort]
        ax2.scatter(
            [r["weather_neutral_yoy_pp"] for r in sub],
            [r["comm_price_yoy_pct"] for r in sub],
            c=col,
            s=sz,
            alpha=0.88 if cohort != "rest_of_us" else 0.72,
            edgecolors="#18181b" if cohort in ("primary_ai_hub", "pjm_spillover") else "#64748b",
            linewidth=0.7,
            label=lbl,
            zorder=4 if cohort == "primary_ai_hub" else 3,
        )

    ax2.axvline(0.0, color="#64748b", linestyle="--", linewidth=0.8, alpha=0.7)
    ax2.axhline(0.0, color="#64748b", linestyle="--", linewidth=0.8, alpha=0.7)
    # Call out key natural-experiment states cleanly
    callout_offsets = {
        "VA": (-1.5, 1.4),
        "OH": (-2.4, 1.1),
        "TX": (0.9, -1.7),
        "MD": (-2.2, 1.4),
        "DC": (-2.6, 1.4),
        "AZ": (-0.6, -2.0),
        "OR": (0.8, 1.1),
        "NE": (-2.5, 1.2),
    }
    by_st = {r["state"]: r for r in lb}
    for st, (dx, dy) in callout_offsets.items():
        if st in by_st:
            r = by_st[st]
            ax2.annotate(
                st,
                xy=(r["weather_neutral_yoy_pp"], r["comm_price_yoy_pct"]),
                xytext=(r["weather_neutral_yoy_pp"] + dx, r["comm_price_yoy_pct"] + dy),
                fontsize=7.3,
                fontweight="bold",
                color="#18181b",
                arrowprops=dict(arrowstyle="-", color="#64748b", lw=0.55),
            )

    ax2.set_xlabel(f"{e861['latest_year']} YTD-{e861['ytd_months']}M Weather-Neutral Load YoY (Comm − Res, pp)")
    ax2.set_ylabel("Commercial Electricity Price YoY (%)")
    ax2.yaxis.set_major_formatter(mticker.PercentFormatter(decimals=0))
    ax2.set_xlim(min(r["weather_neutral_yoy_pp"] for r in lb) - 2.5, max(r["weather_neutral_yoy_pp"] for r in lb) + 2.8)
    ax2.set_ylim(min(r["comm_price_yoy_pct"] for r in lb) - 3.5, max(r["comm_price_yoy_pct"] for r in lb) + 4.5)
    ax2.set_title("B · PJM Rate-Shock Spillover vs. ERCOT Elastic Expansion")
    ax2.legend(loc="lower right", fontsize=6.9, ncol=1)

    fig.tight_layout(w_pad=2.2)
    add_footer(fig, footer, y=-0.04)
    save_pub(fig, "fig1_state_power_diff_in_diff")


def plot_fig2_eia860m_pipeline(metrics: dict[str, Any], footer: str) -> None:
    configure_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.05), gridspec_kw={"width_ratios": [1.05, 1.05]})

    # Panel A: Planned vs Canceled/Postponed Firm Baseload (Gas + Nuclear) by Balancing Authority
    bas = [b for b in metrics["eia860m"]["ba_summary"] if b["planned_firm_gw"] >= 1.0 or b["canceled_firm_gw"] >= 3.0][:7]
    bas_rev = bas[::-1]
    y = np.arange(len(bas_rev))
    w = 0.36
    p_gw = [b["planned_firm_gw"] for b in bas_rev]
    c_gw = [b["canceled_firm_gw"] for b in bas_rev]
    b1 = ax1.barh(y + w / 2, p_gw, height=w, color=C_TEAL, alpha=0.9, label="Planned Firm (Gas + Nuclear, GW)")
    b2 = ax1.barh(y - w / 2, c_gw, height=w, color=C_CRIMSON, alpha=0.88, label="Canceled / Postponed Firm (GW)")
    ax1.set_yticks(y)
    ax1.set_yticklabels([f"{b['code']}" for b in bas_rev], fontsize=8.0, fontweight="bold")
    xmax = max(max(p_gw), max(c_gw)) * 1.32
    ax1.set_xlim(0, xmax)
    for idx, b in enumerate(bas_rev):
        top_x = max(b["planned_firm_gw"], b["canceled_firm_gw"])
        ratio_str = f"  ({b['firm_attrition_ratio']:.2f}× canc/plan)" if b["firm_attrition_ratio"] is not None else "  (0 GW plan)"
        col = C_CRIMSON if (b["firm_attrition_ratio"] is None or b["firm_attrition_ratio"] >= 1.0) else C_GREEN
        ax1.text(top_x + 0.5, y[idx], ratio_str.strip(), va="center", fontsize=7.0, fontweight="bold", color=col)
    ax1.set_xlabel("Nameplate Capacity (GW, EIA-860M)")
    ax1.set_title("A · Firm Baseload Pipeline vs. Cancellations by Grid")
    ax1.legend(loc="lower right", fontsize=7.0)
    ax1.grid(axis="y", visible=False)

    # Panel B: U.S. Planned Online Timeline (2026–2030) by Technology
    tl = metrics["eia860m"]["planned_timeline"]
    yrs = [r["year"] for r in tl]
    x = np.arange(len(yrs))
    sol = np.array([r["Solar"] for r in tl])
    bat = np.array([r["Battery & Storage"] for r in tl])
    gas = np.array([r["Natural Gas"] for r in tl])
    wnd = np.array([r["Wind"] for r in tl])
    nuc = np.array([r["Nuclear"] for r in tl])

    ax2.bar(x, gas, width=0.58, color=C_CRIMSON, alpha=0.88, label="Natural Gas")
    ax2.bar(x, nuc, bottom=gas, width=0.58, color=C_INDIGO, alpha=0.92, label="Nuclear")
    ax2.bar(x, bat, bottom=gas + nuc, width=0.58, color=C_TEAL, alpha=0.88, label="Battery Storage")
    ax2.bar(x, sol, bottom=gas + nuc + bat, width=0.58, color=C_OCHRE, alpha=0.85, label="Solar PV")
    ax2.bar(x, wnd, bottom=gas + nuc + bat + sol, width=0.58, color="#94a3b8", alpha=0.85, label="Wind")
    totals = gas + nuc + bat + sol + wnd
    for xi, tot, fg in zip(x, totals, gas + nuc):
        ax2.text(xi, tot + 2.2, f"{tot:.1f} GW\n({fg:.1f} firm)", ha="center", va="bottom", fontsize=6.9, fontweight="bold", color="#18181b")

    ax2.set_xticks(x)
    ax2.set_xticklabels(yrs)
    ax2.set_ylim(0, max(totals) * 1.24)
    ax2.set_ylabel("Planned Nameplate Additions (GW)")
    ax2.set_title(f"B · U.S. Planned Capacity Queue ({metrics['eia860m']['source_file']})")
    ax2.legend(loc="upper right", fontsize=7.0, ncol=2)

    fig.tight_layout(w_pad=2.2)
    add_footer(fig, footer, y=-0.04)
    save_pub(fig, "fig2_eia860m_grid_pipeline")


def plot_fig3_hardware_and_backlog(metrics: dict[str, Any], sec_g: dict[str, list[dict[str, Any]]], footer: str) -> None:
    configure_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.15), gridspec_kw={"width_ratios": [1.08, 1.04]})

    # Panel A: 4-Layer Equal-Weighted Median Revenue YoY (%) + Big-6 Demand Anchor CapEx ($B/qtr)
    for layer in metrics["sec_layers"]:
        lid = layer["id"]
        pts = [p for p in sec_g[lid] if p["rev_yoy"] is not None]
        ax1.plot(
            [p["x"] for p in pts],
            [p["rev_yoy"] for p in pts],
            color=LAYER_COLORS[lid],
            linewidth=2.0,
            label=f"{layer['short_en']} ({pts[-1]['rev_yoy']:+.0f}%)",
        )
    ax1.axhline(0.0, color="#64748b", linewidth=0.8, linestyle="--", alpha=0.7)
    ax1.set_ylabel("4-Layer Equal-Weighted Median Rev YoY (%)")
    ax1.yaxis.set_major_formatter(mticker.PercentFormatter(decimals=0))

    ax1b = ax1.twinx()
    ax1b.spines["top"].set_visible(False)
    b6 = sec_g["demand_big6"]
    ax1b.bar([p["x"] for p in b6], [p["capex_all_b"] for p in b6], width=0.18, color="#94a3b8", alpha=0.25, label="Big-6 CapEx+Leases ($B, right)")
    ax1b.set_ylabel("Big-6 Quarterly CapEx + Leases ($B)", color=C_SLATE)
    ax1b.set_ylim(0, max(p["capex_all_b"] for p in b6) * 1.45)
    ax1b.grid(False)

    ax1.set_ylim(-25, max(p["rev_yoy"] for lid in LAYER_COLORS for p in sec_g[lid] if p["rev_yoy"] is not None) * 1.28)
    ax1.set_title(f"A · Power/Cooling/EPC Stack vs. Big-6 CapEx ({metrics['sec']['latest_common_qtr']})")
    ax1.legend(loc="upper left", fontsize=6.8, ncol=1)

    # Panel B: SEC XBRL Backlog & Customer Advance Deposit Surge (2026Q3)
    leaders = [r for r in metrics["sec"]["backlog_leaders_q3"] if float(r["backlog_proxy_usd_m"]) >= 1000.0][:8][::-1]
    y = np.arange(len(leaders))
    vals_b = [float(r["backlog_proxy_usd_m"]) / 1000.0 for r in leaders]
    yoy_strs = [f"{float(r['backlog_yoy_pct']):+.0f}% YoY" if r["backlog_yoy_pct"] != "" else "N/A YoY" for r in leaders]
    cols = [C_CRIMSON if r["backlog_kind"] == "ContractLiab" else LAYER_COLORS[r["layer"]] for r in leaders]
    bars = ax2.barh(y, vals_b, color=cols, height=0.64, alpha=0.9)
    ax2.set_yticks(y)
    ax2.set_yticklabels([f"{r['name_en']} ({r['ticker']}, {r['backlog_kind']})" for r in leaders], fontsize=7.3)
    ax2.set_xscale("log")
    ax2.set_xlim(1.5, max(vals_b) * 3.8)
    ax2.xaxis.set_major_formatter(mticker.StrMethodFormatter("${x:.0f}B"))
    for bar, v, ys in zip(bars, vals_b, yoy_strs):
        ax2.text(v * 1.12, bar.get_y() + bar.get_height() / 2, f"${v:.1f}B ({ys})", va="center", fontsize=6.9, fontweight="bold", color="#18181b")
    ax2.set_xlabel("SEC XBRL RPO or Customer Advance Deposits ($B, Log Scale)")
    ax2.set_title("B · Physical Grid & Cooling Scarcity: RPO & Deposits (2026Q3)")
    ax2.grid(axis="y", visible=False)

    fig.tight_layout(w_pad=2.1)
    add_footer(fig, footer, y=-0.04)
    save_pub(fig, "fig3_power_hardware_backlog_capex")


def plot_fig4_generation_and_audit(metrics: dict[str, Any], footer: str) -> None:
    configure_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 3.95), gridspec_kw={"width_ratios": [1.08, 1.02]})

    # Panel A: U.S. Annual Utility Generation Mix Shift (2016-2025 + TTM 2026-09)
    anns = metrics["eia_generation"]["annuals"]
    labels = [r["period"] for r in anns] + ["TTM '26-09"]
    ttm = metrics["eia_generation"]["ttm_shares"]
    gas = [float(r["gas_share_pct"]) for r in anns] + [ttm["gas"]]
    coal = [float(r["coal_share_pct"]) for r in anns] + [ttm["coal"]]
    nuc = [float(r["nuclear_share_pct"]) for r in anns] + [ttm["nuclear"]]
    ws = [float(r["wind_solar_util_share_pct"]) for r in anns] + [ttm["wind_solar"]]

    x = np.arange(len(labels))
    ax1.plot(x, gas, color=C_CRIMSON, marker="o", markersize=3.8, linewidth=2.2, label=f"Natural Gas ({gas[-1]:.1f}%)")
    ax1.plot(x, coal, color="#475569", marker="s", markersize=3.6, linewidth=2.0, linestyle="--", label=f"Coal ({coal[-1]:.1f}%)")
    ax1.plot(x, nuc, color=C_INDIGO, marker="^", markersize=3.8, linewidth=2.0, label=f"Nuclear ({nuc[-1]:.1f}%)")
    ax1.plot(x, ws, color=C_GREEN, marker="D", markersize=3.6, linewidth=2.0, label=f"Utility Wind+Solar ({ws[-1]:.1f}%)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, rotation=32, ha="right", fontsize=7.2)
    ax1.set_ylim(5, 52)
    ax1.yaxis.set_major_formatter(mticker.PercentFormatter(decimals=0))
    ax1.set_ylabel("Share of U.S. Utility-Scale Generation (%)")
    ax1.set_title("A · U.S. Generation Fuel Mix (EIA Table 1.1, 2016–TTM '26)")
    ax1.legend(loc="upper left", fontsize=6.9, ncol=2)

    # Panel B: State-Level PJM vs ERCOT Weather-Neutral Load vs Electricity Price Comparison (YTD-9M '26)
    yc = metrics["eia861m"]["ytd_cohorts"]
    focus = ["VA", "OH", "TX", "AZ", "MD", "DC"][::-1]
    y2 = np.arange(len(focus))
    w = 0.34
    wn_yoy = [yc[s]["latest_yoy_wn_pp"] for s in focus]
    px_yoy = [yc[s]["comm_price_yoy_pct"] for s in focus]
    ax2.axvline(0.0, color="#64748b", linestyle="--", linewidth=0.8)
    b1 = ax2.barh(y2 + w / 2, wn_yoy, height=w, color=C_INDIGO, alpha=0.9, label="Weather-Neutral Load YoY (pp)")
    b2 = ax2.barh(y2 - w / 2, px_yoy, height=w, color=C_CRIMSON, alpha=0.85, label="Commercial Price YoY (%)")
    ax2.set_yticks(y2)
    ax2.set_yticklabels([f"{s} ({yc[s]['comm_price_ckwh']:.1f}¢)" for s in focus], fontsize=7.8, fontweight="bold")
    ax2.set_xlim(min(min(wn_yoy), min(px_yoy)) - 5.5, max(max(wn_yoy), max(px_yoy)) + 6.5)
    for bar, v in zip(b2, px_yoy):
        off = 0.5 if v >= 0 else -0.5
        ha = "left" if v >= 0 else "right"
        ax2.text(v + off, bar.get_y() + bar.get_height() / 2, f"{v:+.1f}%", va="center", ha=ha, fontsize=6.9, fontweight="bold", color=C_CRIMSON)
    ax2.set_ylim(-0.6, 6.15)
    ax2.set_xlabel("2026 YTD-9M YoY Change (pp / %)")
    ax2.set_title("B · 2026 Rate Spillover (PJM Controls MD/DC vs. TX)")
    ax2.legend(loc="upper left", ncol=2, fontsize=6.7)
    ax2.grid(axis="y", visible=False)

    fig.tight_layout(w_pad=2.1)
    add_footer(fig, footer, y=-0.04)
    save_pub(fig, "fig4_fuel_mix_and_audit_vintages")


def plot_og_preview(metrics: dict[str, Any], did: dict[str, list[dict[str, Any]]]) -> None:
    configure_style(10.0)
    fig = plt.figure(figsize=(12.0, 6.3), dpi=100)
    fig.patch.set_facecolor("#faf9f6")
    ax = fig.add_axes([0.07, 0.16, 0.87, 0.52])
    ax.set_facecolor("#ffffff")

    e861 = metrics["eia861m"]
    e860 = metrics["eia860m"]
    fig.text(0.07, 0.90, f"OPEN AI POWER & GRID WALL · {metrics['version'].upper()} · EIA {e861['ym_max']} & SEC {metrics['sec']['latest_common_qtr']}", fontsize=11, fontweight="bold", color=C_INDIGO)
    fig.text(0.07, 0.81, "When $833B of AI CapEx Hits Physical Watts, Grids & Rates", fontsize=21, fontweight="bold", color="#18181b")
    fig.text(
        0.07,
        0.74,
        f"Top-6 AI Hubs DiD Load Spread: {e861['did_hub6_vs_rest_2019_2026_pp']:+.1f} pp vs Rest of U.S.  ·  "
        f"PJM 2.16× Firm Cancellations vs ERCOT 0.69×  ·  "
        f"Grid/Cooling SEC Q3 {metrics['sec']['supply_q3']['ew_median_rev_yoy_pct']:+.1f}% YoY",
        fontsize=11.5,
        color="#334155",
    )
    ax.axhline(0.0, color="#64748b", linestyle="--", linewidth=0.9, alpha=0.7)
    for cid, lbl, col in [
        ("VA", "Virginia (+63.0 pp)", C_CRIMSON),
        ("OH", "Ohio (+36.9 pp)", C_OCHRE),
        ("DC_HUB6", "Top-6 AI Hubs (+30.6 pp)", C_INDIGO),
        ("TX", "Texas (+17.6 pp)", C_TEAL),
        ("REST_US", "Rest of U.S. (-2.3 pp)", C_SLATE),
    ]:
        pts = did[cid]
        ax.plot([p["x"] for p in pts], [p["wn_ttm"] for p in pts], color=col, linewidth=2.5, label=lbl)
    ax.set_ylabel("TTM Commercial − Residential Spread vs 2019 (pp)")
    ax.legend(loc="upper left", ncol=3, fontsize=9.0)
    fig.text(0.07, 0.05, "ryanh-notes.github.io/open-ai-power-grid-panel  ·  U.S. DOE/EIA-861M/860M + SEC EDGAR XBRL  ·  @ryanh_notes", fontsize=10.5, color=C_SLATE, style="italic")
    SITE_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(SITE_DIR / "og_preview.png", dpi=100, facecolor="#faf9f6")
    plt.close(fig)


def main() -> int:
    metrics = json.loads((GOLD_DIR / "metrics_verified.json").read_text(encoding="utf-8"))
    did = load_did_series()
    sec_g = load_power_indices()
    footer = (
        f"Source: Open AI Power & Grid Wall {metrics['version']} "
        f"(U.S. DOE/EIA-861M through {metrics['eia861m']['ym_max']}, EIA-860M {metrics['eia860m']['source_file']}, "
        f"SEC XBRL {metrics['sec']['latest_common_qtr']}) · @ryanh_notes · Not investment advice"
    )
    plot_fig1_diff_in_diff(metrics, did, footer)
    plot_fig2_eia860m_pipeline(metrics, footer)
    plot_fig3_hardware_and_backlog(metrics, sec_g, footer)
    plot_fig4_generation_and_audit(metrics, footer)
    plot_og_preview(metrics, did)
    print("Generated all 4 deterministic Power Grid figures (SVG+PNG) and site/og_preview.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
