"""SIMM correlation and concentration aggregation in float64."""

from statistics import NormalDist

import numpy as np

from .calibration import TENORS

_TENOR_INDEX = {tenor: index for index, tenor in enumerate(TENORS)}
_CURVATURE_QUANTILE = NormalDist().inv_cdf(0.995) ** 2 - 1


def _sqrt_variance(variance, absolute_sum):
    """Allow cancellation at the precision of the weighted quadratic form."""
    if np.any(variance < 0):
        tolerance = 64 * np.finfo(float).eps * np.square(absolute_sum)
        if np.any(variance < -tolerance):
            raise ValueError("SIMM correlations produced a negative variance")
        variance = np.maximum(variance, 0.0)
    return np.sqrt(variance)


def correlated_margin(values, correlation):
    """Return sqrt(v'Rv) for one vector or for each row of a matrix."""
    values = np.asarray(values, dtype=float)
    correlation = np.asarray(correlation, dtype=float)
    scale = np.max(np.abs(values), axis=-1, keepdims=True, initial=0.0)
    normalized = values / np.where(scale == 0, 1.0, scale)
    variance = np.einsum("...i,ij,...j->...", normalized, correlation, normalized)
    margin = _sqrt_variance(variance, np.abs(normalized).sum(axis=-1)) * scale[..., 0]
    return float(margin) if values.ndim == 1 else margin


def _concentration_variance(values, factors, groups=None):
    """Sum v_i v_j min(C_i,C_j)/max(C_i,C_j) within each group."""
    if factors is None or np.all(factors == factors[0]):
        if groups is None:
            return values.sum() ** 2
        totals = np.bincount(groups, weights=values)
        return totals @ totals

    # Sorted factors turn min(C_i,C_j)/max(C_i,C_j) into C_i/C_j for i <= j.
    # For B_i = sum_{j>=i} v_j C_i/C_j within a group, the quadratic form is
    # sum_i (1 - (C_{i-1}/C_i)^2) B_i^2, with C_0 = 0 at each group boundary.
    # Doubling the span of each suffix at each step keeps memory linear.
    order = np.argsort(factors) if groups is None else np.lexsort((factors, groups))
    factors = factors[order]
    suffix = values[order]
    groups = None if groups is None else groups[order]
    step = 1
    while step < len(values):
        ratio = (
            factors[:-step] / factors[step:]
            if groups is None
            else np.divide(
                factors[:-step],
                factors[step:],
                out=np.zeros(len(values) - step),
                where=groups[:-step] == groups[step:],
            )
        )
        suffix[:-step] += ratio * suffix[step:]
        step *= 2

    previous = np.zeros_like(factors)
    np.divide(
        factors[:-1],
        factors[1:],
        out=previous[1:],
        where=True if groups is None else groups[:-1] == groups[1:],
    )
    increments = (1.0 - previous) * (1.0 + previous)
    return np.dot(increments, suffix * suffix)


def bucket_margin(values, rho, concentration=None, *, groups=None, same_group_rho=None):
    """Aggregate weighted factors with scalar, credit issuer, or two-group FX correlations.

    A scalar rho applies to different factors. Credit supplies an additional
    same-group correlation. FX delta supplies a 2-by-2 table indexed by integer
    volatility group (regular=0, high=1). The self-correlation is always 1.
    """
    values = np.asarray(values, dtype=float)
    if values.size <= 1:
        return float(abs(values[0])) if values.size else 0.0
    scale = np.max(np.abs(values))
    if scale == 0:
        return 0.0
    values = values / scale
    factors = None if concentration is None else np.asarray(concentration, dtype=float)
    diagonal = values @ values
    whole = _concentration_variance(values, factors)

    if same_group_rho is not None:
        _, codes = np.unique(groups, return_inverse=True)
        within = _concentration_variance(values, factors, codes)
        variance = (
            (1 - same_group_rho) * diagonal
            + (same_group_rho - rho) * within
            + rho * whole
        )
    elif np.ndim(rho) == 0:
        variance = (1 - rho) * diagonal + rho * whole
    else:
        table = np.asarray(rho, dtype=float)
        codes = np.asarray(groups, dtype=int)
        between = table[0, 1]
        variance = between * whole
        for code in (0, 1):
            selected = codes == code
            local = values[selected]
            if local.size:
                within = _concentration_variance(
                    local, None if factors is None else factors[selected]
                )
                variance += (table[code, code] - between) * within + (
                    1 - table[code, code]
                ) * (local @ local)

    return float(scale * _sqrt_variance(variance, np.abs(values).sum()))


