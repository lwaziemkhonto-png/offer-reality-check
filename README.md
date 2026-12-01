# Offer Reality Check

A **philldevoid** product.

**Offer Reality Check** is a South African salary and Greater Johannesburg cost-of-living intelligence application. It calculates exact monthly net take-home pay under **SARS 2027 Tax Year (`1 March 2026 – 28 February 2027`)** rules and determines how much money remains after rent across Greater Johannesburg locations — for a single job offer or two competing offers side by side.

---

## Core Capabilities

- **Exact `Decimal` Statutory Engine (`src/tax_engine.py`, `src/salary_engine.py`):**
  - Progressive SARS 2026/2027 income tax brackets (`18%` to `45%` above `R 1,878,600`).
  - Primary (`R 17,820`), Secondary (`R 9,765` for `65+`), and Tertiary (`R 3,249` for `75+`) age rebates.
  - Section 11F retirement contribution tax deduction (`27.5%` of remuneration up to `R 430,000/year`).
  - Section 6A Medical Scheme Fees Tax Credits (`R 376` main member, `R 376` first dependant, `R 254` per additional dependant).
  - Employee UIF (`1%` capped at `R 17,712.00/month` = `R 177.12/month` max).
- **Greater Johannesburg Rental Intelligence (`data/rent_estimates.json`, `src/rent_data.py`):**
  - Cited rental benchmarks and published `min`–`max` asking bands across **Sandton, Rosebank, Bryanston, Bedfordview, Fourways, Midrand, Braamfontein, Randburg, and Roodepoort** (`Bachelor / Studio`, `1-Bedroom`, `2-Bedroom`), anchored alongside the Q2 2026 PayProp Gauteng average (`R 9,646/month`), plus custom monthly rent overrides.
- **Two-Offer Comparison & Parity Solver (`src/calculations.py`):**
  - Computes side-by-side deltas for Gross Pay, Deductions, Net Take-Home Pay, Rent, and Money Remaining After Rent, plus the exact **Parity Gross Salary** required in Offer B to match Offer A's post-rent cash.
- **Intentional-Brutalist Interface (`app.py`, `brand/BRAND_REFERENCE.md`):**
  - Built with Streamlit, Plotly (`Waterfall` & `Grouped Bar` charts), and Pandas ledgers adhering strictly to the **philldevoid** light surface + blue/black/white/grey design system.

---

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Automated Tests

```bash
pytest -v
# or using standard library unittest:
python3 -m unittest discover -s tests -v
```

---

## Documentation

- [BRAND_REFERENCE.md](brand/BRAND_REFERENCE.md) — `philldevoid` design philosophy and colour rules
- [PRODUCT_REQUIREMENTS.md](docs/PRODUCT_REQUIREMENTS.md) — Functional & non-functional requirements
- [CALCULATION_METHODOLOGY.md](docs/CALCULATION_METHODOLOGY.md) — Step-by-step SARS 2027 & `Decimal` math
- [USER_FLOWS.md](docs/USER_FLOWS.md) — User journey and screen architecture
- [TESTING_PLAN.md](docs/TESTING_PLAN.md) — Automated test coverage matrix
- [SOURCES.md](docs/SOURCES.md) — Official SARS & Johannesburg rental citations
