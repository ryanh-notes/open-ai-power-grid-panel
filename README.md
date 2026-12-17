# Open AI Power & Grid Wall (2010–2026)

> **Physical Power & Grid Companion in the Open AI Economy Data Series (`v1.0.0`, EIA `2026-09` / SEC `2026Q3`)** — A zero-API-key, deterministic pipeline linking U.S. DOE/EIA state electricity sales & tariffs (`EIA-861M`, `10,251` rows), plant-level generator queues (`EIA-860M`, `288.5 GW` planned vs `186.4 GW` canceled/postponed), monthly generation mix (`EIA Table 1.1`), and `22` U.S. SEC EDGAR XBRL filers (`16` power/cooling/EPC/IPP leaders + `6` Hyperscaler/Neocloud CapEx anchors).

- **Live Interactive Dashboard (EN / 中文):** https://ryanh-notes.github.io/open-ai-power-grid-panel/
- **4-Page Research Note (EN PDF):** https://ryanh-notes.github.io/open-ai-power-grid-panel/AI_Power_Grid_Wall_EN.pdf
- **4-Page Research Note (中文 PDF):** https://ryanh-notes.github.io/open-ai-power-grid-panel/AI_Power_Grid_Wall_ZH.pdf
- **EIA-861M 51-State Panel CSV (`10,251` rows):** https://ryanh-notes.github.io/open-ai-power-grid-panel/eia_state_monthly_panel.csv
- **EIA-860M BA×Tech Pipeline CSV (`12,277` groups):** https://ryanh-notes.github.io/open-ai-power-grid-panel/eia_generator_pipeline.csv
- **Audited SEC Power/Grid XBRL CSV (`700` quarters):** https://ryanh-notes.github.io/open-ai-power-grid-panel/sec_power_grid_panel.csv
- **Frictionless Schema Contract:** [`datapackage.json`](./datapackage.json)
- **Series Companions:** [Open Memory Price Panel](https://ryanh-notes.github.io/open-memory-panel/) · [Open Taiwan AI Supply-Chain Pulse](https://ryanh-notes.github.io/open-taiwan-ai-pulse/) · [Open AI CapEx & ROI Wall](https://ryanh-notes.github.io/open-ai-capex-roi-panel/)
- **Follow Updates on X:** [@ryanh_notes](https://x.com/ryanh_notes)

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
