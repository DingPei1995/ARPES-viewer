# -*- coding: utf-8 -*-
"""
Deflector model of the MBS A1 (L4 lens with octupole deflector and LAC actuator), from CALIB#28\\DEFL.

What the DEFL table is (A1Soft VI comments, read with vi_strings.py; NOT the wiring):
  FileReadDefl.vi   "The Defl table contains info to convert an angle or distance to deflection voltages,
                     as a function of kinetic energy."
  MakeMapArray.vi   "The multiplier #1 is used for all elements as a scale factor."
                    "OctMult #2 was used for Octupole only, from 20170307 all lens voltages! It scales using the
                     'Clone' function."            (CloneTables.vi: "Set Multiplier to = 0.1, OctMult to PE/10")
                    "Lens Angle Correction  LAC(R)=R*LACR+R^3*LACR3"
                    "20191217: 6.725V set as max in LACHand!"
                    "LACConst ... Shall be =0 in Spat Mode!!"
  ShowMapTable.vi   "'Modulation' is an added voltage of CMod*XDefl of definite polarity governed by sign(CMod)"
                    "1) Adjust LensScale 2) Adjust Multiplier(Ek) to get correct X Scale"
                    "LACOffset is mm, + is pushing lens."
  LACHandSpat.vi    "0.603 is the calibrate constant in the DTab. It is 1.345*0.45, where 1.345 is 6.725/5 volt
                     per mm at sens=1 for old motor. 0.45 is the motor stroke for 1 mm at the sample!"
  LensDither.vi     "The LAC actuator moves OUTWARD from the flange at POSITIVE Level!"
  XYToOctArr.vi     "Octupole drive unit, X direction is OctArr(0)"; "Elements 4-7 shall be simply the negative of 0-3."
  GenAcqTE.vi       "DeflMax = hSlit/LensScale"
  LensSpline.vi / MakeMapArray.vi -> SplineCore.vi: tables are interpolated with a (natural) cubic spline.

Checked on the files: the DEFL tables of one mode are identical for every PE except Ek (x PE/10) and OctMult
(= PE/10). So like the lens tables they are functions of R = Ek/PE.

DeflX / DeflY are in DEGREES (angle modes) and mm (Spat mode).
In Spat modes (DL4MSpat5*.txt): Multiplier = 1.0, OctMult = 0.0 (no electrostatic octupole deflection),
and LACR = 0.603 V/mm (constant at all Ek and PE): 2D spatial mapping scans purely via the mechanical LAC
actuator, which is why the perpendicular (up-down) spatial axis is independent of PE and KE.
When switching into a Spat mode, A1Soft resets the angle deflection to zero (RPChangeHand.vi:
"20260210: ... zero Defl if Spat mode selected"), so angle-mode DeflX limits below apply only to angle modes.

MODEL (assumptions marked A1..A3, change them with the keyword arguments):
  s       = DeflX * Multiplier(R)                         (A1: Multiplier converts the deflection to drive units)
  V_oct   = s * OctMult                                   octupole X amplitude, V   (A2: 1 V per drive unit)
  dV_L3   = L3Mod(R) * |s| * OctMult                      added to L3, V ("CMod*XDefl", "OctMult scales all lens V")
  dV_L4   = L4Mod(R) * |s| * OctMult                      added to L4, V
  LAC_V   = LACR(R) * s + LACR3(R) * s^3  (+LACConst)     actuator drive, V, clipped at +-6.725 V
  LAC_mm  = LAC_V / LACSens                               lens-axis shift at the sample, mm (LACSens 0.603 V/mm,
                                                          DMDefaults.txt)          (A3: R in LAC(R) is s)
Verify A1-A3 once in A1Soft (ShowVoltages / ShowMapTable) at DeflX = 0 and 10: see README.
"""
from __future__ import annotations

import numpy as np

import a1calib as a
import geometry

DEFL_PARAMS = ["Multiplier", "OctMult", "Row3", "Row4", "L3Mod", "L4Mod", "LACConst", "LACR", "LACR3"]
LAC_MAX_V = 6.725
LAC_SENS = 0.603            # V per mm at the sample (CALIB#28\MAPFiles\DMDefaults.txt LACSens)


def hslit(cal):
    p = a.os.path.join(cal.root, "ANALYSER", "AnalyserPar.txt")
    for line in open(p, encoding="latin-1"):
        parts = line.split("\t")
        if parts[0] == "hSlit":
            return float(parts[2])
    return 25.0


def is_angle_mode(cal, mode):
    return "angle" in cal.lens[(mode, 10.0)].header.get("Name", "").lower()


