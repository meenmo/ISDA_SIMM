"""Command-line entry point for a CRIF portfolio."""

import argparse
from importlib.resources import files

import polars as pl

from .calibration import CALIBRATIONS, DEFAULT_VERSION
from .crif import read_crif
from .engine import MODES, SIMM


def main(argv=None):
    parser = argparse.ArgumentParser(description="Calculate SIMM initial margin from CRIF.")
    parser.add_argument("--file", help="CRIF CSV path (defaults to the bundled example)")
    parser.add_argument("--version", choices=sorted({v for v, _ in CALIBRATIONS}), default=DEFAULT_VERSION)
    parser.add_argument("--mpor-days", type=int, choices=(1, 10), default=10)
    parser.add_argument("--calculation-mode", choices=MODES, default="Total")
    args = parser.parse_args(argv)
    if (args.version, args.mpor_days) not in CALIBRATIONS:
        parser.error(f"No {args.mpor_days}-day calibration for SIMM {args.version}")

    if args.file:
        crif = read_crif(args.file)
    else:
        with files("simm").joinpath("data", "crif.csv").open("rb") as sample:
            crif = read_crif(sample)

    portfolio = SIMM(crif, "USD", 1, version=args.version, mpor_days=args.mpor_days,
                     calculation_mode=args.calculation_mode)
    print(portfolio.simm)
    # Use ASCII borders so redirected output also works on Windows code pages.
    with pl.Config(tbl_formatting="ASCII_FULL", tbl_rows=-1, tbl_cols=-1):
        print(portfolio.simm_break_down)
