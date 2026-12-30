"""
Reference implementation for SOLEIL ANTARES MBS A-1 angular scale calibration.

Target integration in ARPES-viewer (private repo):
  - Core logic (Qt-free): arpes_viewer/tools/processing/antares_angle_calib.py
    (re-exported by arpes_viewer/tools/processing/detector.py)
  - GUI step: arpes_viewer/ui/panels/detector.py (Tools -> Basic -> Detector corrections)
  - Scripting/Live API: arpes_viewer/ui/common/live.py (detector_correction)

Physics-motivated empirical model anchored to SOLEIL ANTARES crystal benchmarks
(2H-WSe2 PE100 hv=50-150 eV and 30-deg twisted graphene PE200 hv=95 eV):
  - S_slit(R) = [1 + (R0_s / R)**p_s]**(-1/2)
  - S_defl(R) = min(1.0, a_d * sqrt(R + r_d))    (with R = Ek / Ep)

Run directly to verify all golden test vectors in ../data/calibration_model_v1.json:
    python reference_antares_angle_calib.py
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Optional, Sequence, Tuple

import numpy as np

MODEL_VERSION = "ANTARES_MBS_L4Ang0d8_v1"

# Extensible registry of calibrated ANTARES MBS A-1 angle modes.
# Add future benchmarked modes (e.g. "l4mang0d7", "l4ang1d6") here without changing UI/logic.
CALIBRATED_MODES = {
    "l4ang0d8": {
        "display_name": "L4Ang0d8",
        "preset": "SOLEIL ANTARES MBS A-1 — L4Ang0d8 (v1)",
        "version": MODEL_VERSION,
        "R0_s": 0.4557,
        "p_s": 1.4531,
        "a_d": 0.7820,
        "r_d": 0.1692,
        "valid_R": (0.40, 1.50),
        "eval_R_bounds": (0.20, 20.0),
    },
}

KNOWN_UNBENCHMARKED_ANGLE_MODES = ("L4MAng0d7", "L4Ang1d6", "L4Ang3d9")

_PE_RE = re.compile(r"(\d+(?:\.\d+)?)")


@dataclass(frozen=True)
class AngleScale:
    """Angular scale compression factors ``S = theta_meas / theta_true``.

    Restoration divides each angle axis (around its optical zero) by ``S``::

        phi_true   = center_slit + (phi_meas   - center_slit) / s_slit
        theta_true = center_defl + (theta_meas - center_defl) / s_defl
    """
    s_slit: float = 1.0
    s_defl: float = 1.0
    center_slit: float = 0.0
    center_defl: float = 0.0
    preset: str = ""
    version: str = ""
    lens_mode: str = ""
    pass_energy_eV: Optional[float] = None
    ek_ref_eV: Optional[float] = None
    r_ek_ep: Optional[float] = None
    severity: str = ""
    extrapolated: bool = False
    warning: str = ""

    def __post_init__(self):
        if self.s_slit <= 0.0 or not np.isfinite(self.s_slit):
            raise ValueError(f"s_slit must be positive and finite, got {self.s_slit!r}")
        if self.s_defl <= 0.0 or not np.isfinite(self.s_defl):
            raise ValueError(f"s_defl must be positive and finite, got {self.s_defl!r}")

    def as_dict(self) -> dict:
        return {
            "s_slit": float(self.s_slit),
            "s_defl": float(self.s_defl),
            "center_slit": float(self.center_slit),
            "center_defl": float(self.center_defl),
            "preset": self.preset,
            "version": self.version,
            "lens_mode": self.lens_mode,
            "pass_energy_eV": self.pass_energy_eV,
            "ek_ref_eV": self.ek_ref_eV,
            "r_ek_ep": self.r_ek_ep,
            "severity": self.severity,
            "extrapolated": bool(self.extrapolated),
        }


def parse_pass_energy(raw) -> Optional[float]:
    """Parse pass energy from strings like ``'PE200'``, ``'PE100'``, or numeric values."""
    if raw is None:
        return None
    if isinstance(raw, (int, float, np.number)):
        val = float(raw)
        return val if (np.isfinite(val) and val > 0) else None
    m = _PE_RE.search(str(raw))
    if not m:
        return None
    val = float(m.group(1))
    return val if val > 0 else None


def compression_severity(r_ek_ep: float) -> str:
    """Human-readable UI guidance badge based on R = Ek / Ep."""
    if r_ek_ep < 0.70:
        return "strong (correction strongly recommended)"
    if r_ek_ep < 1.20:
        return "moderate (correction recommended)"
    if r_ek_ep <= 1.50:
        return "mild (optional)"
    return "near-unity (high-R; double-check against crystal)"


def antares_mbs_angle_scales(
    lens_mode: str,
    pass_energy_eV: float,
    ek_eV: float,
    *,
    cap_high_r: bool = True,
) -> AngleScale:
    """Compute ``AngleScale(s_slit, s_defl)`` for SOLEIL ANTARES MBS A-1."""
    mode = str(lens_mode or "").strip()
    key = mode.lower()
    if key not in CALIBRATED_MODES:
        supported = ", ".join(v["display_name"] for v in CALIBRATED_MODES.values())
        raise ValueError(
            f"No calibrated Ek/Ep angular scale model for MBS lens mode {mode!r} yet "
            f"(calibrated: {supported}). Use manual scale factors to test other modes."
        )
    pe = float(pass_energy_eV)
    ek = float(ek_eV)
    if pe <= 0 or ek <= 0:
        raise ValueError(f"pass_energy_eV ({pe}) and ek_eV ({ek}) must be positive")

    p = CALIBRATED_MODES[key]
    r_val = ek / pe
    r_lo, r_hi = p["eval_R_bounds"]
    r_eval = float(np.clip(r_val, r_lo, r_hi))

    s_slit = float(1.0 / np.sqrt(1.0 + (p["R0_s"] / r_eval) ** p["p_s"]))
    s_defl_raw = float(p["a_d"] * np.sqrt(r_eval + p["r_d"]))
    s_defl = min(1.0, s_defl_raw) if cap_high_r else s_defl_raw

    v_lo, v_hi = p["valid_R"]
    extrap = not (v_lo <= r_val <= v_hi)
    warn = ""
    if extrap:
        warn = (
            f"R = Ek/Ep = {r_val:.3f} is outside the experimentally anchored range "
            f"[{v_lo:.2f}, {v_hi:.2f}] for {p['display_name']}; double-check against a crystal reference."
        )

    return AngleScale(
        s_slit=s_slit,
        s_defl=s_defl,
        preset=p["preset"],
        version=p["version"],
        lens_mode=p["display_name"],
        pass_energy_eV=pe,
        ek_ref_eV=ek,
        r_ek_ep=r_val,
        severity=compression_severity(r_val),
        extrapolated=extrap,
        warning=warn,
    )


def detect_antares_angle_scale(
    info: dict,
    energy_axis: Optional[np.ndarray] = None,
    *,
    cap_high_r: bool = True,
) -> Optional[AngleScale]:
    """Auto-detect an ANTARES MBS A-1 ``AngleScale`` from ``scan.info`` and energy axis.

    Returns ``None`` if the dataset is not a supported ANTARES angle-mode scan.
    """
    info = info or {}
    if info.get("scan.no_angle_axis"):
        return None
    lens_mode = str(info.get("MBS.lens_mode") or "").strip()
    if lens_mode.lower() not in CALIBRATED_MODES:
        return None
    pe = parse_pass_energy(info.get("MBS.passenergy"))
    if pe is None:
        return None

    acqui = str(info.get("MBS.Acqui_mode") or "").strip().lower()
    ek_ref = None
    if acqui == "fixed" and info.get("MBS.center_ke") is not None:
        try:
            ek_val = float(info["MBS.center_ke"])
            if np.isfinite(ek_val) and ek_val > 0:
                ek_ref = ek_val
        except (TypeError, ValueError):
            pass
    if ek_ref is None and energy_axis is not None:
        e_arr = np.asarray(energy_axis, dtype=float)
        finite = e_arr[np.isfinite(e_arr)]
        if finite.size:
            ek_ref = float(np.median(finite))
    if ek_ref is None and info.get("MBS.center_ke") is not None:
        try:
            ek_ref = float(info["MBS.center_ke"])
        except (TypeError, ValueError):
            return None
    if ek_ref is None or ek_ref <= 0:
        return None

    return antares_mbs_angle_scales(lens_mode, pe, ek_ref, cap_high_r=cap_high_r)


def rescale_angle_axes(
    axes: Sequence[np.ndarray],
    kind: str,
    angle_scale: AngleScale,
    *,
    axis0_role: str = "angle",
    info: Optional[dict] = None,
) -> Tuple[np.ndarray, ...]:
    """Return rescaled axes tuple without mutating input arrays or pixel values.

    Axis layout in ARPES-viewer (matching ``axis_slots(kind, 'constructor')``):
      - ``'cut'``    : ``(slit_angle, energy)``            -> rescale axis 0 by ``s_slit``
      - ``'map'``    : ``(axis0, slit_angle, energy)``     -> rescale axis 1 by ``s_slit``;
                                                              rescale axis 0 by ``s_defl`` ONLY if ``axis0_role == 'angle'``
      - ``'kz_map'`` : ``(photon_energy, slit_angle, E)``  -> rescale axis 1 by ``s_slit`` only
    """
    if info and info.get("det.angle_scale.applied"):
        raise ValueError(
            "Angular scale correction was already applied to this dataset "
            f"(version={info.get('det.angle_scale.version')!r}); refusing to apply twice."
        )
    if info and info.get("scan.no_angle_axis"):
        raise ValueError("Cannot apply angular scale correction to a spatial-mode dataset.")

    out = [np.array(a, dtype=float, copy=True) for a in axes]
    if kind == "cut":
        out[0] = angle_scale.center_slit + (out[0] - angle_scale.center_slit) / angle_scale.s_slit
    elif kind == "map":
        out[1] = angle_scale.center_slit + (out[1] - angle_scale.center_slit) / angle_scale.s_slit
        if str(axis0_role or "angle").strip().lower() == "angle":
            out[0] = angle_scale.center_defl + (out[0] - angle_scale.center_defl) / angle_scale.s_defl
    elif kind == "kz_map":
        out[1] = angle_scale.center_slit + (out[1] - angle_scale.center_slit) / angle_scale.s_slit
    else:
        raise ValueError(f"Unsupported dataset kind for angular scale correction: {kind!r}")
    return tuple(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    cfg_path = os.path.join(os.path.dirname(here), "data", "calibration_model_v1.json")
    with open(cfg_path, "r", encoding="utf-8") as fp:
        cfg = json.load(fp)
    for vec in cfg["golden_test_vectors"]:
        sc = antares_mbs_angle_scales("L4Ang0d8", vec["pass_energy_eV"], vec["ek_eV"], cap_high_r=True)
        assert abs(sc.s_slit - vec["S_slit"]) < 1e-5, f"S_slit mismatch on {vec['label']}"
        assert abs(sc.s_defl - vec["S_defl"]) < 1e-5, f"S_defl mismatch on {vec['label']}"
        assert sc.extrapolated == (not vec["in_validated_range"]), f"extrap mismatch on {vec['label']}"
    th = np.linspace(-6.0, 6.0, 49)
    ph = np.linspace(-18.615, 17.574, 800)
    en = np.linspace(77.0, 93.0, 983)
    sc_gr = detect_antares_angle_scale(
        {"MBS.lens_mode": "L4Ang0d8", "MBS.passenergy": "PE200", "MBS.Acqui_mode": "Fixed", "MBS.center_ke": 85.0},
        en,
    )
    assert sc_gr is not None
    th_c, ph_c, en_c = rescale_angle_axes((th, ph, en), "map", sc_gr, axis0_role="angle")
    assert np.allclose(en_c, en)
    assert abs(th_c[-1] - 6.0 / sc_gr.s_defl) < 1e-9
    assert abs(ph_c[-1] - 17.574 / sc_gr.s_slit) < 1e-9
    print(f"ALL {len(cfg['golden_test_vectors'])} golden test vectors & axis guards PASSED!")
    print(f"  PE200 @ center_ke=85 eV (R={sc_gr.r_ek_ep:.3f}, {sc_gr.severity}): S_slit={sc_gr.s_slit:.4f}, S_defl={sc_gr.s_defl:.4f}")
