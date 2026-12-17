"""tools/processing/deconvolve.py -- the example's algorithm (Qt-free)."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter1d

__all__ = ["richardson_lucy", "sigma_in_steps"]

FWHM_PER_SIGMA = 2.0 * np.sqrt(2.0 * np.log(2.0))      # 2.3548


def sigma_in_steps(fwhm: float, axis_values) -> float:
    """A Gaussian's FWHM, in the axis's units, as a sigma in steps."""
    step = abs(float(axis_values[1]) - float(axis_values[0]))
    return fwhm / FWHM_PER_SIGMA / step


def richardson_lucy(image, sigma: float, axis: int = -1,
                    iterations: int = 20) -> np.ndarray:
    """Richardson-Lucy deconvolution along one axis by a Gaussian of
    ``sigma`` steps. After PyARPES, arpes/analysis/deconvolution.py
    (deconvolve_rl); written anew here, numpy only."""
    data = np.clip(np.nan_to_num(np.asarray(image, dtype=float)), 0.0, None)
    estimate = np.full_like(data, data.mean() if data.size else 0.0)
    for _ in range(int(iterations)):
        blurred = gaussian_filter1d(estimate, sigma, axis=axis, mode="nearest")
        ratio = data / np.maximum(blurred, 1e-12)
        estimate *= gaussian_filter1d(ratio, sigma, axis=axis, mode="nearest")
    return estimate
