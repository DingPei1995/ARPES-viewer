# -*- coding: utf-8 -*-
"""
Physical geometry and acceptance of the MBS A1 analyser with the L4 lens (ANTARES, A-1 #0028).

Sources (paper copies in the instrument binder, photographed 2026-12-10):
  [D2921]  MB Scientific drawing 2921 "A1 Analyzer Lens 4", sheets 1-2, change level 01, 2016-09-06, scale 1:10
  [TN]     MBS "A-1 Technical Note: Acceptance angle A1L4", 2016-08-04
  [MAN]    A-1 manual, section 1.1.2 "Multi Function Electrostatic Lens", p. 6

What these documents add to the calibration files:
  * working distance 35 mm (sample centre to the lens entrance)                              [TN 1A, D2921 detail A]
  * opening of the first lens element 24 mm diameter -> geometric cone full angle ~38 deg      [TN 1B]
  * nominal angular dispersion at the slit: Ang3d9 3.9, Ang1d6 1.6, Ang0d6 0.6 mm/deg; Spat5 x5 [MAN, TN 2-4]
  * real acceptance along the slit (lens aberrations): Ang1d6 +-7 deg, Ang0d6 +-15 deg          [TN 3, 4]
  * "Angular Scan" (deflector) about +-15 deg perpendicular to the slit without tilting         [MAN]
  * Spat5: 25 mm slit / 5 -> at most 5 mm of the sample along the slit                         [TN 2]
  * nose: 45 deg cone, front diameter 52 mm, 9.1 mm free distance to metal from the 45 deg line
    through the sample centre; lens tube diameter 150 / 174 mm; hemisphere 612 mm             [D2921 sheet 1]

Calibration vs nominal: CALIB#28 has no Ang0d6 table. Its wide modes are L4Ang0d8 (LensScale 0.73 mm/deg) and
L4MAng0d7 (0.70 mm/deg); Ang1d6 is calibrated at 1.55 and Ang3d9 at 4.15 mm/deg. A1Soft uses the calibrated
LensScale (DeflMax = hSlit/LensScale), so the calibrated value sets the angle axis; the nominal value only says
which design class a mode belongs to.

ASSUMPTIONS (G1, G2; change here):
  G1  the +-15 deg real acceptance quoted for Ang0d6 also holds for the calibrated wide modes L4Ang0d8 and
      L4MAng0d7 (same lens, same entrance, comparable dispersion). Ang3d9 has no quoted limit: its slit window
      (+-3.0 deg) is far inside the cone and is taken as the limit.
  G2  the lens accepts a circular cone around its axis (round 24 mm entrance, axially symmetric lens) of radius
      ANGULAR_SCAN_PERP_DEG = 15 deg for every mode (the documented scan range, inside the 18.9 deg geometric cone).
      A direction (theta_slit, theta_perp) is accepted if theta_slit^2 + theta_perp^2 <= 15^2 AND |theta_slit| is
      inside the mode's own along-slit limit (slit window, and +-7 deg for Ang1d6). With deflection DeflX
      (perpendicular to the slit) the detector sees theta_perp = DeflX. The +-7 deg of Ang1d6 is taken as an
      along-slit aberration limit, not as the cone radius.
"""
from __future__ import annotations

import numpy as np

WD_MM = 35.0                       # [TN 1A]
ENTRANCE_DIAMETER_MM = 24.0        # [TN 1B]
GEOM_HALF_ANGLE_DEG = float(np.degrees(np.arctan(ENTRANCE_DIAMETER_MM / 2 / WD_MM)))   # 18.9 deg (TN: theta ~ 38 deg full)
SLIT_LENGTH_MM = 25.0              # [TN 2-4]; also CALIB#28 ANALYSER\AnalyserPar.txt hSlit
R0_MM = 200.0                      # CALIB#28 AnalyserPar rMain
ANGULAR_SCAN_PERP_DEG = 15.0       # [MAN]
NOSE_CONE_HALF_ANGLE_DEG = 45.0    # [D2921 detail A]
NOSE_FRONT_DIAMETER_MM = 52.0      # [D2921 detail A]
NOSE_CLEARANCE_MM = 9.1            # [D2921 detail A] free distance to metal from the 45 deg line through the sample
LENS_TUBE_DIAMETER_MM = (150.0, 174.0)   # [D2921 sheet 1]

