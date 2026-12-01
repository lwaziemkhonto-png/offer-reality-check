# Product Requirements Document (PRD) — Offer Reality Check

**Brand:** philldevoid (`PDV-OFC`)  
**Jurisdiction:** South Africa — SARS 2027 Tax Year (`1 March 2026 – 28 February 2027`) & Greater Johannesburg

---

## 1. Product Purpose
**Offer Reality Check** is a South African salary and cost-of-living intelligence application under the **philldevoid** brand. Its purpose is to eliminate financial guesswork when evaluating job offers by showing:
1. **Net Monthly Take-Home Pay** after SARS PAYE, UIF, pension/retirement contributions, and medical aid contributions.
2. **Money Remaining After Rent** across Greater Johannesburg locations (or against an exact custom rent).
3. **Side-by-Side Offer Comparison** between two competing job offers.

---

## 2. Target Users
- **Early-Career & Graduate Candidates:** Translating a first gross salary offer into actual monthly take-home cash and sustainable Johannesburg rent choices.
- **Mid-Career Job Switchers:** Comparing a current Johannesburg package (Offer A) against a new offer (Offer B) with different deductions or a different commute node.
- **Relocating Professionals:** Grounding housing expectations across Johannesburg corridors (*Sandton, Rosebank, Bryanston, Bedfordview, Fourways, Midrand, Braamfontein, Randburg, Roodepoort*).

---

## 3. Functional Requirements

| ID | Capability | Specification |
| :--- | :--- | :--- |
| **FR-01** | **Gross Salary Input** | Accept gross salary as **Monthly (`ZAR/month`)** or **Annual (`ZAR/year`)**. |
| **FR-02** | **Taxpayer Age Profile** | Accept taxpayer age (`18–100`, default `30`) to apply Primary, Secondary (`65+`), and Tertiary (`75+`) SARS rebates. |
| **FR-03** | **Employment Deductions** | Accept employee pension contribution (`% of gross` or fixed monthly `ZAR`), optional employer pension contribution, employee medical aid contribution (`ZAR/month`), optional employer medical aid subsidy (`ZAR/month`), and number of medical scheme beneficiaries (`0–15`). |
| **FR-04** | **Statutory Tax & UIF Engine** | Compute Section 11F retirement tax shield (`min(27.5% of remuneration, R 430,000/yr)`), taxable income, progressive gross tax, age rebates, Section 6A medical tax credits, net PAYE, and employee UIF (`1%` capped at `R 177.12/month`). |
| **FR-05** | **Johannesburg Area & Rent Selection** | Allow selecting any supported Greater Johannesburg area and unit tier (`Bachelor / Studio`, `1-Bedroom Apartment`, `2-Bedroom Apartment`) displaying published market ranges and source attribution, or entering an exact custom monthly rent. |
| **FR-06** | **Post-Rent Position** | Calculate **Money Remaining After Rent** (`Net Take-Home − Monthly Rent`), **Rent-to-Net Ratio (%)**, **Rent-to-Gross Ratio (%)**, and `30%` recommended rent ceiling. |
| **FR-07** | **Functional Plotly Charts** | Render a Gross-to-Post-Rent **Plotly Waterfall** chart on Single Offer and a **Plotly Grouped Bar** comparison chart on Compare Two Offers, styled strictly to `philldevoid` rules. |
| **FR-08** | **Structured Ledger Tables** | Render itemised monthly and annual payslip + rent ledgers using `pandas.DataFrame`. |
| **FR-09** | **Two-Offer Comparison** | Compare Offer A and Offer B side by side across Gross Pay, Total Deductions, Net Take-Home Pay, Rent, and Money Remaining After Rent. |
| **FR-10** | **Citations & Assumptions** | Expose active SARS 2027 tables, Johannesburg rental data sources, capture dates, and explicit assumptions directly in the UI. |

---

## 4. Non-Functional & Engineering Principles
- **`Decimal` Precision:** All monetary calculations in `src/` use `decimal.Decimal` (`ROUND_HALF_UP` to `0.01`), never binary `float`.
- **Strict Separation:** Zero tax or financial arithmetic inside `app.py`; all logic resides in reusable functions in `src/`.
- **philldevoid Brand Compliance:** Intentional brutalism, light surfaces (`#FFFFFF`, `#F5F5F5`), blue primary accent (`#0055FF`), black (`#0A0A0A`) and grey supporting colours, zero brown or green anywhere.
- **No Invented Figures:** Every tax parameter and rental benchmark is versioned in `data/` and cited in `docs/SOURCES.md`.