def defl_max(cal, mode):
    """DeflMax = hSlit / LensScale (GenAcqTE.vi), degrees; 0 for Spat modes (deflection zeroed)."""
    if not is_angle_mode(cal, mode):
        return 0.0
    return hslit(cal) / float(cal.lens[(mode, 10.0)].header["LensScale"])


def params(cal, mode, pe, ek, method="spline"):
    """DEFL table parameters at kinetic energy ek (array)."""
    d = cal.defl[(mode, float(pe))]
    ek = np.atleast_1d(np.asarray(ek, float))
    out = {}
    for i, name in enumerate(DEFL_PARAMS, start=1):
        out[name] = a.interp(d[:, 0], d[:, i], ek, method)
    return out


def applied(cal, mode, pe, ek, deflx, method="spline", lac_uses_scaled=True):
    """Voltages / shifts added by a deflection DeflX (deg in angle modes, mm in Spat) at kinetic energy ek."""
    p = params(cal, mode, pe, ek, method)
    deflx = np.asarray(deflx, float)
    s = deflx * p["Multiplier"]
    r = s if lac_uses_scaled else deflx
    lac_v = p["LACR"] * r + p["LACR3"] * r ** 3 + p["LACConst"]
    lens = cal.lens[(mode, float(pe))].voltages(ek, method)
    return {"s": s, "V_oct": s * p["OctMult"], "dV_L3": p["L3Mod"] * np.abs(s) * p["OctMult"],
            "dV_L4": p["L4Mod"] * np.abs(s) * p["OctMult"], "LAC_V": lac_v,
            "LAC_clipped": np.abs(lac_v) > LAC_MAX_V, "LAC_mm": np.clip(lac_v, -LAC_MAX_V, LAC_MAX_V) / LAC_SENS,
            "LV3": lens["LV3"], "LV4": lens["LV4"], **{k: p[k] for k in ("Multiplier", "L3Mod", "L4Mod", "LACR", "LACR3")}}


def node_report(cal, mode, pe, ek):
    """Where ek sits between DEFL calibration nodes and how much the corrections change across that interval."""
    d = cal.defl[(mode, float(pe))]
    x = d[:, 0]
    i = int(np.clip(np.searchsorted(x, ek) - 1, 0, len(x) - 2))
    lo, hi = d[i], d[i + 1]
    t = (ek - lo[0]) / (hi[0] - lo[0])
    jump = {n: hi[k] - lo[k] for k, n in enumerate(DEFL_PARAMS, start=1)}
    return {"node_lo": lo[0], "node_hi": hi[0], "t": t, "jump": jump}


def spline_overshoot(cal, mode, pe, name="L4Mod", n=400):
    """Max distance between spline and linear interpolation of a DEFL parameter, per calibration interval."""
    d = cal.defl[(mode, float(pe))]
    x = d[:, 0]
    out = []
    for i in range(len(x) - 1):
        e = np.linspace(x[i], x[i + 1], 40)
        sp = params(cal, mode, pe, e, "spline")[name]
        li = params(cal, mode, pe, e, "linear")[name]
        out.append((x[i], x[i + 1], float(np.max(np.abs(sp - li)))))
    return out


def physical_deflx_limit(cal, mode):
    """|DeflX| limit from the lens itself (geometry.py: +-15 deg angular scan, real acceptance cone), deg."""
    if not is_angle_mode(cal, mode):
        return 0.0
    return geometry.max_deflx_physical(mode, cal.lens[(mode, 10.0)].header["LensScale"])


def deflx_limit(cal, mode):
    """min(DeflMax/2 as set by A1Soft, physical limit of the lens), deg."""
    return min(defl_max(cal, mode) / 2.0, physical_deflx_limit(cal, mode))


def max_deflx(cal, mode, pe, ek, lac_uses_scaled=True, oct_limit=None):
    """Largest |DeflX| allowed by DeflMax/2 (half slit), the lens acceptance (geometry.py), the LAC clip and the
    octupole DAC (+-63.2 V)."""
    oct_limit = oct_limit or min(abs(cal.supplies["O64"].vmax), abs(cal.supplies["O60"].vmax))
    lim = deflx_limit(cal, mode)
    if lim <= 0:
        return 0.0, "Spat mode: deflection zeroed by A1Soft"
    grid = np.linspace(0, lim, 401)[1:]
    ok = np.ones_like(grid, bool)
    for sign in (1, -1):
        r = applied(cal, mode, pe, ek, sign * grid, lac_uses_scaled=lac_uses_scaled)
        ok &= ~r["LAC_clipped"] & (np.abs(r["V_oct"]) <= oct_limit)
    if ok.all():
        return lim, "DeflMax/2" if lim >= defl_max(cal, mode) / 2.0 else "lens acceptance"
    first_bad = grid[np.argmin(ok)]
    return float(first_bad), "LAC clip or octupole DAC"
