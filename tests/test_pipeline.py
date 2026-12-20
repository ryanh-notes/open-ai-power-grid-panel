#!/usr/bin/env python3
"""
Hardened unit and integration tests for Open AI Power & Grid Wall (`v1.0.0`).
Run: `pytest -v tests/test_pipeline.py`
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import audit_and_build as ab  # noqa: E402
import fetch_eia as fe  # noqa: E402


def test_zip_magic_byte_guard_rejects_html_stub() -> None:
    assert fe.is_valid_xlsx_bytes(b"<!doctype html><html>error</html>") is False
    assert fe.is_valid_xlsx_bytes(b"PK\x03\x04" + b"0" * 6000) is True


def test_tech_bucket_and_firm_baseload_classification() -> None:
    assert ab.classify_tech_bucket("Natural Gas Fired Combined Cycle") == ("Natural Gas", True)
    assert ab.classify_tech_bucket("Nuclear") == ("Nuclear", True)
    assert ab.classify_tech_bucket("Solar Photovoltaic") == ("Solar", False)
    assert ab.classify_tech_bucket("Batteries") == ("Battery & Storage", False)


def test_14_week_quarter_normalization_and_inclusive_days() -> None:
    assert ab.period_days_inclusive("2026-01-01", "2026-03-31") == 90
    val, flag = ab.normalize_91d(980.0, 98)
    assert flag is True
    assert abs(val - 910.0) < 1e-6
    val2, flag2 = ab.normalize_91d(900.0, 90)
    assert flag2 is False
    assert val2 == 900.0


def test_sec_amazon_ttm_and_mistagged_fy_q4_guards() -> None:
    synthetic_facts = {
        "ticker": "TEST",
        "fye_month": 12,
        "concepts": {
            "Revenues": [
                # Valid Q1..Q3
                {"start": "2025-01-01", "end": "2025-03-31", "val": 10e9, "form": "10-Q", "fp": "Q1", "filed": "2025-05-01"},
                {"start": "2025-01-01", "end": "2025-06-30", "val": 21e9, "form": "10-Q", "fp": "Q2", "filed": "2025-08-01"},
                {"start": "2025-01-01", "end": "2025-09-30", "val": 33e9, "form": "10-Q", "fp": "Q3", "filed": "2025-11-01"},
                # Bogus 10-Q 365-day TTM row (Amazon Cash Flow trap!)
                {"start": "2024-10-01", "end": "2025-09-30", "val": 99e9, "form": "10-Q", "fp": "Q3", "filed": "2025-11-01"},
                # Valid FY 10-K
                {"start": "2025-01-01", "end": "2025-12-31", "val": 47e9, "form": "10-K", "fp": "FY", "filed": "2026-02-20"},
                # Mis-tagged full-year value inside Q4 10-K window (ORCL FY22 trap!)
                {"start": "2025-10-01", "end": "2025-12-31", "val": 47e9, "form": "10-K", "fp": "FY", "filed": "2026-02-20"},
            ]
        },
    }
    rows, meta = ab.extract_bitemporal_duration_series(synthetic_facts, ["Revenues"], fye_month=12, min_year=2025)
    by_cq = {r["calendar_qtr"]: r for r in rows}
    assert meta["mistagged_fy_q4_dropped"] == 1
    assert abs(by_cq["2025Q4"]["val"] / 1e9 - 14.0) < 1e-6  # 47 - 33 = 14, not 47!
    assert by_cq["2025Q4"]["method"] == "diff_fy_minus_9m"


def test_bitemporal_pit_isolates_restatements() -> None:
    facts = {
        "concepts": {
            "Revenues": [
                {"start": "2025-01-01", "end": "2025-03-31", "val": 1000e6, "form": "10-Q", "fp": "Q1", "filed": "2025-05-05"},
                {"start": "2025-01-01", "end": "2025-03-31", "val": 920e6, "form": "10-Q", "fp": "Q1", "filed": "2026-05-04"},
            ]
        }
    }
    rows, meta = ab.extract_bitemporal_duration_series(facts, ["Revenues"], fye_month=12, min_year=2025)
    assert len(rows) == 1
    assert meta["restatement_count"] == 1
    assert rows[0]["pit_val_91d"] == 1000e6
    assert rows[0]["val_91d"] == 920e6
    assert rows[0]["filed_at"] == "2025-05-05"


def test_compiled_metrics_and_did_consistency() -> None:
    metrics = json.loads((ROOT / "data" / "gold" / "metrics_verified.json").read_text(encoding="utf-8"))
    e861 = metrics["eia861m"]
    e860 = metrics["eia860m"]
    sec = metrics["sec"]

    assert e861["rows"] >= 10000
    assert e861["max_us_recon_err_pct"] < 0.05
    expected_did = round(
        e861["ytd_cohorts"]["DC_HUB6"]["weather_neutral_19_26_pp"]
        - e861["ytd_cohorts"]["REST_US"]["weather_neutral_19_26_pp"],
        1,
    )
    assert e861["did_hub6_vs_rest_2019_2026_pp"] == expected_did
    assert e861["did_hub6_vs_rest_2019_2026_pp"] > 20.0

    pjm = next(b for b in e860["ba_summary"] if b["code"] == "PJM")
    erco = next(b for b in e860["ba_summary"] if b["code"] == "ERCO")
    assert pjm["firm_attrition_ratio"] > erco["firm_attrition_ratio"]

    assert sec["supply_filers"] == 16
    assert sec["demand_filers"] == 6
    assert sec["audit"]["recent_max_fy_recon_err_pct"] < 0.1


def test_frictionless_datapackage_and_site_parity() -> None:
    dp = json.loads((ROOT / "datapackage.json").read_text(encoding="utf-8"))
    assert dp["license"] == "CC-BY-4.0"
    assert len(dp["resources"]) == 3
    for res in dp["resources"]:
        assert (ROOT / res["path"]).exists(), f"Missing Frictionless resource {res['path']}"

    html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    assert "sha384-vsrfeLOOY6KuIYKDlmVH5UiBmgIdB1oEf7p01YgWHuqmOHfZr374+odEv96n9tNC" in html
    assert 'crossorigin="anonymous"' in html
    assert "https://ryanh-notes.github.io/open-memory-panel/" in html
    assert "AI_POWER_GRID_DATA" in (ROOT / "site" / "data.js").read_text(encoding="utf-8")


def test_pages_lakehouse_artifacts() -> None:
    import importlib.util

    site_data = ROOT / "site" / "data"
    assert (site_data / "datapackage.json").exists()
    assert (site_data / "metrics_verified.json").exists()
    dp_pages = json.loads((site_data / "datapackage.json").read_text(encoding="utf-8"))
    pq_names = {r["path"] for r in dp_pages["resources"] if r.get("format") == "parquet"}
    expected = {
        "eia_state_monthly_panel.parquet",
        "eia_generator_pipeline.parquet",
        "eia_fuel_generation.parquet",
        "sec_power_grid_panel.parquet",
        "grid_hub_diff_in_diff.parquet",
        "power_stack_indices.parquet",
    }
    assert pq_names == expected
    if importlib.util.find_spec("pyarrow") is not None:
        import pyarrow.parquet as pq  # type: ignore

        for name in expected:
            p = site_data / name
            assert p.exists() and p.stat().st_size > 0
            assert pq.read_table(p).num_rows > 0


def test_eia860m_fallback_candidates_rolling_2027_safe() -> None:
    """Rolling fallback probes newest-first across the 2026->2027 year rollover."""
    import datetime as dt

    cands = fe.generate_rolling_eia860m_candidates(today=dt.date(2027, 2, 10), months_back=6)
    assert cands == [
        "https://www.eia.gov/electricity/data/eia860m/xls/february_generator2027.xlsx",
        "https://www.eia.gov/electricity/data/eia860m/xls/january_generator2027.xlsx",
        "https://www.eia.gov/electricity/data/eia860m/xls/december_generator2026.xlsx",
        "https://www.eia.gov/electricity/data/eia860m/xls/november_generator2026.xlsx",
        "https://www.eia.gov/electricity/data/eia860m/xls/october_generator2026.xlsx",
        "https://www.eia.gov/electricity/data/eia860m/xls/september_generator2026.xlsx",
    ]


def test_p2_parquet_schema_nullability_and_sec_duration_contracts() -> None:
    """P2 Pandera-style column types, non-nulls, PKs, SEC 90-98d non-overlap & Fidelity Scorecard."""
    import csv
    import importlib.util

    metrics = json.loads((ROOT / "data" / "gold" / "metrics_verified.json").read_text(encoding="utf-8"))
    pjm = next(b for b in metrics["eia860m"]["ba_summary"] if b["code"] == "PJM")
    audit_md = (ROOT / "AUDIT_REPORT.md").read_text(encoding="utf-8")
    assert "## Fidelity Scorecard" in audit_md
    assert "`PASS`" in audit_md
    assert f"`{pjm['firm_attrition_ratio']:.2f}×`" in audit_md

    sec_rows = list(csv.DictReader((ROOT / "data" / "silver" / "sec_power_grid_panel.csv").open(encoding="utf-8")))
    assert len(sec_rows) >= 650
    by_tk: dict[str, list[tuple[str, str, str]]] = {}
    seen_sec: set[tuple[str, str]] = set()
    for r in sec_rows:
        key = (r["ticker"], r["calendar_qtr"])
        assert key not in seen_sec
        seen_sec.add(key)
        days = int(r["period_days"])
        assert 80 <= days <= 105, f"Non-quarterly duration leak ({days}d) in {r}"
        assert r["period_start"] < r["period_end"] < r["rev_filed_at"]
        by_tk.setdefault(r["ticker"], []).append((r["period_start"], r["period_end"], r["calendar_qtr"]))
    for tk, segs in by_tk.items():
        segs.sort()
        for (s1, e1, q1), (s2, e2, q2) in zip(segs, segs[1:]):
            assert s2 > e1, f"Overlapping SEC quarters for {tk}: {q1} ({s1}..{e1}) vs {q2} ({s2}..{e2})"

    if importlib.util.find_spec("pyarrow") is None:
        return
    import pyarrow as pa  # type: ignore
    import pyarrow.parquet as pq  # type: ignore

    site_data = ROOT / "site" / "data"
    e861_tbl = pq.read_table(site_data / "eia_state_monthly_panel.parquet")
    for col in ("ym", "year", "month", "state", "cohort", "comm_mwh", "res_mwh", "comm_price_ckwh"):
        assert e861_tbl[col].null_count == 0
    assert pa.types.is_integer(e861_tbl.schema.field("year").type)
    assert pa.types.is_floating(e861_tbl.schema.field("comm_mwh").type)
    e861_pks = list(zip(e861_tbl["ym"].to_pylist(), e861_tbl["state"].to_pylist()))
    assert len(e861_pks) == len(set(e861_pks))

    sec_tbl = pq.read_table(site_data / "sec_power_grid_panel.parquet")
    assert pa.types.is_date(sec_tbl.schema.field("period_start").type)
    assert pa.types.is_date(sec_tbl.schema.field("period_end").type)
    assert pa.types.is_integer(sec_tbl.schema.field("period_days").type)
    for col in ("ticker", "calendar_qtr", "period_start", "period_end", "period_days", "rev_filed_at", "rev_usd_m"):
        assert sec_tbl[col].null_count == 0

    did_tbl = pq.read_table(site_data / "grid_hub_diff_in_diff.parquet")
    did_pks = list(zip(did_tbl["ym"].to_pylist(), did_tbl["cohort_id"].to_pylist()))
    assert len(did_pks) == len(set(did_pks))

    idx_tbl = pq.read_table(site_data / "power_stack_indices.parquet")
    idx_pks = list(zip(idx_tbl["calendar_qtr"].to_pylist(), idx_tbl["group_id"].to_pylist()))
    assert len(idx_pks) == len(set(idx_pks))
