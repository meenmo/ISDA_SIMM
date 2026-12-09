"""Versioned SIMM parameter data and risk-factor lookups."""

import json
from functools import lru_cache
from importlib.resources import files
from math import inf, isfinite, sqrt
from statistics import NormalDist
from types import MappingProxyType


DEFAULT_VERSION = "2.8+2512"
TENORS = ("2w", "1m", "3m", "6m", "1y", "2y", "3y", "5y", "10y", "15y", "20y", "30y")
RISK_CLASSES = ("Rates", "CreditQ", "CreditNonQ", "Equity", "Commodity", "FX")
CALIBRATIONS = MappingProxyType({
    ("2.6", 1): "2.6-1d.json",
    ("2.6", 10): "2.6.json",
    (DEFAULT_VERSION, 10): "2.8+2512.json",
    ("2.9+2606", 10): "2.9+2606.json",
})
ARCHIVED_CALIBRATIONS = MappingProxyType({
    (version, 10): f"{version}.json"
    for version in ("2.3", "2.4", "2.5", "2.7", "2.8+2506")
})

# Data fields, engine parameter names and expected table shapes. The matrices
# use TENORS, RISK_CLASSES or ascending non-residual bucket number as their axes.
_FIELDS = {
    "risk_weights": {
        "rates_regular": ("reg_vol_rw", "tenors"),
        "rates_low": ("low_vol_rw", "tenors"),
        "rates_high": ("high_vol_rw", "tenors"),
        "inflation": ("inflation_rw", "number"),
        "cross_currency_basis": ("ccy_basis_swap_spread_rw", "number"),
        "rates_vega": ("ir_vrw", "number"),
        "credit_qualifying": ("creditQ_rw", "buckets_12_residual"),
        "credit_qualifying_vega": ("creditQ_vrw", "number"),
        "credit_base_correlation": ("base_corr_weight", "number"),
        "credit_non_qualifying": ("creiditNonQ_rw", "buckets_2_residual"),
        "credit_non_qualifying_vega": ("creditNonQ_vrw", "number"),
        "equity": ("equity_rw", "buckets_12_residual"),
        "equity_vega": ("equity_vrw", "number"),
        "equity_vega_bucket_12": ("equity_vrw_bucket_12", "number"),
        "commodity": ("commodity_rw", "buckets_17"),
        "commodity_vega": ("commodity_vrw", "number"),
        "fx": ("fx_rw", "fx_groups"),
        "fx_vega": ("fx_vrw", "number"),
    },
    "volatility_ratios": {
        "rates": ("ir_hvr", "number"),
        "equity": ("equity_hvr", "number"),
        "commodity": ("commodity_hvr", "number"),
        "fx": ("fx_hvr", "number"),
    },
    "correlations": {
        "rates_tenors": ("ir_corr", "matrix_12"),
        "rates_sub_curves": ("sub_curves_corr", "number"),
        "rates_inflation": ("inflation_corr", "number"),
        "rates_cross_currency_basis": ("ccy_basis_spread_corr", "number"),
        "rates_currencies": ("ir_gamma_diff_ccy", "number"),
        "credit_qualifying_within_bucket": ("creditQ_corr", "credit_qualifying_cases"),
        "credit_qualifying_across_buckets": ("creditQ_corr_non_res", "matrix_12"),
        "credit_non_qualifying_within_bucket": ("creditNonQ_corr", "credit_non_qualifying_cases"),
        "credit_non_qualifying_across_buckets": ("cr_gamma_diff_ccy", "number"),
        "equity_within_bucket": ("equity_corr", "buckets_12_residual"),
        "equity_across_buckets": ("equity_corr_non_res", "matrix_12"),
        "commodity_within_bucket": ("commodity_corr", "buckets_17"),
        "commodity_across_buckets": ("commodity_corr_non_res", "matrix_17"),
        "fx_regular_calculation_currency": ("fx_reg_vol_corr", "fx_groups"),
        "fx_high_calculation_currency": ("fx_high_vol_corr", "fx_groups"),
        "fx_vega": ("fx_vega_corr", "number"),
        "risk_classes": ("corr_params", "matrix_6"),
    },
    "currency_groups": {
        "rates_regular_volatility": ("reg_vol_ccy_bucket", "currencies"),
        "rates_low_volatility": ("low_vol_ccy_bucket", "currencies"),
        "fx_high_volatility": ("high_vol_currency_group", "currencies"),
        "fx_category_1": ("fx_category1", "currencies"),
        "fx_category_2": ("fx_category2", "currencies"),
    },
    "concentration_thresholds_usd_millions": {
        "rates_delta": ("ir_delta_CT", "currencies_default"),
        "rates_vega": ("ir_vega_CT", "currencies_default"),
        "credit_delta": ("credit_delta_CT", "credit_delta"),
        "credit_vega": ("credit_vega_CT", "credit_vega"),
        "equity_delta": ("equity_delta_CT", "buckets_12_residual"),
        "equity_vega": ("equity_vega_CT", "buckets_12_residual"),
        "commodity_delta": ("commodity_delta_CT", "buckets_17"),
        "commodity_vega": ("commodity_vega_CT", "buckets_17"),
        "fx_delta": ("fx_delta_CT", "fx_delta"),
        "fx_vega": ("fx_vega_CT", "fx_vega"),
    },
}

