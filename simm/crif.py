"""Polars input boundary for CRIF portfolios."""

import sys

import polars as pl

from .calibration import RISK_TYPE_CLASSES

PRODUCT_CLASSES = ("RatesFX", "Credit", "Equity", "Commodity")
PRODUCT_CLASS_NAMES = {name.casefold(): name for name in PRODUCT_CLASSES}
_NON_SENSITIVITIES = {
    "PV",
    "Notional",
    "Param_AddOnFixedAmount",
    "Param_AddOnNotionalFactor",
    "Param_ProductClassMultiplier",
}


def read_crif(source):
    """Read a CSV path or binary stream, preserving identifiers and bucket labels as text."""
    return pl.read_csv(
        source, infer_schema=False, schema_overrides={"AmountUSD": pl.Float64}
    )


def as_frame(frame):
    """Materialize a Polars frame once at the public calculation boundary."""
    if isinstance(frame, pl.DataFrame):
        return frame
    if isinstance(frame, pl.LazyFrame):
        return frame.collect()

    # Older callers can supply an existing pandas frame. This conversion needs
    # neither an installed Arrow library nor a pandas import in the engine.
    pandas = sys.modules.get("pandas")
    if pandas is not None and isinstance(frame, pandas.DataFrame):
        columns = {
            name: series.astype(object).where(series.notna(), None).tolist()
            for name, series in frame.items()
        }
        return pl.from_dict(columns, strict=False)

    raise TypeError("CRIF input must be a Polars DataFrame or LazyFrame")


def risk_frame(crif):
    """Select SIMM records and reject unsupported risk types before aggregation."""
    frame = as_frame(crif)
    if "IMModel" in frame.columns:
        # A Schedule notional is not a SIMM add-on. Parameter records may have a blank model.
        model = pl.col("IMModel").cast(pl.String).str.strip_chars().str.to_uppercase()
        frame = frame.filter(model.fill_null("") != "SCHEDULE")
    if "RiskType" not in frame.columns:
        raise ValueError("CRIF input must contain RiskType")
    kinds = set(frame.get_column("RiskType").unique())
    unknown = kinds.difference(RISK_TYPE_CLASSES, _NON_SENSITIVITIES)
    if unknown:
        raise ValueError(
            f"Unknown CRIF RiskType: {', '.join(sorted(map(repr, unknown)))}"
        )
    return frame


def portfolio_frame(crif):
    """Canonicalize the SIMM product classes used to partition a netting set."""
    frame = risk_frame(crif)
    sensitivities = pl.col("RiskType").is_in(tuple(RISK_TYPE_CLASSES))
    if "ProductClass" not in frame.columns:
        if frame.select(sensitivities.any()).item():
            raise ValueError("SIMM sensitivities must have a ProductClass")
        return frame.with_columns(pl.lit(None, dtype=pl.String).alias("ProductClass"))

    product = pl.col("ProductClass")
    names = frame.select(product.filter(sensitivities).unique()).to_series()
    replacements = {}
    for name in names:
        if name is None or not str(name).strip():
            raise ValueError("SIMM sensitivities must have a ProductClass")
        canonical = PRODUCT_CLASS_NAMES.get(str(name).strip().casefold())
        if canonical is None:
            raise ValueError(
                f"Unknown SIMM ProductClass {name!r}; expected one of {PRODUCT_CLASSES}"
            )
        if name != canonical:
            replacements[name] = canonical
    if replacements:
        frame = frame.with_columns(product.cast(pl.String).replace(replacements))
    return frame
