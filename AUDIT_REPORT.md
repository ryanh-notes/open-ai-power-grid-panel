# Automated Audit Report — Open AI Power & Grid Wall (v1.0.0)

- **Content SHA-256 Fingerprint**: `750affbea036`
- **EIA-861M Coverage**: `10,251` rows (`2010-01..2026-09`, `51` jurisdictions/mo, national recon max err `0.0%`, preliminary months: `['2026-01', '2026-02', '2026-03', '2026-04', '2026-05', '2026-06', '2026-07', '2026-08', '2026-09']`)
- **EIA-860M Vintage**: `october_generator2026.xlsx` (`12,277` BA×Tech rows | Operating `1421.6 GW`, Planned `288.5 GW`, Canceled/Postponed `186.4 GW`)
- **SEC EDGAR Bitemporal PIT**: `700` standalone quarters across `22` filers (`16` power/cooling/EPC/IPP + `6` CapEx anchors), 2024+ FY 4-quarter recon max err `0.00286%`, mistagged FY-in-Q4 guards triggered: `5`, historical divestiture seams logged: `5`, historical restatements isolated: `126`

## Key Audited Empirical Checks

1. **Weather-Neutral Diff-in-Diff (`2019→2026 YTD-9M`)**: Primary 6 AI Hub states (`VA/TX/OH/GA/AZ/OR`) net Commercial − Residential spread = `+30.6 pp` vs. Rest of U.S. `-2.3 pp` → **DiD Spread = `+32.9 pp`**.
2. **2026 PJM Grid Saturation & Rate Spillover**: `VA` load decelerated (`+3.7%` YoY, `+1.1 pp` weather-neutral) while price surged `+15.3%`; `OH` hit `+14.9 pp` load & `+20.0%` price; flat-load PJM controls `MD` (`-2.1 pp`) & `DC` (`-3.2 pp`) absorbed `+18.4% / +18.5%` price spillover.
3. **ERCOT Elastic Supply Contrast**: `TX` grew `+8.4%` (`142.7 TWh`) at `+0.6%` YoY price (`8.65 c/kWh`), backed by `21.9 GW` firm gas/nuclear pipeline (`0.69×` attrition) vs. PJM's `2.16×` firm cancellation overhang.
4. **Scope Honesty**: Regulated utilities (`D`, `AEP`, `SO`, `NEE`) and `DLR` lag at `2026-03-31` in SEC XBRL and `CEG` at `2026-06-30`; all 16 supply filers in our 4-layer index filed complete `2026Q3` statements.

## Fidelity Scorecard (Deterministic Schema & Accounting Contracts)

| Contract Gate | Status | Audited Value |
| :--- | :---: | :--- |
| EIA-861M 51-Jurisdiction Coverage & National Recon | `PASS` | `10,251` rows, max national recon err `0.0%` (`< 0.05%` gate) |
| EIA-860M ZIP Magic-Byte & Vintage Audit | `PASS` | `october_generator2026.xlsx` (`12,277` BA×Tech rows) |
| SEC Primary-Key & Non-Overlapping Quarter Guards | `PASS` | `700` quarters across `22` filers (`0` duplicates, `0` 365d TTM leaks) |
| SEC 2024+ 4-Quarter FY Reconciliation | `PASS` | max recon err `0.00286%` (`< 0.10%` gate) |
| SEC Mistagged FY-in-Q4 & Restatement Isolation | `PASS` | `5` FY-in-Q4 dropped, `126` restatements isolated |
| Deterministic Zero-Diff Fingerprint | `PASS` | `fp=750affbea036` (zero wall-clock timestamps) |
