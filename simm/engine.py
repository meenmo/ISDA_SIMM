"""Calculate portfolio margin and report the winning collection regulation."""

import numpy as np
import polars as pl

from .aggregation import correlated_margin
from .calibration import DEFAULT_VERSION, RISK_CLASSES, Calibration
from .crif import PRODUCT_CLASS_NAMES, portfolio_frame, risk_frame
from .risk import risk_margins

MEASURES = ("Delta", "Vega", "Curvature", "BaseCorr")
PRODUCT_INDEX = ["Product Class", "Risk Class", "SIMM_RiskClass", "Risk Measure"]
PRODUCT_SCHEMA = {
    "Product Class": pl.String,
    "Risk Class": pl.String,
    "SIMM_RiskClass": pl.Float64,
    "Risk Measure": pl.String,
    "SIMM_RiskMeasure": pl.Float64,
}
MODES = ("Total", "Segregated", "Unsegregated")


class SIMM:
    """Compute SIMM for a single netting set from a CRIF DataFrame.

    The default is ten-day v2.8+2512. AmountUSD supplies the sensitivities.
    The total, component margins and reporting table are available as
    `simm`, `simm_components` and `simm_break_down`.
    """

    def __init__(
        self,
        crif,
        calculation_currency,
        exchange_rate,
        *,
        version=DEFAULT_VERSION,
        mpor_days=10,
        calculation_mode="Total",
    ):
        if calculation_mode not in MODES:
            raise ValueError(f"calculation_mode must be one of {MODES}")
        self.crif = portfolio_frame(crif)
        self.calc_currency = calculation_currency
        try:
            self.exchange_rate = float(exchange_rate)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(
                "exchange_rate must be a finite positive USD conversion rate"
            ) from exc
        if (
            isinstance(exchange_rate, (bool, np.bool_))
            or not np.isfinite(self.exchange_rate)
            or self.exchange_rate <= 0
        ):
            raise ValueError(
                "exchange_rate must be a finite positive USD conversion rate"
            )
        self.weights = Calibration(version, mpor_days)
        self.calculation_mode = calculation_mode
        self.calculate_simm()

    def _regulatory_portfolios(self):
        if "CollectRegulations" not in self.crif.columns:
            if self.calculation_mode != "Unsegregated":
                yield None, self.crif
            return

        # Split each distinct label once. Raw CRIF rows retain their order and original labels.
        labels = self.crif["CollectRegulations"]
        if labels.dtype.is_float():
            labels = labels.fill_nan(None)
        labels = labels.cast(pl.String)
        memberships = (
            labels.unique()
            .to_frame()
            .with_columns(
                tags=pl.col("CollectRegulations")
                .str.to_uppercase()
                .str.split(",")
                .list.eval(pl.element().str.strip_chars().str.replace(r"^\[\s*\]$", ""))
            )
        )
        tokens = memberships.get_column("tags").explode().drop_nulls().unique()
        regulations = tokens.filter(~tokens.is_in(["", "ALL"])).sort()
        universal = pl.col("tags").list.contains("ALL")
        if not len(regulations) and self.calculation_mode != "Unsegregated":
            included = memberships.filter(universal).get_column("CollectRegulations")
            yield None, self.crif.filter(labels.is_in(included.implode()))
            return

        for regulation in regulations:
            unsegregated = regulation == "SEC-UNSEG"
            if self.calculation_mode == "Segregated" and unsegregated:
                continue
            if self.calculation_mode == "Unsegregated" and not unsegregated:
                continue
            included = memberships.filter(
                universal | pl.col("tags").list.contains(regulation)
            )
            mask = labels.is_in(included.get_column("CollectRegulations").implode())
            yield "SEC-unseg" if unsegregated else regulation, self.crif.filter(mask)

    def risk_class_margins(self, crif):
        return self._risk_class_margins(risk_frame(crif))

    def _risk_class_margins(self, crif):
        margins = risk_margins(crif, self.calc_currency, self.weights)
        if self.exchange_rate != 1:
            for measures in margins.values():
                for key in measures:
                    measures[key] *= self.exchange_rate
        return margins

    def _product_margins(self, risks):
        # Each column is a risk class in the calibration's correlation order.
        measures = np.array(
            [[risks[risk].get(m, 0.0) for risk in RISK_CLASSES] for m in MEASURES]
        )
        vectors = np.vstack([measures.sum(axis=0), measures])
        return correlated_margin(vectors, self.weights.corr_params)

    def _product_risks(self, product_class):
        product_class = PRODUCT_CLASS_NAMES.get(str(product_class).strip().casefold(), product_class)
        product = self.winning_crif.filter(pl.col("ProductClass") == product_class)
        return product_class, self._risk_class_margins(product)

    def simm_product(self, product_class):
        _, risks = self._product_risks(product_class)
        return float(self._product_margins(risks)[0])

    @staticmethod
    def _report_rows(product, risks):
        for risk_class, measures in risks.items():
            if any(measures.values()):
                total = sum(measures.values())
                for measure, value in measures.items():
                    yield product, risk_class, total, measure, value

    def results_product_class(self, product_class):
        product_class, risks = self._product_risks(product_class)
        rows = self._report_rows(product_class, risks)
        return (
            pl.DataFrame(rows, schema=PRODUCT_SCHEMA, orient="row")
            .with_columns(pl.col(pl.Float64).round(2))
            .sort(PRODUCT_INDEX)
        )

    def _addons(self, crif):
        """Return fixed and notional add-ons in calculation currency, plus dimensionless scales."""
        parameters = crif.filter(
            pl.col("RiskType").is_in(
                (
                    "Param_AddOnFixedAmount",
                    "Notional",
                    "Param_AddOnNotionalFactor",
                    "Param_ProductClassMultiplier",
                )
            )
        )
        if parameters.is_empty():
            return 0.0, {}
        if "AmountUSD" not in parameters.columns:
            raise ValueError("Each add-on or notional row must have a finite AmountUSD")
        if "Qualifier" not in parameters.columns:
            parameters = parameters.with_columns(
                pl.lit(None, dtype=pl.String).alias("Qualifier")
            )
        amount = pl.col("AmountUSD")
        risk_type = pl.col("RiskType")
        multiplier = risk_type == "Param_ProductClassMultiplier"
        factor = risk_type == "Param_AddOnNotionalFactor"
        qualifier = pl.col("Qualifier")
        if parameters.schema["Qualifier"].is_float():
            qualifier = qualifier.fill_nan(None)
        name = qualifier.cast(pl.String).str.strip_chars()
        product = name.str.to_lowercase().replace_strict(
            PRODUCT_CLASS_NAMES, default=None, return_dtype=pl.String
        )
        parameters = parameters.with_columns(
            amount.cast(pl.Float64, strict=False),
            pl.when(multiplier).then(product).otherwise(name).alias("Qualifier"),
        )
        qualifier = pl.col("Qualifier")
        finite, missing_name, invalid_multiplier, invalid_factor = parameters.select(
            amount.is_finite().fill_null(False).all().alias("finite"),
            ((factor | (risk_type == "Notional")) & (qualifier.fill_null("") == ""))
            .any()
            .alias("missing_name"),
            (multiplier & (qualifier.is_null() | (amount < 1.0)))
            .any()
            .alias("invalid_multiplier"),
            (factor & (amount < 0.0)).any().alias("invalid_factor"),
        ).row(0)
        if not finite:
            raise ValueError("Each add-on or notional row must have a finite AmountUSD")
        if missing_name:
            raise ValueError(
                "SIMM notionals and notional factors require a nonblank Qualifier"
            )
        if invalid_multiplier:
            raise ValueError(
                "A product-class multiplier requires a valid product class and a value of at least 1"
            )
        if invalid_factor:
            raise ValueError("A notional add-on factor must be nonnegative")
        # Factors are single parameter values per product within this regulation.
        # Notionals are separate trade amounts and contribute at their gross value.
        totals = parameters.group_by("Qualifier").agg(
            fixed=amount.filter(risk_type == "Param_AddOnFixedAmount").sum(),
            notional=amount.filter(risk_type == "Notional").abs().sum(),
            percent=amount.filter(factor).first(),
            multiplier=amount.filter(multiplier).first(),
            factor_count=amount.filter(factor).n_unique(),
            multiplier_count=amount.filter(multiplier).n_unique(),
        )
        conflicts = totals.filter(
            (pl.col("factor_count") > 1) | (pl.col("multiplier_count") > 1)
        )
        if not conflicts.is_empty():
            raise ValueError(
                f"Conflicting add-on parameters for qualifier {conflicts['Qualifier'][0]!r}"
            )
        notional_addon = pl.col("notional") * (pl.col("percent") / 100)
        fixed_and_notional = totals.select(
            pl.col("fixed").sum()
            + notional_addon.filter(pl.col("Qualifier").is_not_null()).sum()
        ).item()
        multipliers = totals.select("Qualifier", "multiplier").drop_nulls()
        return fixed_and_notional * self.exchange_rate, dict(multipliers.iter_rows())

    def addon_margin(self):
        """Return the winning portfolio's fixed and gross-notional add-ons in calculation currency."""
        return self._addons(self.winning_crif)[0]

    def _portfolio_margin(self, crif):
        add_on, multipliers = self._addons(crif)
        amounts = np.zeros(1 + len(MEASURES))
        records = []
        products = crif.filter(pl.col("ProductClass").is_not_null()).partition_by(
            "ProductClass", maintain_order=True, as_dict=True
        )
        for (product,), rows in products.items():
            risks = self._risk_class_margins(rows)
            margins = self._product_margins(risks)
            amounts += margins
            add_on += margins[0] * (multipliers.get(product, 1.0) - 1.0)
            records.extend(
                (*record, margins[0]) for record in self._report_rows(product, risks)
            )
        components = dict(zip(MEASURES, amounts[1:]))
        components["AddOn"] = add_on
        return amounts[0] + add_on, components, records

    def calculate_simm(self):
        best = None
        for regulation, portfolio in self._regulatory_portfolios():
            result = self._portfolio_margin(portfolio)
            if best is None or result[0] > best[0]:
                best = result
                winning_regulation, winning_crif = regulation, portfolio
        if best is None:
            winning_regulation, winning_crif = None, self.crif.clear()
            best = self._portfolio_margin(winning_crif)
        self.simm, self.simm_components, records = best
        self.winning_regulation, self.winning_crif = winning_regulation, winning_crif
        add_on = self.simm_components["AddOn"]
        schema = {**PRODUCT_SCHEMA, "SIMM_ProductClass": pl.Float64}
        if not records and add_on:
            records.append((None,) * len(schema))
        breakdown = pl.DataFrame(records, schema=schema, orient="row").with_columns(
            pl.lit(self.simm, dtype=pl.Float64).alias("SIMM Total")
        )
        index = ["SIMM Total", "Product Class", "SIMM_ProductClass", *PRODUCT_INDEX[1:]]
        if add_on:
            index.insert(1, "Add-On")
            breakdown = breakdown.with_columns(
                pl.lit(add_on, dtype=pl.Float64).alias("Add-On")
            )
        self.simm_break_down = (
            breakdown.select(*index, "SIMM_RiskMeasure")
            .with_columns(pl.col(pl.Float64).round(2))
            .sort(index)
        )
        return self.simm_break_down

    # Historical public method name.
    simm_risk_class = risk_class_margins