# nominal design values per mode: (mm per deg at the slit or linear magnification, real half acceptance along slit)
NOMINAL = {
    "Spat5":   {"scale": 5.0, "unit": "x", "acc_deg": None},
    "Ang3d9":  {"scale": 3.9, "unit": "mm/deg", "acc_deg": None},
    "Ang1d6":  {"scale": 1.6, "unit": "mm/deg", "acc_deg": 7.0},
    "Ang0d6":  {"scale": 0.6, "unit": "mm/deg", "acc_deg": 15.0},
}
# calibrated mode -> nominal class (G1)
MODE_CLASS = {"L4MSpat5": "Spat5", "L4Ang3d9": "Ang3d9", "L4Ang1d6": "Ang1d6",
              "L4Ang0d8": "Ang0d6", "L4MAng0d7": "Ang0d6"}


def slit_half_window(lens_scale, slit=SLIT_LENGTH_MM):
    """Half of the angle (deg) or position (mm) range that fits on the slit: hSlit / LensScale / 2."""
    return slit / float(lens_scale) / 2.0


def physical_half_acceptance(mode):
    """Real half acceptance (deg) of an angle mode from [TN]; None if not documented (G1)."""
    return NOMINAL[MODE_CLASS[mode]]["acc_deg"]


def half_acceptance_along_slit(mode, lens_scale):
    """Usable half angle along the slit at DeflX = 0: the slit window clipped by the real acceptance."""
    w = slit_half_window(lens_scale)
    acc = physical_half_acceptance(mode)
    return w if acc is None else min(w, acc)


def max_deflx_physical(mode, lens_scale):
    """Largest |DeflX| (deg) the lens accepts: the documented +-15 deg angular scan (G2)."""
    return ANGULAR_SCAN_PERP_DEG


def usable_along_slit(mode, lens_scale, deflx):
    """Half angle along the slit (deg) inside the 15 deg cone at deflection DeflX and inside the mode's own
    along-slit limit (G2)."""
    deflx = np.abs(np.asarray(deflx, float))
    inside = np.sqrt(np.clip(ANGULAR_SCAN_PERP_DEG ** 2 - deflx ** 2, 0.0, None))
    return np.minimum(inside, half_acceptance_along_slit(mode, lens_scale))


def table(cal):
    """Rows comparing calibrated LensScale with the nominal design and the resulting acceptance."""
    rows = []
    for m in cal.modes:
        ls = float(cal.lens[(m, 10.0)].header["LensScale"])
        nom = NOMINAL[MODE_CLASS[m]]
        is_angle = nom["unit"] == "mm/deg"
        w = slit_half_window(ls)
        if is_angle:
            rows.append([m, MODE_CLASS[m], ls, nom["scale"], round(100 * (ls / nom["scale"] - 1), 1), round(w, 2),
                         nom["acc_deg"] if nom["acc_deg"] is not None else "-",
                         round(half_acceptance_along_slit(m, ls), 2), round(max_deflx_physical(m, ls), 2),
                         round(float(usable_along_slit(m, ls, 10.0)), 2)])
        else:
            rows.append([m, MODE_CLASS[m], ls, nom["scale"], round(100 * (ls / nom["scale"] - 1), 1),
                         "+-%.2f mm" % w, "-", "-", "0 (Spat)", "-"])
    header = ["mode", "nominal_class", "LensScale_calib", "nominal", "calib_vs_nominal_%", "slit_half_window",
              "real_half_acceptance_deg(TN)", "usable_half_angle_DeflX0_deg", "max_|DeflX|_deg",
              "usable_half_angle_at_DeflX10_deg"]
    return header, rows
