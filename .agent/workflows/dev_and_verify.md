---
description: Run unit tests, validate JSON data files, and launch the Offer Reality Check Streamlit app
---

# Offer Reality Check — Dev & Verification Workflow

## 1. Set Up Virtual Environment (First Time)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Run the Automated Unit Test Suite
```bash
python3 -m unittest discover -s tests -v
```
Or, if `pytest` is installed in the active environment:
```bash
pytest -v
```

## 3. Update Annual SARS Tax Tables or Rent Estimates
1. Edit `data/tax_tables_2027.json` when the National Treasury / SARS Budget Speech announces new tax year brackets, rebates, Section 6A medical credits, or Section 11F caps.
2. Edit `data/rent_estimates.json` with updated quarterly PayProp / metro rental benchmarks.
3. Update boundary assertions in `tests/test_tax_engine.py` and `docs/SOURCES.md`, then re-run the test suite.

## 4. Launch Streamlit Locally
```bash
streamlit run app.py
```
