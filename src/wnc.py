"""Compatibility names for the original weights-and-correlations module."""

from simm.calibration import CALIBRATIONS, DEFAULT, DEFAULT_VERSION, RISK_CLASSES, Calibration

PARAMETER_MODULES = CALIBRATIONS
RW, rho, gamma, T, psi = DEFAULT.RW, DEFAULT.rho, DEFAULT.gamma, DEFAULT.T, DEFAULT.psi
__all__ = ["Calibration", "DEFAULT", "DEFAULT_VERSION", "RW", "rho", "gamma", "T", "psi",
           *DEFAULT.parameters]


def __getattr__(name):
    return getattr(DEFAULT, name)