_FX_GROUPS = ("Regular", "High")
_CREDIT_CASES = {
    "credit_qualifying_cases": ("same_issuer", "different_issuer", "residual", "base_correlation"),
    "credit_non_qualifying_cases": ("same_group", "different_group", "residual"),
}
_BUCKET_KEYS = {
    "buckets_12_residual": tuple(range(13)),
    "buckets_2_residual": tuple(range(3)),
    "buckets_17": tuple(range(1, 18)),
}
_KEYS = {
    "tenors": TENORS,
    "credit_vega": ("Qualifying", "Non-Qualifying"),
    "fx_delta": ("Category1", "Category2", "Others"),
    "fx_vega": tuple(
        f"Category{i}-Category{j}" for i in range(1, 4) for j in range(i, 4)
    ),
}
# The preserved v2.7 source is asymmetric at these one-based pairs.
_ARCHIVED_ASYMMETRIES = {
    ("2.7", "rates_tenors"): {(2, 11), (2, 12)},
    ("2.7", "commodity_across_buckets"): {(4, 14), (5, 8), (6, 11), (6, 13)},
}


def _require_keys(value, keys, location):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise ValueError(f"Unexpected keys at {location}; expected {list(keys)}")


def _currency(value):
    return isinstance(value, str) and len(value) == 3 and value.isascii() and value.isalpha() and value.isupper()


def _parameter(value, shape, section, field, version):
    """Validate a field and normalize JSON keys and sequences for lookups."""
    location = f"{version}/{section}/{field}"

    def number(x):
        if type(x) not in (float, int) or not isfinite(x):
            raise ValueError(f"Expected a finite number at {location}")
        if section == "correlations":
            if not -1 <= x <= 1:
                raise ValueError(f"Correlation outside [-1, 1] at {location}")
        elif x <= 0:
            raise ValueError(f"Expected a positive parameter at {location}")
        return x

    if shape == "number":
        return number(value)
    if shape == "currencies":
        if not isinstance(value, list) or not all(map(_currency, value)) or len(set(value)) != len(value):
            raise ValueError(f"Invalid currency list at {location}")
        return tuple(value)
    if shape.startswith("matrix_"):
        n = int(shape.split("_")[1])
        if not isinstance(value, list) or len(value) != n or any(
            not isinstance(row, list) or len(row) != n for row in value
        ):
            raise ValueError(f"Expected a {n} by {n} correlation matrix at {location}")
        matrix = tuple(tuple(map(number, row)) for row in value)
        if any(matrix[i][i] != 1 for i in range(n)):
            raise ValueError(f"Expected unit diagonal at {location}")
        asymmetric = {(i + 1, j + 1) for i in range(n) for j in range(i + 1, n) if matrix[i][j] != matrix[j][i]}
        if asymmetric != _ARCHIVED_ASYMMETRIES.get((version, field), set()):
            raise ValueError(f"Unexpected asymmetric correlations at {location}: {asymmetric}")
        return matrix
    if shape == "fx_groups":
        _require_keys(value, _FX_GROUPS, location)
        for row in value.values():
            _require_keys(row, _FX_GROUPS, location)
        if value["High"]["Regular"] != value["Regular"]["High"]:
            raise ValueError(f"Asymmetric FX groups at {location}")
        return MappingProxyType({
            group: MappingProxyType({k: number(v) for k, v in row.items()}) for group, row in value.items()
        })
    if shape in _CREDIT_CASES:
        keys = _CREDIT_CASES[shape]
        _require_keys(value, keys, location)
        return tuple(number(value[key]) for key in keys)
    if shape == "credit_delta":
        _require_keys(value, _KEYS["credit_vega"], location)
        return MappingProxyType({
            category: _parameter(value[category], buckets, section, field, version)
            for category, buckets in (("Qualifying", "buckets_12_residual"), ("Non-Qualifying", "buckets_2_residual"))
        })
    if shape in _BUCKET_KEYS:
        keys = _BUCKET_KEYS[shape]
        _require_keys(value, [str(i) for i in keys], location)
        return MappingProxyType({i: number(value[str(i)]) for i in keys})
    if shape == "currencies_default":
        if not isinstance(value, dict) or "Others" not in value or not all(
            _currency(k) for k in value if k != "Others"
        ):
            raise ValueError(f"Invalid currency thresholds at {location}")
    else:
        _require_keys(value, _KEYS[shape], location)
    return MappingProxyType({k: number(v) for k, v in value.items()})


