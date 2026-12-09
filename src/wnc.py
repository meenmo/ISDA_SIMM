"""Compatibility names for the original weights-and-correlations module."""

from Weights_and_Corr.v2_9_2606_4 import *
from . import (
    list_creditQ,
    list_credit_nonQ,
    list_equity,
    list_commodity,
    list_rates,
    list_fx,
    simm_tenor_list
    
)
from simm.calibration import CALIBRATIONS, DEFAULT, DEFAULT_VERSION, RISK_CLASSES, Calibration

PARAMETER_MODULES = CALIBRATIONS
RW, rho, gamma, T, psi = DEFAULT.RW, DEFAULT.rho, DEFAULT.gamma, DEFAULT.T, DEFAULT.psi
__all__ = ["Calibration", "DEFAULT", "DEFAULT_VERSION", "RW", "rho", "gamma", "T", "psi",
           *DEFAULT.parameters]


def __getattr__(name):
    return getattr(DEFAULT, name)
