# Automated Audit Report — Open AI Power & Grid Wall (v1.0.0)

- **Content SHA-256 Fingerprint**: `b1a59f1042ac`
- **EIA-861M Coverage**: `10,302` rows (`2010-01..2026-10`, `51` jurisdictions/mo, national recon max err `0.0%`, preliminary months: `['2026-01', '2026-02', '2026-03', '2026-04', '2026-05', '2026-06', '2026-07', '2026-08', '2026-09', '2026-10']`)
- **EIA-860M Vintage**: `november_generator2026.xlsx` (`12,324` BA×Tech rows | Operating `1426.2 GW`, Planned `295.0 GW`, Canceled/Postponed `186.5 GW`)
- **SEC EDGAR Bitemporal PIT**: `700` standalone quarters across `22` filers (`16` power/cooling/EPC/IPP + `6` CapEx anchors), 2024+ FY 4-quarter recon max err `0.00286%`, mistagged FY-in-Q4 guards triggered: `5`, historical divestiture seams logged: `5`, historical restatements isolated: `126`

## Key Audited Empirical Checks

1. **Weather-Neutral Diff-in-Diff (`2019→2026 YTD-10M`)**: Primary 6 AI Hub states (`VA/TX/OH/GA/AZ/OR`) net Commercial − Residential spread = `+31.4 pp` vs. Rest of U.S. `-1.8 pp` → **DiD Spread = `+33.2 pp`**.
2. **2026 PJM Grid Saturation & Rate Spillover**: `VA` load decelerated (`+4.3%` YoY, `+1.7 pp` weather-neutral) while price surged `+15.0%`; `OH` hit `+14.4 pp` load & `+18.2%` price; flat-load PJM controls `MD` (`-1.9 pp`) & `DC` (`-3.0 pp`) absorbed `+17.5% / +18.0%` price spillover.
3. **ERCOT Elastic Supply Contrast**: `TX` grew `+8.1%` (`159.2 TWh`) at `+1.3%` YoY price (`8.70 c/kWh`), backed by `21.9 GW` firm gas/nuclear pipeline (`0.69×` attrition) vs. PJM's `1.92×` firm cancellation overhang.
4. **Scope Honesty**: Regulated utilities (`D`, `AEP`, `SO`, `NEE`) and `DLR` lag at `2026-03-31` in SEC XBRL and `CEG` at `2026-06-30`; all 16 supply filers in our 4-layer index filed complete `2026Q3` statements.

## Fidelity Scorecard (Deterministic Schema & Accounting Contracts)

| Contract Gate | Status | Audited Value |
| :--- | :---: | :--- |
| EIA-861M 51-Jurisdiction Coverage & National Recon | `PASS` | `10,302` rows, max national recon err `0.0%` (`< 0.05%` gate) |
| EIA-860M ZIP Magic-Byte & Vintage Audit | `PASS` | `november_generator2026.xlsx` (`12,324` BA×Tech rows) |
| SEC Primary-Key & Non-Overlapping Quarter Guards | `PASS` | `700` quarters across `22` filers (`0` duplicates, `0` 365d TTM leaks) |
| SEC 2024+ 4-Quarter FY Reconciliation | `PASS` | max recon err `0.00286%` (`< 0.10%` gate) |
| SEC Mistagged FY-in-Q4 & Restatement Isolation | `PASS` | `5` FY-in-Q4 dropped, `126` restatements isolated |
| Deterministic Zero-Diff Fingerprint | `PASS` | `fp=b1a59f1042ac` (zero wall-clock timestamps) |
