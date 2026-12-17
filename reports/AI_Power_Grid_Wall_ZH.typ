// Open AI Power & Grid Wall — 中文实证研究简报 (ZH, v1.0.0)
#import "verified_vars.typ": *

#let sans_font = ("PingFang SC", "Noto Sans CJK SC", "Liberation Sans")
#let serif_font = ("Songti SC", "Noto Serif CJK SC", "Georgia", "Liberation Serif")

#set document(
  title: "AI 电力与电网墙：2010–2026 美国电网负荷、装机延期与设备订单实证面板",
  author: "Ryan H. (@ryanh_notes)",
)
#set page(
  paper: "a4",
  margin: (top: 1.4cm, bottom: 1.4cm, left: 1.55cm, right: 1.55cm),
  header: context {
    if counter(page).get().first() > 1 [
      #set text(font: sans_font, size: 7.3pt, fill: rgb("#64748b"))
      AI 电力与电网墙（#v_ym_min–#v_ym_max）#h(1fr) 美国 DOE/EIA 与 SEC XBRL 双时态审计简报 · #v_version
      #v(-4pt)
      #line(length: 100%, stroke: 0.4pt + rgb("#cbd5e1"))
    ]
  },
  footer: context {
    set text(font: sans_font, size: 7.3pt, fill: rgb("#64748b"))
    line(length: 100%, stroke: 0.4pt + rgb("#cbd5e1"))
    v(-3pt)
    [Ryan H. (\@ryanh_notes) · 开源 AI 经济数据系列 · 仅供实证研究，不构成投资建议 #h(1fr) 第 #counter(page).display("1 / 1", both: true) 页]
  },
)
#set text(font: serif_font, size: 8.55pt, fill: rgb("#18181b"), lang: "zh")
#set par(justify: true, leading: 0.56em, spacing: 0.65em)

#show heading: set text(font: sans_font, weight: "bold")
#show heading.where(level: 1): it => block(above: 9pt, below: 4pt, sticky: true)[
  #set text(size: 11.0pt, fill: rgb("#3b3b8f"))
  #it
  #v(-5pt)
  #line(length: 100%, stroke: 0.6pt + rgb("#e2e8f0"))
]

#let keybox(title: "核心实证发现", body) = block(
  breakable: false,
  fill: rgb("#f3f8f4"),
  stroke: (left: 3.5pt + rgb("#2f6b3a")),
  inset: (x: 9pt, y: 5pt),
  radius: 3pt,
  width: 100%,
)[
  #text(font: sans_font, size: 8.0pt, weight: "bold", fill: rgb("#2f6b3a"))[#title]
  #v(2pt)
  #set text(size: 8.2pt)
  #body
]

#let warnbox(title: "因果识别与口径边界", body) = block(
  breakable: false,
  fill: rgb("#fbf5ee"),
  stroke: (left: 3.5pt + rgb("#b5651d")),
  inset: (x: 9pt, y: 5pt),
  radius: 3pt,
  width: 100%,
)[
  #text(font: sans_font, size: 8.0pt, weight: "bold", fill: rgb("#b5651d"))[#title]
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
  #text(font: sans_font, size: 6.4pt, weight: "bold", fill: rgb("#64748b"))[#label]
  #v(1.5pt)
  #text(font: ("Georgia", "Liberation Serif"), size: 10.6pt, weight: "bold", fill: rgb("#18181b"))[#val]
  #v(1.5pt)
  #text(font: sans_font, size: 6.5pt, fill: rgb("#475569"))[#sub]
]

// ==================== PAGE 1 ====================
#block(width: 100%, below: 5pt)[
  #text(font: sans_font, size: 7.4pt, weight: "bold", fill: rgb("#3b3b8f"), tracking: 0.06em)[
    开源 AI 经济数据系列 · 物理电力与电网瓶颈面板 · #v_version
  ]
  #v(2pt)
  #text(font: sans_font, size: 16.8pt, weight: "bold", fill: rgb("#18181b"))[
    AI 电力与电网墙：从算力资本开支到兆瓦、并网延期与电价冲击
  ]
  #v(2pt)
  #text(font: sans_font, size: 8.1pt, fill: rgb("#475569"))[
    基于零 API Key 的自动化实证管线，融合美国能源信息署 EIA-861M（#v_eia861_rows 条州月度记录）、EIA-860M（#v_eia860_rows 条电厂组记录）、Table 1.1 与 22 家 SEC EDGAR XBRL 财报（#v_sec_rows 个季度）。
  ]
]

