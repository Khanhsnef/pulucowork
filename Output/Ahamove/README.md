# Ahamove — Driver Management Output Index

**Owner:** Lê Phương Khanh | Driver Management Leader  
**Scope:** Xe máy (Instant) — Giao ngay 1H, Siêu tốc, Ghép đơn, 4H  
**Last updated:** 2026-12-03

---

## Cấu Trúc Thư Mục

```
Output/Ahamove/
│
├── 01. STRATEGY_PLANNING/        # Chiến lược cung ứng, Tiering, OKR, Roadmap
│   ├── ahabenefits/                # AhaBenefits points flow & proposal
│   ├── driver-journey/             # Driver Journey framework, milestones, proposal
│   ├── driver-ranking/             # Ranking params, layer benefits, priority registration
│   ├── ev-transition/              # EV charging financial model
│   ├── okr/                        # OKR Q2 2026 (md + xlsx)
│   ├── team-restructure/           # Kickoff docs tái cơ cấu team
│   ├── docs/                       # PRD, Strategy decks (.docx)
│   ├── sql/                        # BigQuery queries dùng cho strategy analysis
│   └── templates/                  # Template tái sử dụng (Ops One-Pager, Brief)
│
├── 02. CAMPAIGNS_PROJECTS/         # Campaign incentive, Mega Sales, Rollout Projects
│   ├── landing-pages/              # HTML landing pages (tuyển dụng, campaign)
│   ├── images/                     # Assets: logo, ảnh tài xế, brand assets
│   ├── briefs/                     # Campaign brief (mục tiêu, budget, target)
│   └── results/                    # Post-campaign analysis (kết quả thực tế vs target)
│
├── 03. DRIVER_COMMUNITY/           # Community engagement, offline/online events
│   ├── events/                     # Kế hoạch event, Run-of-Show, checklist
│   ├── comms/                      # Zalo message, push notification, SMS template
│   └── content/                    # Social post, newsletter, Zalo OA content
│
├── 04. OPS_METRICS/                # Dashboard, SQL, data vận hành hàng ngày
│   ├── sql/                        # BigQuery queries: AR, FR, CPO, SLA
│   ├── dashboards/                 # Dashboard spec, layout, config
│   └── raw-data/                   # CSV export từ Aira / BigQuery
│
├── 05. ANALYSIS_REPORTS/         # Phân tích chuyên sâu, báo cáo định kỳ
│   ├── monthly/                    # Monthly performance report
│   ├── root-cause/                 # RCA: AR drop, supply shock, fraud investigation
│   └── unit-economics/             # CPO breakdown, EPH/RPH, LTV/CAC analysis
│
├── 06. COMPETITIVE_INTEL/          # Thông tin đối thủ (Grab, Be, XanhSM, SPX, GHN)
│   ├── battlecards/                # Battlecard từng đối thủ (strengths, counters)
│   ├── monitoring/                 # Weekly intel snapshot, signal log
│   └── war-gaming/                 # Scenario analysis, competitor response model
│
└── 07. TEAM_MANAGEMENT/            # Quản lý subteam DM, đào tạo, hiệu suất
    ├── training/                   # Training materials, SOP, onboarding
    ├── 1on1/                       # 1:1 notes, coaching logs
    └── performance/                # Performance review, OKR assignment
```

---

## 📁 File Index — Đầy Đủ

### 01. STRATEGY_PLANNING

#### `ahabenefits/`
| File | Mô tả |
|------|-------|
| `2026-05-ahabenefits-points-flow.md` | Points flow diagram & logic (markdown) |
| `2026-05-ahabenefits-points-flow.html` | Points flow — bản HTML tương tác |
| `2026-05-ahabenefits-proposal.html` | Proposal chính thức AhaBenefits |