@lru_cache(maxsize=None)
def load_parameters(version=DEFAULT_VERSION, mpor_days=10):
    """Read immutable, validated parameters for an active or archived calibration."""
    key = (version, mpor_days)
    filename = CALIBRATIONS.get(key) or ARCHIVED_CALIBRATIONS.get(key)
    if filename is None:
        raise ValueError(f"Unknown SIMM calibration: version={version}, mpor_days={mpor_days}")
    resource = files("simm").joinpath("calibrations").joinpath(filename)
    document = json.loads(resource.read_text(encoding="utf-8"))
    if (document["version"], document["mpor_days"]) != key or document["schema_version"] != 1:
        raise ValueError(f"Invalid calibration identity or schema in {filename}")
    if not document.get("source_url", "").startswith("https://"):
        raise ValueError(f"Missing calibration provenance in {filename}")
    sections = document["parameters"]
    if mpor_days == 1:
        if document.get("inherits_mpor_days") != 10:
            raise ValueError(f"Expected ten-day base calibration for {filename}")
        # Reuse the parent's immutable tables. An override replaces a complete field.
        parameters = dict(load_parameters(version, 10))
        if sections.keys() - _FIELDS.keys():
            raise ValueError(f"Unknown calibration section in {filename}")
    else:
        if "inherits_mpor_days" in document:
            raise ValueError(f"Unexpected calibration inheritance in {filename}")
        _require_keys(sections, _FIELDS, filename)
        parameters = {}
    for section, fields in sections.items():
        definitions = _FIELDS[section]
        if mpor_days == 10:
            _require_keys(fields, definitions, f"{filename}/{section}")
        for field, value in fields.items():
            if field not in definitions:
                raise ValueError(f"Unknown calibration field {filename}/{section}/{field}")
            attribute, shape = definitions[field]
            parameters[attribute] = _parameter(value, shape, section, field, version)
    for first, second in (("reg_vol_ccy_bucket", "low_vol_ccy_bucket"), ("fx_category1", "fx_category2")):
        if set(parameters[first]) & set(parameters[second]):
            raise ValueError(f"Overlapping currency categories at {filename}/{first}/{second}")
    return MappingProxyType(parameters)


RISK_TYPE_CLASSES = MappingProxyType({
    "Risk_IRCurve": "Rates", "Risk_Inflation": "Rates", "Risk_XCcyBasis": "Rates",
    "Risk_IRVol": "Rates", "Risk_InflationVol": "Rates",
    "Risk_CreditQ": "CreditQ", "Risk_CreditVol": "CreditQ", "Risk_BaseCorr": "CreditQ",
    "Risk_CreditNonQ": "CreditNonQ", "Risk_CreditVolNonQ": "CreditNonQ",
    "Risk_Equity": "Equity", "Risk_EquityVol": "Equity",
    "Risk_Commodity": "Commodity", "Risk_CommodityVol": "Commodity",
    "Risk_FX": "FX", "Risk_FXVol": "FX",
})
_DELTA_WEIGHTS = {"CreditQ": "creditQ_rw", "CreditNonQ": "creiditNonQ_rw",
                  "Equity": "equity_rw", "Commodity": "commodity_rw"}
_BUCKET_CORRELATIONS = {"CreditQ": "creditQ_corr_non_res", "Equity": "equity_corr_non_res",
                        "Commodity": "commodity_corr_non_res"}


