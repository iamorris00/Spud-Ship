"""Constants and helpers shared by every generator module. All depths: metres, from KB."""
from __future__ import annotations

import zlib

import numpy as np

WELL_ID = "SW-1"
WELL_NAME = "SW-1 (synthetic well)"
LICENCE = "CC-BY-4.0"
BANNER = "SYNTHETIC DATA. NOT A REAL WELL. No real company, field or measurement is represented."

# Datum. Every depth in every file is measured from KB unless a column says otherwise.
KB_ELEV_M = 42.0          # kelly bushing above mean sea level
GL_ELEV_M = 36.0          # ground level above mean sea level (KB is 6.0 m above GL)
DEPTH_REFERENCE = "KB"

BIT_M = 0.2159            # 8 1/2 in bit, m
SHOE_MD = 1900.0          # 9 5/8 in casing shoe; the 8 1/2 in section starts here
TD_MD = 3000.0
STEP_M = 0.2              # open-hole log sample spacing, m
NULL_LAS = -999.25

# Open-hole curves: mnemonic -> (SI unit as stored, LAS unit string, decimals, description)
CURVES = {
    "GR": ("gAPI", "GAPI", 2, "Gamma ray"),
    "RHOB": ("kg/m3", "K/M3", 1, "Bulk density (kg/m3, 2650 = 2.65 g/cm3)"),
    "NPHI": ("v/v", "V/V", 4, "Neutron porosity, limestone matrix, fraction (not percent)"),
    "RT": ("ohm.m", "OHMM", 3, "True (deep) resistivity"),
    "RXO": ("ohm.m", "OHMM", 3, "Flushed-zone (shallow) resistivity"),
    "DT": ("us/m", "US/M", 2, "Compressional slowness (us/m, 1 us/ft = 3.2808 us/m)"),
    "CALI": ("m", "M", 4, "Caliper, hole diameter (bit size 0.2159 m = 8 1/2 in)"),
}


def rng_for(seed: int, name: str) -> np.random.Generator:
    """Independent, reproducible stream per named component, so changing one never shifts another."""
    return np.random.default_rng(np.random.SeedSequence([int(seed), zlib.crc32(name.encode())]))


def boxcar(x: np.ndarray, window_m: float, step_m: float = STEP_M) -> np.ndarray:
    """Moving average along depth (a crude tool vertical response); edges padded with the end value."""
    n = max(1, int(round(window_m / step_m)))
    if n % 2 == 0:
        n += 1
    if n == 1:
        return x.copy()
    pad = n // 2
    return np.convolve(np.pad(x, pad, mode="edge"), np.ones(n) / n, mode="valid")


def smooth_noise(rng: np.random.Generator, n: int, corr_m: float, step_m: float = STEP_M) -> np.ndarray:
    """Zero-mean, unit-variance noise with a correlation length of about corr_m."""
    w = max(1, int(round(corr_m / step_m)))
    x = rng.standard_normal(n + 6 * w)
    y = boxcar(boxcar(x, w * step_m, step_m), w * step_m, step_m)[3 * w:3 * w + n]
    return y / y.std()
