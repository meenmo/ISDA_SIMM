"""Compatibility helpers for the original risk-class margin API."""

import polars as pl

from simm.calibration import DEFAULT, RISK_TYPE_CLASSES
from simm.crif import risk_frame
from simm.risk import risk_margins

from . import dict_margin_by_risk_class


class MarginByRiskClass:
    def __init__(self, crif, calculation_currency, weights=DEFAULT):
        self.crif = risk_frame(crif)
        self.calculation_currency = calculation_currency
        self.weights = weights
        self.results = dict_margin_by_risk_class
        self.list_risk_types = (
            self.crif["RiskType"].unique(maintain_order=True).to_list()
        )

    def _measure(self, measure, rates=False):
        # Limit the work to the risk types used by this legacy entry point.
        if measure == "BaseCorr":
            kinds = ["Risk_BaseCorr"]
        else:
            kinds = [
                kind
                for kind, risk in RISK_TYPE_CLASSES.items()
                if (risk == "Rates") == rates
                and ("Vol" in kind) == (measure != "Delta")
                and kind != "Risk_BaseCorr"
            ]
        rows = self.crif.filter(pl.col("RiskType").is_in(kinds))
        values = risk_margins(rows, self.calculation_currency, self.weights)
        measures = list(self.results["Rates"])
        columns = {
            risk: [
                float(values[risk].get(name, 0.0) if name == measure else initial[name])
                for name in measures
            ]
            for risk, initial in self.results.items()
        }
        return pl.DataFrame({"Risk Measure": measures, **columns})

    def IRDeltaMargin(self):
        return self._measure("Delta", rates=True)

    def DeltaMargin(self):
        return self._measure("Delta")

    def IRVegaMargin(self):
        return self._measure("Vega", rates=True)

    def VegaMargin(self):
        return self._measure("Vega")

    def IRCurvatureMargin(self):
        return self._measure("Curvature", rates=True)

    def CurvatureMargin(self):
        return self._measure("Curvature")

    def BaseCorrMargin(self):
        return self._measure("BaseCorr")
