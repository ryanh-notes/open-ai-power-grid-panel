#!/usr/bin/env python3
"""
Bronze Fetcher 1: U.S. DOE/EIA Official Electricity Workbooks -> Deterministic CSVs.

Sources (zero API key, U.S. Federal public statistical releases):
1. EIA-861M Monthly Electric Power Sales & Revenue (`sales_revenue.xlsx`, 2010-present, 51 jurisdictions)
2. EIA-860M Preliminary Monthly Electric Generator Inventory (latest valid ZIP `.xlsx`, BA x Tech x Status GW)
3. EIA Electric Power Monthly Table 1.1 & Table 1.1.A (`table_1_01.xlsx` + `table_1_01_a.xlsx`, fuel mix)

Design guarantees:
- Validates ZIP magic bytes (`PK\\x03\\x04`) so broken stub/redirect HTML files fail-closed
  (e.g., auto-falls back from stub EIA-860M links to the latest valid full workbook).
- Unpacks binary Excel into normalized, sorted, 100% text-diffable Bronze CSVs (raw `.xlsx` is .gitignored).
- Zero wall-clock timestamps in tracked CSVs or `data/bronze/manifest.json`.
- Supports `--allow-cached` for resilient CI execution.
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import hashlib
import io
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
BRONZE_DIR = ROOT / "data" / "bronze"
EIA_DIR = BRONZE_DIR / "eia"
MANIFEST_PATH = BRONZE_DIR / "manifest.json"

EIA861M_URL = "https://www.eia.gov/electricity/data/eia861m/xls/sales_revenue.xlsx"
EIA860M_INDEX_URL = "https://www.eia.gov/electricity/data/eia860m/"
EIA_T101_URL = "https://www.eia.gov/electricity/monthly/xls/table_1_01.xlsx"
EIA_T101A_URL = "https://www.eia.gov/electricity/monthly/xls/table_1_01_a.xlsx"

MONTH_MAP = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "sept": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

US_51 = {
    "AK", "AL", "AR", "AZ", "CA", "CO", "CT", "DC", "DE", "FL", "GA", "HI",
    "IA", "ID", "IL", "IN", "KS", "KY", "LA", "MA", "MD", "ME", "MI", "MN",
    "MO", "MS", "MT", "NC", "ND", "NE", "NH", "NJ", "NM", "NV", "NY", "OH",
    "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VA", "VT", "WA",
    "WI", "WV", "WY",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_valid_xlsx_bytes(raw: bytes) -> bool:
    return len(raw) > 5000 and raw[:4] == b"PK\x03\x04"


def fetch_bytes(url: str, retries: int = 4, timeout: int = 45) -> bytes:
    last_err: Exception | None = None
    headers = {"User-Agent": "OpenAIPowerGridPanel/1.0 (https://ryanh-notes.github.io/open-ai-power-grid-panel/)"}
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(2.0 * attempt)
    raise RuntimeError(f"Failed fetching {url}: {last_err}")


def to_num(val: Any) -> float | None:
    if val is None:
        return None
    s = str(val).strip().replace(",", "")
    if not s or s in (".", "..", "NM", "W", "--", "NA"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_eia861m_bytes(raw: bytes) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not is_valid_xlsx_bytes(raw):
        raise ValueError("EIA-861M download failed ZIP magic-byte guard")
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    if "Monthly-States" not in wb.sheetnames:
        raise ValueError(f"Missing Monthly-States sheet in EIA-861M: {wb.sheetnames}")
    ws = wb["Monthly-States"]

    rows: list[dict[str, Any]] = []
    months_states: dict[str, set[str]] = collections.defaultdict(set)
    us_totals_seen = 0
    for idx, r in enumerate(ws.iter_rows(values_only=True)):
        if idx < 3 or not r or r[0] is None or not str(r[0]).strip().isdigit():
            continue
        yr = int(str(r[0]).strip())
        mo = int(str(r[1]).strip())
        st = str(r[2]).strip().upper()
        status = str(r[3] or "").strip()
        if st == "US":
            us_totals_seen += 1
        elif st not in US_51:
            continue
        else:
            months_states[f"{yr:04d}-{mo:02d}"].add(st)

        # Columns: 4-7 Res(Rev,MWh,Cust,Price), 8-11 Comm, 12-15 Ind, 16-19 Trans, 20-23 Total
        def fval(col_idx: int) -> str:
            v = to_num(r[col_idx] if col_idx < len(r) else None)
            return "" if v is None else f"{v:.4f}".rstrip("0").rstrip(".")

        def ival(col_idx: int) -> str:
            v = to_num(r[col_idx] if col_idx < len(r) else None)
            return "" if v is None else str(int(round(v)))

        rows.append(
            {
                "year": yr,
                "month": mo,
                "ym": f"{yr:04d}-{mo:02d}",
                "state": st,
                "data_status": status,
                "res_rev_k": fval(4),
                "res_mwh": fval(5),
                "res_cust": ival(6),
                "res_price_ckwh": fval(7),
                "comm_rev_k": fval(8),
                "comm_mwh": fval(9),
                "comm_cust": ival(10),
                "comm_price_ckwh": fval(11),
                "ind_rev_k": fval(12),
                "ind_mwh": fval(13),
                "ind_cust": ival(14),
                "ind_price_ckwh": fval(15),
                "total_rev_k": fval(20),
                "total_mwh": fval(21),
                "total_cust": ival(22),
                "total_price_ckwh": fval(23),
            }
        )
    wb.close()

    incomplete = {ym: 51 - len(st_set) for ym, st_set in months_states.items() if len(st_set) != 51}
    if incomplete:
        raise ValueError(f"Incomplete 51-state coverage in EIA-861M: {list(incomplete.items())[:5]}")
    if len(rows) < 9000:
        raise ValueError(f"Unexpectedly low EIA-861M row count: {len(rows)}")

    rows.sort(key=lambda x: (x["ym"], "" if x["state"] == "US" else x["state"]))
    yms = sorted(months_states.keys())
    vintage = {
        "rows": len(rows),
        "months": len(yms),
        "ym_min": yms[0],
        "ym_max": yms[-1],
        "us_total_rows": us_totals_seen,
        "latest_status": sorted({r["data_status"] for r in rows if r["ym"] == yms[-1]}),
    }
    return rows, vintage


MONTH_NAMES_BY_NUM = {
    1: "january",
    2: "february",
    3: "march",
    4: "april",
    5: "may",
    6: "june",
    7: "july",
    8: "august",
    9: "september",
    10: "october",
    11: "november",
    12: "december",
}


def generate_rolling_eia860m_candidates(
    today: dt.date | None = None,
    months_back: int = 6,
) -> list[str]:
    """Synthesize newest-first EIA-860M workbook URLs across year boundaries (2026->2027 safe)."""
    d = today or dt.date.today()
    y, m = d.year, d.month
    urls: list[str] = []
    for _ in range(months_back):
        urls.append(f"https://www.eia.gov/electricity/data/eia860m/xls/{MONTH_NAMES_BY_NUM[m]}_generator{y}.xlsx")
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    return urls


def discover_eia860m_candidates(today: dt.date | None = None) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    try:
        html = fetch_bytes(EIA860M_INDEX_URL).decode("utf-8", errors="replace")
        matches = re.findall(r'href="([^"]*generator\d{4}\.xlsx)"', html, re.I)
        for m in matches:
            url = m if m.startswith("http") else f"https://www.eia.gov{m if m.startswith('/') else '/' + m}"
            if url not in seen:
                seen.add(url)
                out.append(url)
    except Exception as exc:
        print(f"[EIA-860M WARN] Index page unavailable ({exc}); falling back to rolling monthly probe.")
    for url in generate_rolling_eia860m_candidates(today=today, months_back=6):
        if url not in seen:
            seen.add(url)
            out.append(url)
    return out


def parse_eia860m_bytes(raw: bytes, source_url: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not is_valid_xlsx_bytes(raw):
        raise ValueError(f"EIA-860M candidate {source_url} failed ZIP magic-byte guard")
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    target_sheets = ["Operating", "Planned", "Retired", "Canceled or Postponed"]
    missing = [s for s in target_sheets if s not in wb.sheetnames]
    if missing:
        raise ValueError(f"EIA-860M missing required sheets {missing}")

    grouped: dict[tuple[str, str, str, str, str, str, str], list[float]] = collections.defaultdict(
        lambda: [0.0, 0.0]
    )
    sheet_totals: dict[str, dict[str, float | int]] = {}

    for sheet_name in target_sheets:
        ws = wb[sheet_name]
        idx_map: dict[str, int] = {}
        units_n = 0
        total_mw = 0.0
        for row_idx, r in enumerate(ws.iter_rows(values_only=True)):
            if row_idx < 2 or not r:
                continue
            if row_idx == 2:
                hdr = [str(x).strip() if x is not None else "" for x in r]
                for col_i, h in enumerate(hdr):
                    hl = h.lower()
                    if hl == "plant state":
                        idx_map["state"] = col_i
                    elif "balancing authority code" in hl:
                        idx_map["ba"] = col_i
                    elif "nameplate capacity" in hl:
                        idx_map["mw"] = col_i
                    elif hl == "technology":
                        idx_map["tech"] = col_i
                    elif hl == "energy source code":
                        idx_map["fuel"] = col_i
                    elif hl == "planned operation year" or hl == "retirement year":
                        idx_map.setdefault("yr", col_i)
                    elif hl == "operating year" and "yr" not in idx_map:
                        idx_map["op_yr"] = col_i
                    elif hl == "status":
                        idx_map["status"] = col_i
                continue
            if r[0] is None or not str(r[0]).strip().isdigit():
                continue
            st = str(r[idx_map["state"]] or "").strip().upper()
            ba = str(r[idx_map.get("ba", -1)] or "Unknown").strip() if "ba" in idx_map else "Unknown"
            if not ba:
                ba = "Unknown"
            tech = str(r[idx_map["tech"]] or "Other").strip()
            fuel = str(r[idx_map.get("fuel", -1)] or "").strip() if "fuel" in idx_map else ""
            yr_col = idx_map.get("yr") if sheet_name != "Operating" else idx_map.get("op_yr")
            yr_val = str(r[yr_col] or "").strip() if yr_col is not None and yr_col < len(r) else ""
            if yr_val.endswith(".0"):
                yr_val = yr_val[:-2]
            ustatus = str(r[idx_map.get("status", -1)] or "").strip() if "status" in idx_map else ""
            mw = to_num(r[idx_map["mw"]]) or 0.0
            if mw < 0:
                continue
            key = (sheet_name, st, ba, tech, fuel, yr_val, ustatus)
            grouped[key][0] += mw
            grouped[key][1] += 1
            units_n += 1
            total_mw += mw
        sheet_totals[sheet_name] = {"units": units_n, "gw": round(total_mw / 1000.0, 3)}
    wb.close()

    rows = []
    for (sheet_name, st, ba, tech, fuel, yr_val, ustatus), (mw, cnt) in sorted(grouped.items()):
        rows.append(
            {
                "sheet_status": sheet_name,
                "plant_state": st,
                "balancing_authority": ba,
                "technology": tech,
                "energy_source": fuel,
                "target_or_op_year": yr_val,
                "unit_status_code": ustatus,
                "unit_count": int(cnt),
                "nameplate_mw": round(mw, 3),
            }
        )
    vintage = {
        "source_file": source_url.split("/")[-1],
        "source_url": source_url,
        "grouped_rows": len(rows),
        "sheet_totals": sheet_totals,
    }
    return rows, vintage


def parse_eia_generation_bytes(raw_t101: bytes, raw_t101a: bytes) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not is_valid_xlsx_bytes(raw_t101) or not is_valid_xlsx_bytes(raw_t101a):
        raise ValueError("EIA Table 1.1 / 1.1.A failed ZIP magic-byte guard")

    wb1 = openpyxl.load_workbook(io.BytesIO(raw_t101), read_only=True, data_only=True)
    ws1 = wb1[wb1.sheetnames[0]]
    rows1 = list(ws1.iter_rows(values_only=True))
    wb1.close()

    wb2 = openpyxl.load_workbook(io.BytesIO(raw_t101a), read_only=True, data_only=True)
    ws2 = wb2[wb2.sheetnames[0]]
    rows2 = list(ws2.iter_rows(values_only=True))
    wb2.close()

    def extract_series(raw_rows: list[tuple[Any, ...]]) -> tuple[dict[tuple[str, str], tuple[Any, ...]], str]:
        title = str(raw_rows[0][0] or "")
        section = "pre"
        cur_year: int | None = None
        out: dict[tuple[str, str], tuple[Any, ...]] = {}
        for r in raw_rows:
            p = str(r[0] or "").strip()
            if not p:
                continue
            if p == "Annual Totals":
                section = "annual"
                continue
            if p.startswith("Year to Date") or p.startswith("Rolling 12 Months"):
                section = "ytd"
                continue
            if p.startswith("Year "):
                try:
                    cur_year = int(p.split()[1])
                    section = "monthly"
                except ValueError:
                    pass
                continue
            if section == "annual" and p.isdigit() and 2016 <= int(p) <= 2035:
                out[("annual", f"{int(p):04d}")] = r
                continue
            if section == "monthly" and cur_year is not None and p.lower() in MONTH_MAP:
                mo = MONTH_MAP[p.lower()]
                out[("monthly", f"{cur_year:04d}-{mo:02d}")] = r
        return out, title

    s1, title1 = extract_series(rows1)
    s2, title2 = extract_series(rows2)

    out_rows: list[dict[str, Any]] = []
    for k in sorted(s1.keys()):
        granularity, period = k
        r1 = s1[k]
        r2 = s2.get(k)
        # Table 1.1 cols: 1:Coal, 2:PetLiq, 3:PetCoke, 4:NatGas, 5:OtherGas, 6:Nuclear, 7:Hydro, 8:SolarUtil, 9:RenewExHydroSolar, 10:Pumped, 11:Other, 12:TotalUtil, 14:EstTotalSolarPV, 15:EstTotalSolar
        # Table 1.1.A cols: 1:Wind
        coal = to_num(r1[1]) or 0.0
        nat_gas = (to_num(r1[4]) or 0.0) + (to_num(r1[5]) or 0.0)
        nuclear = to_num(r1[6]) or 0.0
        hydro = to_num(r1[7]) or 0.0
        solar_util = to_num(r1[8]) or 0.0
        renew_other = to_num(r1[9]) or 0.0
        wind = (to_num(r2[1]) or 0.0) if r2 else 0.0
        total_util = to_num(r1[12]) or 0.0
        small_solar = to_num(r1[13]) or 0.0
        est_total_solar = to_num(r1[15]) or solar_util
        if total_util <= 0:
            continue
        out_rows.append(
            {
                "granularity": granularity,
                "period": period,
                "coal_twh": round(coal / 1000.0, 3),
                "natural_gas_twh": round(nat_gas / 1000.0, 3),
                "nuclear_twh": round(nuclear / 1000.0, 3),
                "hydro_twh": round(hydro / 1000.0, 3),
                "wind_twh": round(wind / 1000.0, 3),
                "solar_utility_twh": round(solar_util / 1000.0, 3),
                "solar_small_scale_twh": round(small_solar / 1000.0, 3),
                "solar_total_twh": round(est_total_solar / 1000.0, 3),
                "other_renew_twh": round(max(0.0, renew_other - wind) / 1000.0, 3),
                "total_utility_twh": round(total_util / 1000.0, 3),
            }
        )

    monthly_periods = [r["period"] for r in out_rows if r["granularity"] == "monthly"]
    vintage = {
        "t101_title": title1,
        "t101a_title": title2,
        "rows": len(out_rows),
        "monthly_min": min(monthly_periods) if monthly_periods else "",
        "monthly_max": max(monthly_periods) if monthly_periods else "",
    }
    return out_rows, vintage


def write_csv_atomic(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    data = buf.getvalue().encode("utf-8")
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)
    return sha256_bytes(data)


def load_manifest() -> dict[str, Any]:
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"schema_version": "1.0", "files": {}}


def save_manifest(manifest: dict[str, Any]) -> None:
    BRONZE_DIR.mkdir(parents=True, exist_ok=True)
    ordered = {k: manifest["files"][k] for k in sorted(manifest["files"])}
    manifest["files"] = ordered
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="Fetch U.S. DOE/EIA monthly power & generator inventory workbooks.")
    ap.add_argument("--allow-cached", action="store_true", help="Keep cached CSVs on transient network error")
    args = ap.parse_args()

    EIA_DIR.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    vintages: dict[str, Any] = {}

    p861 = EIA_DIR / "eia861m_monthly_states.csv"
    p860 = EIA_DIR / "eia860m_ba_tech_summary.csv"
    pgen = EIA_DIR / "eia_monthly_generation.csv"
    pvint = EIA_DIR / "eia_vintages.json"

    try:
        # 1. EIA-861M
        raw861 = fetch_bytes(EIA861M_URL)
        rows861, v861 = parse_eia861m_bytes(raw861)
        h861 = write_csv_atomic(p861, list(rows861[0].keys()), rows861)
        manifest["files"]["eia/eia861m_monthly_states.csv"] = {
            "sha256": h861,
            "rows": len(rows861),
            "source_url": EIA861M_URL,
            "ym_range": f"{v861['ym_min']}..{v861['ym_max']}",
        }
        vintages["eia861m"] = v861
        print(f"[EIA-861M OK] {len(rows861)} rows ({v861['ym_min']}..{v861['ym_max']})")

        # 2. EIA-860M (iterate candidates newest-first until ZIP magic bytes pass)
        cands = discover_eia860m_candidates()
        rows860, v860 = None, None
        for url in cands[:8]:
            try:
                raw860 = fetch_bytes(url)
                if not is_valid_xlsx_bytes(raw860):
                    print(f"[EIA-860M SKIP] Non-ZIP stub at {url} ({len(raw860)} bytes)")
                    continue
                rows860, v860 = parse_eia860m_bytes(raw860, url)
                break
            except Exception as exc:
                print(f"[EIA-860M WARN] Candidate {url} failed: {exc}")
        if rows860 is None or v860 is None:
            raise RuntimeError("No valid EIA-860M ZIP workbook found")
        h860 = write_csv_atomic(p860, list(rows860[0].keys()), rows860)
        manifest["files"]["eia/eia860m_ba_tech_summary.csv"] = {
            "sha256": h860,
            "rows": len(rows860),
            "source_url": v860["source_url"],
            "source_file": v860["source_file"],
        }
        vintages["eia860m"] = v860
        print(f"[EIA-860M OK] {v860['source_file']}: {len(rows860)} grouped rows | {v860['sheet_totals']}")

        # 3. EIA Table 1.1 & 1.1.A
        raw101 = fetch_bytes(EIA_T101_URL)
        raw101a = fetch_bytes(EIA_T101A_URL)
        rows_gen, v_gen = parse_eia_generation_bytes(raw101, raw101a)
        hgen = write_csv_atomic(pgen, list(rows_gen[0].keys()), rows_gen)
        manifest["files"]["eia/eia_monthly_generation.csv"] = {
            "sha256": hgen,
            "rows": len(rows_gen),
            "source_url": EIA_T101_URL,
            "monthly_range": f"{v_gen['monthly_min']}..{v_gen['monthly_max']}",
        }
        vintages["eia_generation"] = v_gen
        print(f"[EIA-1.1 OK] {len(rows_gen)} rows (monthly {v_gen['monthly_min']}..{v_gen['monthly_max']})")

        vint_bytes = (json.dumps(vintages, indent=2, sort_keys=True) + "\n").encode("utf-8")
        pvint.write_bytes(vint_bytes)
        manifest["files"]["eia/eia_vintages.json"] = {"sha256": sha256_bytes(vint_bytes)}
        save_manifest(manifest)
        return 0
    except Exception as exc:
        if args.allow_cached and all(p.exists() for p in (p861, p860, pgen, pvint)):
            print(f"[WARN] Live EIA fetch failed ({exc}); retaining verified cached Bronze CSVs.")
            return 0
        print(f"[ERR] EIA fetch failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
