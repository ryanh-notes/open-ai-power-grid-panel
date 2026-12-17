// Open AI Power & Grid Wall — Institutional Research Note (EN, v1.0.0)
#import "verified_vars.typ": *

#let sans_font = ("PingFang SC", "Noto Sans CJK SC", "Liberation Sans")
#let serif_font = ("Georgia", "Liberation Serif", "Songti SC", "Noto Serif CJK SC")

#set document(
  title: "Open AI Power & Grid Wall (2010–2026)",
  author: "Ryan H. (@ryanh_notes)",
)
#set page(
  paper: "a4",
  margin: (top: 1.4cm, bottom: 1.4cm, left: 1.55cm, right: 1.55cm),
  header: context {
    if counter(page).get().first() > 1 [
      #set text(font: sans_font, size: 7.3pt, fill: rgb("#64748b"))
      Open AI Power & Grid Wall (#v_ym_min–#v_ym_max) #h(1fr) Audited Physical Grid & XBRL Note · #v_version
      #v(-4pt)
      #line(length: 100%, stroke: 0.4pt + rgb("#cbd5e1"))
    ]
  },
  footer: context {
    set text(font: sans_font, size: 7.3pt, fill: rgb("#64748b"))
    line(length: 100%, stroke: 0.4pt + rgb("#cbd5e1"))
    v(-3pt)
    [Ryan H. (\@ryanh_notes) · Open AI Economy Data Series · Not Investment Advice #h(1fr) Page #counter(page).display("1 / 1", both: true)]
  },
)
#set text(font: serif_font, size: 8.5pt, fill: rgb("#18181b"), lang: "en")
#set par(justify: true, leading: 0.53em, spacing: 0.64em)

#show heading: set text(font: sans_font, weight: "bold")
#show heading.where(level: 1): it => block(above: 9pt, below: 4pt, sticky: true)[
  #set text(size: 11.0pt, fill: rgb("#3b3b8f"))
  #it
  #v(-5pt)
  #line(length: 100%, stroke: 0.6pt + rgb("#e2e8f0"))
]

#let keybox(title: "Key Empirical Finding", body) = block(
  breakable: false,
  fill: rgb("#f3f8f4"),
  stroke: (left: 3.5pt + rgb("#2f6b3a")),
  inset: (x: 9pt, y: 5pt),
  radius: 3pt,
  width: 100%,
)[
  #text(font: sans_font, size: 7.9pt, weight: "bold", fill: rgb("#2f6b3a"))[#title]
  #v(2pt)
  #set text(size: 8.2pt)
  #body
]

#let warnbox(title: "Identification & Scope Discipline", body) = block(
  breakable: false,
  fill: rgb("#fbf5ee"),
  stroke: (left: 3.5pt + rgb("#b5651d")),
  inset: (x: 9pt, y: 5pt),
  radius: 3pt,
  width: 100%,
)[
  #text(font: sans_font, size: 7.9pt, weight: "bold", fill: rgb("#b5651d"))[#title]
  #v(2pt)
  #set text(size: 8.2pt)
  #body
]

#let kpicard(accent, label, val, sub) = block(
  fill: rgb("#fafaf9"),
  stroke: (top: 2.5pt + accent, rest: 0.5pt + rgb("#e2e8f0")),
  inset: (x: 6.5pt, y: 5pt),
  radius: 3pt,
  width: 100%,
  height: 62pt,
)[
  #text(font: sans_font, size: 6.3pt, weight: "bold", fill: rgb("#64748b"))[#upper(label)]
  #v(1.5pt)
  #text(font: serif_font, size: 10.6pt, weight: "bold", fill: rgb("#18181b"))[#val]
  #v(1.5pt)
  #text(font: sans_font, size: 6.5pt, fill: rgb("#475569"))[#sub]
]

