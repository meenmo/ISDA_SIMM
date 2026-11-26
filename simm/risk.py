"""Net CRIF risk factors and calculate margin for each risk class of one product."""

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache, partial
from math import isfinite, sqrt

import numpy as np
import polars as pl

from .aggregation import across_buckets, bucket_margin, curvature_margin, rates_margin
from .calibration import RISK_TYPE_CLASSES

_CREDIT = ("CreditQ", "CreditNonQ")
_VOL_TYPES = {
    "Risk_IRVol",
    "Risk_InflationVol",
    "Risk_FXVol",
    "Risk_CreditVol",
    "Risk_CreditVolNonQ",
    "Risk_EquityVol",
    "Risk_CommodityVol",
}
_COLUMNS = ["RiskType", "Qualifier", "Bucket", "Label1", "Label2", "AmountUSD"]


@lru_cache(maxsize=256)
def _curvature_scale(tenor, calendar_days):
    days = float(tenor[:-1]) * {"w": 7, "m": 365 / 12, "y": 365}[tenor[-1]]
    if days <= 0:
        raise ValueError(f"Expected a positive option expiry, got {tenor!r}")
    return 0.5 * min(1.0, calendar_days / days)


def _concentration(net, threshold):
    return max(1.0, sqrt(abs(net) / threshold))


def _bucket_number(value):
    if isinstance(value, str) and value.strip().lower() == "residual":
        return 0
    if value is None:
        raise ValueError("A bucketed risk sensitivity must have a Bucket")
    number = float(value)
    if not number.is_integer() or number < 0:
        raise ValueError(f"Invalid SIMM bucket {value!r}")
    return int(number)


def _net_factors(crif):
    # Only include dimensions that identify independent factors for this risk type.
    # Option expiries must survive initial netting until curvature scaling is applied.
    groups = {}
    # Net raw trades in a columnar pass before dispatching distinct risk factors.
    if crif.is_empty():
        return groups
    schema = crif.schema
    dimensions = []
    for column in _COLUMNS[:-1]:
        expr = pl.col(column) if column in schema else pl.lit(None)
        if column in schema and schema[column].is_float():
            expr = expr.fill_nan(None)
        if column in ("Label1", "Label2"):
            expr = expr.cast(pl.String).fill_null("")
        dimensions.append(expr.alias(column))
    # A missing amount must invalidate the group even if other trades have an
    # amount. Polars sum would otherwise skip nulls and understate exposure.
    amount = pl.col("AmountUSD") if "AmountUSD" in schema else pl.lit(None)
    net = (
        crif.lazy()
        .filter(pl.col("RiskType").is_in(tuple(RISK_TYPE_CLASSES)))
        .select(
            *dimensions,
            amount.cast(pl.Float64, strict=False)
            .fill_null(float("nan"))
            .alias("AmountUSD"),
        )
        .group_by(_COLUMNS[:-1], maintain_order=True)
        .agg(pl.col("AmountUSD").sum())
        .collect()
    )
    for kind, name, bucket, tenor, label, amount in net.iter_rows():
        risk = RISK_TYPE_CLASSES[kind]
        vol = kind in _VOL_TYPES
        if name is None:
            raise ValueError("Risk sensitivities must have a Qualifier")
        name = str(name).strip()
        if not name:
            raise ValueError(f"Missing Qualifier for {kind}")
        tenor = (
            str(tenor).strip().lower()
            if vol or kind == "Risk_IRCurve" or risk in _CREDIT
            else ""
        )
        label = str(label).strip()
        if not isfinite(amount):
            raise ValueError(
                f"Risk sensitivities must have a finite AmountUSD for {kind} {name}"
            )
        if risk == "Rates":
            bucket = name.upper()
            if kind in ("Risk_Inflation", "Risk_InflationVol"):
                name = "Inf"
            elif kind == "Risk_XCcyBasis":
                name = "XCcy"
            else:
                name = label.casefold() if not vol else "IR"
            label = ""
        elif risk == "FX":
            bucket, label = 1, ""
            name = name.upper()
            if vol:
                if len(name) != 6:
                    raise ValueError(f"Expected two FX currency codes, got {name!r}")
                name = "".join(sorted((name[:3], name[3:])))
        elif kind == "Risk_BaseCorr":
            bucket, tenor, label = 1, "", ""
        else:
            bucket = _bucket_number(bucket)
            if risk not in _CREDIT:
                label = ""
        measure = (
            "BaseCorr" if kind == "Risk_BaseCorr" else ("Vega" if vol else "Delta")
        )
        by_bucket = groups.setdefault((risk, measure), {})
        factors = by_bucket.setdefault(bucket, {})
        key = (name, tenor, label)
        factors[key] = factors.get(key, 0.0) + amount
    return groups


