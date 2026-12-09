"""Hand-calculated ten-day benchmarks using sections D, G, H, K and L.

Public methodology sources for the parameters used below:
https://www.isda.org/a/hhkiE/ISDA-SIMM_v2.82512_PUBLIC.pdf
https://www.isda.org/a/ZYxiE/ISDA-SIMM_v2.92606_PUBLIC.pdf
"""

import unittest
from importlib.resources import files
from io import BytesIO
from math import sqrt

from simm import SIMM, read_crif


class ReferencePortfolioTests(unittest.TestCase):
    def test_bundled_example(self):
        with files("simm").joinpath("data", "crif.csv").open("rb") as sample:
            portfolio = SIMM(read_crif(sample), "USD", 1, version="2.8+2512")

        rates = (41 - 13) * 61
        fx = 73 * 7.4
        rates_fx = sqrt(rates**2 + fx**2 + 2 * 0.15 * rates * fx)
        expected = {
            "RatesFX": rates_fx,
            "Credit": 37 * 44,
            "Equity": 83 * 15,
            "Commodity": 47 * 22,
        }
        for product, margin in expected.items():
            with self.subTest(product=product):
                self.assertAlmostEqual(portfolio.simm_product(product), margin)
        self.assertEqual(portfolio.addon_margin(), 125)
        self.assertAlmostEqual(portfolio.simm, sum(expected.values()) + 125)

    def test_two_product_portfolio(self):
        crif = BytesIO(
            b"ProductClass,RiskType,Qualifier,Bucket,Label1,Label2,AmountUSD,CollectRegulations\n"
            b"Equity,Risk_Equity,Issuer-A,2,,,11,USPR\n"
            b"Equity,Risk_Equity,Issuer-B,2,,,-7,USPR\n"
            b"Equity,Risk_IRCurve,USD,,2w,OIS,3,USPR\n"
            b"Commodity,Risk_Commodity,Coal,1,,,-5,USPR\n"
            b",Notional,Option-A,,,,1200,USPR\n"
            b",Notional,Option-A,,,,-850,USPR\n"
            b",Param_AddOnNotionalFactor,Option-A,,,,2,USPR\n"
            b",Param_AddOnFixedAmount,,,,,20,ALL\n"
            b",Param_AddOnFixedAmount,,,,,95,ESA\n"
        )
        portfolio = read_crif(crif)
        # Equity bucket 2 weight and intra-bucket correlation, USD two-week
        # weight, and rates/equity correlation. All trades are below threshold.
        for version, equity_weight, equity_rho, rate_weight, cross_rho in [
            ("2.8+2512", 31, 0.17, 107, 0.11),
            ("2.9+2606", 33, 0.18, 100, 0.06),
        ]:
            with self.subTest(version=version):
                equity = equity_weight * sqrt(11**2 + 7**2 - 2 * equity_rho * 11 * 7)
                rates = 3 * rate_weight
                equity_product = sqrt(equity**2 + rates**2 + 2 * cross_rho * equity * rates)
                commodity_product = 5 * 22
                addon = 20 + 0.02 * (1200 + 850)
                eur_per_usd = 0.8
                result = SIMM(portfolio, "EUR", eur_per_usd, version=version)
                self.assertEqual(result.winning_regulation, "USPR")
                self.assertAlmostEqual(
                    result.simm_product("Equity"), equity_product * eur_per_usd
                )
                self.assertAlmostEqual(
                    result.simm_product("Commodity"), commodity_product * eur_per_usd
                )
                self.assertAlmostEqual(result.simm_components["AddOn"], addon * eur_per_usd)
                expected_total = (equity_product + commodity_product + addon) * eur_per_usd
                self.assertAlmostEqual(result.simm, expected_total)
