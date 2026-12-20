# Open AI Power & Grid Wall (2010–2026)

[![Live Dashboard](https://img.shields.io/badge/Live_Dashboard-Interactive_EN%2F%E4%B8%AD%E6%96%87-1d4ed8?style=flat-square)](https://ryanh-notes.github.io/open-ai-power-grid-panel/)
[![Dataset](https://img.shields.io/badge/Audited_Data-v1.0.0_%C2%B7_EIA%2BSEC-0f766e?style=flat-square)](https://ryanh-notes.github.io/open-ai-power-grid-panel/eia_state_monthly_panel.csv)
[![License](https://img.shields.io/badge/License-MIT_%2B_CC_BY_4.0-475569?style=flat-square)](./LICENSE)
[![Follow on X](https://img.shields.io/badge/X-Follow_%40ryanh__notes-111827?style=flat-square&logo=x&logoColor=white)](https://x.com/ryanh_notes)

> **Physical Power & Grid Companion in the Open AI Economy Data Series (`v1.0.0`, EIA `2026-09` / SEC `2026Q3`)** — A zero-API-key, deterministic pipeline linking U.S. DOE/EIA state electricity sales & tariffs (`EIA-861M`, `10,251` rows), plant-level generator queues (`EIA-860M`, `288.5 GW` planned vs `186.4 GW` canceled/postponed), monthly generation mix (`EIA Table 1.1`), and `22` U.S. SEC EDGAR XBRL filers (`16` power/cooling/EPC/IPP leaders + `6` Hyperscaler/Neocloud CapEx anchors).

[![Open AI Power & Grid Wall Preview](./site/og_preview.png)](https://ryanh-notes.github.io/open-ai-power-grid-panel/)

- **Live Interactive Dashboard (EN / 中文):** https://ryanh-notes.github.io/open-ai-power-grid-panel/
- **4-Page Research Note (EN PDF):** https://ryanh-notes.github.io/open-ai-power-grid-panel/AI_Power_Grid_Wall_EN.pdf
- **4-Page Research Note (中文 PDF):** https://ryanh-notes.github.io/open-ai-power-grid-panel/AI_Power_Grid_Wall_ZH.pdf
- **EIA-861M 51-State Panel CSV (`10,251` rows):** https://ryanh-notes.github.io/open-ai-power-grid-panel/eia_state_monthly_panel.csv
- **EIA-860M BA×Tech Pipeline CSV (`12,277` groups):** https://ryanh-notes.github.io/open-ai-power-grid-panel/eia_generator_pipeline.csv
- **Audited SEC Power/Grid XBRL CSV (`700` quarters):** https://ryanh-notes.github.io/open-ai-power-grid-panel/sec_power_grid_panel.csv
- **Frictionless Schema Contract:** [`datapackage.json`](./datapackage.json)
- **Monthly Audited Updates on X:** [@ryanh_notes](https://x.com/ryanh_notes)

### Open AI Economy Data Series (4 Open, Audited Dashboards)

| Pillar | Live Dashboard | GitHub Repo | Core Scope |
| :--- | :--- | :--- | :--- |
| **1/4 Price Side** | [Memory Price Panel ↗](https://ryanh-notes.github.io/open-memory-panel/) | [`open-memory-panel`](https://github.com/ryanh-notes/open-memory-panel) | 70-yr DRAM/NAND/HBM prices (`714` rows) & AI accelerator BoM |
| **2/4 Hardware Revenue** | [Taiwan AI Supply-Chain Pulse ↗](https://ryanh-notes.github.io/open-taiwan-ai-pulse/) | [`open-taiwan-ai-pulse`](https://github.com/ryanh-notes/open-taiwan-ai-pulse) | 29 Taiwan AI leaders (`3,206` monthly rows, IFRS dedup, PIT vs. RW) |
| **3/4 Physical Power & Grid (This Repo)** | [US AI Power & Grid Wall ↗](https://ryanh-notes.github.io/open-ai-power-grid-panel/) | [`open-ai-power-grid-panel`](https://github.com/ryanh-notes/open-ai-power-grid-panel) | DOE/EIA state load DiD (`10,251` rows), `288.5 GW` queue & 22 SEC filers |
| **4/4 Capital Cycle & ROI** | [AI CapEx, Leases & ROI Wall ↗](https://ryanh-notes.github.io/open-ai-capex-roi-panel/) | [`open-ai-capex-roi-panel`](https://github.com/ryanh-notes/open-ai-capex-roi-panel) | 6 Compute Buyers (`-$22.2B` All-In FCF) vs. 7 Suppliers (`+$269.9B` FCF) |

---

## Key Empirical Findings (`v1.0.0`, Fingerprint `750affbea036`)

1. **Weather-Neutral Diff-in-Diff (`2019 → 2026 YTD-9M`, All 51 U.S. Jurisdictions):**
   - Subtracting same-state Residential MWh growth from Commercial MWh growth removes weather and demographic swings: **Primary 6 AI Hubs (`VA, TX, OH, GA, AZ, OR`)** posted a net weather-neutral excess of **`+30.6 pp`** (`+41.5%` Comm vs `+10.9%` Res) while the **Rest of U.S.** logged **`-2.3 pp`** — a pure **`+32.9 pp` Diff-in-Diff divergence**.
2. **Natural Experiment — PJM Rate-Shock Spillover vs. ERCOT Supply Elasticity (`EIA-860M` + `EIA-861M`):**
   - **ERCOT (`TX`)** holds **`87.1 GW`** of planned capacity (`21.9 GW` firm Natural Gas + Nuclear vs `15.1 GW` canceled, **`0.69x`** attrition) and absorbed **`142.7 TWh`** YTD commercial sales (`+8.4%` YoY) at flat **`8.65 c/kWh` (`+0.6%` YoY)**.
   - **PJM (`VA, OH, MD, DC`)** plans only **`7.2 GW`** firm baseload against **`15.5 GW`** already canceled/postponed (**`2.16x`** attrition). In 2026 YTD, `VA` commercial growth decelerated (`+3.7%` / `+1.1 pp` weather-neutral) while prices surged **`+15.3%`** (`11.24 c/kWh`); `OH` hit **`+14.9 pp`** excess load & **`+20.0%`** tariffs; and even flat-load PJM controls **`MD` (`-2.1 pp`) & `DC` (`-3.2 pp`)** absorbed **`+18.4% / +18.5%`** commercial price spikes.
3. **Cash-Upfront Grid Scarcity (`SEC EDGAR XBRL 2026Q3`):**
   - Backed by **`$718.6B`** TTM Big-6 cash CapEx (**`$832.9B`** incl. finance & operating lease ROU additions), 16 pure-play power/cooling/EPC/IPP leaders grew **`+28.4%` EW median YoY** (`+44.4%` OCF; **`+47.2%` backlogs**). Balance-sheet scarcity surged ahead of revenue: **`VRT` deposits `+264.0%` (`$4.12B`)**, **`FIX` deposits `+123.3%` (`$3.87B`)**, **`PWR` RPO `+99.1%` (`$41.75B`)**, **`VST` RPO `+116.1%` (`$7.85B`)**, and **`GEV` RPO `+45.4%` (`$196.72B`)**.

---

## Zero-Clone Query via DuckDB / Parquet

All Silver/Gold Parquet tables and Frictionless metadata (`datapackage.json`) are published statically on GitHub Pages so DuckDB can query them over HTTP range requests without cloning:

```sql
SELECT ym, state, cohort, comm_yoy_pct, weather_neutral_load_yoy_pp, comm_price_ckwh
FROM read_parquet('https://ryanh-notes.github.io/open-ai-power-grid-panel/data/eia_state_monthly_panel.parquet')
WHERE ym >= '2026-01'
ORDER BY ym DESC, weather_neutral_load_yoy_pp DESC
LIMIT 10;
```

Or in Python (`pip install duckdb`):

```python
import duckdb
df = duckdb.sql("SELECT * FROM read_parquet('https://ryanh-notes.github.io/open-ai-power-grid-panel/data/eia_generator_pipeline.parquet')").df()
```

### Benchmark & Interop: How This Complements `catalyst-cooperative/pudl` & `edgartools`

- **Complementing `catalyst-cooperative/pudl` (EIA-860M lag):** `pudl` is the canonical U.S. utility regulatory warehouse (FERC + annual EIA-860/923), but monthly `EIA-860M` releases frequently outpace annual `EIA-860` vintages (`pudl #1780`) and require heavyweight `pixi`/`dagster`/`dbt` builds. This pipeline parses live monthly `EIA-860M` workbooks directly (`october_generator2026.xlsx`, `12,277` BA×Tech groups) with ZIP magic-byte guards in `<1s`, linking physical grid bottlenecks straight to SEC equipment backlogs—while keeping static Parquet outputs trivially joinable with `pudl` Parquet releases in DuckDB.
- **Avoiding generic SEC XBRL wrapper pitfalls (`edgartools`):** Rather than wrapping generic GAAP auto-mappings, our zero-dependency CompanyFacts compiler isolates `pit_val` vs. `latest_val` restatements (avoiding look-ahead `as_of` drift such as `edgartools #1699`), enforces contiguous `90–98d` standalone quarter bounds and blocks `10-Q` `365d` TTM rows (avoiding `#1694` non-consecutive TTM corruption), and drops mistagged FY-in-Q4 `10-K` facts. All schema, nullability, uniqueness, and duration contracts are verified on every CI run (see [`AUDIT_REPORT.md`](./AUDIT_REPORT.md) Fidelity Scorecard).

---

## Reproducible Medallion Pipeline & Zero-Diff CI/CD

```bash
python3 scripts/fetch_eia.py
python3 scripts/fetch_sec_xbrl.py
python3 scripts/audit_and_build.py
pytest -v tests/test_pipeline.py
python3 scripts/generate_report_assets.py
typst compile reports/AI_Power_Grid_Wall_EN.typ site/AI_Power_Grid_Wall_EN.pdf
typst compile reports/AI_Power_Grid_Wall_ZH.typ site/AI_Power_Grid_Wall_ZH.pdf
```

- **Identification Discipline:** EIA Commercial tariffs also include non-AI offices and industrial re-shoring; weather-neutral DiD isolates structural load anomalies rather than pure AI metering. Regulated utilities (`D, AEP, SO, NEE` at `2026-03-31`) & `CEG` (`2026-06-30`) are intentionally excluded from `2026Q3` SEC indices.
- **License:** Dual **MIT** (code) + **CC BY 4.0** (curated datasets & reports). Upstream U.S. DOE/EIA & SEC EDGAR data remain U.S. federal public releases. *Not investment advice.*