@dataclass(frozen=True)
class _Bucket:
    margin: float
    net: float
    gross: float
    concentration: float = 1.0

    @classmethod
    def from_factors(cls, margin, values, concentration=1.0):
        return cls(margin, sum(values), sum(map(abs, values)), concentration)


def _combine(buckets, gamma, *, curvature=False, interest_rate=False):
    """Apply cross-bucket correlation to the regular buckets; add residual separately."""
    regular = [key for key in buckets if key != 0]
    values = [buckets[key] for key in regular]
    if callable(gamma):
        gamma = np.array(
            [[1.0 if i == j else gamma(i, j) for j in regular] for i in regular]
        )
    margin = across_buckets(
        [v.margin for v in values],
        [v.net for v in values],
        gamma**2 if curvature else gamma,
        [v.concentration for v in values] if interest_rate and not curvature else None,
    )
    if curvature:
        margin = curvature_margin(
            sum(v.net for v in values), sum(v.gross for v in values), margin
        )
    if 0 in buckets:
        r = buckets[0]
        margin += curvature_margin(r.net, r.gross, r.margin) if curvature else r.margin
    return margin


def _rates(buckets, measure, w):
    weighted, curves = {}, {}
    for currency, factors in buckets.items():
        threshold = w.concentration_threshold("Rates", measure, currency=currency)
        concentration = _concentration(
            sum(v for (name, _, _), v in factors.items() if name != "XCcy"), threshold
        )
        tenors, names, amounts = [], [], []
        curvature_factors = defaultdict(float)
        weights = (
            w.reg_vol_rw
            if currency in w.reg_vol_ccy_bucket
            else w.low_vol_rw
            if currency in w.low_vol_ccy_bucket
            else w.high_vol_rw
        )
        for (name, tenor, _), value in factors.items():
            vertex = name if name in ("Inf", "XCcy") else tenor
            tenors.append(vertex)
            names.append(name)
            if measure == "Vega":
                amounts.append(value * w.ir_vrw * concentration)
                curvature_factors[vertex] += value * _curvature_scale(
                    tenor, w.calendar_days
                )
            elif name == "XCcy":
                amounts.append(value * w.ccy_basis_swap_spread_rw)
            else:
                weight = w.inflation_rw if name == "Inf" else weights[tenor]
                amounts.append(value * weight * concentration)
        k = rates_margin(amounts, tenors, names if measure == "Delta" else None, w)
        weighted[currency] = _Bucket.from_factors(k, amounts, concentration)
        if measure == "Vega":
            cv = list(curvature_factors.values())
            k = rates_margin(cv, list(curvature_factors), None, w, curvature=True)
            curves[currency] = _Bucket.from_factors(k, cv)
    margin = _combine(weighted, w.ir_gamma_diff_ccy, interest_rate=True)
    curvature = (
        _combine(curves, w.ir_gamma_diff_ccy, curvature=True) / w.ir_hvr**2
        if curves
        else 0.0
    )
    return margin, curvature


def _fx(factors, measure, currency, w):
    def vol_group(ccy):
        return "High" if ccy in w.high_vol_currency_group else "Regular"

    groups, weighted, concentration = [], [], []
    if measure == "Delta":
        base = vol_group(currency)
        for (ccy, _, _), value in factors.items():
            if ccy == currency:
                continue
            group = vol_group(ccy)
            cr = _concentration(
                value, w.concentration_threshold("Risk_FX", "Delta", currency=ccy)
            )
            weighted.append(value * w.fx_rw[base][group] * cr)
            groups.append(int(group == "High"))
            concentration.append(cr)
        corr = w.fx_high_vol_corr if base == "High" else w.fx_reg_vol_corr
        matrix = [
            [corr[i][j] for j in ("Regular", "High")] for i in ("Regular", "High")
        ]
        return bucket_margin(weighted, matrix, concentration, groups=groups), 0.0

    exposures, curves = defaultdict(float), defaultdict(float)
    for (pair, tenor, _), amount in factors.items():
        sigma = w.sigma_multiplier * w.fx_rw[vol_group(pair[:3])][vol_group(pair[3:])]
        exposures[pair] += amount * sigma * w.fx_hvr
        curves[pair] += amount * sigma * _curvature_scale(tenor, w.calendar_days)
    for pair, value in exposures.items():
        cr = _concentration(
            value, w.concentration_threshold("Risk_FXVol", "Vega", currency=pair)
        )
        weighted.append(value * w.fx_vrw * cr)
        concentration.append(cr)
    cv = list(curves.values())
    k = bucket_margin(cv, w.fx_vega_corr**2)
    return (
        bucket_margin(weighted, w.fx_vega_corr, concentration),
        curvature_margin(sum(cv), sum(map(abs, cv)), k),
    )


