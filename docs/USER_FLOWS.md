# User Journey & Phase 2 UI Architecture — Offer Reality Check

**Brand Authority:** `brand/BRAND_REFERENCE.md` (`philldevoid`)

---

## 1. Screen Inventory & Navigation Flow

```mermaid
flowchart LR
    S1["Screen 01: Landing / Calculator<br/>(Identity + Structured Offer & Rent Inputs)"] --> S2["Screen 02: Financial Results<br/>(2 Hero KPIs + 6 Component KPIs)"]
    S2 --> S3["Screen 03: Financial Breakdown<br/>(Waterfall, 100% Share Bar, Monthly/Annual Ledger, Live Formula Cards)"]
    S1 --> S4["Screen 04: Offer Comparison<br/>(Offer A vs Offer B, Net & Disposable Deltas, Data-Driven Recommendation)"]
```

---

## 2. Screen-by-Screen Composition

### Screen 01 — Landing / Calculator (`MODE 01` Left Rail on Desktop, Top Stack on Mobile)
- **Masthead (`PDVMasthead`):** `3px solid #0A0A0A` top border, `PHILLDEVOID // PDV-OFC` monospace kicker (`#0055FF`), uppercase `OFFER REALITY CHECK` display title, and active `SARS 2027 Tax Year` identifier.
- **Four Numbered Input Groups:**
  1. `01 // GROSS INCOME`: Frequency toggle (`Monthly` | `Annual` with automatic value preservation when switched), gross `ZAR` input, live annual/monthly echo, and `Clear to R 0` / `Example (R 45k)` controls.
  2. `02 // EMPLOYMENT CONTRIBUTIONS`: Basis selector (`% of Gross` | `Fixed Monthly ZAR` with automatic conversion) and employee pension contribution.
  3. `03 // MEDICAL AID & DEPENDANTS`: Monthly employee medical contribution (`ZAR`), registered beneficiaries stepper (`0–15`) with live SARS Section 6A credit readout, plus an optional expander for taxpayer age (`18–100`) and employer contributions.
  4. `04 // JOHANNESBURG LOCATION & RENT`: Greater Johannesburg location selector, apartment size selector, published market range & source card, and optional custom monthly rent override.

### Screen 02 — Financial Results (`01 // FINANCIAL RESULTS`)
- **Actual Financial Position Banner (`PDVPositionBanner`):** Plain-English summary with `4px solid #0055FF` left rule.
- **Two-Tier KPI Hierarchy (8 Analytical Outputs):**
  - *Hero Tier (`2` cards):* `01 // ESTIMATED NET SALARY` (`#0055FF`) and `02 // DISPOSABLE INCOME (AFTER RENT)` with factual rent-to-net tag (`<= 25% NET`, `<= 30% NET`, `30–40% NET`, `> 40% NET`, or `MONTHLY DEFICIT`).
  - *Component Tier (`3 × 2` grid):* `03 // GROSS MONTHLY INCOME`, `04 // ESTIMATED PAYE`, `05 // UIF CONTRIBUTION`, `06 // PENSION CONTRIBUTION`, `07 // MEDICAL AID`, and `08 // MONTHLY RENT`.

### Screen 03 — Financial Breakdown (`02 // FINANCIAL BREAKDOWN`)
- **Visual Salary Allocation:** Plotly Gross-to-Disposable `Waterfall` chart + `100%` horizontal stacked `% of Gross` bar.
- **Monthly vs. Annual Ledger:** `pandas.DataFrame` with `Line Item`, `% of Gross`, `Monthly (ZAR)`, and `Annual (ZAR)`.
- **Step-by-Step Calculation Explanations:** Four dynamic `PDVFormulaExplainer` cards substituted with the user's live `Decimal` values covering Taxable Income & Section 11F, SARS PAYE Bracket + Rebate + Section 6A Credits, UIF Ceiling, and Net & Disposable Income.

### Screen 04 — Offer Comparison (`MODE 02 // OFFER COMPARISON`)
- Symmetrical `Offer A` vs. `Offer B` input panels with one-click `Sync Offer A from Single Offer` and `Copy Offer A Inputs -> Offer B` actions.
- **Data-Driven Financial Recommendation Banner:** Evaluates strictly entered salaries, deductions, and rents across net income delta and rent-adjusted disposable income delta, with zero unsupported lifestyle assumptions.
- Three delta tiles (`Gross Income Difference`, `Net Income Difference`, `Rent-Adjusted Disposable Difference`), a comparative **Plotly Grouped Bar** chart (`Offer A` `#0A0A0A` vs `Offer B` `#0055FF`), and a side-by-side comparison matrix.