// ==================== PAGE 1 ====================
#block(width: 100%, below: 5pt)[
  #text(font: sans_font, size: 7.4pt, weight: "bold", fill: rgb("#3b3b8f"), tracking: 0.08em)[
    OPEN AI ECONOMY DATA SERIES · PHYSICAL POWER & GRID COMPANION · #v_version
  ]
  #v(2pt)
  #text(font: serif_font, size: 17.4pt, weight: "bold", fill: rgb("#18181b"))[
    The AI Power & Grid Wall: Megawatts, Grid Attrition & Rate Shocks
  ]
  #v(2pt)
  #text(font: sans_font, size: 8.1pt, fill: rgb("#475569"))[
    A zero-API-key empirical panel combining U.S. DOE/EIA-861M (#v_eia861_rows state-month rows), EIA-860M (#v_eia860_rows BA×tech units), EIA Table 1.1, and 22 SEC EDGAR XBRL filers (#v_sec_rows quarters) bridging AI CapEx into physical electricity.
  ]
]

#grid(
  columns: (1fr, 1fr, 1fr, 1fr),
  gutter: 7pt,
  kpicard(rgb("#3b3b8f"), "Weather-Neutral DiD", v_did_pp, "Hub-6 (+30.6 pp) vs Rest (-2.3 pp)"),
  kpicard(rgb("#b91c1c"), "PJM vs. ERCOT Firm Ratio", v_pjm_firm_ratio, "Canc/Plan gas+nuc (vs TX " + v_erco_firm_ratio + ")"),
  kpicard(rgb("#2f6b3a"), "Power Stack Q3 Rev YoY", v_sup_q3_rev_yoy, "OCF " + v_sup_q3_ocf_yoy + " | Backlog " + v_sup_q3_bl_yoy),
  kpicard(rgb("#b5651d"), "Big-6 TTM Demand Anchor", v_big6_ttm_allin, "Cash " + v_big6_ttm_capex + " + Lease ROU"),
)

= 1. Weather-Neutral Identification: Isolating Data-Center Load Across 51 Jurisdictions

