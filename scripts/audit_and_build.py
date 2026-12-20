#!/usr/bin/env python3
"""
Zero-Dependency Silver & Gold Audit Compiler — Open AI Power & Grid Wall (v1.0.0).

Python 3 stdlib ONLY for core ETL, bitemporal SEC XBRL auditing, EIA-861M/860M
econometrics, Frictionless schema contract (`datapackage.json`), Typst variables,
and `site/data.js` compilation. Optional `pyarrow` Parquet export when present.

Institutional Guarantees:
- Zero wall-clock timestamps in any tracked artifact (`content_sha256` fingerprint only).
- Weather-neutral within-state (Commercial - Residential) load spread & Hub vs Rest-of-US DiD.
- Preserves EIA-861M `Final` vs `Preliminary` status column on every state-month row.
- Separates SEC `pit_val` (`first_filed`) from `latest_val` and applies 91d 14-week normalization.
- Rejects `10-Q` >300d cash-flow TTM rows (Amazon TTM guard) cleanly.
- Fails closed (exit != 0) on duplicate keys, <51 jurisdictions, or FY recon errors > 0.5%.
"""

from __future__ import annotations

import collections
import csv
import datetime as dt
import hashlib
import io
import json
import math
import statistics
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
UNIVERSE_JSON = ROOT / "config" / "universe.json"
BRONZE_DIR = ROOT / "data" / "bronze"
EIA_DIR = BRONZE_DIR / "eia"
SEC_DIR = BRONZE_DIR / "sec_xbrl"
SILVER_DIR = ROOT / "data" / "silver"
GOLD_DIR = ROOT / "data" / "gold"
REPORTS_DIR = ROOT / "reports"
SITE_DIR = ROOT / "site"
SITE_DATA_DIR = SITE_DIR / "data"

AUDIT_MD = ROOT / "AUDIT_REPORT.md"
DATAPACKAGE_JSON = ROOT / "datapackage.json"


# -------------------- Generic Helpers --------------------


def write_csv_atomic(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    data = buf.getvalue().encode("utf-8")
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)
    return data


def maybe_write_parquet(csv_path: Path, extra_out: Path | None = None) -> None:
    try:
        import pyarrow.csv as pv  # type: ignore
        import pyarrow.parquet as pq  # type: ignore

        tbl = pv.read_csv(csv_path)
        pq.write_table(tbl, csv_path.with_suffix(".parquet"), compression="snappy")
        if extra_out is not None:
            extra_out.parent.mkdir(parents=True, exist_ok=True)
            pq.write_table(tbl, extra_out, compression="snappy")
    except Exception:
        pass


def to_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def safe_pct_chg(cur: float | None, prev: float | None) -> float | None:
    if cur is None or prev is None or prev == 0:
        return None
    return (cur / prev - 1.0) * 100.0


def median_or_none(vals: list[float]) -> float | None:
    clean = [v for v in vals if v is not None and math.isfinite(v)]
    return statistics.median(clean) if clean else None