def _credit_bucket(risk, bucket, factors, measure, w):
    by_issuer = defaultdict(float)
    for (issuer, _, _), value in factors.items():
        by_issuer[issuer] += value
    threshold = w.concentration_threshold(risk, measure, bucket=bucket)
    ratios = {
        issuer: _concentration(value, threshold) for issuer, value in by_issuer.items()
    }
    if measure == "Delta":
        weight = w.risk_weight(risk, bucket)
    else:
        weight = w.creditQ_vrw if risk == "CreditQ" else w.creditNonQ_vrw
    values, groups, concentration, cv = [], [], [], []
    for (issuer, tenor, label), value in factors.items():
        cr = ratios[issuer]
        values.append(value * weight * cr)
        groups.append(issuer if risk == "CreditQ" else label)
        concentration.append(cr)
        if measure == "Vega":
            cv.append(value * _curvature_scale(tenor, w.calendar_days))
    same, different, residual = (
        w.creditQ_corr if risk == "CreditQ" else w.creditNonQ_corr
    )[:3]
    if bucket == 0:
        different, same, groups = residual, None, None
    k = bucket_margin(
        values, different, concentration, groups=groups, same_group_rho=same
    )
    weighted = _Bucket.from_factors(k, values)
    if not cv:
        return weighted, None
    k = bucket_margin(
        cv,
        different**2,
        groups=groups,
        same_group_rho=same**2 if same is not None else None,
    )
    return weighted, _Bucket.from_factors(k, cv)


def _asset_bucket(risk, bucket, factors, measure, w):
    """Equity and commodity risk factors net across expiry after curvature scaling."""
    vol = measure == "Vega"
    delta_weight = w.risk_weight(risk, bucket)
    rho = w.intra_bucket_correlation(risk, bucket=bucket)
    threshold = w.concentration_threshold(risk, measure, bucket=bucket)
    if risk == "Equity":
        hvr, vrw = (
            w.equity_hvr,
            w.equity_vrw_bucket_12 if bucket == 12 else w.equity_vrw,
        )
    else:
        hvr, vrw = w.commodity_hvr, w.commodity_vrw
    exposures, curves = defaultdict(float), defaultdict(float)
    sigma = delta_weight * w.sigma_multiplier
    for (qualifier, tenor, _), amount in factors.items():
        exposures[qualifier] += amount * (sigma * hvr if vol else 1.0)
        if vol and not (risk == "Equity" and bucket == 12):
            curves[qualifier] += (
                amount * sigma * _curvature_scale(tenor, w.calendar_days)
            )
    weight = vrw if vol else delta_weight
    ratios = [_concentration(value, threshold) for value in exposures.values()]
    values = [value * weight * cr for value, cr in zip(exposures.values(), ratios)]
    weighted = _Bucket.from_factors(bucket_margin(values, rho, ratios), values)
    cv = list(curves.values())
    return weighted, _Bucket.from_factors(bucket_margin(cv, rho**2), cv) if cv else None


def risk_margins(crif, calculation_currency, calibration):
    """Calculate unrounded, USD-denominated risk measures for one product class."""
    w = calibration
    result = {
        risk: dict.fromkeys(("Delta", "Vega", "Curvature"), 0.0)
        for risk in dict.fromkeys(RISK_TYPE_CLASSES.values())
    }
    result["CreditQ"]["BaseCorr"] = 0.0
    for (risk, measure), buckets in _net_factors(crif).items():
        if measure == "BaseCorr":
            values = [v * w.base_corr_weight for v in buckets[1].values()]
            result[risk][measure] = bucket_margin(
                values, w.intra_bucket_correlation("Risk_BaseCorr")
            )
            continue
        if risk == "Rates":
            margin, curvature = _rates(buckets, measure, w)
        elif risk == "FX":
            margin, curvature = _fx(
                buckets[1], measure, calculation_currency.upper(), w
            )
        else:
            weighted, curves = {}, {}
            compute = _credit_bucket if risk in _CREDIT else _asset_bucket
            for bucket, factors in buckets.items():
                weighted[bucket], curve = compute(risk, bucket, factors, measure, w)
                if curve is not None:
                    curves[bucket] = curve
            gamma = partial(w.inter_bucket_correlation, risk)
            margin = _combine(weighted, gamma)
            curvature = _combine(curves, gamma, curvature=True) if curves else 0.0
        result[risk][measure] = margin
        if measure == "Vega":
            result[risk]["Curvature"] = curvature
    return result