#grid(
  columns: (1fr, 1fr, 1fr, 1fr),
  gutter: 7pt,
  kpicard(rgb("#3b3b8f"), "去天气化 DiD 净剪刀差", v_did_pp, "核心六州 +30.6pp vs 其余 -2.3pp"),
  kpicard(rgb("#b91c1c"), "PJM vs 德州稳态装机取消比", v_pjm_firm_ratio, "气电+核电取消/规划（TX " + v_erco_firm_ratio + "）"),
  kpicard(rgb("#2f6b3a"), "电网/液冷 Q3 中位营收同比", v_sup_q3_rev_yoy, "OCF " + v_sup_q3_ocf_yoy + " | 积压订单 " + v_sup_q3_bl_yoy),
  kpicard(rgb("#b5651d"), "Big-6 滚动全年 CapEx+租约", v_big6_ttm_allin, "纯现金 CapEx " + v_big6_ttm_capex),
)

= 1. 同州去天气化双重差分（DiD）：剥离气候扰动后的真实算力负荷

直接追踪月度总用电同比极易被极端夏冬气温或人口迁移误导。为此，本面板对 EIA-861M 覆盖的全美 51 个司法辖区（#raw(v_ym_min) 至 #raw(v_ym_max)）构造*同州去天气化负荷差值*——在同一州、同一时段内用「商业用电同比增速」减去「居民用电同比增速」，再将 *6 大 AI 数据中心核心州*（`VA/TX/OH/GA/AZ/OR`）与其余 45 州（`REST_US`）作双重差分（DiD）。

#v(2pt)
#figure(
  image("figures/fig1_state_power_diff_in_diff.svg", width: 100%),
  caption: [全美去天气化商业负荷 DiD 走势（2019–#v_ym_max）及 2026 前 9 月全美 51 辖区超额负荷与电价涨幅象限图。],
)
#v(2pt)

2019 年至 2026 年 1–9 月累计，六大核心 AI 州商业用电大增 *#v_hub6_comm_19_26*，同期居民用电仅增 *#v_hub6_res_19_26*，去天气化净超额达 *#v_hub6_wn_19_26*；而全美其余 45 州商业累计仅 *#v_rest_comm_19_26*（净差值 *#v_rest_wn_19_26*），两者形成高达 *#v_did_pp* 的结构性 DiD 剪刀差。步入 2026 年前 9 月，内部走势呈现鲜明电网瓶颈分化：*俄亥俄州（OH）*以 *#v_oh_yoy_wn* 超额负荷伴随 *#v_oh_price_yoy* 商业电价暴涨（均价 *#v_oh_price*）；而 *弗吉尼亚（VA）*商业增速明显受限回落至 *#v_va_yoy_comm*（去天气化仅 *#v_va_yoy_wn*），电价却依然飙升 *#v_va_price_yoy*（*#v_va_price*）。

#warnbox(title: "方法论严谨性声明 — 不将全部商业用电增量机械归因于 AI")[
  EIA-861M 将数据中心、写字楼、医院与部分轻工业归入同一商业费率口径。同州 `商业 − 居民` 双重差分可有效抵消州级气候波动与人口净流入，但仍包含一般商业复苏与制造业回流成分，因此应作为物理电网饱和度的监测指标，而非纯 AI 单表计量。
]

// ==================== PAGE 2 ====================
#pagebreak()

= 2. 发电装机队列损耗（EIA-860M）：为何 PJM 电价外溢而德州 ERCOT 稳健吸纳

2026 年区域电价的剧烈分化并非短期偶然，而是直接映射出 EIA-860M 电厂级并网数据库（#raw(v_eia860_file)）的物理供给弹性。全美虽有 *#v_planned_total_gw* 在途规划装机（在运装机 *#v_operating_total_gw*），但已有 *#v_canceled_total_gw* 被*取消或推迟*。

#v(2pt)
#figure(
  image("figures/fig2_eia860m_grid_pipeline.svg", width: 100%),
  caption: [各平衡区稳态基荷（燃气+核电）规划 vs 取消/延期 GW 对比（左）与 2026–2030 年全美分技术投产队列（右）。],
)
#v(2pt)

