"""Find the readout time T from recordings of an object with known length, moving up and down."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class ReadoutFit:
    T: float          # readout time (s)
    T_se: float       # standard error of T
    scale: float      # value of the line at v = 0 (1.0 if the px/mm scale is right)
    scale_se: float
    r2: float
    slope: float
    intercept: float


def fit_readout(vm, ratio, H: int) -> ReadoutFit:
    """Least-squares fit of   R = s * (1 + (T/H) * vm)   =   s + (s*T/H) * vm.

    vm     measured speeds of the runs (px/s, signed)
    ratio  R = measured length / true length for each run, using the px/mm you *assumed*
    s      scale error of that px/mm (1.0 if it is exactly right); it is the height of the line at vm = 0

    A wrong px/mm scales the whole line, so the slope alone is s*T/H. The readout time is therefore
    T = slope * H / intercept  (not slope * H). Standard errors use the delta method.
    """
    x = np.asarray(vm, float)
    y = np.asarray(ratio, float)
    n = len(x)
    A = np.vstack([x, np.ones(n)]).T
    (slope, intercept), *_ = np.linalg.lstsq(A, y, rcond=None)
    resid = y - (slope * x + intercept)
    s2 = float(resid @ resid) / max(n - 2, 1)
    cov = s2 * np.linalg.inv(A.T @ A)
    T = slope * H / intercept
    grad = np.array([H / intercept, -slope * H / intercept ** 2])      # dT/d(slope, intercept)
    T_se = float(np.sqrt(grad @ cov @ grad))
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - float(resid @ resid) / ss_tot if ss_tot > 0 else 1.0
    return ReadoutFit(T=float(T), T_se=T_se, scale=float(intercept), scale_se=float(np.sqrt(cov[1, 1])),
                      r2=r2, slope=float(slope), intercept=float(intercept))
