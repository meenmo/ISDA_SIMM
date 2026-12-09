"""Regression tests with small, independently constructed CRIF portfolios."""

import unittest

import polars as pl

from simm import SIMM


def row(kind, amount, **fields):
    return {"RiskType": kind, "AmountUSD": amount, "ProductClass": None, **fields}


def equity(amount, **fields):
    return row(
        "Risk_Equity",
        amount,
        ProductClass="Equity",
        Qualifier="Example share",
        Bucket="6",
        **fields,
    )


def calculate(*rows, currency="USD", rate=1, **options):
    return SIMM(pl.from_dicts(rows), currency, rate, version="2.6", **options)


class PublicPortfolioTests(unittest.TestCase):
    def test_single_rates_factor_in_each_active_calibration(self):
        # Two trades at one USD 3y vertex net to 12.5 USD per basis point.
        # The published 3y delta weight is the only non-unit multiplier here.
        curve = {
            "ProductClass": "RatesFX",
            "Qualifier": "USD",
            "Label1": "3y",
            "Label2": "OIS",
        }
        trades = pl.from_dicts(
            [row("Risk_IRCurve", 20.0, **curve), row("Risk_IRCurve", -7.5, **curve)]
        )
        for version, days, weight in [
            ("2.6", 1, 18),
            ("2.6", 10, 64),
            ("2.8+2512", 10, 66),
            ("2.9+2606", 10, 54),
        ]:
            with self.subTest(version=version, days=days):
                result = SIMM(trades.lazy(), "USD", 1, version=version, mpor_days=days)
                self.assertAlmostEqual(result.simm, 12.5 * weight)
                self.assertEqual(result.simm_components["Delta"], result.simm)

    def test_default_calibration_is_v2_9_2606(self):
        curve = {"ProductClass": "RatesFX", "Qualifier": "USD", "Label1": "3y", "Label2": "OIS"}
        result = SIMM(pl.from_dicts([row("Risk_IRCurve", 12.5, **curve)]), "USD", 1)
        self.assertAlmostEqual(result.simm, 12.5 * 54)

    def test_notional_factors_apply_to_gross_amount_per_qualifier(self):
        result = calculate(
            row("Notional", 500.0, Qualifier="Desk A"),
            row("Notional", -450.0, Qualifier="Desk A"),
            row("Notional", -500.0, Qualifier="Desk B"),
            row("Param_AddOnNotionalFactor", 4.0, Qualifier="Desk A"),
            row("Param_AddOnNotionalFactor", 2.0, Qualifier="Desk B"),
        )
        self.assertEqual(result.simm, (500 + 450) * 0.04 + 500 * 0.02)
        self.assertEqual(result.addon_margin(), result.simm)

    def test_regulatory_winner_and_addons_in_calculation_currency(self):
        a, b = {"CollectRegulations": "CFTC"}, {"CollectRegulations": "JFSA"}
        result = calculate(
            equity(4.0, **a),
            row("Param_AddOnFixedAmount", 6.0, **a),
            row("Notional", -30.0, Qualifier="Desk A", **a),
            row("Notional", 10.0, Qualifier="Desk A", **a),
            row("Param_AddOnNotionalFactor", 5.0, Qualifier="Desk A", **a),
            row("Param_ProductClassMultiplier", 1.25, Qualifier="Equity", **a),
            row("Param_AddOnFixedAmount", 123.0, **b),
            currency="CHF",
            rate=0.8,
        )
        # CFTC has USD 100 base, USD 25 multiplier adjustment, USD 6 fixed
        # and USD 2 gross-notional add-on. JFSA has only USD 123.
        self.assertEqual(result.winning_regulation, "CFTC")
        self.assertAlmostEqual(result.simm, 133 * 0.8)
        self.assertAlmostEqual(result.addon_margin(), 8 * 0.8)
        self.assertAlmostEqual(result.simm_components["AddOn"], 33 * 0.8)
        self.assertEqual(result.simm_break_down["Add-On"].unique().to_list(), [26.4])
        self.assertEqual(
            result.simm_break_down["SIMM Total"].unique().to_list(), [106.4]
        )

    def test_equal_parameter_declarations_apply_once(self):
        factor = row("Param_AddOnNotionalFactor", 2.0, Qualifier="Desk A")
        multiplier = row("Param_ProductClassMultiplier", 1.5, Qualifier="Equity")
        result = calculate(
            equity(4.0),
            multiplier,
            multiplier,
            row("Notional", 900.0, Qualifier="Desk A"),
            factor,
            factor,
        )
        self.assertAlmostEqual(result.simm, 100 * 1.5 + 900 * 0.02)

    def test_fixed_only_needs_no_qualifier_or_product_class(self):
        crif = pl.DataFrame(
            {"RiskType": ["Param_AddOnFixedAmount"], "AmountUSD": [14.0]}
        )
        result = SIMM(crif, "USD", 1)
        self.assertEqual(result.simm, 14.0)
        self.assertEqual(result.addon_margin(), 14.0)
        self.assertEqual(result.simm_break_down["Add-On"].to_list(), [14.0])

    def test_winner_uses_unrounded_margin(self):
        result = calculate(
            row(
                "Param_AddOnFixedAmount", 1.001, Qualifier=None, CollectRegulations="AA"
            ),
            row(
                "Param_AddOnFixedAmount", 1.004, Qualifier=None, CollectRegulations="BB"
            ),
        )
        self.assertEqual(result.winning_regulation, "BB")
        self.assertAlmostEqual(result.addon_margin(), 1.004)
        self.assertEqual(result.simm_break_down["SIMM Total"].to_list(), [1.0])

    def test_qualifiers_on_addon_parameters_are_validated(self):
        for kind, qualifier in [
            ("Notional", None),
            ("Param_AddOnNotionalFactor", "  "),
            ("Param_ProductClassMultiplier", None),
            ("Param_ProductClassMultiplier", "Eqiuty"),
        ]:
            with (
                self.subTest(kind=kind, qualifier=qualifier),
                self.assertRaises(ValueError),
            ):
                calculate(equity(4.0), row(kind, 1.25, Qualifier=qualifier))

    def test_conflicting_or_invalid_parameters_raise(self):
        for kind, qualifier, numbers in [
            ("Param_AddOnNotionalFactor", "Desk A", [3.0, 5.0]),
            ("Param_AddOnNotionalFactor", "Desk A", [-0.5]),
            ("Param_ProductClassMultiplier", "Equity", [1.2, 1.3]),
            ("Param_ProductClassMultiplier", "Equity", [0.9]),
        ]:
            with (
                self.subTest(kind=kind, numbers=numbers),
                self.assertRaises(ValueError),
            ):
                calculate(
                    equity(4.0),
                    row("Notional", 40.0, Qualifier="Desk A"),
                    *(row(kind, n, Qualifier=qualifier) for n in numbers),
                )

    def test_nonfinite_and_missing_amounts_raise(self):
        for bad in (None, float("nan"), float("inf"), -float("inf")):
            for kind, qualifier in [
                ("Risk_Equity", "Example share"),
                ("Param_AddOnFixedAmount", None),
                ("Notional", "Desk A"),
                ("Param_AddOnNotionalFactor", "Desk A"),
                ("Param_ProductClassMultiplier", "Equity"),
            ]:
                with self.subTest(kind=kind, bad=bad), self.assertRaises(ValueError):
                    calculate(
                        equity(4.0),
                        row(
                            kind,
                            bad,
                            Qualifier=qualifier,
                            ProductClass="Equity" if kind == "Risk_Equity" else None,
                            Bucket="6",
                        ),
                    )

    def test_exchange_rate_must_be_finite_and_positive(self):
        for invalid in (0.0, -0.1, float("nan"), float("inf"), -float("inf")):
            with self.subTest(rate=invalid), self.assertRaises(ValueError):
                calculate(equity(4.0), currency="CHF", rate=invalid)

    def test_schedule_notional_and_pv_do_not_enter_simm_margin(self):
        result = calculate(
            equity(4.0, IMModel="SIMM"),
            row("Notional", -75.0, Qualifier="Desk A", IMModel="SIMM"),
            row("Notional", 500.0, Qualifier="Desk A", IMModel="Schedule"),
            row("Param_AddOnNotionalFactor", 4.0, Qualifier="Desk A"),
            row("PV", 350.0, ProductClass="Equity"),
        )
        self.assertEqual(result.simm, 4 * 25 + 75 * 0.04)

    def test_missing_product_class_or_unknown_sensitivity_raise(self):
        for invalid in [
            row("Risk_Equity", 4.0, Qualifier="Example share", Bucket="6"),
            row(
                "Risk_Equity",
                4.0,
                ProductClass=" ",
                Qualifier="Example share",
                Bucket="6",
            ),
            row(
                "Risk_Equitx",
                4.0,
                ProductClass="Equity",
                Qualifier="Example share",
                Bucket="6",
            ),
            row(
                "Risk_Equity",
                4.0,
                ProductClass="Eqiuty",
                Qualifier="Example share",
                Bucket="6",
            ),
        ]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                calculate(invalid)

    def test_regulation_column_absent_all_and_explicit_empty(self):
        for label in (None, float("nan"), "", "  ", "[]", "[ ]"):
            with self.subTest(label=label):
                result = calculate(equity(4.0, CollectRegulations=label))
                self.assertEqual(result.simm, 0.0)
                self.assertTrue(result.winning_crif.is_empty())
        for fields in ({}, {"CollectRegulations": "All"}):
            for mode, expected in [
                ("Total", 100.0),
                ("Segregated", 100.0),
                ("Unsegregated", 0.0),
            ]:
                with self.subTest(fields=fields, mode=mode):
                    self.assertEqual(
                        calculate(equity(4.0, **fields), calculation_mode=mode).simm,
                        expected,
                    )

    def test_mixed_regulations_include_all_and_exclude_blank(self):
        trades = [
            equity(4.0, CollectRegulations=" CFTC, JFSA "),
            equity(5.0, CollectRegulations="SEC-unseg"),
            equity(2.0, CollectRegulations="ALL"),
            equity(20.0, CollectRegulations="[]"),
        ]
        for mode, amount in [("Total", 7), ("Unsegregated", 7), ("Segregated", 6)]:
            with self.subTest(mode=mode):
                result = calculate(*trades, calculation_mode=mode)
                self.assertEqual(result.simm, 25 * amount)
                self.assertEqual(result.winning_crif.height, 2)