class Calibration:
    """Validated, version-specific SIMM tables and lookups for one margin horizon."""

    def __init__(self, version=DEFAULT_VERSION, mpor_days=10):
        if (version, mpor_days) not in CALIBRATIONS:
            raise ValueError(f"Unsupported SIMM calibration: version={version}, mpor_days={mpor_days}")
        self.parameters = load_parameters(version, mpor_days)
        self.version = version
        self.mpor_days = mpor_days
        self.calendar_days = 14 * mpor_days / 10
        self.sigma_multiplier = sqrt(365 / self.calendar_days) / NormalDist().inv_cdf(0.99)

    def __getattr__(self, name):
        try:
            return self.parameters[name]
        except KeyError:
            raise AttributeError(name) from None

    def __reduce__(self):
        return type(self), (self.version, self.mpor_days)

    def risk_weight(self, risk_class, bucket):
        """Look up the delta weight for a numbered or residual risk bucket."""
        risk = RISK_TYPE_CLASSES.get(risk_class, risk_class)
        return self.parameters[_DELTA_WEIGHTS[risk]][bucket]

    def intra_bucket_correlation(self, risk_class, index1=None, index2=None, bucket=None):
        risk = RISK_TYPE_CLASSES.get(risk_class, risk_class)
        if risk == "Rates":
            return self.ir_corr[TENORS.index(index1)][TENORS.index(index2)]
        if risk_class == "Risk_BaseCorr":
            return self.creditQ_corr[3]
        if risk in ("CreditQ", "CreditNonQ"):
            correlations = self.creditQ_corr if risk == "CreditQ" else self.creditNonQ_corr
            if "Res" in (index1, index2):
                return correlations[2]
            return correlations[0] if index1 == index2 else correlations[1]
        if risk == "Equity":
            return self.equity_corr[bucket]
        if risk == "Commodity":
            return self.commodity_corr[bucket]
        raise ValueError(f"No bucket correlation for {risk_class}")

    def inter_bucket_correlation(self, risk_class, bucket1=None, bucket2=None):
        risk = RISK_TYPE_CLASSES.get(risk_class, risk_class)
        if risk == "CreditNonQ":
            return self.cr_gamma_diff_ccy
        matrix = self.parameters[_BUCKET_CORRELATIONS[risk]]
        i, j = int(bucket1) - 1, int(bucket2) - 1
        if min(i, j) < 0:
            raise KeyError((bucket1, bucket2))
        return matrix[i][j]

    def fx_category(self, currency):
        if currency in self.fx_category1:
            return "Category1"
        if currency in self.fx_category2:
            return "Category2"
        return "Category3"

    def concentration_threshold(self, risk_class, type, currency=None, bucket=None):
        """Return the concentration threshold in USD. A one-day horizon disables concentration."""
        if type not in ("Delta", "Vega"):
            raise ValueError(f"Unknown risk measure: {type}")
        if self.mpor_days == 1:
            return inf
        delta = type == "Delta"
        risk = RISK_TYPE_CLASSES.get(risk_class, risk_class)
        if risk == "Rates":
            table = self.ir_delta_CT if delta else self.ir_vega_CT
            threshold = table.get(currency, table["Others"])
        elif risk in ("CreditQ", "CreditNonQ"):
            category = "Qualifying" if risk == "CreditQ" else "Non-Qualifying"
            threshold = self.credit_delta_CT[category][bucket] if delta else self.credit_vega_CT[category]
        elif risk == "Equity":
            threshold = (self.equity_delta_CT if delta else self.equity_vega_CT)[bucket]
        elif risk == "Commodity":
            threshold = (self.commodity_delta_CT if delta else self.commodity_vega_CT)[bucket]
        elif risk == "FX" and delta:
            threshold = self.fx_delta_CT.get(self.fx_category(currency), self.fx_delta_CT["Others"])
        elif risk == "FX":
            pair = sorted((self.fx_category(currency[:3]), self.fx_category(currency[3:])))
            threshold = self.fx_vega_CT["-".join(pair)]
        else:
            raise ValueError(f"Unknown risk class: {risk_class}")
        return threshold * 1_000_000

    def risk_class_correlation(self, risk_class1, risk_class2):
        return self.corr_params[RISK_CLASSES.index(risk_class1)][RISK_CLASSES.index(risk_class2)]

    RW = risk_weight
    rho = intra_bucket_correlation
    gamma = inter_bucket_correlation
    T = concentration_threshold
    psi = risk_class_correlation


DEFAULT = Calibration()