#### `driver-journey/`
| File | Mô tả |
|------|-------|
| `2026-05-driver-journey-framework.md` | Framework Driver Journey v3 (markdown) |
| `2026-05-driver-journey-framework.html` | Framework — bản HTML |
| `2026-05-driver-lifecycle-journey.md` | Full lifecycle deep-dive (68KB) |
| `2026-05-driver-lifecycle-journey.html` | Lifecycle — bản HTML tương tác (gồm KPI Nhi, Weekly Health, Execution Roadmap by Milestone) |
| `2026-05-driver-journey-summary.md` | **One-pager tóm tắt** — Journey 2 giai đoạn, KPI Nhi (monthly), Weekly Health, Next Actions theo PIC (Ops/Product/PA) |
| `2026-05-driver-journey-summary.html` | One-pager — bản HTML dark theme (6 section: Vấn đề · Journey · KPI · Weekly Health · Next Actions · Scope) |
| `2026-06-driver-journey-milestones.md` | **Driver Journey v4.0 — 5 Phase × 25 Milestones** gắn Ranking Params v2.0 |
| `2026-06-driver-journey-proposal.md` | **PROPOSAL SCR format** — Situation/Complication/Resolution + Cohort Retention Baseline Jan 2025–Apr 2026 |
| `2026-06-driver-journey-proposal.html` | HTML report tương tác — dark theme, sidebar nav, Timeline SVG, Cohort heatmap |
| `2026-06-driver-journey-presenter-guide.html` | Presenter guide — talking points, objection handling, 3 closing asks |

#### `driver-ranking/`
| File | Mô tả |
|------|-------|
| `2026-05-driver-ranking-params.md` | Ranking params spec (markdown) |
| `2026-05-driver-ranking-params.html` | Ranking params — bản HTML (sheet chi tiết 9 mục) |
| `2026-05-driver-ranking-diagram.html` | Sơ đồ tổng quan 1 trang (card flow) — dùng để present |
| `2026-05-driver-ranking-layer-benefits.html` | Layer benefits visualization |
| `2026-05-driver-ranking-finalized.html` | Finalized ranking system |
| `2026-05-driver-ranking-priority-registration.md` | Priority registration spec |
| `2026-05-driver-ranking-priority-registration.html` | Priority registration — bản HTML |
| `2026-05-driver-ranking-ahabenefits-combined.docx` | Combined ranking + AhaBenefits (.docx) |
| `2-2026-05-driver-ranking-ahabenefits-combined.docx` | Phiên bản v2 combined doc |

#### `ev-transition/`
| File | Mô tả |
|------|-------|
| `2026-05-ev-charging-financial-model.html` | **Financial model EV charging** — CAPEX/OPEX/IRR/NPV, 3 loại trạm, 4 business model, EVN tariff 2025 |

#### `okr/`
| File | Mô tả |
|------|-------|
| `2026-q2-dm-team-okr.md` | OKR Q2 2026 — DM Team (đầy đủ) |
| `2026-q2-okr-dm-internal.md` | OKR Q2 internal — full KR breakdown |
| `2026-q2-okr-dm-internal.xlsx` | OKR tracking spreadsheet |
| `OKR Q2-2026 - DM Team (Khanh Le).xlsx` | OKR gốc từ leadership |

#### `team-restructure/`
| File | Mô tả |
|------|-------|
| `2026-06-driver-restructure-kickoff.md` | Kickoff doc tái cơ cấu (markdown) |
| `2026-06-driver-restructure-kickoff.docx` | Kickoff doc — bản Word full |
| `2026-06-driver-restructure-kickoff_Format_Dep.docx` | Phiên bản format đẹp cho Dep |

#### `docs/`
| File | Mô tả |
|------|-------|
| `Ahamove_FT_Driver_Pool_PRD.docx` | PRD: Full-time Driver Pool |
| `Supply Strategy 2026 - Internal.docx` | Supply strategy document (internal) |

#### Root của `01. STRATEGY_PLANNING/`
| File | Mô tả |
|------|-------|
| `2026-06-driver-journey-milestones.html` | Milestones HTML standalone (77KB) |
| `2026-06-open-source-repos-application.md` | Tài liệu chiến lược ứng dụng open-source repositories vào tối ưu vận hành |
| `2026-11-high-star-github-repos-strategic-guide.md` | **Tổng hợp 20 GitHub Repositories số sao cao (High-Star)** theo 4 trụ cột chiến lược (Data/DuckDB, Decision Science/Lifelines, AI Agent/MCP/MarkItDown, Automation/Crawl4AI) cho Ahamove & Pulu Workspace |
| `2027-supply-strategy-driver-specialization.md` | **v1.0 Brand Vision** — Twin Specialized Fleets (Bulky Baga Pro & COD Champion), Virtual COD Overdraft tiers, FinTech T0 luồng vận hành |
| `2026-10-driver-specialization-moat-strategy.md` | **v2.0 Data-Backed Proposal** — Pyramid Principle; 3 painpoints SQL-backed; Virtual COD Overdraft phân tầng; FinTech T0 Partner; G1-G6 roadmap Q4/2026→Q3/2027; RACI; Risk register |
| `2026-12-tet-2027-operation-plan-dashboard.html` | **HTML Operation Plan Dashboard Tết Đinh Mùi 2027** — Báo cáo tuần T2–CN, bộ lọc 4 vùng (NW/HAN/SGN/EXP), 12 ngày đỉnh volume, 5 phân khúc tài xế, Gantt 2027 & Action Plan |