#block(breakable: false)[
  #set text(size: 7.75pt)
  #table(
    columns: (1.5fr, 0.9fr, 1.0fr, 1.0fr, 1.1fr, 1.7fr),
    stroke: (x: none, y: 0.45pt + rgb("#cbd5e1")),
    fill: (x, y) => if y == 0 { rgb("#f1f5f9") } else if calc.odd(y) { rgb("#fafaf9") },
    inset: (x: 5pt, y: 3.8pt),
    align: (left, right, right, right, right, left),
    [*辖区 / 所属电网*], [*2026 商业增速*], [*去天气化超额*], [*电价同比*], [*稳态取消比*], [*2026 物理电网特征*],
    [`VA`（北弗吉尼亚 / PJM）], [#v_va_yoy_comm], [#v_va_yoy_wn], [#v_va_price_yoy], [#v_pjm_firm_ratio (PJM)], [容量见顶 + 电价跳涨],
    [`OH`（哥伦布 / PJM）], [+14.7%], [#v_oh_yoy_wn], [#v_oh_price_yoy], [#v_pjm_firm_ratio (PJM)], [新集群高增 + 电价飙升],
    [`MD`（PJM 邻州对照）], [+0.5%], [#v_md_yoy_wn], [#v_md_price_yoy], [#v_pjm_firm_ratio (PJM)], [*负荷零增长却遭电价外溢*],
    [`DC`（PJM 邻区对照）], [-1.8%], [#v_dc_yoy_wn], [#v_dc_price_yoy], [#v_pjm_firm_ratio (PJM)], [*负荷萎缩仍遭电价外溢*],
    [`TX`（德州 ERCOT）], [#v_tx_yoy_comm], [+4.8 pp], [#v_tx_price_yoy], [#v_erco_firm_ratio (ERCO)], [*规划 #v_erco_plan_all（电价仅 #v_tx_price）*],
  )
]

#keybox(title: "自然实验对照：PJM 电价外溢冲击 vs. 德州 ERCOT 供给弹性")[
  全美两大算力枢纽形成了极具说服力的自然实验对照：
  - *德州 ERCOT（TX）*手握高达 *#v_erco_plan_all* 的总规划装机，其中稳态基荷（天然气+核电）达 *#v_erco_plan_firm*，显著高于已取消的 *#v_erco_canc_firm*（取消/规划比 *#v_erco_firm_ratio*）。充足并网供给使德州前 9 月商业用电高达 *#v_tx_twh*（同比 *#v_tx_yoy_comm*）的同时，商业电价稳定在 *#v_tx_price*（仅 *#v_tx_price_yoy*）。
  - *PJM 电网（VA/OH/MD/DC）*稳态基荷仅规划 *#v_pjm_plan_firm*，却已取消或延期高达 *#v_pjm_canc_firm*（*取消量达规划量的 #v_pjm_firm_ratio*）。当区域容量竞价因 AI 用电而全面吃紧时，连自身去天气化负荷为负的同网邻州 *马里兰（MD，#v_md_yoy_wn）* 与 *华盛顿特区（DC，#v_dc_yoy_wn）* 也分别承受了 *#v_md_price_yoy* 和 *#v_dc_price_yoy* 的批发外溢涨价。
]

// ==================== PAGE 3 ====================
#pagebreak()

= 3. 现金预收款与 RPO 爆发（SEC XBRL `2026Q3`）：从交期瓶颈到设备寡头定价权

当并网受阻且单机柜功耗倒逼风冷转向液冷，六大算力买家（`MSFT/GOOGL/AMZN/META/ORCL/CRWV` 滚动全年纯现金 CapEx *#v_big6_ttm_capex*、含融资与经营租约新增达 *#v_big6_ttm_allin*）被迫以预付款锁定稀缺产能。截至 `2026Q3`，16 家纯电力/液冷/机电 EPC/核电龙头的等权中位营收同比增长 *#v_sup_q3_rev_yoy*，经营现金流同比大增 *#v_sup_q3_ocf_yoy*，在手积压订单与预收款中位增幅达 *#v_sup_q3_bl_yoy*。

#v(2pt)
#figure(
  image("figures/fig3_power_hardware_backlog_capex.svg", width: 100%),
  caption: [四层电力/液冷/EPC 指数 vs Big-6 季度 CapEx（左）与 2026Q3 核心企业 RPO/客户预收款对数规模（右）。],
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
    [*物理电力供应链分层（SEC `2026Q3`）*], [*标的数*], [*中位营收同比*], [*积压同比*], [*代表性稀缺环节与订单实测*],
    [L1 · 发电燃气轮机与电网硬件], [5], [#v_l1_rev_yoy], [+45.4%], [`GEV` RPO #v_gev_liab（#v_gev_bl_yoy）；`POWL` \$2.70B（+92.9%）],
    [L2 · 数据中心液冷、热管理与配电], [4], [#v_l2_rev_yoy], [+122.3%], [`VRT` 客户预收 #v_vrt_liab（*#v_vrt_bl_yoy*）；`NVT` +43.7%],
    [L3 · 高压电网工程与数据中心机电 EPC], [3], [#v_l3_rev_yoy], [+99.1%], [`PWR` RPO #v_pwr_rpo（*#v_pwr_bl_yoy*）；`EME` #v_eme_rpo；`FIX` #v_fix_liab],
    [L4 · 市场化基荷核电 IPP 与互联 REIT], [4], [#v_l4_rev_yoy], [+25.2%], [`VST` RPO \$7.85B（+116.1%）；`EQIX` RPO \$15.90B],
  )
]

#keybox(title: "先行指标在资产负债表：预收款比营收领先数个季度")[
  Big-6 现金 CapEx 同比与 16 家电力供应链营收同期的相关性为 *r = #v_corr_cap_pwr*（2020–2026Q3）——高压变压器、燃气轮机与机电工程存在 2–4 年交付周期，收入确认滞后于下单，真正的实时紧缺信号落在资产负债表的*合同负债与 RPO*：*Vertiv（VRT）客户预收款同比暴增 #v_vrt_bl_yoy 至 #v_vrt_liab*，*Comfort Systems（FIX）大增 #v_fix_bl_yoy 至 #v_fix_liab*，*Quanta Services（PWR）RPO 翻倍（#v_pwr_bl_yoy）达 #v_pwr_rpo*，*GE Vernova（GEV）RPO 攀升至 #v_gev_liab*。
]

// ==================== PAGE 4 ====================
#pagebreak()

= 4. 发电燃料结构约束与自动化工程审计规范

EIA Table 1.1 / 1.1.A 月度发电结构显示，虽然全美*公用事业级风光占比*已从 2016 年的 6.7% 升至截至 `2026-09` 滚动全年的 *#v_ttm_ws_share*（燃煤同期由 30.4% 降至 *#v_ttm_coal_share*），但*天然气（#v_ttm_gas_share）与核电（#v_ttm_nuc_share）合计仍承担 58.6% 的基荷电力*——这解释了为何 PJM 高达 `2.16×` 的稳态电源取消率会直接卡死电网扩容上限。

#v(2pt)
#figure(
  image("figures/fig4_fuel_mix_and_audit_vintages.svg", width: 100%),
  caption: [全美分燃料净发电份额演变（EIA Table 1.1，2016–TTM 2026-09，左）及 2026 PJM 邻州电价外溢对比（右）。],
)
#v(2pt)

== 开源工程治理、双时态审计与口径透明度

- *SEC XBRL 双时态隔离与异常处理：* 编译器严格区分初报时点值 `pit_val`（`first_filed`）与最新重述值（累计隔离 *#v_restatements* 次历史重述），对 14 周超长财季实施 91 天折算，拦截亚马逊 `10-Q` 内混入的 365 天 TTM 现金流干扰行，自动剔除 5 条把全年收入误标为 91 天 Q4 的 SEC 错报记录（如 `ORCL` FY22），使 `2024+` 四季加总对账最大误差控制在 *#v_max_fy_err*。
- *EIA 版本控制与非陈旧性约束：* 逐行保留 `EIA-861M` 的 `Final / Preliminary`（`2026-01..2026-09` 为初步值）状态标记，在抓取 `EIA-860M` 时强制校验 ZIP `PK` 魔数（自动跳过官方空壳跳转链接），并将 XBRL 申报滞后至 `2026-03-31` 的传统管制公用事业（`D/AEP/SO/NEE`）明确排除在 `2026Q3` 指数之外。
- *零二进制膨胀 CI 契约：* 原始 `.xlsx` 与渲染产物均纳入 `.gitignore` 隔离，仅提交文本可 diff 的 CSV 与零时间戳 `metrics_verified.json`（指纹 #raw(v_fp)），配套 Frictionless `datapackage.json` 与 *MIT（代码）+ CC BY 4.0（整理数据集）* 双许可，GitHub Actions 双 Job 架构每月 26/29 日及每周一自动审计并部署 Pages。

#block(breakable: false)[
  #set text(size: 7.45pt, fill: rgb("#334155"))
  #rect(fill: rgb("#f8fafc"), stroke: 0.6pt + rgb("#cbd5e1"), radius: 3pt, inset: 7pt, width: 100%)[
    *系列互链与一键复现（零 API Key）：*\
    • *在线交互面板与原始 CSV：* `https://ryanh-notes.github.io/open-ai-power-grid-panel/`（GitHub：`ryanh-notes/open-ai-power-grid-panel`）\
    • *存储价格端：* `https://ryanh-notes.github.io/open-memory-panel/` · *台湾算力硬件端：* `https://ryanh-notes.github.io/open-taiwan-ai-pulse/` · *CapEx 与 ROI 端：* `https://ryanh-notes.github.io/open-ai-capex-roi-panel/`\
    • *本地全量复现：* `python3 scripts/fetch_eia.py && python3 scripts/fetch_sec_xbrl.py && python3 scripts/audit_and_build.py && pytest -v`
  ]
]
