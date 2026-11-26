"""Compatibility helpers for CRIF columns and tenor scaling."""

import math

import polars as pl

from simm.calibration import TENORS
from simm.crif import as_frame
from simm.risk import _bucket_number


def concentration_threshold(sum_s, T):
    return max(1.0, math.sqrt(abs(sum_s) / T))


def _present_values(crif, column):
    series = as_frame(crif).get_column(column)
    if series.dtype.is_float():
        series = series.fill_nan(None)
    return series.drop_nulls()


def sum_sensitivities(crif):
    return _present_values(crif, "AmountUSD").cast(pl.Float64).sum()


def tenor_list(crif):
    tenors = _present_values(crif, "Label1").cast(pl.String).str.to_lowercase()
    return tenors.filter(tenors.is_in(TENORS)).unique(maintain_order=True).to_list()


def unique_list(x, column=None):
    if isinstance(x, list):
        return list(dict.fromkeys(x))
    return as_frame(x).get_column(column).unique(maintain_order=True).to_list()


def currencyPair_list(crif):
    pairs = (
        _present_values(crif, "Qualifier").cast(pl.String).unique(maintain_order=True)
    )
    result = []
    seen = set()
    for pair in pairs:
        if len(pair) == 6:
            key = tuple(sorted((pair[:3], pair[3:])))
            if key not in seen:
                seen.add(key)
                result.append(pair)
    return result


def product_list(crif):
    return _present_values(crif, "ProductClass").unique(maintain_order=True).to_list()


def bucket_list(df):
    buckets = _present_values(df, "Bucket").unique(maintain_order=True)
    return list(dict.fromkeys(_bucket_number(value) for value in buckets))


def scaling_func(t, calendar_days=14):
    t = t.lower()
    if t == "2w":
        tenor_days = 14
    elif t.endswith("m"):
        tenor_days = (365 / 12) * float(t[:-1])
    elif t.endswith("y"):
        tenor_days = 365 * float(t[:-1])
    else:
        return None
    return 0.5 * min(1, calendar_days / tenor_days)