def rates_margin(values, tenors, curves, weights, *, curvature=False):
    """Aggregate a currency's curve vertices, inflation and cross-currency basis."""
    values = np.asarray(values, dtype=float)
    if values.size <= 1:
        return float(abs(values[0])) if values.size else 0.0
    scale = np.max(np.abs(values))
    if scale == 0:
        return 0.0
    values = values / scale
    tenors = np.asarray(tenors)
    is_inflation = tenors == "Inf"
    is_basis = tenors == "XCcy"
    regular = ~(is_inflation | is_basis)
    inflation = values[is_inflation].sum()
    basis = values[is_basis].sum()
    exponent = 2 if curvature else 1
    inflation_rho = weights.inflation_corr**exponent
    basis_rho = weights.ccy_basis_spread_corr**exponent
    variance = inflation**2 + basis**2 + 2 * basis_rho * inflation * basis

    if regular.any():
        matrix = np.asarray(weights.ir_corr, dtype=float) ** exponent
        tenor_ids = np.fromiter((_TENOR_INDEX[t] for t in tenors[regular]), dtype=int)
        amounts = values[regular]
        totals = np.bincount(tenor_ids, weights=amounts, minlength=len(TENORS))
        all_curves = totals @ matrix @ totals
        variance += 2 * totals.sum() * (inflation_rho * inflation + basis_rho * basis)
        if curves is None:
            variance += all_curves
        else:
            unique, ids = np.unique(np.asarray(curves)[regular], return_inverse=True)
            if len(unique) == 1:
                variance += all_curves
            else:
                # Factor the sub-curve correlation into a common tenor matrix
                # and independent copies of that same matrix for each curve.
                by_curve = np.bincount(
                    ids * len(TENORS) + tenor_ids,
                    weights=amounts,
                    minlength=len(unique) * len(TENORS),
                ).reshape(-1, len(TENORS))
                independent = np.einsum("ci,ij,cj->", by_curve, matrix, by_curve)
                phi = weights.sub_curves_corr**exponent
                variance += phi * all_curves + (1 - phi) * independent

    return float(scale * _sqrt_variance(variance, np.abs(values).sum()))


def across_buckets(margins, sums, gamma, concentration=None):
    """Combine bucket margins and signed sensitivities, capped per bucket at ±K."""
    margins = np.asarray(margins, dtype=float)
    if margins.size <= 1:
        return float(margins[0]) if margins.size else 0.0
    scale = np.max(margins)
    if scale == 0:
        return 0.0
    signed = np.clip(sums, -margins, margins) / scale
    margins = margins / scale
    factors = None if concentration is None else np.asarray(concentration, dtype=float)
    if np.ndim(gamma) == 0:
        covariance = (1 - gamma) * (signed @ signed) + gamma * _concentration_variance(
            signed, factors
        )
    else:
        correlation = np.array(gamma, dtype=float, copy=True)
        if factors is not None:
            correlation *= np.minimum.outer(factors, factors) / np.maximum.outer(
                factors, factors
            )
        np.fill_diagonal(correlation, 1.0)
        covariance = signed @ correlation @ signed
    # Replace the diagonal signed² in the quadratic form with K². Computing
    # (K-|S|)(K+|S|) avoids subtracting two nearly equal variances.
    adjustment = (margins - np.abs(signed)) @ (margins + np.abs(signed))
    return float(scale * _sqrt_variance(adjustment + covariance, margins.sum()))


def curvature_margin(total, absolute_total, k):
    """Apply the SIMM curvature multiplier and floor to aggregated exposures."""
    theta = min(total / absolute_total, 0.0) if absolute_total else 0.0
    multiplier = _CURVATURE_QUANTILE * (1 + theta) - theta
    return max(total + multiplier * k, 0.0)
