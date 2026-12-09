# ISDA SIMM
This is an implementation of ISDA Standard Initial Margin Model (a.k.a. [ISDA SIMM™](https://www.isda.org/category/margin/isda-simm/)) version 2.3~2.9 to calculate the initial margin of uncleared over-the-counter derivatives in Python. The implementation is soley based on the official [ISDA SIMM Methodology Documents](https://www.isda.org/a/ZYxiE/ISDA-SIMM_v2.92606_PUBLIC.pdf).

비청산 장외파생상품 개시증거금 ISDA SIMM 산출 Python 엔진입니다

**Your contribution will be always welcomed!**


## Getting started

The package supports Python 3.10 or later. The development environment uses
Python 3.14, selected by `.python-version` when creating an environment with uv.
From the repository root, use a virtual environment and run
`python -m pip install -r requirements.txt`. This installs the package and the
NumPy and Polars versions specified in `pyproject.toml`.
Run `python -m simm` for the bundled example or supply your own CRIF file:

```sh
python -m simm --file portfolio.csv --version 2.6 --mpor-days 1
```

The default calibration is ten-day v2.8+2512. The engine also provides v2.6
(one or ten days) and v2.9+2606 (ten days). For CRIF with collection regulations,
`--calculation-mode` accepts `Total`, `Segregated`, or `Unsegregated`.

```python
from simm import SIMM, read_crif

crif = read_crif("portfolio.csv")
portfolio = SIMM(crif, "USD", 1, version="2.6", mpor_days=10)
print(portfolio.simm)
print(portfolio.simm_break_down)
```

Pass one netting set per calculation. The legacy `python -m main` command and
`from src.agg_margins import SIMM` import are also supported.

The third argument to `SIMM` is the number of calculation-currency units per USD.
For example, `SIMM(crif, "EUR", 0.8)` converts USD amounts to EUR at EUR 0.80
per USD. Fixed and gross-notional add-ons use the same rate. Product-class
multipliers are dimensionless and must be at least one.

When `CollectRegulations` is present, an empty entry (including `[]`) excludes
that row from collection. `ALL` includes a row in every applicable collection
regulation. Omitting the column lets the default calculation use the whole SIMM
portfolio. Rows marked `IMModel=Schedule` are excluded.

`read_crif` returns a Polars DataFrame and reads identifiers and bucket labels
as text. You can also pass a Polars DataFrame or LazyFrame to `SIMM`; a lazy
input is collected once when the calculation starts. Existing pandas DataFrames
are converted once on input. All reports, including `simm_break_down`, are
Polars DataFrames with ordinary named columns for product class, risk class,
and risk measure. For example, use
`portfolio.simm_break_down.filter(pl.col("Risk Measure") == "Delta")`
with `import polars as pl`. The calculation requires only Polars and NumPy.

## Engine and calibrations

- `simm/engine.py` selects the winning collection regulation, combines product
  margins and add-ons, and builds the Polars results table.
- `simm/risk.py` nets CRIF sensitivities into risk factors and calculates delta,
  vega, curvature, and credit base correlation.
- `simm/aggregation.py` implements the NumPy correlation calculations.
- `simm/calibrations/` contains versioned JSON files. Each identifies its source,
  horizon, and parameter groups. One-day v2.6 inherits the ten-day data and
  overrides horizon-specific parameters. `simm/calibration.py` validates these
  files and distinguishes selectable calibrations from historical data.

## Bundled example

The [seven-row example](simm/data/crif.csv) was written from scratch for this project.
Its issuer, index and commodity benchmark names are fictional, and all amounts were
chosen for illustration. The two USD five-year OIS sensitivities (+41 and −13)
net to +28. The RatesFX product also contains a EUR sensitivity of −73, expressed
in USD. A fixed USD 125 add-on applies once to the portfolio.

Running `python -m simm` with the default ten-day v2.8+2512 calibration gives
the following USD margins, rounded to cents.

| Product class or add-on | Margin (USD) |
| --- | ---: |
| Commodity | 1,034.00 |
| Credit | 1,628.00 |
| Equity | 1,245.00 |
| RatesFX | 1,867.05 |
| Add-on | 125.00 |
| **Total** | **5,899.05** |

## Verification

From a checkout with the package installed, run `python -m unittest discover -s tests`. The public suite uses synthetic portfolios, including mixed-product calculations derived independently from the published v2.8+2512 and v2.9+2606 methodologies. CI runs the tests against an installed wheel. Licensed ISDA benchmark files belong outside the checkout and are used separately for local verification.

## Licensing

The project code uses the [MIT license](LICENSE). ISDA publishes separate licensing terms for SIMM. Confirm the terms for your intended use or redistribution with ISDA. [ISDA SIMM licensing FAQ](https://www.isda.org/2021/04/08/isda-simm-licensing-faq/)
