"""Layer-cake geological model and the noise-free petrophysical truth along the wellbore.

Twelve flat beds defined by TVD (from KB). Rock-physics rules (all documented in README):

  Archie       Rt  = a Rw / (phi^m Sw^n)         a=1, m=2, n=2, Rw=0.06 ohm.m at formation temperature
  Flushed zone Rxo = a Rmf / (phi^m Sxo^n)       Rmf=0.30 ohm.m, Sxo = Sw^0.25 (so Sxo=1 where Sw=1)
  Density      rhob = (1-Vsh)(rho_ma(1-phi) + phi rho_fxo) + Vsh rho_sh(z),  rho_fxo = Sxo rho_mf + (1-Sxo) rho_hc
  Neutron      nphi = (1-Vsh)(phi HI_fxo + matrix offset) + Vsh nphi_sh(z), HI_fxo = Sxo + (1-Sxo) HI_gas
  Sonic        dt   = (1-Vsh)((1-phi) dt_ma + phi dt_fxo) + Vsh dt_sh(z)      (Wyllie time average)
  Gamma ray    gr   = (1-Vsh) gr_clean + Vsh gr_shale

Shale beds take Rt from a compaction trend Rsh(z) instead of Archie. Sands are clean enough (Vsh <= 0.12)
that Archie is a fair approximation; it is exact by construction in `rt`.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .common import rng_for, smooth_noise

# Fluid and rock constants (SI)
RW, RMF = 0.06, 0.30                 # ohm.m
ARCHIE_A, ARCHIE_M, ARCHIE_N = 1.0, 2.0, 2.0
SXO_EXPONENT = 0.25                  # Sxo = Sw ** 0.25
RHO_MF, RHO_GAS = 1010.0, 250.0      # kg/m3 (filtrate; gas at reservoir conditions)
HI_GAS = 0.25                        # effective hydrogen index of gas incl. excavation effect
DT_FILTRATE, DT_GAS = 620.0, 900.0   # us/m
GR_SHALE = 118.0                     # gAPI
LITHS = ("shale", "sandstone", "limestone")
MATRIX = {  # clean-fraction matrix: rho kg/m3, dt us/m, neutron apparent offset (limestone scale), gr gAPI
    "sandstone": (2650.0, 182.0, -0.035, 30.0),
    "limestone": (2710.0, 156.0, 0.000, 18.0),
}


@dataclass(frozen=True)
class Bed:
    name: str
    lith: str          # shale | sandstone | limestone
    top_tvd: float     # m, from KB
    base_tvd: float
    phi: float         # effective porosity of the non-shale fraction, v/v
    vsh: float         # shale volume, v/v
    sw: float          # water saturation, v/v
    fluid: str         # water | gas
    rop_m_h: float     # nominal rate of penetration used by the drilling simulator
    note: str
    phi_sd: float = 0.012
    vsh_sd: float = 0.02
    sw_sd: float = 0.0


BEDS = [
    Bed("B01 Upper shale", "shale", 1750, 1930, 0.10, 0.93, 1.0, "water", 28, "Cased above 1900 m MD; compacting marine shale", 0.0, 0.025),
    Bed("B02 Marker limestone", "limestone", 1930, 1970, 0.06, 0.05, 1.0, "water", 12, "Tight, hard; ROP drops"),
    Bed("B03 Shale", "shale", 1970, 2060, 0.10, 0.92, 1.0, "water", 28, "Shale", 0.0, 0.025),
    Bed("B04 Tight sandstone", "sandstone", 2060, 2110, 0.11, 0.12, 1.0, "water", 22, "Cemented, wet, low porosity"),
    Bed("B05 Washout shale", "shale", 2110, 2200, 0.10, 0.94, 1.0, "water", 26, "Caving shale; washout planted at 2236-2246 m MD", 0.0, 0.025),
    Bed("B06 Gas sand", "sandstone", 2200, 2262, 0.24, 0.06, 0.25, "gas", 55, "Clean sandstone, gas to base (Sw 0.25); drilling break", 0.012, 0.015, 0.03),
    Bed("B07 Shale barrier", "shale", 2262, 2300, 0.10, 0.90, 1.0, "water", 28, "Seal between the gas and water sands", 0.0, 0.025),
    Bed("B08 Water sand", "sandstone", 2300, 2380, 0.25, 0.04, 1.0, "water", 42, "Clean wet sandstone: the injection target for the DTS test", 0.012, 0.015),
    Bed("B09 Thick shale", "shale", 2380, 2520, 0.10, 0.95, 1.0, "water", 25, "Thick shale", 0.0, 0.025),
    Bed("B10 Porous limestone", "limestone", 2520, 2610, 0.12, 0.03, 1.0, "water", 14, "Wet vuggy limestone"),
    Bed("B11 Shale", "shale", 2610, 2700, 0.10, 0.92, 1.0, "water", 24, "Shale", 0.0, 0.025),
    Bed("B12 Lower sandstone", "sandstone", 2700, 2900, 0.17, 0.10, 1.0, "water", 30, "Wet sandstone, silty"),
]
TOPS = np.array([b.top_tvd for b in BEDS])


def bed_index(tvd) -> np.ndarray:
    """Bed number (0-based) containing each TVD; clipped to the first and last bed."""
    return np.clip(np.searchsorted(TOPS, np.asarray(tvd), side="right") - 1, 0, len(BEDS) - 1)


def bed_md_ranges(traj) -> list[tuple[float, float]]:
    """(top MD, base MD) of each bed along this well."""
    return [(float(traj.md_at_tvd(b.top_tvd)), float(traj.md_at_tvd(b.base_tvd))) for b in BEDS]


def archie_rt(phi, sw, rw=RW):
    return ARCHIE_A * rw / (np.power(phi, ARCHIE_M) * np.power(sw, ARCHIE_N))


def archie_sw(rt, phi, rw=RW):
    """Water saturation inverted from Archie."""
    return np.sqrt(ARCHIE_A * rw / (np.power(phi, ARCHIE_M) * rt))


def true_properties(seed: int, tvd: np.ndarray) -> dict:
    """Noise-free petrophysical truth at each sample (what the tools would read in a perfect hole)."""
    rng = rng_for(seed, "geology")
    n = tvd.size
    idx = bed_index(tvd)
    col = lambda f: np.array([f(b) for b in BEDS])  # noqa: E731
    phi = col(lambda b: b.phi)[idx] + col(lambda b: b.phi_sd)[idx] * smooth_noise(rng, n, 3.0)
    vsh = col(lambda b: b.vsh)[idx] + col(lambda b: b.vsh_sd)[idx] * smooth_noise(rng, n, 4.0)
    sw = col(lambda b: b.sw)[idx] + col(lambda b: b.sw_sd)[idx] * smooth_noise(rng, n, 3.0)
    is_shale = col(lambda b: b.lith == "shale")[idx]
    lith_code = np.array([LITHS.index(b.lith) for b in BEDS])[idx]
    phi = np.clip(phi, 0.02, 0.40)
    vsh = np.clip(vsh, 0.0, 1.0)
    sw = np.clip(sw, 0.05, 1.0)

    sxo = sw ** SXO_EXPONENT
    rho_fxo = sxo * RHO_MF + (1 - sxo) * RHO_GAS
    hi_fxo = sxo + (1 - sxo) * HI_GAS
    dt_fxo = sxo * DT_FILTRATE + (1 - sxo) * DT_GAS
    rho_ma = np.where(lith_code == 2, MATRIX["limestone"][0], MATRIX["sandstone"][0])
    dt_ma = np.where(lith_code == 2, MATRIX["limestone"][1], MATRIX["sandstone"][1])
    nphi_off = np.where(lith_code == 2, MATRIX["limestone"][2], MATRIX["sandstone"][2])
    gr_clean = np.where(lith_code == 2, MATRIX["limestone"][3], MATRIX["sandstone"][3])

    # shale endpoints compact with depth
    rho_sh = np.clip(2400.0 + 0.18 * (tvd - 1750.0), None, 2650.0)
    nphi_sh = 0.34 - 0.0001 * (tvd - 1800.0)
    dt_sh = 300.0 - 0.06 * (tvd - 1800.0)
    rsh = (1.4 + 0.0011 * (tvd - 1750.0)) * (1.0 + 0.08 * smooth_noise(rng, n, 3.0))

    rhob = (1 - vsh) * (rho_ma * (1 - phi) + phi * rho_fxo) + vsh * rho_sh
    nphi = (1 - vsh) * (phi * hi_fxo + nphi_off) + vsh * nphi_sh
    dt = (1 - vsh) * ((1 - phi) * dt_ma + phi * dt_fxo) + vsh * dt_sh
    gr = (1 - vsh) * gr_clean + vsh * GR_SHALE
    rt = np.where(is_shale, rsh, archie_rt(phi, sw))
    rxo = np.where(is_shale, 0.9 * rsh, ARCHIE_A * RMF / (phi ** ARCHIE_M * sxo ** ARCHIE_N))
    return {
        "bed": idx, "lith_code": lith_code, "phi": phi, "vsh": vsh, "sw": sw, "sxo": sxo,
        "gr": gr, "rhob": rhob, "nphi": nphi, "dt": dt, "rt": rt, "rxo": rxo,
        "permeable": (~is_shale) & (phi > 0.10),
    }
