"""Compatibility wrappers around the NumPy aggregation functions."""

from simm.aggregation import bucket_margin, rates_margin
from simm.calibration import DEFAULT, RISK_CLASSES, RISK_TYPE_CLASSES

from . import list_credit_nonQ, list_creditQ, list_fx


def _validate_risk(risk_class):
    if risk_class not in RISK_TYPE_CLASSES and risk_class not in RISK_CLASSES:
        raise ValueError(f"Unknown SIMM risk class or RiskType: {risk_class!r}")


def _margin(risk, values, factors, bucket, index, weights, exponent):
    if risk in list_creditQ or risk in list_credit_nonQ:
        correlations = weights.creditQ_corr if risk in list_creditQ else weights.creditNonQ_corr
        same, different, residual = correlations[:3]
        if bucket in (0, "Residual") or (index is not None and all(i == "Res" for i in index)):
            return bucket_margin(values, residual**exponent, factors)
        groups = index if index is not None else [""] * len(values)
        return bucket_margin(values, different**exponent, factors, groups=groups, same_group_rho=same**exponent)
    rho = weights.fx_vega_corr if risk in list_fx else weights.rho(risk, bucket=bucket)
    return bucket_margin(values, rho**exponent, factors)


def k_delta(risk_class, list_WS, list_CR=None, bucket=None, tenor=None, index=None,
            calculation_currency="USD", weights=DEFAULT):
    _validate_risk(risk_class)
    if len(list_WS) < 2:
        return abs(float(list_WS[0])) if len(list_WS) else 0.0
    if risk_class == "Rates":
        return rates_margin(list_WS, tenor, index, weights)
    if risk_class in list_fx:
        high = weights.high_vol_currency_group
        table = weights.fx_high_vol_corr if calculation_currency in high else weights.fx_reg_vol_corr
        rho = [[table[a][b] for b in ("Regular", "High")] for a in ("Regular", "High")]
        return bucket_margin(list_WS, rho, list_CR, groups=[c in high for c in bucket])
    return _margin(risk_class, list_WS, list_CR, bucket, index, weights, 1)


def k_vega(risk_class, VR, VCR=None, bucket=None, index='', weights=DEFAULT):
    _validate_risk(risk_class)
    if len(VR) < 2:
        return abs(float(VR[0])) if len(VR) else 0.0
    if risk_class == "Rates":
        return rates_margin(VR, index, None, weights)
    groups = None if isinstance(index, str) and not index else index
    return _margin(risk_class, VR, VCR, bucket, groups, weights, 1)


def k_curvature(risk_class, CVR_list, bucket=None, index=None, weights=DEFAULT):
    _validate_risk(risk_class)
    if len(CVR_list) < 2:
        return abs(float(CVR_list[0])) if len(CVR_list) else 0.0
    if risk_class == "Rates":
        return rates_margin(CVR_list, index, None, weights, curvature=True)
    return _margin(risk_class, CVR_list, None, bucket, index, weights, 2)