Naive year-over-year electricity tracking conflates structural hyperscale server demand with regional weather swings (heatwaves, mild winters) and suburban population inflows. To isolate industrial-grade commercial load cleanly across all 51 U.S. jurisdictions in U.S. DOE/EIA-861M (#raw(v_ym_min) to #raw(v_ym_max)), we construct a *within-state weather-neutral spread*: subtracting Residential MWh growth from Commercial MWh growth in the same state and calendar period, then comparing our pre-designated *6 Primary AI Data-Center Hubs* (`VA`, `TX`, `OH`, `GA`, `AZ`, `OR`) against the remaining 45 states (`REST_US`).

#v(2pt)
#figure(
  image("figures/fig1_state_power_diff_in_diff.svg", width: 100%),
  caption: [Within-state weather-neutral commercial load DiD (2019–#v_ym_max) and 2026 YTD-9M load vs. price shock across all 51 jurisdictions.],
)
#v(2pt)

Across 2019 to 2026 YTD (`Jan–Sep`), commercial electricity sales in the 6 Primary AI Hubs jumped *#v_hub6_comm_19_26* versus residential sales of *#v_hub6_res_19_26*, yielding a weather-neutral net excess of *#v_hub6_wn_19_26*. Over the identical span, the Rest of U.S. recorded commercial growth of *#v_rest_comm_19_26*—a net weather-neutral spread of *#v_rest_wn_19_26*. The resulting Difference-in-Differences spread is *#v_did_pp*. Crucially, the 2026 cross-section splits sharply by regional grid capacity: *Ohio (`OH`)* posted *#v_oh_yoy_wn* excess load alongside a *#v_oh_price_yoy* commercial tariff jump (to *#v_oh_price*), whereas *Virginia (`VA`)* saw commercial load throttle to *#v_va_yoy_comm* (*#v_va_yoy_wn* weather-neutral) while prices still surged *#v_va_price_yoy* (*#v_va_price*).

#warnbox(title: "Methodological Guardrail — Not 100% Attributable to AI")[
  EIA-861M aggregates data centers inside the *Commercial* rate class alongside offices, hospitals, and retail—and manufacturing re-shoring occasionally spills into commercial tariffs. Our `Commercial − Residential` DiD removes statewide weather and population trends, not sector-specific confounding within commercial tariffs; treat Hub spreads as physical grid stress signals rather than pure AI metering.
]

// ==================== PAGE 2 ====================
#pagebreak()

= 2. Generator Pipeline Attrition (`EIA-860M`): Why PJM Spiked While ERCOT Absorbed Growth

Utility-level rate divergence in 2026 is not an accounting accident—it maps directly onto physical interconnection queues in U.S. DOE/EIA Form 860M (#raw(v_eia860_file)). Across all U.S. balancing authorities, *#v_planned_total_gw* of utility-scale generation is currently *Planned*, yet *#v_canceled_total_gw* has already been *Canceled or Postponed* alongside *#v_operating_total_gw* of operating fleet capacity.

#v(2pt)
#figure(
  image("figures/fig2_eia860m_grid_pipeline.svg", width: 100%),
  caption: [EIA-860M firm baseload (natural gas + nuclear) pipeline vs. cancellations by Balancing Authority and U.S. planned queue (2026–2030).],
)
#v(2pt)

#block(breakable: false)[
  #set text(size: 7.75pt)
  #table(
    columns: (1.5fr, 0.9fr, 1.0fr, 1.0fr, 1.1fr, 1.6fr),
    stroke: (x: none, y: 0.45pt + rgb("#cbd5e1")),
    fill: (x, y) => if y == 0 { rgb("#f1f5f9") } else if calc.odd(y) { rgb("#fafaf9") },
    inset: (x: 5pt, y: 3.8pt),
    align: (left, right, right, right, right, left),
    [*Jurisdiction / Grid*], [*2026 Load YoY*], [*Weather-Neutral*], [*Price YoY*], [*Firm Attrition*], [*2026 Grid Regime*],
    [`VA` (NoVA / PJM)], [#v_va_yoy_comm], [#v_va_yoy_wn], [#v_va_price_yoy], [#v_pjm_firm_ratio (PJM)], [Capacity ceiling + rate spike],
    [`OH` (Col. / PJM)], [+14.7%], [#v_oh_yoy_wn], [#v_oh_price_yoy], [#v_pjm_firm_ratio (PJM)], [Acute cluster load + price surge],
    [`MD` (PJM Control)], [+0.5%], [#v_md_yoy_wn], [#v_md_price_yoy], [#v_pjm_firm_ratio (PJM)], [*Flat-load capacity spillover*],
    [`DC` (PJM Control)], [-1.8%], [#v_dc_yoy_wn], [#v_dc_price_yoy], [#v_pjm_firm_ratio (PJM)], [*Flat-load capacity spillover*],
    [`TX` (ERCOT)], [#v_tx_yoy_comm], [+4.8 pp], [#v_tx_price_yoy], [#v_erco_firm_ratio (ERCO)], [*#v_erco_plan_all planned (#v_tx_price)*],
  )
]

#keybox(title: "The Natural Experiment: PJM Rate Spillover vs. ERCOT Supply Elasticity")[
  Compare America's two largest data-center markets head-to-head:
  - *ERCOT (`TX`)* carries *#v_erco_plan_all* in total planned additions—including *#v_erco_plan_firm* of dispatchable Natural Gas + Nuclear vs. *#v_erco_canc_firm* canceled (*#v_erco_firm_ratio* attrition). As a result, Texas absorbed *#v_tx_twh* of YTD commercial demand (*#v_tx_yoy_comm* YoY) at an essentially unchanged tariff of *#v_tx_price* (*#v_tx_price_yoy* YoY).
  - *PJM (`VA`, `OH`, `MD`, `DC`)* holds *#v_pjm_plan_all* total planned, with only *#v_pjm_plan_firm* of firm baseload planned against *#v_pjm_canc_firm* already canceled or postponed (*#v_pjm_firm_ratio* attrition!). When regional PJM capacity auctions cleared sharply higher into 2025–2026, even flat-load PJM jurisdictions—*Maryland (#v_md_yoy_wn)* and *D.C. (#v_dc_yoy_wn)*—absorbed *#v_md_price_yoy* and *#v_dc_price_yoy* commercial price spikes.
]

// ==================== PAGE 3 ====================
#pagebreak()

= 3. Cash-Upfront Grid Scarcity (`SEC XBRL 2026Q3`): Turbines, Liquid Cooling & EPCs

When grid queues stall and rack thermal densities climb from air to liquid cooling, Hyperscaler and Neocloud capital expenditure (*#v_big6_ttm_capex* TTM cash CapEx; *#v_big6_ttm_allin* including finance & operating lease ROU additions across `MSFT`, `GOOGL`, `AMZN`, `META`, `ORCL`, `CRWV`) converts directly into multi-year equipment backlogs and non-refundable customer deposits. Across all 16 live `2026Q3` physical-infrastructure leaders, Equal-Weighted Median revenue growth accelerated to *#v_sup_q3_rev_yoy* YoY with OCF up *#v_sup_q3_ocf_yoy* and backlogs up *#v_sup_q3_bl_yoy*.

#v(2pt)
#figure(
  image("figures/fig3_power_hardware_backlog_capex.svg", width: 100%),
  caption: [Four-layer power/cooling/EPC equal-weighted median growth vs. Big-6 CapEx (left) and SEC XBRL RPO/customer deposits in 2026Q3 (right).],
)
#v(2pt)

#block(breakable: false)[
  #set text(size: 7.75pt)
  #table(
    columns: (2.2fr, 0.5fr, 0.9fr, 0.9fr, 2.3fr),
    stroke: (x: none, y: 0.45pt + rgb("#cbd5e1")),
    fill: (x, y) => if y == 0 { rgb("#f1f5f9") } else if calc.odd(y) { rgb("#fafaf9") },
    inset: (x: 5pt, y: 3.8pt),
    align: (left, center, right, right, left),
    [*Physical Power / Grid Layer (SEC `2026Q3`)*], [*n*], [*EW Rev YoY*], [*Backlog YoY*], [*Audited Scarcity Leaders (SEC XBRL)*],
    [L1 · Power Gen & Grid Hardware], [5], [#v_l1_rev_yoy], [+45.4%], [`GEV` RPO #v_gev_liab (#v_gev_bl_yoy); `POWL` RPO \$2.70B (+92.9%)],
    [L2 · Thermal, Cooling & Enclosures], [4], [#v_l2_rev_yoy], [+122.3%], [`VRT` Deposits #v_vrt_liab (*#v_vrt_bl_yoy*); `NVT` +43.7% rev],
    [L3 · High-Voltage Grid & DC MEP EPC], [3], [#v_l3_rev_yoy], [+99.1%], [`PWR` RPO #v_pwr_rpo (*#v_pwr_bl_yoy*); `EME` #v_eme_rpo; `FIX` #v_fix_liab],
    [L4 · Baseload IPPs & Interconnect REIT], [4], [#v_l4_rev_yoy], [+25.2%], [`VST` RPO \$7.85B (+116.1%); `EQIX` RPO \$15.90B],
  )
]

#keybox(title: "Upfront Deposits Confirm Bottlenecks — Not Linear Contagion")[
  Contemporaneous correlation between Big-6 Cash CapEx YoY and 16-firm Power Stack EW revenue YoY is *r = #v_corr_cap_pwr* (`2020–2026Q3`): physical turbines, substations, and EPC labor have multi-year manufacturing lead times, so revenue ramps linearly *after* multi-year backlogs lock in. The true leading gauge sits on the balance sheet: *Vertiv's customer contract liabilities exploded #v_vrt_bl_yoy YoY to #v_vrt_liab*, *Comfort Systems jumped #v_fix_bl_yoy to #v_fix_liab*, *Quanta Services reached #v_pwr_rpo RPO (#v_pwr_bl_yoy)*, and *GE Vernova RPO climbed #v_gev_bl_yoy to #v_gev_liab*.
]

// ==================== PAGE 4 ====================
#pagebreak()

= 4. U.S. Fuel Mix Reality Check & Reproducible Engineering Audit

Where do the incremental megawatts actually come from? EIA Electric Power Monthly Table 1.1 / 1.1.A proves that while *Utility Wind + Solar* scaled from 6.7% in 2016 to *#v_ttm_ws_share* in the TTM ending `2026-09` (and Coal fell from 30.4% to *#v_ttm_coal_share*), *Natural Gas (#v_ttm_gas_share) + Nuclear (#v_ttm_nuc_share) = 58.6%* still carry the baseload grid—making PJM's `2.16×` firm-generation cancellation ratio the single tightest structural constraint on Mid-Atlantic AI expansion.

#v(2pt)
#figure(
  image("figures/fig4_fuel_mix_and_audit_vintages.svg", width: 100%),
  caption: [U.S. utility-scale generation mix shift (EIA Table 1.1, 2016–TTM 2026-09) and 2026 YTD PJM rate spillover vs. Texas.],
)
#v(2pt)

== Open Engineering, Vintage Discipline & Scope Contract

- *Bitemporal SEC & M&A Safeguards:* The stdlib-only audit compiler separates `pit_val` (`first_filed`) from `latest_val` (isolating *#v_restatements* historical restatements), applies 91-day normalization to 14-week quarters, blocks Amazon's 365-day `10-Q` cash-flow TTM leakage, drops `5` SEC filings where full-year revenue was mistagged inside a 91-day Q4 duration (e.g., `ORCL` FY22), and verifies `2024+` 4-quarter FY reconciliation within *#v_max_fy_err*.
- *Zero-Stale-Quarter Hygiene & EIA Vintages:* Preserves `Data Status` (`Final` vs. `Preliminary` for `2026-01..2026-09`) on every EIA-861M row, validates ZIP `PK` magic bytes on EIA-860M (auto-skipping non-ZIP redirect stubs), and excludes lagging regulated utilities (`D`, `AEP`, `SO`, `NEE` at `2026-03-31`; `CEG` at `2026-06-30`) from `2026Q3` SEC composites.
- *Text-Diffable Git & Zero-Churn CI:* Unpacks raw `.xlsx` into clean Bronze CSVs (`data/bronze/eia/`), omits all wall-clock timestamps (#raw(v_fp) content fingerprint), ships a Frictionless `datapackage.json` + dual *MIT (code) + CC BY 4.0 (curated datasets)* license, and runs 2 decoupled GitHub Actions jobs (`etl-audit` + `render-and-deploy-pages`).

#block(breakable: false)[
  #set text(size: 7.45pt, fill: rgb("#334155"))
  #rect(fill: rgb("#f8fafc"), stroke: 0.6pt + rgb("#cbd5e1"), radius: 3pt, inset: 7pt, width: 100%)[
    *Series Navigation & Reproduction (Zero API Keys):*\
    • *Live Dashboard & CSVs:* `https://ryanh-notes.github.io/open-ai-power-grid-panel/` (GitHub: `ryanh-notes/open-ai-power-grid-panel`)\
    • *Price Wall Companion:* `https://ryanh-notes.github.io/open-memory-panel/` · *Taiwan Hardware Companion:* `https://ryanh-notes.github.io/open-taiwan-ai-pulse/` · *CapEx & ROI Wall:* `https://ryanh-notes.github.io/open-ai-capex-roi-panel/`\
    • *Reproduce Locally:* `python3 scripts/fetch_eia.py && python3 scripts/fetch_sec_xbrl.py && python3 scripts/audit_and_build.py && pytest -v`
  ]
]