---

### 02. CAMPAIGNS_PROJECTS

#### Root
| File | Mô tả |
|------|-------|
| `2026-04-baga-driver-slides.html` | Baga driver recruitment slides |
| `2026-05-ao-khi-campaign-plan.md` | Kế hoạch truyền thông 990 áo khỉ — 2 track: bán 800 áo 120k + tặng 190 áo |
| `2026-05-ao-khi-comms-drafts.md` | Draft nội dung post/push/Lark sẵn sàng gửi — 5 ngày Phase 2 |
| `2026-05-ao-khi-campaign-tracker.xlsx` | **Master tracker 6 sheets**: Plan, Nội dung, Form, Slot tracking, Track B EV, Checklist 31 items |
| `2026-05-ao-khi-gantt-plan.xlsx` | **Gantt-style plan 3 sheets**: Timeline 4 tuần, Phân tích SC/CN vs TL, Nội dung 5 bài |
| `2026-05-mar-weekly-w20.pptx` | Weekly review W20 presentation |
| `2026-11-dmx-2011-routing-plan.xlsx` | **ĐMX 20/11 (SGN, 30 TX cắm chốt, 721 đơn)** — 7 sheets: Tóm tắt, Kế hoạch theo giờ, Lịch tài xế, Chuyến chi tiết, Cụm phường, Danh sách đơn, Giả định |
| `2026-11-dmx-2911-routing-plan.xlsx` | **ĐMX 29/11 (SGN+HAN, 80 TX cắm chốt, 2.500 đơn)** — cùng cấu trúc 7 sheets |
| `2026-11-dmx-mega-sale-brief.html` | One-pager trình Điện máy xanh: 100% đội cắm chốt, phân bổ theo kho, lũy kế giao theo giờ, đề nghị phối hợp |
| `2026-11-dmx-mega-sale-routing-plan.xlsx` | *(Bản cũ — phương án Hybrid Team + Instant, đã thay bằng 2 file theo ngày)* |
| `create-form.gs` | Google Apps Script tạo form tự động |

#### `landing-pages/`
| File | Mô tả |
|------|-------|
| `2026-04-ahamove-selex-landing.html` | Landing page Selex EV campaign |
| `index.html` | Landing page index (mirror) |

---

### 04. OPS_METRICS

#### Root
| File | Mô tả |
|------|-------|
| `weekly-ops-dashboard.xlsx` | Dashboard vận hành tuần (master) |
| `copyweekly-ops-dashboard.xlsx` | Copy backup dashboard |
| `daily-ops-report-template.xlsx` | Template báo cáo ops hàng ngày |
| `bao_cao_operation_plan_tet_duong_den_tet_am_2027.md` | **Báo cáo phân tích lịch sử & Operation Plan Tết 2027 (Lark Docs)** — Phân tích tuần T2–CN, ngày đỉnh volume, 5 phân khúc tài xế & kế hoạch hành động |
| `2026-12-tet-2027-regional-ops-dashboard-v2.html` | **Dashboard Phân Tích Vận Hành Khu Vực V2 (HAN · SGN)** — 12 tuần tròn W1–W12 (8W Tết W5–W12), đồng bộ trục tuần/ngày HAN vs SGN, tách thang đo Volume/tỷ lệ & trọng tâm phân tích 4 tuần trước Tết (W8–W11) |
| `2026-12-tet-2027-regional-ops-plan.xlsx` | **Workbook Excel 7 Sheets Operation Plan Tết 2027 (HAN · SGN · EXP)** — Báo cáo tuần T2–CN, biểu đồ native Excel tách volume & tỷ lệ, chuỗi 90 ngày đồng bộ, phân khúc & kiểm định dữ liệu |
| `2026-12-tet-2027-regional-ops-dashboard-v2.xlsx` | **Dashboard Excel V2 Đồng Bộ HTML (HAN · SGN)** — Sheet `01_Dashboard_V2` 15 biểu đồ native so sánh song song HAN vs SGN trên 8W đầy đủ (W5–W12), trọng tâm đánh giá 4 tuần trước Tết (W8–W11) & Action Plan Timeline 2027 |