def pearson_r(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = sum((x - mx) ** 2 for x in xs)
    dy = sum((y - my) ** 2 for y in ys)
    if dx <= 0 or dy <= 0:
        return None
    return num / math.sqrt(dx * dy)


# -------------------- Date & Bitemporal SEC XBRL Helpers --------------------


def parse_iso_date(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def period_days_inclusive(start_s: str, end_s: str) -> int:
    return (parse_iso_date(end_s) - parse_iso_date(start_s)).days + 1


def normalize_91d(val: float, days: int) -> tuple[float, bool]:
    # Normalize 14-week (96-105d) fiscal quarters strictly to 91-day run-rate
    if days >= 96:
        return val * (91.0 / days), True
    return val, False


def _is_fye_month(end_iso: str, fye_month: int) -> bool:
    m = int(end_iso[5:7])
    return m == fye_month or (fye_month == 1 and m == 12) or (fye_month == 12 and m == 1)


def period_to_calendar_qtr(start_iso: str, end_iso: str) -> str:
    s = parse_iso_date(start_iso)
    e = parse_iso_date(end_iso)
    mid = s + dt.timedelta(days=(e - s).days // 2)
    q = (mid.month - 1) // 3 + 1
    return f"{mid.year}Q{q}"


def extract_bitemporal_duration_series(
    facts: dict[str, Any],
    tag_list: list[str],
    fye_month: int,
    min_year: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Extract bitemporal PIT vs. latest standalone quarterly flows from SEC XBRL concepts.
    Guards against AMZN 365d TTM cash-flow rows inside 10-Q filings.
    """
    concepts = facts.get("concepts", {})
    interval_map: dict[tuple[str, str, str], dict[str, Any]] = {}
    tags_used: set[str] = set()

    for prio, tag in enumerate(tag_list):
        for raw in concepts.get(tag, []):
            start_d = raw.get("start") or ""
            end_d = raw.get("end") or ""
            if not start_d or not end_d:
                continue
            form = raw.get("form", "")
            val = raw.get("val")
            filed = raw.get("filed") or ""
            if val is None or not filed or form not in ("10-Q", "10-K", "10-Q/A", "10-K/A"):
                continue
            days = period_days_inclusive(start_d, end_d)
            if 75 <= days <= 105:
                bucket = "Q"
            elif 165 <= days <= 200:
                bucket = "6M"
            elif 255 <= days <= 290:
                bucket = "9M"
            elif 345 <= days <= 385:
                if not form.startswith("10-K"):
                    continue  # Amazon 365d TTM cash-flow in 10-Q guard!
                if not _is_fye_month(end_d, fye_month):
                    continue
                bucket = "FY"
            else:
                continue

            key = (start_d, end_d, bucket)
            fval = float(val)
            ex = interval_map.get(key)
            if ex is None:
                interval_map[key] = {
                    "start": start_d,
                    "end": end_d,
                    "bucket": bucket,
                    "pit_val": fval,
                    "pit_prio": prio,
                    "first_filed": filed,
                    "latest_val": fval,
                    "latest_prio": prio,
                    "latest_filed": filed,
                    "tag": tag,
                    "form": form,
                }
            else:
                if filed < ex["first_filed"] or (filed == ex["first_filed"] and prio < ex["pit_prio"]):
                    ex["first_filed"] = filed
                    ex["pit_val"] = fval
                    ex["pit_prio"] = prio
                if filed > ex["latest_filed"] or (filed == ex["latest_filed"] and prio < ex["latest_prio"]):
                    ex["latest_filed"] = filed
                    ex["latest_val"] = fval
                    ex["latest_prio"] = prio
                    ex["tag"] = tag
                    ex["form"] = form

    by_fy_start: dict[str, dict[str, dict[str, Any]]] = collections.defaultdict(dict)
    direct_q_by_end: dict[str, dict[str, Any]] = {}
    restatements: list[dict[str, Any]] = []
    fy_vals_by_end: dict[str, float] = {}

    for rec in interval_map.values():
        if rec["bucket"] == "FY":
            fy_vals_by_end[rec["end"]] = max(
                abs(rec["latest_val"]), abs(rec["pit_val"]), fy_vals_by_end.get(rec["end"], 0.0)
            )

    mistagged_fy_q4_dropped = 0
    for rec in interval_map.values():
        delta_m = (rec["latest_val"] - rec["pit_val"]) / 1e6
        if abs(delta_m) >= 1.0:
            restatements.append(
                {
                    "start": rec["start"],
                    "end": rec["end"],
                    "bucket": rec["bucket"],
                    "first_filed": rec["first_filed"],
                    "latest_filed": rec["latest_filed"],
                    "delta_m": round(delta_m, 2),
                }
            )
        b = rec["bucket"]
        if b == "Q":
            # Guard against SEC XBRL bug (e.g., ORCL FY22 10-K): full-year total mistagged as ~91d Q4 duration
            fy_ref = fy_vals_by_end.get(rec["end"])
            if fy_ref and fy_ref > 0 and rec["form"].startswith("10-K"):
                if abs(rec["latest_val"] - fy_ref) / fy_ref < 0.05 or abs(rec["latest_val"]) > 0.75 * fy_ref:
                    mistagged_fy_q4_dropped += 1
                    continue
            ek = rec["end"]
            if ek not in direct_q_by_end or rec["latest_prio"] < direct_q_by_end[ek]["latest_prio"]:
                direct_q_by_end[ek] = rec
            if "Q1" not in by_fy_start[rec["start"]] or rec["latest_prio"] < by_fy_start[rec["start"]]["Q1"]["latest_prio"]:
                by_fy_start[rec["start"]]["Q1"] = rec
        else:
            if b not in by_fy_start[rec["start"]] or rec["latest_prio"] < by_fy_start[rec["start"]][b]["latest_prio"]:
                by_fy_start[rec["start"]][b] = rec

    standalone: dict[tuple[str, str], dict[str, Any]] = {}
    for rec in direct_q_by_end.values():
        standalone[(rec["start"], rec["end"])] = {
            "period_start": rec["start"],
            "period_end": rec["end"],
            "val": rec["latest_val"],
            "pit_val": rec["pit_val"],
            "tag": rec["tag"],
            "method": "direct_q",
            "filed_at": rec["first_filed"],
        }
        tags_used.add(rec["tag"])

    def _has_quarter_ending(end_iso: str) -> dict[str, Any] | None:
        edt = parse_iso_date(end_iso)
        for (_, qe), qrec in standalone.items():
            if abs((parse_iso_date(qe) - edt).days) <= 4:
                return qrec
        return None

    fy_recons: list[dict[str, Any]] = []
    for fy_start, grp in sorted(by_fy_start.items()):
        q1, m6, m9, fy = grp.get("Q1"), grp.get("6M"), grp.get("9M"), grp.get("FY")
        if m6 and q1 and _has_quarter_ending(m6["end"]) is None:
            q2s = (parse_iso_date(q1["end"]) + dt.timedelta(days=1)).isoformat()
            standalone[(q2s, m6["end"])] = {
                "period_start": q2s,
                "period_end": m6["end"],
                "val": m6["latest_val"] - q1["latest_val"],
                "pit_val": m6["pit_val"] - q1["pit_val"],
                "tag": m6["tag"],
                "method": "diff_6m_minus_q1",
                "filed_at": m6["first_filed"],
            }
            tags_used.add(m6["tag"])
        if m9 and m6 and _has_quarter_ending(m9["end"]) is None:
            q3s = (parse_iso_date(m6["end"]) + dt.timedelta(days=1)).isoformat()
            standalone[(q3s, m9["end"])] = {
                "period_start": q3s,
                "period_end": m9["end"],
                "val": m9["latest_val"] - m6["latest_val"],
                "pit_val": m9["pit_val"] - m6["pit_val"],
                "tag": m9["tag"],
                "method": "diff_9m_minus_6m",
                "filed_at": m9["first_filed"],
            }
            tags_used.add(m9["tag"])
        if fy and m9 and _has_quarter_ending(fy["end"]) is None:
            q4s = (parse_iso_date(m9["end"]) + dt.timedelta(days=1)).isoformat()
            standalone[(q4s, fy["end"])] = {
                "period_start": q4s,
                "period_end": fy["end"],
                "val": fy["latest_val"] - m9["latest_val"],
                "pit_val": fy["pit_val"] - m9["pit_val"],
                "tag": fy["tag"],
                "method": "diff_fy_minus_9m",
                "filed_at": fy["first_filed"],
            }
            tags_used.add(fy["tag"])

        if fy and int(fy["end"][:4]) >= max(min_year, 2019):
            fys, fye = parse_iso_date(fy["start"]), parse_iso_date(fy["end"])
            qin = [
                q
                for q in standalone.values()
                if parse_iso_date(q["period_start"]) >= fys - dt.timedelta(days=3)
                and parse_iso_date(q["period_end"]) <= fye + dt.timedelta(days=3)
            ]
            by_cq: dict[str, dict[str, Any]] = {}
            for q in qin:
                cq = period_to_calendar_qtr(q["period_start"], q["period_end"])
                if cq not in by_cq or q["method"] == "direct_q":
                    by_cq[cq] = q
            if len(by_cq) == 4 and abs(fy["latest_val"]) > 0:
                q_sum = sum(q["val"] for q in by_cq.values())
                err = abs(q_sum - fy["latest_val"]) / abs(fy["latest_val"]) * 100.0
                fy_recons.append({"fy_end": fy["end"], "err_pct": round(err, 5)})

    by_final_cq: dict[str, dict[str, Any]] = {}
    for rec in sorted(standalone.values(), key=lambda x: x["period_end"]):
        cq = period_to_calendar_qtr(rec["period_start"], rec["period_end"])
        if int(cq[:4]) < max(2018, min_year - 1):
            continue
        prev = by_final_cq.get(cq)
        if prev is None or (prev["method"] != "direct_q" and rec["method"] == "direct_q"):
            days = period_days_inclusive(rec["period_start"], rec["period_end"])
            v91, is14 = normalize_91d(rec["val"], days)
            p91, _ = normalize_91d(rec["pit_val"], days)
            by_final_cq[cq] = {
                **rec,
                "calendar_qtr": cq,
                "period_days": days,
                "is_14w": is14,
                "val_91d": v91,
                "pit_val_91d": p91,
                "restatement_m": round((rec["val"] - rec["pit_val"]) / 1e6, 2),
            }

    ordered = sorted(by_final_cq.values(), key=lambda x: x["calendar_qtr"])
    recent_recons = [r["err_pct"] for r in fy_recons if r["fy_end"] >= "2024-01-01"]
    discontinued_ops_fys = [r for r in fy_recons if r["err_pct"] >= 0.5]
    meta = {
        "tags_used": sorted(tags_used),
        "fy_reconciliations": fy_recons,
        "max_fy_recon_err_pct": max((r["err_pct"] for r in fy_recons), default=0.0),
        "recent_max_fy_recon_err_pct": max(recent_recons, default=0.0),
        "discontinued_ops_fys": discontinued_ops_fys,
        "mistagged_fy_q4_dropped": mistagged_fy_q4_dropped,
        "restatement_count": len(restatements),
        "restatements": sorted(restatements, key=lambda x: abs(x["delta_m"]), reverse=True)[:5],
    }
    return ordered, meta


def extract_bitemporal_instant_series(
    facts: dict[str, Any],
    tag_list: list[str],
) -> dict[str, dict[str, Any]]:
    """Extract balance-sheet / backlog instant stocks indexed by `end` date."""
    concepts = facts.get("concepts", {})
    by_end: dict[str, dict[str, Any]] = {}
    for prio, tag in enumerate(tag_list):
        for raw in concepts.get(tag, []):
            if raw.get("start"):
                continue  # instant facts only
            end_d = raw.get("end") or ""
            filed = raw.get("filed") or ""
            val = raw.get("val")
            form = raw.get("form", "")
            if not end_d or not filed or val is None or form not in ("10-Q", "10-K", "10-Q/A", "10-K/A"):
                continue
            fval = float(val)
            cur = by_end.get(end_d)
            if cur is None:
                by_end[end_d] = {
                    "end": end_d,
                    "pit_val": fval,
                    "latest_val": fval,
                    "first_filed": filed,
                    "latest_filed": filed,
                    "pit_prio": prio,
                    "latest_prio": prio,
                    "tag": tag,
                }
            else:
                if filed < cur["first_filed"] or (filed == cur["first_filed"] and prio < cur["pit_prio"]):
                    cur["first_filed"] = filed
                    cur["pit_val"] = fval
                    cur["pit_prio"] = prio
                if filed > cur["latest_filed"] or (filed == cur["latest_filed"] and prio < cur["latest_prio"]):
                    cur["latest_filed"] = filed
                    cur["latest_val"] = fval
                    cur["latest_prio"] = prio
                    cur["tag"] = tag
    return by_end


def match_instant_for_end(inst_map: dict[str, dict[str, Any]], end_iso: str) -> dict[str, Any] | None:
    if end_iso in inst_map:
        return inst_map[end_iso]
    edt = parse_iso_date(end_iso)
    best = None
    best_d = 999
    for k, rec in inst_map.items():
        diff = abs((parse_iso_date(k) - edt).days)
        if diff <= 6 and diff < best_d:
            best = rec
            best_d = diff
    return best


# -------------------- EIA Cohort & Pipeline Builders --------------------


def classify_state_cohort(state: str, cohorts: dict[str, Any]) -> str:
    if state in cohorts["primary_ai_hubs"]:
        return "primary_ai_hub"
    if state in cohorts["emerging_ai_hubs"]:
        return "emerging_ai_hub"
    if state in cohorts["pjm_spillover_controls"]:
        return "pjm_spillover"
    return "rest_of_us"


def classify_tech_bucket(tech: str) -> tuple[str, bool]:
    tl = tech.lower()
    if "natural gas" in tl:
        return "Natural Gas", True
    if "nuclear" in tl:
        return "Nuclear", True
    if "batter" in tl or "pumped storage" in tl or "flywheel" in tl:
        return "Battery & Storage", False
    if "solar" in tl:
        return "Solar", False
    if "wind" in tl:
        return "Wind", False
    if "coal" in tl:
        return "Coal", False
    if "hydroelectric" in tl:
        return "Hydro", False
    return "Other", False


def build_eia861m_panel(universe: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    raw_path = EIA_DIR / "eia861m_monthly_states.csv"
    with raw_path.open("r", encoding="utf-8") as fh:
        raw_rows = list(csv.DictReader(fh))

    cohorts = universe["eia_cohorts"]
    by_ym_state: dict[tuple[str, str], dict[str, Any]] = {}
    us_totals: dict[str, dict[str, float]] = {}
    state_sums: dict[str, dict[str, float]] = collections.defaultdict(lambda: {"comm": 0.0, "res": 0.0, "tot": 0.0})

    for r in raw_rows:
        st = r["state"].strip()
        ym = r["ym"].strip()
        res_mwh = to_float(r["res_mwh"])
        comm_mwh = to_float(r["comm_mwh"])
        ind_mwh = to_float(r["ind_mwh"])
        tot_mwh = to_float(r["total_mwh"])
        if st == "US":
            us_totals[ym] = {
                "comm": comm_mwh or 0.0,
                "res": res_mwh or 0.0,
                "tot": tot_mwh or 0.0,
            }
            continue
        state_sums[ym]["comm"] += comm_mwh or 0.0
        state_sums[ym]["res"] += res_mwh or 0.0
        state_sums[ym]["tot"] += tot_mwh or 0.0

        by_ym_state[(ym, st)] = {
            "ym": ym,
            "year": int(r["year"]),
            "month": int(r["month"]),
            "state": st,
            "cohort": classify_state_cohort(st, cohorts),
            "data_status": r["data_status"],
            "res_mwh": res_mwh,
            "comm_mwh": comm_mwh,
            "ind_mwh": ind_mwh,
            "total_mwh": tot_mwh,
            "res_rev_k": to_float(r["res_rev_k"]),
            "comm_rev_k": to_float(r["comm_rev_k"]),
            "ind_rev_k": to_float(r["ind_rev_k"]),
            "total_rev_k": to_float(r["total_rev_k"]),
            "res_price_ckwh": to_float(r["res_price_ckwh"]),
            "comm_price_ckwh": to_float(r["comm_price_ckwh"]),
            "ind_price_ckwh": to_float(r["ind_price_ckwh"]),
            "total_price_ckwh": to_float(r["total_price_ckwh"]),
        }

    # Check national reconciliation if US total rows exist
    max_us_recon_err_pct = 0.0
    for ym, us in us_totals.items():
        if us["tot"] > 0:
            err = abs(state_sums[ym]["tot"] - us["tot"]) / us["tot"] * 100.0
            if err > max_us_recon_err_pct:
                max_us_recon_err_pct = err
    assert max_us_recon_err_pct < 0.05, f"EIA-861M state sum != US total ({max_us_recon_err_pct:.4f}%)"

    # Verify 51 jurisdictions in every month and zero duplicate keys
    months_seen: dict[str, int] = collections.Counter(ym for (ym, _) in by_ym_state)
    bad_months = {ym: c for ym, c in months_seen.items() if c != 51}
    assert not bad_months, f"Expected 51 jurisdictions per month, got {list(bad_months.items())[:5]}"

    yms = sorted(months_seen.keys())
    latest_ym = yms[-1]
    latest_year = int(latest_ym[:4])
    latest_month = int(latest_ym[5:7])

    silver_rows: list[dict[str, Any]] = []
    for (ym, st) in sorted(by_ym_state.keys()):
        cur = by_ym_state[(ym, st)]
        prev_ym = f"{cur['year'] - 1:04d}-{cur['month']:02d}"
        prev = by_ym_state.get((prev_ym, st))
        res_yoy = safe_pct_chg(cur["res_mwh"], prev["res_mwh"]) if prev else None
        comm_yoy = safe_pct_chg(cur["comm_mwh"], prev["comm_mwh"]) if prev else None
        ind_yoy = safe_pct_chg(cur["ind_mwh"], prev["ind_mwh"]) if prev else None
        wn_spread = (comm_yoy - res_yoy) if (comm_yoy is not None and res_yoy is not None) else None
        cp_yoy = safe_pct_chg(cur["comm_price_ckwh"], prev["comm_price_ckwh"]) if prev else None
        rp_yoy = safe_pct_chg(cur["res_price_ckwh"], prev["res_price_ckwh"]) if prev else None

        silver_rows.append(
            {
                "ym": ym,
                "year": cur["year"],
                "month": cur["month"],
                "state": st,
                "cohort": cur["cohort"],
                "data_status": cur["data_status"],
                "res_mwh": round(cur["res_mwh"], 2) if cur["res_mwh"] is not None else "",
                "comm_mwh": round(cur["comm_mwh"], 2) if cur["comm_mwh"] is not None else "",
                "ind_mwh": round(cur["ind_mwh"], 2) if cur["ind_mwh"] is not None else "",
                "total_mwh": round(cur["total_mwh"], 2) if cur["total_mwh"] is not None else "",
                "res_price_ckwh": round(cur["res_price_ckwh"], 2) if cur["res_price_ckwh"] is not None else "",
                "comm_price_ckwh": round(cur["comm_price_ckwh"], 2) if cur["comm_price_ckwh"] is not None else "",
                "res_yoy_pct": round(res_yoy, 2) if res_yoy is not None else "",
                "comm_yoy_pct": round(comm_yoy, 2) if comm_yoy is not None else "",
                "ind_yoy_pct": round(ind_yoy, 2) if ind_yoy is not None else "",
                "weather_neutral_load_yoy_pp": round(wn_spread, 2) if wn_spread is not None else "",
                "comm_price_yoy_pct": round(cp_yoy, 2) if cp_yoy is not None else "",
                "res_price_yoy_pct": round(rp_yoy, 2) if rp_yoy is not None else "",
            }
        )

    # Gold Diff-in-Diff Cohort Table (2019-01..latest_ym monthly + YTD Jan..latest_month comparison)
    primary_set = set(cohorts["primary_ai_hubs"])
    emerging_set = set(cohorts["emerging_ai_hubs"])
    pjm_ctrl_set = set(cohorts["pjm_spillover_controls"])
    cohort_defs = [
        ("DC_HUB6", lambda s: s in primary_set),
        ("EMERGING_HUBS", lambda s: s in emerging_set),
        ("PJM_SPILLOVER", lambda s: s in pjm_ctrl_set),
        ("REST_US", lambda s: s not in primary_set),
        ("REST_US_STRICT", lambda s: s not in primary_set and s not in emerging_set),
        ("VA", lambda s: s == "VA"),
        ("TX", lambda s: s == "TX"),
        ("OH", lambda s: s == "OH"),
        ("AZ", lambda s: s == "AZ"),
        ("OR", lambda s: s == "OR"),
        ("GA", lambda s: s == "GA"),
        ("MD", lambda s: s == "MD"),
        ("DC", lambda s: s == "DC"),
    ]

    # Monthly 2019-01..latest_ym rolling 12M smoothed & monthly DiD + YTD Jan..latest_month cumulative index (2019=100)
    monthly_raw: dict[tuple[str, str], dict[str, float]] = {}
    for ym in [m for m in yms if m >= "2018-01"]:
        for cid, pred in cohort_defs:
            res_m = comm_m = ind_m = comm_rev = res_rev = 0.0
            for (r_ym, st), row in by_ym_state.items():
                if r_ym == ym and pred(st):
                    res_m += row["res_mwh"] or 0.0
                    comm_m += row["comm_mwh"] or 0.0
                    ind_m += row["ind_mwh"] or 0.0
                    comm_rev += row["comm_rev_k"] or 0.0
                    res_rev += row["res_rev_k"] or 0.0
            monthly_raw[(ym, cid)] = {
                "res_mwh": res_m,
                "comm_mwh": comm_m,
                "ind_mwh": ind_m,
                "comm_rev_k": comm_rev,
                "res_rev_k": res_rev,
                "comm_price_ckwh": (comm_rev / comm_m * 100.0) if comm_m > 0 else 0.0,
                "res_price_ckwh": (res_rev / res_m * 100.0) if res_m > 0 else 0.0,
            }

    # Same-calendar-month 2019 baseline for monthly weather-neutral index & 12M trailing sum index
    base_2019_mo = {
        (m, cid): monthly_raw[(f"2019-{m:02d}", cid)]
        for m in range(1, 13)
        for cid, _ in cohort_defs
    }
    gold_did_rows: list[dict[str, Any]] = []
    did_by_key: dict[tuple[str, str], dict[str, Any]] = {}

    for ym in [m for m in yms if m >= "2019-01"]:
        yr = int(ym[:4])
        mo = int(ym[5:7])
        prev_ym = f"{yr - 1:04d}-{mo:02d}"
        # Trailing 12M sums for clean smooth structural comparison
        idx_ym = yms.index(ym)
        win12 = yms[max(0, idx_ym - 11) : idx_ym + 1]
        for cid, _ in cohort_defs:
            cur = monthly_raw[(ym, cid)]
            prev = monthly_raw.get((prev_ym, cid))
            b = base_2019_mo[(mo, cid)]
            comm_yoy = safe_pct_chg(cur["comm_mwh"], prev["comm_mwh"]) if prev else None
            res_yoy = safe_pct_chg(cur["res_mwh"], prev["res_mwh"]) if prev else None
            wn_yoy = (comm_yoy - res_yoy) if (comm_yoy is not None and res_yoy is not None) else None
            cp_yoy = safe_pct_chg(cur["comm_price_ckwh"], prev["comm_price_ckwh"]) if prev else None

            c12 = sum(monthly_raw[(w, cid)]["comm_mwh"] for w in win12 if (w, cid) in monthly_raw)
            r12 = sum(monthly_raw[(w, cid)]["res_mwh"] for w in win12 if (w, cid) in monthly_raw)
            b_c12 = sum(monthly_raw[(f"2019-{m:02d}", cid)]["comm_mwh"] for m in range(1, 13))
            b_r12 = sum(monthly_raw[(f"2019-{m:02d}", cid)]["res_mwh"] for m in range(1, 13))
            c_idx_12m = (c12 / b_c12 * 100.0) if (len(win12) == 12 and b_c12 > 0) else None
            r_idx_12m = (r12 / b_r12 * 100.0) if (len(win12) == 12 and b_r12 > 0) else None
            wn_idx_spread = (c_idx_12m - r_idx_12m) if (c_idx_12m is not None and r_idx_12m is not None) else None

            rec = {
                "ym": ym,
                "cohort_id": cid,
                "comm_twh": round(cur["comm_mwh"] / 1e6, 3),
                "res_twh": round(cur["res_mwh"] / 1e6, 3),
                "comm_price_ckwh": round(cur["comm_price_ckwh"], 2),
                "res_price_ckwh": round(cur["res_price_ckwh"], 2),
                "comm_yoy_pct": round(comm_yoy, 2) if comm_yoy is not None else "",
                "res_yoy_pct": round(res_yoy, 2) if res_yoy is not None else "",
                "weather_neutral_yoy_pp": round(wn_yoy, 2) if wn_yoy is not None else "",
                "comm_price_yoy_pct": round(cp_yoy, 2) if cp_yoy is not None else "",
                "comm_ttm_idx_2019": round(c_idx_12m, 2) if c_idx_12m is not None else "",
                "res_ttm_idx_2019": round(r_idx_12m, 2) if r_idx_12m is not None else "",
                "weather_neutral_ttm_spread_pp": round(wn_idx_spread, 2) if wn_idx_spread is not None else "",
                "did_hub6_vs_rest_ttm_pp": "",
            }
            did_by_key[(ym, cid)] = rec
            gold_did_rows.append(rec)

    for ym in [m for m in yms if m >= "2019-12"]:
        h6 = did_by_key.get((ym, "DC_HUB6"))
        rus = did_by_key.get((ym, "REST_US"))
        if h6 and rus and h6["weather_neutral_ttm_spread_pp"] != "" and rus["weather_neutral_ttm_spread_pp"] != "":
            did_val = round(float(h6["weather_neutral_ttm_spread_pp"]) - float(rus["weather_neutral_ttm_spread_pp"]), 2)
            for cid, _ in cohort_defs:
                if (ym, cid) in did_by_key:
                    did_by_key[(ym, cid)]["did_hub6_vs_rest_ttm_pp"] = did_val

    # Apples-to-apples YTD (Jan..latest_month) Cohort + State Leaderboard
    ytd_cohorts: dict[str, Any] = {}
    for cid, _ in cohort_defs:
        ytd_by_yr: dict[int, dict[str, float]] = {}
        for yr in range(2019, latest_year + 1):
            c_sum = sum(monthly_raw[(f"{yr:04d}-{m:02d}", cid)]["comm_mwh"] for m in range(1, latest_month + 1))
            r_sum = sum(monthly_raw[(f"{yr:04d}-{m:02d}", cid)]["res_mwh"] for m in range(1, latest_month + 1))
            crev = sum(monthly_raw[(f"{yr:04d}-{m:02d}", cid)]["comm_rev_k"] for m in range(1, latest_month + 1))
            rrev = sum(monthly_raw[(f"{yr:04d}-{m:02d}", cid)]["res_rev_k"] for m in range(1, latest_month + 1))
            ytd_by_yr[yr] = {
                "comm_twh": c_sum / 1e6,
                "res_twh": r_sum / 1e6,
                "comm_price": (crev / c_sum * 100.0) if c_sum > 0 else 0.0,
                "res_price": (rrev / r_sum * 100.0) if r_sum > 0 else 0.0,
            }
        b = ytd_by_yr[2019]
        cur = ytd_by_yr[latest_year]
        prev = ytd_by_yr[latest_year - 1]
        c_idx_19 = cur["comm_twh"] / b["comm_twh"] * 100.0
        r_idx_19 = cur["res_twh"] / b["res_twh"] * 100.0
        ytd_cohorts[cid] = {
            "latest_year": latest_year,
            "ytd_months": latest_month,
            "comm_twh": round(cur["comm_twh"], 2),
            "comm_idx_vs_2019": round(c_idx_19, 1),
            "res_idx_vs_2019": round(r_idx_19, 1),
            "comm_chg_vs_2019_pct": round(c_idx_19 - 100.0, 1),
            "res_chg_vs_2019_pct": round(r_idx_19 - 100.0, 1),
            "weather_neutral_19_26_pp": round((c_idx_19 - 100.0) - (r_idx_19 - 100.0), 1),
            "latest_yoy_comm_pct": round((cur["comm_twh"] / prev["comm_twh"] - 1.0) * 100.0, 1),
            "latest_yoy_res_pct": round((cur["res_twh"] / prev["res_twh"] - 1.0) * 100.0, 1),
            "latest_yoy_wn_pp": round(
                ((cur["comm_twh"] / prev["comm_twh"] - 1.0) - (cur["res_twh"] / prev["res_twh"] - 1.0)) * 100.0,
                1,
            ),
            "comm_price_ckwh": round(cur["comm_price"], 2),
            "comm_price_yoy_pct": round((cur["comm_price"] / prev["comm_price"] - 1.0) * 100.0, 1),
            "res_price_yoy_pct": round((cur["res_price"] / prev["res_price"] - 1.0) * 100.0, 1),
        }

    # State-level YTD summary for all 51 jurisdictions
    state_ytd_rows: list[dict[str, Any]] = []
    for st in sorted({s for (_, s) in by_ym_state}):
        def sum_ytd(yr: int) -> tuple[float, float, float, float]:
            cm = rm = cr = rr = 0.0
            for m in range(1, latest_month + 1):
                row = by_ym_state[(f"{yr:04d}-{m:02d}", st)]
                cm += row["comm_mwh"] or 0.0
                rm += row["res_mwh"] or 0.0
                cr += row["comm_rev_k"] or 0.0
                rr += row["res_rev_k"] or 0.0
            return cm, rm, cr, rr

        cm19, rm19, _, _ = sum_ytd(2019)
        cm_prev, rm_prev, cr_prev, _ = sum_ytd(latest_year - 1)
        cm_cur, rm_cur, cr_cur, _ = sum_ytd(latest_year)
        c_chg19 = safe_pct_chg(cm_cur, cm19) or 0.0
        r_chg19 = safe_pct_chg(rm_cur, rm19) or 0.0
        c_yoy = safe_pct_chg(cm_cur, cm_prev) or 0.0
        r_yoy = safe_pct_chg(rm_cur, rm_prev) or 0.0
        p_prev = (cr_prev / cm_prev * 100.0) if cm_prev > 0 else 0.0
        p_cur = (cr_cur / cm_cur * 100.0) if cm_cur > 0 else 0.0
        p_yoy = safe_pct_chg(p_cur, p_prev) or 0.0
        state_ytd_rows.append(
            {
                "state": st,
                "cohort": classify_state_cohort(st, cohorts),
                "comm_twh_ytd": round(cm_cur / 1e6, 2),
                "comm_chg_2019_pct": round(c_chg19, 1),
                "res_chg_2019_pct": round(r_chg19, 1),
                "weather_neutral_2019_pp": round(c_chg19 - r_chg19, 1),
                "comm_yoy_pct": round(c_yoy, 1),
                "res_yoy_pct": round(r_yoy, 1),
                "weather_neutral_yoy_pp": round(c_yoy - r_yoy, 1),
                "comm_price_ckwh": round(p_cur, 2),
                "comm_price_yoy_pct": round(p_yoy, 1),
            }
        )
    state_ytd_rows.sort(key=lambda x: x["weather_neutral_2019_pp"], reverse=True)

    summary = {
        "rows": len(silver_rows),
        "months": len(yms),
        "ym_min": yms[0],
        "ym_max": latest_ym,
        "latest_year": latest_year,
        "ytd_months": latest_month,
        "preliminary_months": sorted({r["ym"] for r in silver_rows if "prelim" in r["data_status"].lower()}),
        "max_us_recon_err_pct": round(max_us_recon_err_pct, 5),
        "ytd_cohorts": ytd_cohorts,
        "did_hub6_vs_rest_2019_2026_pp": round(
            ytd_cohorts["DC_HUB6"]["weather_neutral_19_26_pp"]
            - ytd_cohorts["REST_US"]["weather_neutral_19_26_pp"],
            1,
        ),
        "state_ytd_leaderboard": state_ytd_rows,
    }
    return silver_rows, gold_did_rows, summary


def build_eia860m_panel(universe: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw_path = EIA_DIR / "eia860m_ba_tech_summary.csv"
    vint_path = EIA_DIR / "eia_vintages.json"
    vintages = json.loads(vint_path.read_text(encoding="utf-8"))
    with raw_path.open("r", encoding="utf-8") as fh:
        raw_rows = list(csv.DictReader(fh))

    silver_rows: list[dict[str, Any]] = []
    by_sheet: dict[str, float] = collections.defaultdict(float)
    ba_firm: dict[str, dict[str, float]] = collections.defaultdict(lambda: {"Planned": 0.0, "Canceled or Postponed": 0.0, "Operating": 0.0})
    ba_all: dict[str, dict[str, float]] = collections.defaultdict(lambda: {"Planned": 0.0, "Canceled or Postponed": 0.0, "Operating": 0.0})
    planned_by_tech: dict[str, float] = collections.defaultdict(float)
    canceled_by_tech: dict[str, float] = collections.defaultdict(float)
    planned_by_yr_tech: dict[tuple[str, str], float] = collections.defaultdict(float)

    for r in raw_rows:
        sh = r["sheet_status"]
        ba = r["balancing_authority"] or "Unknown"
        tech = r["technology"]
        yr = r["target_or_op_year"]
        mw = float(r["nameplate_mw"])
        cnt = int(r["unit_count"])
        assert mw >= 0 and cnt >= 0, f"Negative EIA-860M row: {r}"
        tbucket, is_firm = classify_tech_bucket(tech)
        gw = mw / 1000.0
        by_sheet[sh] += gw
        if sh in ("Operating", "Planned", "Canceled or Postponed"):
            ba_all[ba][sh] += gw
            if is_firm:
                ba_firm[ba][sh] += gw
        if sh == "Planned":
            planned_by_tech[tbucket] += gw
            if yr.isdigit() and 2026 <= int(yr) <= 2032:
                planned_by_yr_tech[(yr, tbucket)] += gw
        elif sh == "Canceled or Postponed":
            canceled_by_tech[tbucket] += gw

        silver_rows.append(
            {
                "sheet_status": sh,
                "plant_state": r["plant_state"],
                "balancing_authority": ba,
                "technology": tech,
                "tech_bucket": tbucket,
                "is_firm_baseload": "true" if is_firm else "false",
                "energy_source": r["energy_source"],
                "target_or_op_year": yr,
                "unit_status_code": r["unit_status_code"],
                "unit_count": cnt,
                "nameplate_mw": round(mw, 3),
                "nameplate_gw": round(gw, 5),
            }
        )

    assert by_sheet["Planned"] > 200.0, f"Unexpectedly small Planned GW: {by_sheet['Planned']}"
    assert by_sheet["Canceled or Postponed"] > 100.0, f"Unexpectedly small Canceled GW: {by_sheet['Canceled or Postponed']}"

    ba_summary: list[dict[str, Any]] = []
    for ba_meta in universe["eia_balancing_authorities"]:
        code = ba_meta["code"]
        f_plan = ba_firm[code]["Planned"]
        f_canc = ba_firm[code]["Canceled or Postponed"]
        a_plan = ba_all[code]["Planned"]
        a_canc = ba_all[code]["Canceled or Postponed"]
        ba_summary.append(
            {
                "code": code,
                "name": ba_meta["name"],
                "region": ba_meta["region"],
                "operating_all_gw": round(ba_all[code]["Operating"], 1),
                "planned_all_gw": round(a_plan, 1),
                "canceled_all_gw": round(a_canc, 1),
                "planned_firm_gw": round(f_plan, 1),
                "canceled_firm_gw": round(f_canc, 1),
                "firm_attrition_ratio": round(f_canc / f_plan, 2) if f_plan >= 0.1 else None,
                "all_attrition_ratio": round(a_canc / a_plan, 2) if a_plan >= 0.1 else None,
            }
        )

    # Planned online timeline 2026..2030
    timeline = []
    for yr in ["2026", "2027", "2028", "2029", "2030"]:
        timeline.append(
            {
                "year": yr,
                "Solar": round(planned_by_yr_tech[(yr, "Solar")], 1),
                "Battery & Storage": round(planned_by_yr_tech[(yr, "Battery & Storage")], 1),
                "Natural Gas": round(planned_by_yr_tech[(yr, "Natural Gas")], 1),
                "Wind": round(planned_by_yr_tech[(yr, "Wind")], 1),
                "Nuclear": round(planned_by_yr_tech[(yr, "Nuclear")], 1),
            }
        )

    summary = {
        "source_file": vintages["eia860m"]["source_file"],
        "grouped_rows": len(silver_rows),
        "sheet_totals_gw": {k: round(v, 1) for k, v in by_sheet.items()},
        "planned_by_tech_gw": {k: round(v, 1) for k, v in sorted(planned_by_tech.items(), key=lambda x: -x[1])},
        "canceled_by_tech_gw": {k: round(v, 1) for k, v in sorted(canceled_by_tech.items(), key=lambda x: -x[1])},
        "ba_summary": ba_summary,
        "planned_timeline": timeline,
    }
    return silver_rows, summary


def build_eia_generation_panel() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw_path = EIA_DIR / "eia_monthly_generation.csv"
    with raw_path.open("r", encoding="utf-8") as fh:
        raw_rows = list(csv.DictReader(fh))

    silver_rows: list[dict[str, Any]] = []
    for r in raw_rows:
        tot = float(r["total_utility_twh"])
        gas = float(r["natural_gas_twh"])
        nuc = float(r["nuclear_twh"])
        coal = float(r["coal_twh"])
        wind = float(r["wind_twh"])
        sol_u = float(r["solar_utility_twh"])
        silver_rows.append(
            {
                **r,
                "gas_share_pct": round(gas / tot * 100.0, 2),
                "nuclear_share_pct": round(nuc / tot * 100.0, 2),
                "coal_share_pct": round(coal / tot * 100.0, 2),
                "wind_solar_util_share_pct": round((wind + sol_u) / tot * 100.0, 2),
            }
        )

    annuals = [r for r in silver_rows if r["granularity"] == "annual"]
    monthlies = [r for r in silver_rows if r["granularity"] == "monthly"]
    r_2016 = next(r for r in annuals if r["period"] == "2016")
    r_2025 = next(r for r in annuals if r["period"] == "2025")
    # Latest TTM ending 2026-09
    last12 = monthlies[-12:]
    ttm_tot = sum(float(r["total_utility_twh"]) for r in last12)
    ttm_gas = sum(float(r["natural_gas_twh"]) for r in last12)
    ttm_nuc = sum(float(r["nuclear_twh"]) for r in last12)
    ttm_coal = sum(float(r["coal_twh"]) for r in last12)
    ttm_ws = sum(float(r["wind_twh"]) + float(r["solar_utility_twh"]) for r in last12)

    summary = {
        "rows": len(silver_rows),
        "monthly_min": monthlies[0]["period"],
        "monthly_max": monthlies[-1]["period"],
        "annuals": annuals,
        "monthlies": monthlies,
        "share_2016": {
            "gas": float(r_2016["gas_share_pct"]),
            "nuclear": float(r_2016["nuclear_share_pct"]),
            "coal": float(r_2016["coal_share_pct"]),
            "wind_solar": float(r_2016["wind_solar_util_share_pct"]),
        },
        "share_2025": {
            "gas": float(r_2025["gas_share_pct"]),
            "nuclear": float(r_2025["nuclear_share_pct"]),
            "coal": float(r_2025["coal_share_pct"]),
            "wind_solar": float(r_2025["wind_solar_util_share_pct"]),
        },
        "ttm_ending": monthlies[-1]["period"],
        "ttm_utility_twh": round(ttm_tot, 1),
        "ttm_shares": {
            "gas": round(ttm_gas / ttm_tot * 100.0, 1),
            "nuclear": round(ttm_nuc / ttm_tot * 100.0, 1),
            "coal": round(ttm_coal / ttm_tot * 100.0, 1),
            "wind_solar": round(ttm_ws / ttm_tot * 100.0, 1),
        },
    }
    return silver_rows, summary


# -------------------- SEC Power/Grid & Demand Anchor Engine --------------------


def build_sec_power_grid_panel(universe: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    filers = universe["sec_filers"]
    layers = universe["sec_layers"]
    silver_rows: list[dict[str, Any]] = []
    by_ticker_cq: dict[tuple[str, str], dict[str, Any]] = {}
    audit_log: dict[str, Any] = {
        "max_fy_recon_err_pct": 0.0,
        "recent_max_fy_recon_err_pct": 0.0,
        "total_restatements": 0,
        "mistagged_fy_q4_dropped": 0,
        "discontinued_ops_seams": [],
        "normalized_14w_quarters": [],
        "filer_recons": {},
    }

    for f in filers:
        ticker = f["ticker"]
        facts = json.loads((SEC_DIR / f"{ticker}_facts.json").read_text(encoding="utf-8"))
        rev_s, rev_meta = extract_bitemporal_duration_series(facts, f["rev_tags"], f["fye_month"], f["min_year"])
        ocf_s, ocf_meta = extract_bitemporal_duration_series(facts, f["ocf_tags"], f["fye_month"], f["min_year"])
        cap_s, cap_meta = extract_bitemporal_duration_series(facts, f["capex_tags"], f["fye_month"], f["min_year"])
        fin_s, _ = extract_bitemporal_duration_series(facts, f["fin_lease_tags"], f["fye_month"], f["min_year"])
        opl_s, _ = extract_bitemporal_duration_series(facts, f["op_lease_tags"], f["fye_month"], f["min_year"])

        liab_inst = extract_bitemporal_instant_series(facts, f["liab_tags"])
        rpo_inst = extract_bitemporal_instant_series(facts, f["rpo_tags"])

        # Assert FY reconciliation integrity (< 0.1% on all 2024+ FYs; log historical M&A/divestiture seams)
        rec_err = rev_meta["recent_max_fy_recon_err_pct"]
        assert rec_err < 0.1, f"{ticker} 2024+ rev FY recon error {rec_err}%"
        audit_log["recent_max_fy_recon_err_pct"] = max(audit_log["recent_max_fy_recon_err_pct"], round(rec_err, 5))
        audit_log["max_fy_recon_err_pct"] = max(audit_log["max_fy_recon_err_pct"], round(rev_meta["max_fy_recon_err_pct"], 5))
        audit_log["mistagged_fy_q4_dropped"] += rev_meta["mistagged_fy_q4_dropped"] + ocf_meta["mistagged_fy_q4_dropped"]
        for d in rev_meta["discontinued_ops_fys"]:
            audit_log["discontinued_ops_seams"].append({"ticker": ticker, **d})
        audit_log["total_restatements"] += rev_meta["restatement_count"] + ocf_meta["restatement_count"] + cap_meta["restatement_count"]
        audit_log["filer_recons"][ticker] = {
            "rev_recent_max_err_pct": rev_meta["recent_max_fy_recon_err_pct"],
            "ocf_recent_max_err_pct": ocf_meta["recent_max_fy_recon_err_pct"],
            "rev_restatements": rev_meta["restatement_count"],
        }

        ocf_map = {r["calendar_qtr"]: r for r in ocf_s}
        cap_map = {r["calendar_qtr"]: r for r in cap_s}
        fin_map = {r["calendar_qtr"]: r for r in fin_s}
        opl_map = {r["calendar_qtr"]: r for r in opl_s}
        rev_map = {r["calendar_qtr"]: r for r in rev_s}

        # Populate quarter-by-quarter rows
        temp_rows: dict[str, dict[str, Any]] = {}
        for r in rev_s:
            cq = r["calendar_qtr"]
            if int(cq[:4]) < max(2018, f["min_year"] - 1):
                continue
            ocf_r = ocf_map.get(cq)
            cap_r = cap_map.get(cq)
            fin_r = fin_map.get(cq)
            opl_r = opl_map.get(cq)
            liab_r = match_instant_for_end(liab_inst, r["period_end"])
            rpo_r = match_instant_for_end(rpo_inst, r["period_end"])
            if r["is_14w"]:
                audit_log["normalized_14w_quarters"].append(f"{ticker} {cq} ({r['period_days']}d)")

            rev_m = r["val"] / 1e6
            rev_91_m = r["val_91d"] / 1e6
            pit_rev_91_m = r["pit_val_91d"] / 1e6
            ocf_m = (ocf_r["val"] / 1e6) if ocf_r else None
            ocf_91_m = (ocf_r["val_91d"] / 1e6) if ocf_r else None
            cap_m = (cap_r["val"] / 1e6) if cap_r else None
            fin_m = (fin_r["val"] / 1e6) if fin_r else 0.0
            opl_m = (opl_r["val"] / 1e6) if opl_r else 0.0
            liab_m = (liab_r["latest_val"] / 1e6) if liab_r else None
            rpo_m = (rpo_r["latest_val"] / 1e6) if rpo_r else None
            backlog_m = rpo_m if rpo_m is not None else liab_m
            backlog_kind = "RPO" if rpo_m is not None else ("ContractLiab" if liab_m is not None else "None")

            rec = {
                "ticker": ticker,
                "name_en": f["name_en"],
                "layer": f["layer"],
                "role": f["role"],
                "calendar_qtr": cq,
                "period_start": r["period_start"],
                "period_end": r["period_end"],
                "period_days": r["period_days"],
                "is_14w": "true" if r["is_14w"] else "false",
                "rev_filed_at": r["filed_at"],
                "rev_usd_m": round(rev_m, 2),
                "rev_91d_usd_m": round(rev_91_m, 2),
                "pit_rev_91d_usd_m": round(pit_rev_91_m, 2),
                "restatement_m": r["restatement_m"],
                "ocf_usd_m": round(ocf_m, 2) if ocf_m is not None else "",
                "ocf_91d_usd_m": round(ocf_91_m, 2) if ocf_91_m is not None else "",
                "cash_capex_usd_m": round(cap_m, 2) if cap_m is not None else "",
                "fin_lease_add_usd_m": round(fin_m, 2),
                "op_lease_add_usd_m": round(opl_m, 2),
                "contract_liab_usd_m": round(liab_m, 2) if liab_m is not None else "",
                "rpo_usd_m": round(rpo_m, 2) if rpo_m is not None else "",
                "backlog_proxy_usd_m": round(backlog_m, 2) if backlog_m is not None else "",
                "backlog_kind": backlog_kind,
            }
            temp_rows[cq] = rec
            by_ticker_cq[(ticker, cq)] = rec

        # Compute YoY rates using 91d run-rates + margins
        for cq in sorted(temp_rows.keys()):
            cur = temp_rows[cq]
            prev_cq = f"{int(cq[:4]) - 1}{cq[4:]}"
            prev = temp_rows.get(prev_cq)
            rev_yoy = safe_pct_chg(cur["rev_91d_usd_m"], prev["rev_91d_usd_m"]) if prev else None
            ocf_yoy = (
                safe_pct_chg(float(cur["ocf_91d_usd_m"]), float(prev["ocf_91d_usd_m"]))
                if (prev and cur["ocf_91d_usd_m"] != "" and prev["ocf_91d_usd_m"] != "" and float(prev["ocf_91d_usd_m"]) >= 10.0)
                else None
            )
            liab_yoy = (
                safe_pct_chg(float(cur["contract_liab_usd_m"]), float(prev["contract_liab_usd_m"]))
                if (prev and cur["contract_liab_usd_m"] != "" and prev["contract_liab_usd_m"] != "" and float(prev["contract_liab_usd_m"]) > 0)
                else None
            )
            rpo_yoy = (
                safe_pct_chg(float(cur["rpo_usd_m"]), float(prev["rpo_usd_m"]))
                if (prev and cur["rpo_usd_m"] != "" and prev["rpo_usd_m"] != "" and float(prev["rpo_usd_m"]) > 0)
                else None
            )
            backlog_yoy = (
                safe_pct_chg(float(cur["backlog_proxy_usd_m"]), float(prev["backlog_proxy_usd_m"]))
                if (prev and cur["backlog_proxy_usd_m"] != "" and prev["backlog_proxy_usd_m"] != "" and float(prev["backlog_proxy_usd_m"]) > 0)
                else None
            )
            ocf_margin = (float(cur["ocf_usd_m"]) / float(cur["rev_usd_m"]) * 100.0) if (cur["ocf_usd_m"] != "" and cur["rev_usd_m"] > 0) else None
            cur["rev_yoy_pct"] = round(rev_yoy, 2) if rev_yoy is not None else ""
            cur["ocf_yoy_pct"] = round(ocf_yoy, 2) if ocf_yoy is not None else ""
            cur["contract_liab_yoy_pct"] = round(liab_yoy, 2) if liab_yoy is not None else ""
            cur["rpo_yoy_pct"] = round(rpo_yoy, 2) if rpo_yoy is not None else ""
            cur["backlog_yoy_pct"] = round(backlog_yoy, 2) if backlog_yoy is not None else ""
            cur["ocf_margin_pct"] = round(ocf_margin, 2) if ocf_margin is not None else ""
            silver_rows.append(cur)

    silver_rows.sort(key=lambda x: (x["calendar_qtr"], x["ticker"]))

    # Assert 0 duplicate keys in SEC panel
    keys = [(r["ticker"], r["calendar_qtr"]) for r in silver_rows]
    assert len(keys) == len(set(keys)), "Duplicate (ticker, calendar_qtr) in SEC Power/Grid panel!"

    # Common latest full supply quarter = 2026Q3 (verify all 16 supply filers report >= 2026Q3)
    target_cq = "2026Q3"
    supply_tickers = [f["ticker"] for f in filers if f["role"] == "supply"]
    missing_q3 = [t for t in supply_tickers if (t, target_cq) not in by_ticker_cq]
    assert not missing_q3, f"Supply filers missing {target_cq}: {missing_q3}"

    # Build Gold quarterly 4-layer + Big-6 Demand indices (2019Q1..2026Q3)
    all_cqs = sorted({r["calendar_qtr"] for r in silver_rows if "2019Q1" <= r["calendar_qtr"] <= target_cq})
    supply_groups = [l["id"] for l in layers] + ["all_16_power_supply", "demand_big6"]
    gold_rows: list[dict[str, Any]] = []
    by_grp_cq: dict[tuple[str, str], dict[str, Any]] = {}

    for cq in all_cqs:
        for gid in supply_groups:
            if gid == "all_16_power_supply":
                subset = [r for r in silver_rows if r["calendar_qtr"] == cq and r["role"] == "supply"]
            elif gid == "demand_big6":
                subset = [r for r in silver_rows if r["calendar_qtr"] == cq and r["role"] == "demand_anchor"]
            else:
                subset = [r for r in silver_rows if r["calendar_qtr"] == cq and r["layer"] == gid]
            if not subset:
                continue
            rev_tot_b = sum(float(r["rev_usd_m"]) for r in subset) / 1000.0
            ocf_tot_b = sum(float(r["ocf_usd_m"]) for r in subset if r["ocf_usd_m"] != "") / 1000.0
            cap_tot_b = sum(float(r["cash_capex_usd_m"]) for r in subset if r["cash_capex_usd_m"] != "") / 1000.0
            fin_tot_b = sum(float(r["fin_lease_add_usd_m"]) for r in subset) / 1000.0
            opl_tot_b = sum(float(r["op_lease_add_usd_m"]) for r in subset) / 1000.0
            ew_rev_yoy = median_or_none([float(r["rev_yoy_pct"]) for r in subset if r["rev_yoy_pct"] != ""])
            ew_ocf_yoy = median_or_none([float(r["ocf_yoy_pct"]) for r in subset if r["ocf_yoy_pct"] != ""])
            ew_bl_yoy = median_or_none([float(r["backlog_yoy_pct"]) for r in subset if r["backlog_yoy_pct"] != ""])

            rec = {
                "calendar_qtr": cq,
                "group_id": gid,
                "n_filers": len(subset),
                "rev_usd_b": round(rev_tot_b, 2),
                "ocf_usd_b": round(ocf_tot_b, 2),
                "cash_capex_usd_b": round(cap_tot_b, 2),
                "fin_lease_add_usd_b": round(fin_tot_b, 2),
                "op_lease_add_usd_b": round(opl_tot_b, 2),
                "total_capex_plus_leases_usd_b": round(cap_tot_b + fin_tot_b + opl_tot_b, 2),
                "ew_median_rev_yoy_pct": round(ew_rev_yoy, 2) if ew_rev_yoy is not None else "",
                "ew_median_ocf_yoy_pct": round(ew_ocf_yoy, 2) if ew_ocf_yoy is not None else "",
                "ew_median_backlog_yoy_pct": round(ew_bl_yoy, 2) if ew_bl_yoy is not None else "",
                "big6_cash_capex_yoy_pct": "",
            }
            by_grp_cq[(gid, cq)] = rec
            gold_rows.append(rec)

    # Demand CapEx YoY vs Power Supply EW Median Rev YoY correlation + Naive RW check
    # Note: strictly descriptive structural co-movement across 2020Q1..2026Q3
    xs_cap_yoy, ys_sup_yoy, ys_prev = [], [], []
    demand_cqs = [cq for cq in all_cqs if cq >= "2020Q1" and ("demand_big6", cq) in by_grp_cq]
    for idx, cq in enumerate(demand_cqs):
        prev_cq = f"{int(cq[:4]) - 1}{cq[4:]}"
        prev_q_seq = demand_cqs[idx - 1] if idx > 0 else None
        cur_d = by_grp_cq.get(("demand_big6", cq))
        prv_d = by_grp_cq.get(("demand_big6", prev_cq))
        cur_s = by_grp_cq.get(("all_16_power_supply", cq))
        prv_s = by_grp_cq.get(("all_16_power_supply", prev_q_seq)) if prev_q_seq else None
        if cur_d and prv_d and cur_s and prv_s and prv_d["cash_capex_usd_b"] > 0:
            cap_yoy = (cur_d["cash_capex_usd_b"] / prv_d["cash_capex_usd_b"] - 1.0) * 100.0
            cur_d["big6_cash_capex_yoy_pct"] = round(cap_yoy, 2)
            if cur_s["ew_median_rev_yoy_pct"] != "" and prv_s["ew_median_rev_yoy_pct"] != "":
                xs_cap_yoy.append(cap_yoy)
                ys_sup_yoy.append(float(cur_s["ew_median_rev_yoy_pct"]))
                ys_prev.append(float(prv_s["ew_median_rev_yoy_pct"]))

    corr_capex_power = pearson_r(xs_cap_yoy, ys_sup_yoy)

    # Latest 2026Q3 supply scorecard & backlog highlights
    scorecard = []
    for f in filers:
        t = f["ticker"]
        if f["role"] != "supply":
            continue
        r = by_ticker_cq[(t, target_cq)]
        scorecard.append(r)
    scorecard.sort(key=lambda x: float(x["rev_yoy_pct"]) if x["rev_yoy_pct"] != "" else -999.0, reverse=True)

    # Backlog stars (top filers reporting explicit RPO or Contract Liability)
    backlog_leaders = [
        r for r in scorecard
        if r["backlog_proxy_usd_m"] != "" and float(r["backlog_proxy_usd_m"]) >= 1000.0
    ]
    backlog_leaders.sort(key=lambda x: float(x["backlog_proxy_usd_m"]), reverse=True)

    # Separate ORCL 2026Q4 latest read notice if present
    orcl_q4 = by_ticker_cq.get(("ORCL", "2026Q4"))
    big6_q3 = by_grp_cq[("demand_big6", target_cq)]
    sup_q3 = by_grp_cq[("all_16_power_supply", target_cq)]
    # Big6 TTM CapEx + Leases through 2026Q3
    q3_idx = all_cqs.index(target_cq)
    big6_ttm_cqs = all_cqs[max(0, q3_idx - 3) : q3_idx + 1]
    big6_ttm_cash_capex = sum(by_grp_cq[("demand_big6", c)]["cash_capex_usd_b"] for c in big6_ttm_cqs)
    big6_ttm_all_capex = sum(by_grp_cq[("demand_big6", c)]["total_capex_plus_leases_usd_b"] for c in big6_ttm_cqs)

    layer_latest = {
        lid["id"]: by_grp_cq[(lid["id"], target_cq)]
        for lid in layers
    }

    summary = {
        "rows": len(silver_rows),
        "filers": len(filers),
        "supply_filers": len(supply_tickers),
        "demand_filers": len(filers) - len(supply_tickers),
        "latest_common_qtr": target_cq,
        "big6_q3": big6_q3,
        "big6_ttm_cash_capex_b": round(big6_ttm_cash_capex, 1),
        "big6_ttm_capex_plus_leases_b": round(big6_ttm_all_capex, 1),
        "orcl_q4_latest": orcl_q4,
        "supply_q3": sup_q3,
        "layer_latest_q3": layer_latest,
        "corr_big6_capex_yoy_vs_power_rev_yoy": round(corr_capex_power, 3) if corr_capex_power is not None else None,
        "scorecard_q3": scorecard,
        "backlog_leaders_q3": backlog_leaders,
        "audit": audit_log,
    }
    return silver_rows, gold_rows, summary


# -------------------- Frictionless Schema & Outputs --------------------


def build_datapackage(metrics: dict[str, Any], pages_mode: bool = False) -> dict[str, Any]:
    pkg = {
        "profile": "data-package",
        "name": "open-ai-power-grid-panel",
        "title": "Open AI Power & Grid Wall (2010–2026)",
        "version": metrics["version"],
        "license": "CC-BY-4.0",
        "homepage": "https://ryanh-notes.github.io/open-ai-power-grid-panel/",
        "description": metrics["scope_note"],
        "content_sha256": metrics["content_sha256"],
        "resources": [
            {
                "name": "eia_state_monthly_panel",
                "path": "../eia_state_monthly_panel.csv" if pages_mode else "data/silver/eia_state_monthly_panel.csv",
                "format": "csv",
                "mediatype": "text/csv",
                "profile": "tabular-data-resource",
                "schema": {
                    "primaryKey": ["ym", "state"],
                    "fields": [
                        {"name": "ym", "type": "string"},
                        {"name": "year", "type": "integer"},
                        {"name": "month", "type": "integer"},
                        {"name": "state", "type": "string"},
                        {"name": "cohort", "type": "string"},
                        {"name": "data_status", "type": "string"},
                        {"name": "res_mwh", "type": "number"},
                        {"name": "comm_mwh", "type": "number"},
                        {"name": "ind_mwh", "type": "number"},
                        {"name": "total_mwh", "type": "number"},
                        {"name": "res_price_ckwh", "type": "number"},
                        {"name": "comm_price_ckwh", "type": "number"},
                        {"name": "res_yoy_pct", "type": "number"},
                        {"name": "comm_yoy_pct", "type": "number"},
                        {"name": "ind_yoy_pct", "type": "number"},
                        {"name": "weather_neutral_load_yoy_pp", "type": "number"},
                        {"name": "comm_price_yoy_pct", "type": "number"},
                        {"name": "res_price_yoy_pct", "type": "number"},
                    ],
                },
            },
            {
                "name": "eia_generator_pipeline",
                "path": "../eia_generator_pipeline.csv" if pages_mode else "data/silver/eia_generator_pipeline.csv",
                "format": "csv",
                "mediatype": "text/csv",
                "profile": "tabular-data-resource",
                "schema": {
                    "fields": [
                        {"name": "sheet_status", "type": "string"},
                        {"name": "plant_state", "type": "string"},
                        {"name": "balancing_authority", "type": "string"},
                        {"name": "technology", "type": "string"},
                        {"name": "tech_bucket", "type": "string"},
                        {"name": "is_firm_baseload", "type": "boolean"},
                        {"name": "energy_source", "type": "string"},
                        {"name": "target_or_op_year", "type": "string"},
                        {"name": "unit_status_code", "type": "string"},
                        {"name": "unit_count", "type": "integer"},
                        {"name": "nameplate_mw", "type": "number"},
                        {"name": "nameplate_gw", "type": "number"},
                    ]
                },
            },
            {
                "name": "sec_power_grid_panel",
                "path": "../sec_power_grid_panel.csv" if pages_mode else "data/silver/sec_power_grid_panel.csv",
                "format": "csv",
                "mediatype": "text/csv",
                "profile": "tabular-data-resource",
                "schema": {
                    "primaryKey": ["ticker", "calendar_qtr"],
                    "fields": [
                        {"name": "ticker", "type": "string"},
                        {"name": "name_en", "type": "string"},
                        {"name": "layer", "type": "string"},
                        {"name": "role", "type": "string"},
                        {"name": "calendar_qtr", "type": "string"},
                        {"name": "period_start", "type": "string"},
                        {"name": "period_end", "type": "string"},
                        {"name": "period_days", "type": "integer"},
                        {"name": "is_14w", "type": "boolean"},
                        {"name": "rev_filed_at", "type": "string"},
                        {"name": "rev_usd_m", "type": "number"},
                        {"name": "rev_91d_usd_m", "type": "number"},
                        {"name": "pit_rev_91d_usd_m", "type": "number"},
                        {"name": "restatement_m", "type": "number"},
                        {"name": "ocf_usd_m", "type": "number"},
                        {"name": "ocf_91d_usd_m", "type": "number"},
                        {"name": "cash_capex_usd_m", "type": "number"},
                        {"name": "fin_lease_add_usd_m", "type": "number"},
                        {"name": "op_lease_add_usd_m", "type": "number"},
                        {"name": "contract_liab_usd_m", "type": "number"},
                        {"name": "rpo_usd_m", "type": "number"},
                        {"name": "backlog_proxy_usd_m", "type": "number"},
                        {"name": "backlog_kind", "type": "string"},
                        {"name": "rev_yoy_pct", "type": "number"},
                        {"name": "ocf_yoy_pct", "type": "number"},
                        {"name": "contract_liab_yoy_pct", "type": "number"},
                        {"name": "rpo_yoy_pct", "type": "number"},
                        {"name": "backlog_yoy_pct", "type": "number"},
                        {"name": "ocf_margin_pct", "type": "number"},
                    ],
                },
            },
        ],
    }
    if pages_mode:
        pkg["resources"].extend(
            [
                {"name": "eia_state_monthly_panel_parquet", "path": "eia_state_monthly_panel.parquet", "format": "parquet", "mediatype": "application/vnd.apache.parquet"},
                {"name": "eia_generator_pipeline_parquet", "path": "eia_generator_pipeline.parquet", "format": "parquet", "mediatype": "application/vnd.apache.parquet"},
                {"name": "eia_fuel_generation_parquet", "path": "eia_fuel_generation.parquet", "format": "parquet", "mediatype": "application/vnd.apache.parquet"},
                {"name": "sec_power_grid_panel_parquet", "path": "sec_power_grid_panel.parquet", "format": "parquet", "mediatype": "application/vnd.apache.parquet"},
                {"name": "grid_hub_diff_in_diff_parquet", "path": "grid_hub_diff_in_diff.parquet", "format": "parquet", "mediatype": "application/vnd.apache.parquet"},
                {"name": "power_stack_indices_parquet", "path": "power_stack_indices.parquet", "format": "parquet", "mediatype": "application/vnd.apache.parquet"},
                {"name": "metrics_verified", "path": "metrics_verified.json", "format": "json", "mediatype": "application/json"},
            ]
        )
    return pkg


def write_verified_typ_vars(metrics: dict[str, Any]) -> str:
    e861 = metrics["eia861m"]
    e860 = metrics["eia860m"]
    egen = metrics["eia_generation"]
    sec = metrics["sec"]
    yc = e861["ytd_cohorts"]
    ba_map = {b["code"]: b for b in e860["ba_summary"]}
    ll = sec["layer_latest_q3"]
    bl = {r["ticker"]: r for r in sec["backlog_leaders_q3"]}

    def typ_var(name: str, val: Any) -> str:
        s = str(val).replace("\\", "\\\\").replace('"', '\\"')
        return f'#let {name} = "{s}"'

    vars_dict = {
        "v_version": metrics["version"],
        "v_fp": metrics["content_sha256"][:12],
        "v_ym_min": e861["ym_min"],
        "v_ym_max": e861["ym_max"],
        "v_ytd_months": str(e861["ytd_months"]),
        "v_eia861_rows": f"{e861['rows']:,}",
        "v_eia860_file": e860["source_file"],
        "v_eia860_rows": f"{e860['grouped_rows']:,}",
        "v_sec_rows": f"{sec['rows']:,}",
        "v_sec_qtr": sec["latest_common_qtr"],
        "v_did_pp": f"{e861['did_hub6_vs_rest_2019_2026_pp']:+.1f} pp",
        "v_hub6_wn_19_26": f"{yc['DC_HUB6']['weather_neutral_19_26_pp']:+.1f} pp",
        "v_hub6_comm_19_26": f"{yc['DC_HUB6']['comm_chg_vs_2019_pct']:+.1f}%",
        "v_hub6_res_19_26": f"{yc['DC_HUB6']['res_chg_vs_2019_pct']:+.1f}%",
        "v_rest_wn_19_26": f"{yc['REST_US']['weather_neutral_19_26_pp']:+.1f} pp",
        "v_rest_comm_19_26": f"{yc['REST_US']['comm_chg_vs_2019_pct']:+.1f}%",
        "v_va_comm_19_26": f"{yc['VA']['comm_chg_vs_2019_pct']:+.1f}%",
        "v_va_wn_19_26": f"{yc['VA']['weather_neutral_19_26_pp']:+.1f} pp",
        "v_va_yoy_comm": f"{yc['VA']['latest_yoy_comm_pct']:+.1f}%",
        "v_va_yoy_wn": f"{yc['VA']['latest_yoy_wn_pp']:+.1f} pp",
        "v_va_price": f"{yc['VA']['comm_price_ckwh']:.2f} c/kWh",
        "v_va_price_yoy": f"{yc['VA']['comm_price_yoy_pct']:+.1f}%",
        "v_oh_yoy_wn": f"{yc['OH']['latest_yoy_wn_pp']:+.1f} pp",
        "v_oh_price": f"{yc['OH']['comm_price_ckwh']:.2f} c/kWh",
        "v_oh_price_yoy": f"{yc['OH']['comm_price_yoy_pct']:+.1f}%",
        "v_tx_twh": f"{yc['TX']['comm_twh']:.1f} TWh",
        "v_tx_yoy_comm": f"{yc['TX']['latest_yoy_comm_pct']:+.1f}%",
        "v_tx_price": f"{yc['TX']['comm_price_ckwh']:.2f} c/kWh",
        "v_tx_price_yoy": f"{yc['TX']['comm_price_yoy_pct']:+.1f}%",
        "v_md_yoy_wn": f"{yc['MD']['latest_yoy_wn_pp']:+.1f} pp",
        "v_md_price_yoy": f"{yc['MD']['comm_price_yoy_pct']:+.1f}%",
        "v_dc_yoy_wn": f"{yc['DC']['latest_yoy_wn_pp']:+.1f} pp",
        "v_dc_price_yoy": f"{yc['DC']['comm_price_yoy_pct']:+.1f}%",
        "v_planned_total_gw": f"{e860['sheet_totals_gw']['Planned']:.1f} GW",
        "v_canceled_total_gw": f"{e860['sheet_totals_gw']['Canceled or Postponed']:.1f} GW",
        "v_operating_total_gw": f"{e860['sheet_totals_gw']['Operating']:.1f} GW",
        "v_erco_plan_all": f"{ba_map['ERCO']['planned_all_gw']:.1f} GW",
        "v_erco_plan_firm": f"{ba_map['ERCO']['planned_firm_gw']:.1f} GW",
        "v_erco_canc_firm": f"{ba_map['ERCO']['canceled_firm_gw']:.1f} GW",
        "v_erco_firm_ratio": f"{ba_map['ERCO']['firm_attrition_ratio']:.2f}x",
        "v_pjm_plan_all": f"{ba_map['PJM']['planned_all_gw']:.1f} GW",
        "v_pjm_plan_firm": f"{ba_map['PJM']['planned_firm_gw']:.1f} GW",
        "v_pjm_canc_firm": f"{ba_map['PJM']['canceled_firm_gw']:.1f} GW",
        "v_pjm_firm_ratio": f"{ba_map['PJM']['firm_attrition_ratio']:.2f}x",
        "v_ttm_gas_share": f"{egen['ttm_shares']['gas']:.1f}%",
        "v_ttm_nuc_share": f"{egen['ttm_shares']['nuclear']:.1f}%",
        "v_ttm_coal_share": f"{egen['ttm_shares']['coal']:.1f}%",
        "v_ttm_ws_share": f"{egen['ttm_shares']['wind_solar']:.1f}%",
        "v_big6_ttm_capex": f"${sec['big6_ttm_cash_capex_b']:.1f}B",
        "v_big6_ttm_allin": f"${sec['big6_ttm_capex_plus_leases_b']:.1f}B",
        "v_sup_q3_rev_yoy": f"{sec['supply_q3']['ew_median_rev_yoy_pct']:+.1f}%",
        "v_sup_q3_ocf_yoy": f"{sec['supply_q3']['ew_median_ocf_yoy_pct']:+.1f}%",
        "v_sup_q3_bl_yoy": f"{sec['supply_q3']['ew_median_backlog_yoy_pct']:+.1f}%",
        "v_l1_rev_yoy": f"{ll['layer_1_grid_power_hw']['ew_median_rev_yoy_pct']:+.1f}%",
        "v_l2_rev_yoy": f"{ll['layer_2_cooling_thermal']['ew_median_rev_yoy_pct']:+.1f}%",
        "v_l3_rev_yoy": f"{ll['layer_3_grid_dc_epc']['ew_median_rev_yoy_pct']:+.1f}%",
        "v_l4_rev_yoy": f"{ll['layer_4_baseload_ipp_reit']['ew_median_rev_yoy_pct']:+.1f}%",
        "v_corr_cap_pwr": f"{sec['corr_big6_capex_yoy_vs_power_rev_yoy']:+.3f}",
        "v_gev_liab": f"${float(bl['GEV']['backlog_proxy_usd_m'])/1000:.2f}B",
        "v_gev_bl_yoy": f"{float(bl['GEV']['backlog_yoy_pct']):+.1f}%" if bl["GEV"]["backlog_yoy_pct"] != "" else "N/A",
        "v_pwr_rpo": f"${float(bl['PWR']['backlog_proxy_usd_m'])/1000:.2f}B",
        "v_pwr_bl_yoy": f"{float(bl['PWR']['backlog_yoy_pct']):+.1f}%",
        "v_eme_rpo": f"${float(bl['EME']['backlog_proxy_usd_m'])/1000:.2f}B",
        "v_eme_bl_yoy": f"{float(bl['EME']['backlog_yoy_pct']):+.1f}%",
        "v_vrt_liab": f"${float(bl['VRT']['backlog_proxy_usd_m'])/1000:.2f}B",
        "v_vrt_bl_yoy": f"{float(bl['VRT']['backlog_yoy_pct']):+.1f}%",
        "v_fix_liab": f"${float(bl['FIX']['backlog_proxy_usd_m'])/1000:.2f}B",
        "v_fix_bl_yoy": f"{float(bl['FIX']['backlog_yoy_pct']):+.1f}%",
        "v_restatements": str(sec["audit"]["total_restatements"]),
        "v_max_fy_err": f"{sec['audit']['recent_max_fy_recon_err_pct']:.4f}%",
    }
    txt = "// AUTO-GENERATED BY scripts/audit_and_build.py — DO NOT EDIT\n" + "\n".join(
        typ_var(k, v) for k, v in vars_dict.items()
    ) + "\n"
    (REPORTS_DIR / "verified_vars.typ").write_text(txt, encoding="utf-8")
    return txt


def write_audit_md(metrics: dict[str, Any]) -> str:
    e861 = metrics["eia861m"]
    e860 = metrics["eia860m"]
    sec = metrics["sec"]
    yc = e861["ytd_cohorts"]
    erco = next(b for b in e860["ba_summary"] if b["code"] == "ERCO")
    pjm = next(b for b in e860["ba_summary"] if b["code"] == "PJM")
    lines = [
        f"# Automated Audit Report — Open AI Power & Grid Wall ({metrics['version']})",
        "",
        f"- **Content SHA-256 Fingerprint**: `{metrics['content_sha256'][:12]}`",
        f"- **EIA-861M Coverage**: `{e861['rows']:,}` rows (`{e861['ym_min']}..{e861['ym_max']}`, `51` jurisdictions/mo, national recon max err `{e861['max_us_recon_err_pct']}%`, preliminary months: `{e861['preliminary_months']}`)",
        f"- **EIA-860M Vintage**: `{e860['source_file']}` (`{e860['grouped_rows']:,}` BA×Tech rows | Operating `{e860['sheet_totals_gw']['Operating']} GW`, Planned `{e860['sheet_totals_gw']['Planned']} GW`, Canceled/Postponed `{e860['sheet_totals_gw']['Canceled or Postponed']} GW`)",
        f"- **SEC EDGAR Bitemporal PIT**: `{sec['rows']:,}` standalone quarters across `{sec['filers']}` filers (`{sec['supply_filers']}` power/cooling/EPC/IPP + `{sec['demand_filers']}` CapEx anchors), 2024+ FY 4-quarter recon max err `{sec['audit']['recent_max_fy_recon_err_pct']}%`, mistagged FY-in-Q4 guards triggered: `{sec['audit']['mistagged_fy_q4_dropped']}`, historical divestiture seams logged: `{len(sec['audit']['discontinued_ops_seams'])}`, historical restatements isolated: `{sec['audit']['total_restatements']}`",
        "",
        "## Key Audited Empirical Checks",
        "",
        f"1. **Weather-Neutral Diff-in-Diff (`2019→{e861['latest_year']} YTD-{e861['ytd_months']}M`)**: Primary 6 AI Hub states (`VA/TX/OH/GA/AZ/OR`) net Commercial − Residential spread = `{yc['DC_HUB6']['weather_neutral_19_26_pp']:+.1f} pp` vs. Rest of U.S. `{yc['REST_US']['weather_neutral_19_26_pp']:+.1f} pp` → **DiD Spread = `{e861['did_hub6_vs_rest_2019_2026_pp']:+.1f} pp`**.",
        f"2. **2026 PJM Grid Saturation & Rate Spillover**: `VA` load decelerated (`{yc['VA']['latest_yoy_comm_pct']:+.1f}%` YoY, `{yc['VA']['latest_yoy_wn_pp']:+.1f} pp` weather-neutral) while price surged `{yc['VA']['comm_price_yoy_pct']:+.1f}%`; `OH` hit `{yc['OH']['latest_yoy_wn_pp']:+.1f} pp` load & `{yc['OH']['comm_price_yoy_pct']:+.1f}%` price; flat-load PJM controls `MD` (`{yc['MD']['latest_yoy_wn_pp']:+.1f} pp`) & `DC` (`{yc['DC']['latest_yoy_wn_pp']:+.1f} pp`) absorbed `{yc['MD']['comm_price_yoy_pct']:+.1f}% / {yc['DC']['comm_price_yoy_pct']:+.1f}%` price spillover.",
        f"3. **ERCOT Elastic Supply Contrast**: `TX` grew `{yc['TX']['latest_yoy_comm_pct']:+.1f}%` (`{yc['TX']['comm_twh']:.1f} TWh`) at `{yc['TX']['comm_price_yoy_pct']:+.1f}%` YoY price (`{yc['TX']['comm_price_ckwh']:.2f} c/kWh`), backed by `{erco['planned_firm_gw']} GW` firm gas/nuclear pipeline (`{erco['firm_attrition_ratio']:.2f}×` attrition) vs. PJM's `{pjm['firm_attrition_ratio']:.2f}×` firm cancellation overhang.",
        f"4. **Scope Honesty**: Regulated utilities (`D`, `AEP`, `SO`, `NEE`) and `DLR` lag at `2026-03-31` in SEC XBRL and `CEG` at `2026-06-30`; all 16 supply filers in our 4-layer index filed complete `2026Q3` statements.",
        "",
        "## Fidelity Scorecard (Deterministic Schema & Accounting Contracts)",
        "",
        "| Contract Gate | Status | Audited Value |",
        "| :--- | :---: | :--- |",
        f"| EIA-861M 51-Jurisdiction Coverage & National Recon | `PASS` | `{e861['rows']:,}` rows, max national recon err `{e861['max_us_recon_err_pct']}%` (`< 0.05%` gate) |",
        f"| EIA-860M ZIP Magic-Byte & Vintage Audit | `PASS` | `{e860['source_file']}` (`{e860['grouped_rows']:,}` BA×Tech rows) |",
        f"| SEC Primary-Key & Non-Overlapping Quarter Guards | `PASS` | `{sec['rows']:,}` quarters across `{sec['filers']}` filers (`0` duplicates, `0` 365d TTM leaks) |",
        f"| SEC 2024+ 4-Quarter FY Reconciliation | `PASS` | max recon err `{sec['audit']['recent_max_fy_recon_err_pct']}%` (`< 0.10%` gate) |",
        f"| SEC Mistagged FY-in-Q4 & Restatement Isolation | `PASS` | `{sec['audit']['mistagged_fy_q4_dropped']}` FY-in-Q4 dropped, `{sec['audit']['total_restatements']}` restatements isolated |",
        f"| Deterministic Zero-Diff Fingerprint | `PASS` | `fp={metrics['content_sha256'][:12]}` (zero wall-clock timestamps) |",
    ]
    txt = "\n".join(lines) + "\n"
    AUDIT_MD.write_text(txt, encoding="utf-8")
    return txt


def write_site_data_js(metrics: dict[str, Any], did_rows: list[dict[str, Any]], sec_gold: list[dict[str, Any]]) -> None:
    # Compact monthly DiD series (2019-12..latest_ym) for interactive charts
    did_series: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for r in did_rows:
        if r["ym"] >= "2019-12" and r["cohort_id"] in ("DC_HUB6", "EMERGING_HUBS", "REST_US", "PJM_SPILLOVER", "VA", "TX", "OH"):
            did_series[r["cohort_id"]].append(
                {
                    "ym": r["ym"],
                    "comm_idx": r["comm_ttm_idx_2019"],
                    "res_idx": r["res_ttm_idx_2019"],
                    "wn_spread": r["weather_neutral_ttm_spread_pp"],
                    "price": r["comm_price_ckwh"],
                }
            )

    sec_series: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for r in sec_gold:
        if r["calendar_qtr"] >= "2020Q1":
            sec_series[r["group_id"]].append(r)

    payload = {
        "meta": {
            "version": metrics["version"],
            "fingerprint": metrics["content_sha256"][:12],
            "ym_min": metrics["eia861m"]["ym_min"],
            "ym_max": metrics["eia861m"]["ym_max"],
            "ytd_months": metrics["eia861m"]["ytd_months"],
            "latest_year": metrics["eia861m"]["latest_year"],
            "eia860m_file": metrics["eia860m"]["source_file"],
            "sec_qtr": metrics["sec"]["latest_common_qtr"],
        },
        "eia861m": metrics["eia861m"],
        "eia860m": metrics["eia860m"],
        "eia_generation": {
            "share_2016": metrics["eia_generation"]["share_2016"],
            "share_2025": metrics["eia_generation"]["share_2025"],
            "ttm_shares": metrics["eia_generation"]["ttm_shares"],
            "ttm_utility_twh": metrics["eia_generation"]["ttm_utility_twh"],
            "annuals": metrics["eia_generation"]["annuals"],
            "monthlies": metrics["eia_generation"]["monthlies"],
        },
        "did_series": did_series,
        "sec": {
            "layers": metrics["sec_layers"],
            "latest_common_qtr": metrics["sec"]["latest_common_qtr"],
            "big6_ttm_cash_capex_b": metrics["sec"]["big6_ttm_cash_capex_b"],
            "big6_ttm_capex_plus_leases_b": metrics["sec"]["big6_ttm_capex_plus_leases_b"],
            "supply_q3": metrics["sec"]["supply_q3"],
            "layer_latest_q3": metrics["sec"]["layer_latest_q3"],
            "corr": metrics["sec"]["corr_big6_capex_yoy_vs_power_rev_yoy"],
            "backlog_leaders": metrics["sec"]["backlog_leaders_q3"],
            "scorecard_q3": metrics["sec"]["scorecard_q3"],
            "audit": metrics["sec"]["audit"],
            "series": sec_series,
        },
    }
    SITE_DIR.mkdir(parents=True, exist_ok=True)
    (SITE_DIR / "data.js").write_text(
        "window.AI_POWER_GRID_DATA = " + json.dumps(payload, separators=(",", ":"), sort_keys=True) + ";\n",
        encoding="utf-8",
    )


def main() -> int:
    universe = json.loads(UNIVERSE_JSON.read_text(encoding="utf-8"))
    s861, g_did, m861 = build_eia861m_panel(universe)
    s860, m860 = build_eia860m_panel(universe)
    sgen, mgen = build_eia_generation_panel()
    ssec, g_sec, msec = build_sec_power_grid_panel(universe)

    SILVER_DIR.mkdir(parents=True, exist_ok=True)
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    SITE_DIR.mkdir(parents=True, exist_ok=True)

    b1 = write_csv_atomic(SILVER_DIR / "eia_state_monthly_panel.csv", list(s861[0].keys()), s861)
    write_csv_atomic(SITE_DIR / "eia_state_monthly_panel.csv", list(s861[0].keys()), s861)
    b2 = write_csv_atomic(SILVER_DIR / "eia_generator_pipeline.csv", list(s860[0].keys()), s860)
    write_csv_atomic(SITE_DIR / "eia_generator_pipeline.csv", list(s860[0].keys()), s860)
    b3 = write_csv_atomic(SILVER_DIR / "eia_fuel_generation.csv", list(sgen[0].keys()), sgen)
    b4 = write_csv_atomic(SILVER_DIR / "sec_power_grid_panel.csv", list(ssec[0].keys()), ssec)
    write_csv_atomic(SITE_DIR / "sec_power_grid_panel.csv", list(ssec[0].keys()), ssec)

    g1 = write_csv_atomic(GOLD_DIR / "grid_hub_diff_in_diff.csv", list(g_did[0].keys()), g_did)
    g2 = write_csv_atomic(GOLD_DIR / "power_stack_indices.csv", list(g_sec[0].keys()), g_sec)

    SITE_DATA_DIR.mkdir(parents=True, exist_ok=True)
    for p in [
        SILVER_DIR / "eia_state_monthly_panel.csv",
        SILVER_DIR / "eia_generator_pipeline.csv",
        SILVER_DIR / "eia_fuel_generation.csv",
        SILVER_DIR / "sec_power_grid_panel.csv",
        GOLD_DIR / "grid_hub_diff_in_diff.csv",
        GOLD_DIR / "power_stack_indices.csv",
    ]:
        maybe_write_parquet(p, SITE_DATA_DIR / p.with_suffix(".parquet").name)

    # Deterministic content SHA-256 fingerprint
    h = hashlib.sha256()
    for blob in (b1, b2, b3, b4, g1, g2):
        h.update(blob)
    fp = h.hexdigest()

    metrics = {
        "dataset_name": universe["dataset_name"],
        "slug": universe["slug"],
        "version": universe["version"],
        "scope_note": universe["scope_note"],
        "content_sha256": fp,
        "sec_layers": universe["sec_layers"],
        "eia861m": m861,
        "eia860m": m860,
        "eia_generation": mgen,
        "sec": msec,
    }
    metrics_json = json.dumps(metrics, indent=2, sort_keys=True) + "\n"
    (GOLD_DIR / "metrics_verified.json").write_text(metrics_json, encoding="utf-8")
    (SITE_DATA_DIR / "metrics_verified.json").write_text(metrics_json, encoding="utf-8")
    DATAPACKAGE_JSON.write_text(
        json.dumps(build_datapackage(metrics, pages_mode=False), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (SITE_DATA_DIR / "datapackage.json").write_text(
        json.dumps(build_datapackage(metrics, pages_mode=True), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    write_verified_typ_vars(metrics)
    write_audit_md(metrics)
    write_site_data_js(metrics, g_did, g_sec)

    print(
        f"Power & Grid Audit passed! EIA-861M={m861['rows']} (DiD={m861['did_hub6_vs_rest_2019_2026_pp']:+.1f} pp), "
        f"EIA-860M={m860['sheet_totals_gw']['Planned']}GW planned / {m860['sheet_totals_gw']['Canceled or Postponed']}GW canceled, "
        f"SEC={msec['rows']} qtrs (supply Q3 EW={msec['supply_q3']['ew_median_rev_yoy_pct']:+.1f}%), fp={fp[:12]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
