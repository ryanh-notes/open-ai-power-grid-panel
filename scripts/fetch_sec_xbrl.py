#!/usr/bin/env python3
"""
Bronze Fetcher 2: U.S. SEC EDGAR XBRL CompanyFacts (Deterministic & Resilient).

Zero external dependencies (Python 3 stdlib only, zero API key).
- Deterministic snapshots: omits volatile `fetched_utc` inside `*_facts.json`.
- Supports `--allow-cached` for resilient CI execution.
- Captures BOTH duration flows (Rev, OCF, CapEx, Lease ROU Additions) AND
  instant balance-sheet stocks (Contract Liabilities / Deposits, Remaining Performance
  Obligations) with full `filed` & `accn` provenance for bitemporal PIT auditing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
UNIVERSE_JSON = ROOT / "config" / "universe.json"
BRONZE_DIR = ROOT / "data" / "bronze"
SEC_RAW_DIR = BRONZE_DIR / "sec_xbrl"
MANIFEST_PATH = BRONZE_DIR / "manifest.json"

DEFAULT_SEC_UA = "OpenAIPowerGridPanel research@ryanh-notes.dev"
SEC_FACTS_TMPL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_manifest() -> dict[str, Any]:
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"schema_version": "1.0", "files": {}}


def save_manifest(manifest: dict[str, Any]) -> None:
    BRONZE_DIR.mkdir(parents=True, exist_ok=True)
    manifest["files"] = {k: manifest["files"][k] for k in sorted(manifest["files"])}
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def fetch_json(url: str, user_agent: str, retries: int = 4, timeout: int = 30) -> dict[str, Any]:
    last_err: Exception | None = None
    headers = {"User-Agent": user_agent, "Accept-Encoding": "identity"}
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(2.0 * attempt)
    raise RuntimeError(f"Failed fetching {url}: {last_err}")


def trim_company_facts(
    raw_facts: dict[str, Any],
    filer: dict[str, Any],
    min_end_date: str = "2017-01-01",
) -> dict[str, Any]:
    gaap = raw_facts.get("facts", {}).get("us-gaap", {})
    wanted_tags = sorted(
        set(
            filer["rev_tags"]
            + filer["ocf_tags"]
            + filer["capex_tags"]
            + filer["liab_tags"]
            + filer["rpo_tags"]
            + filer["fin_lease_tags"]
            + filer["op_lease_tags"]
        )
    )
    trimmed_concepts: dict[str, list[dict[str, Any]]] = {}
    total_facts = 0
    for tag in wanted_tags:
        unit_rows = gaap.get(tag, {}).get("units", {}).get("USD", [])
        keep: list[dict[str, Any]] = []
        for item in unit_rows:
            if item.get("form") not in ("10-Q", "10-K", "10-Q/A", "10-K/A"):
                continue
            end_d = item.get("end", "")
            if not end_d or end_d < min_end_date:
                continue
            keep.append(
                {
                    "start": item.get("start", ""),
                    "end": end_d,
                    "val": item.get("val"),
                    "accn": item.get("accn"),
                    "fy": item.get("fy"),
                    "fp": item.get("fp"),
                    "form": item.get("form"),
                    "filed": item.get("filed"),
                    "frame": item.get("frame"),
                }
            )
        keep.sort(key=lambda x: (x["end"], x["start"] or "", x["filed"] or "", x["accn"] or ""))
        if keep:
            trimmed_concepts[tag] = keep
            total_facts += len(keep)

    return {
        "ticker": filer["ticker"],
        "cik": filer["cik"],
        "entity_name": raw_facts.get("entityName", filer["name_en"]),
        "layer": filer["layer"],
        "role": filer["role"],
        "fye_month": filer["fye_month"],
        "min_year": filer["min_year"],
        "fact_count": total_facts,
        "concepts": trimmed_concepts,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Fetch SEC EDGAR XBRL CompanyFacts for Power/Grid & Demand Anchors.")
    ap.add_argument("--delay", type=float, default=0.25, help="Throttle seconds between SEC requests")
    ap.add_argument("--allow-cached", action="store_true", help="Retain cached SEC facts on transient network failure")
    args = ap.parse_args()

    ua = os.environ.get("SEC_USER_AGENT", DEFAULT_SEC_UA)
    universe = json.loads(UNIVERSE_JSON.read_text(encoding="utf-8"))
    filers = universe["sec_filers"]

    SEC_RAW_DIR.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    ok = 0

    for idx, f in enumerate(filers, start=1):
        ticker = f["ticker"]
        cik = f["cik"]
        out_path = SEC_RAW_DIR / f"{ticker}_facts.json"
        url = SEC_FACTS_TMPL.format(cik=cik)
        try:
            raw = fetch_json(url, ua)
            trimmed = trim_company_facts(raw, f)
            payload = (json.dumps(trimmed, indent=2, sort_keys=True) + "\n").encode("utf-8")
            tmp = out_path.with_suffix(".tmp")
            tmp.write_bytes(payload)
            tmp.replace(out_path)
            manifest["files"][f"sec_xbrl/{ticker}_facts.json"] = {
                "sha256": sha256_bytes(payload),
                "fact_count": trimmed["fact_count"],
                "cik": cik,
            }
            ok += 1
            print(f"[{idx:02d}/{len(filers)}] {ticker:5s} -> {trimmed['fact_count']} trimmed facts")
        except Exception as exc:
            if args.allow_cached and out_path.exists():
                print(f"[WARN] {ticker}: live fetch failed ({exc}); keeping cached JSON")
                ok += 1
            else:
                print(f"[ERR] {ticker} failed: {exc}", file=sys.stderr)
                return 1
        time.sleep(args.delay)

    save_manifest(manifest)
    print(f"SEC XBRL Bronze complete: {ok}/{len(filers)} filers ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