#### 🏷️ Tag Request Portal — Web App (3-Gate Approval + RBAC + SLA)
| File | Mô tả |
|------|-------|
| `Code.gs` | Backend Google Apps Script: state machine 3-gate (Lead → DM → QM), RBAC hardcode theo email (`ROLE_MAP`), SLA + `checkSLABreaches()` gửi email escalate. Target Sheet `1tsoIA...6xrE4` |
| `Index.html` | Web App UI **v2.1 (approve inline)**: 2 tab (Tạo Request / Master), gửi xong nhảy thẳng Master; mỗi dòng Master hiện nút phê duyệt theo state+role (Lead ✓ Duyệt inline · DM popup gán mã tag · QM inline status+Lưu), Từ chối mở popup lý do; filter chip "Cần tôi xử lý", badge quá hạn SLA, Live UI Editor (DM) |
| `UI_CONFIG.md` | File cấu hình text/nội dung UI + tài liệu state machine, ma trận RBAC, SLA keys (sửa rồi bảo AI đồng bộ vào code) |
| `DEPLOY_GUIDE.md` | **SOP triển khai**: deploy Web App (Execute as Me + Anyone within org), khởi tạo/migrate sheet, gắn trigger `checkSLABreaches`, checklist test 12 bước, xử lý sự cố |
| `2026-07-dm-qm-tag-request-manager.html` | **Bản DEMO offline** luồng 3-gate **approve inline** (2 tab, duyệt ngay trên dòng Master) — mock data + công tắc đổi role để preview UI từng vai trò (không ghi Sheet, không RBAC thật) |
| `2026-07-DM-QM-Tag-Management-System.xlsx` | Excel export cấu trúc sheet tag management |
| `export_0*_*.csv` | Snapshot CSV các sheet: requests, DM review, QM handover, tag dictionary |

#### `dashboards/`
| File | Mô tả |
|------|-------|
| `incentive_simulation_app.py` | App Streamlit giả lập incentive giờ cao điểm & tối ưu nguồn cung |
| `sgn_overview_dashboard.py` | SGN Ops Overview dashboard — live pull từ Google Sheet `SGN Overview` |
| `dmx_mega_sale_ops.py` | **ĐMX Mega Sale 20/11 & 29/11** — Streamlit + DuckDB: diễn biến theo giờ (thanh thời gian), sơ đồ cụm ước lượng quanh kho, đơn còn lại vs mốc 12h/14h, lịch tài xế, what-if (số TX/sức chở/phút giao/giờ đẩy đơn), Kế hoạch vs Thực tế (nạp CSV Ahamove). Data: `raw-data/dmx-mega-sale/orders.parquet` |
| `dmx_sim_engine.py` | Engine mô phỏng điều phối đội cắm chốt (dùng chung cho `dmx_mega_sale_ops.py`) |

#### `sql/`
| File | Mô tả |
|------|-------|
| `q1-active-trend-fixed.sql` | Query active driver trend Q1 |
| `q2-driver-monthly-activity.sql` | Query monthly activity breakdown |
| `q3-cohort-retention.sql` | Query cohort retention analysis |
| `q4-segment-transition.sql` | Query segment transition tracking |
| `churn-feature-mart.sql` | **Feature mart cho Churn Scoring Model** — label activity-gap (NEW 14d/OLD 30d), 12 features, tách cohort NEW/OLD |
| `2026-10-cod-balance-ar-fr-analysis.sql` | **3 queries phân tích AR/FR đơn COD/Transfer COD** — Q1: AR/FR đơn COD bị từ chối do thiếu tiền mặt × COD value block × Ranking; Q2: AR/FR đơn transfer_COD cần COD Balance × block × Ranking; Q3: Baseline AR/FR/CR toàn ranking để validate threshold SC≥95%/CN≥90% |

#### `raw-data/`
| File | Mô tả |
|------|-------|
| `Cancel 12.csv` | Raw cancel data tháng 12 |
| `Cancel 2_3.csv` | Raw cancel data tháng 2–3 |
| `active trend.xlsx` | Active driver trend export |
| `Analyze bấy bá - phần 2 - active.csv` | Active data phân tích dispatch (10MB) |
| `Analyze bấy bá - phần 2 - dispatch.csv` | Dispatch data phân tích (1.8MB) |
| `Analyze bấy bá - phần 2 - dispatch 2.csv` | Dispatch data v2 (1.8MB) |

---

### 05. ANALYSIS_REPORTS

#### Root
| File | Mô tả |
|------|-------|
| `2026-03-fuel-price-impact-analysis.xlsx` | Phân tích tác động giá xăng Q1 2026 |
| `2026-05-active-segment-trend.html` | Active driver segment trend analysis |
| `2026-05-analysis-fr-decline-dispatch-impact.html` | FR decline & dispatch impact analysis |
| `2026-05-biweekly-hod-report.md` | Bi-weekly HoD report template |
| `2026-05-fr-decline-all-services-analysis.html` | FR decline — full services breakdown |
| `2026-05-fr-decline-root-cause-analysis.html` | FR decline root cause analysis |
| `2026-06-pulu-smartflow-risk-assessment.md` | **Đánh giá rủi ro & đề xuất bảo mật/hiệu năng** hệ thống PuluSmartFlow |
| `2026-07-driver-churn-detection-data-design.md` | **Data design cho Churn Detection Framework** — label activity-gap, kiến trúc 3 bảng, 12 features, roadmap scoring model |
| `2026-09-driver-supply-monthly-analysis.xlsx` | **Phân tích supply 2025 vs 2026** từ metabase_driver_monthly_full — 6 sheets: Executive Summary, Monthly Flow (active/new/churn), YoY Cohort, Segmentation theo giờ, Newcomer vs Churn profile, YoY Summary gốc |
| `2026-11-duckdb-lifelines-driver-tiering-churn-poc.md` | **Báo cáo thực nghiệm DuckDB + Lifelines (Kaplan-Meier & Cox PH)** trên 191,338 dòng / 15,825 tài xế: Phân tích 4-Tier Restructuring, phát hiện điểm nghẽn 70.64% ngân sách thưởng ở T1 ("Sure Things") và điểm vàng Uplift (+9.36%p retention) ở T3/T4 |
| `data-spec-driver-analysis.html` | Data spec cho driver analysis queries |

---

### 06. COMPETITIVE_INTEL

#### Root
| File | Mô tả |
|------|-------|
#### `monitoring/`
| File | Mô tả |
|------|-------|
| `2026-09-14-weekly-market-brief.md` | Bản tin thị trường đầu tuần (07/09 - 14/09/2026): Làn sóng tài xế Grab 2 bánh đình công/tắt app (11/09), công đoàn California thắng lớn & DoorDash Retail expansion |
| `2026-09-14-weekly-market-brief.html` | Bản HTML tương tác của bản tin vận hành & thị trường đầu tuần ngày 14/09 |
| `2026-08-llm-supply-strategy-brief.md` | Tóm tắt meeting T6 với MT: LLM (Lalamove) đã vượt AHM (Ent&SME, HCM 71%), chiến lược oversupply+giá rẻ, call-to-action Supply 2W/4W |
| `2026-06-22-weekly-market-brief.md` | BẢN TIN VẬN HÀNH & THỊ TRƯỜNG ĐẦU TUẦN (16/06 - 22/06/2026) |
| `2026-06-22-weekly-market-brief.html` | Bản HTML tương tác của Bản tin thị trường đầu tuần 22/06 |
| `2026-06-22-competitor-intel-report.md` | Báo cáo giám sát cạnh tranh ngày 22/06: ShopeeFood tuyển dụng mạnh, Uber thâu tóm Getir |
| `2026-06-22-competitor-intel-report.html` | Bản HTML tương tác của báo cáo giám sát cạnh tranh ngày 22/06 |
| `2026-06-21-competitor-intel-report.md` | Báo cáo giám sát cạnh tranh ngày 21/06: ShopeeFood campaign siêu sale, Uber liên minh Robotaxi, DoorDash mở rộng Grocery |
| `2026-06-21-competitor-intel-report.html` | Bản HTML tương tác của báo cáo giám sát cạnh tranh ngày 21/06 |
| `2026-06-20-competitor-intel-report.md` | Báo cáo giám sát cạnh tranh ngày 20/06: ShopeeFood siêu sale 21/6, DoorDash tung Summer of DashPass |
| `2026-06-20-competitor-intel-report.html` | Bản HTML tương tác của báo cáo giám sát cạnh tranh ngày 20/06 |
| `2026-06-19-competitor-intel-report.md` | Báo cáo giám sát cạnh tranh ngày 19/06: GSM thay CEO (Nguyễn Văn Thanh rời ghế) & DoorDash gặp sự cố |
| `2026-06-19-competitor-intel-report.html` | Bản HTML tương tác của báo cáo giám sát cạnh tranh ngày 19/06 |
| `2026-06-18-competitor-intel-report.md` | Báo cáo giám sát cạnh tranh ngày 18/06: Uber tập trung Robotaxi & Be kết hợp B2B y tế |
| `2026-06-18-competitor-intel-report.html` | Bản HTML tương tác của báo cáo giám sát cạnh tranh ngày 18/06 |
| `2026-06-17-competitor-intel-report.md` | Báo cáo giám sát cạnh tranh ngày 17/06: GSM ký Taxi Quê Lụa, GrabBenefits & Be Group EV lobby |
| `2026-06-17-competitor-intel-report.html` | Bản HTML tương tác của báo cáo giám sát cạnh tranh ngày 17/06 |
| `2026-06-16-competitor-intel-report.md` | Báo cáo giám sát cạnh tranh ngày 16/06: GSM thay CEO toàn cầu & Be Group PR campaign |
| `2026-06-16-competitor-intel-report.html` | Bản HTML tương tác của báo cáo giám sát cạnh tranh ngày 16/06 |
| `2026-06-16-weekly-market-brief.md` | Bản tin vận hành & thị trường đầu tuần ngày 16/06: Grab EV, XanhSM thắt chặt P&L, luật ILO mới |
| `2026-06-16-weekly-market-brief.html` | Bản HTML tương tác của bản tin vận hành & thị trường đầu tuần ngày 16/06 |

---

### 07. TEAM_MANAGEMENT

#### Root
| File | Mô tả |
|------|-------|
| `2026-05-claude-guide-for-team.md` | Hướng dẫn Claude AI toàn diện cho team (người chưa biết gì) |
| `2026-05-claude-guide-for-team.pdf` | Bản PDF để share |
| `2026-05-claude-complete-training-guide.html` | Complete training guide — HTML format |
| `2026-05-claude-training-presenter-guide.html` | Presenter guide cho buổi training Claude |
| `2026-05-pulu-workspace-architecture-guide.html` | Hướng dẫn kiến trúc workspace Pulu-workspace |
| `2026-06-dm-org-chart-raci.html` | Org chart & RACI matrix DM team |
| `2026-06-nhi-scope-new-driver.html` | Scope tuyển dụng tài xế mới (Nhi) |
| `2026-06-new-dashboard-sop.md` | SOP quy trình xây dựng Dashboard mới bằng DuckDB & Streamlit |
| `2026-Q2-DM-OKR-assignment.xlsx` | OKR assignment từng member DM team |
| `dm-weekly-review-template.pptx` | Template weekly review DM team |
| `gen_pdf.py` | Script tạo PDF từ markdown |

---

## 🤖 Sub-Agents (`/.claude/agents/`)

| Agent | File | Kích hoạt khi |
|-------|------|---------------|
| SQL Data Analyst | `sql-analyst.md` | Cần query AR, FR, CPO, Active Drivers... |
| Report Writer | `report-writer.md` | Có data → viết báo cáo Lark Docs |
| Competitive Intel | `competitive-intel.md` | Phân tích Grab, Be, XanhSM |
| Driver Comms Writer | `driver-comms.md` | Viết thông báo/script cho tài xế |
| Landing Page Builder | `landing-page-builder.md` | Tạo landing page HTML |
| Content Writer | `content-writer.md` | Caption, blog, LinkedIn, script vlog |
| Event Planner | `event-planner.md` | Lên kế hoạch event offline/online |
| Meeting Prep | `meeting-prep.md` | Chuẩn bị trước cuộc họp quan trọng |
| Weekly Review | `weekly-review.md` | Review cuối tuần + plan tuần tới |

---

## ▶️ Chạy Dashboard Local

```bash
streamlit run "output/Ahamove/04. OPS_METRICS/dashboards/incentive_simulation_app.py" --server.port 8501
```

```bash
streamlit run "output/Ahamove/04. OPS_METRICS/dashboards/sgn_overview_dashboard.py" --server.port 8501
```

---

## 📄 Templates (`output/templates/`)

| File | Mô tả |
| ---- | ----- |
| `ahamove-weekly-perf-mau2.html` | Mẫu 2 — Weekly Performance Dashboard. Scrollable HTML report, 5 sections: Sản lượng/AR/FR, GSV migration, Tỷ trọng ghép, OTR trend, OTR heatmap theo mức ghép. Brand Ahamove, SVG charts thuần, self-contained. |

---

*Last updated: 2026-06-30 | Scanned by Claude Code*
