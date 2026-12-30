# Implementation Spec: SOLEIL ANTARES MBS A-1 Angular Scale Calibration in `Tools -> Basic -> Detector corrections`

**Target Repository**: `ARPES-viewer` (`arpes_viewer`, private repo)  
**Target Feature Location**: `Tools -> Basic -> Detector corrections` (`arpes_viewer/tools/processing/detector.py`, `arpes_viewer/ui/panels/detector.py`, `arpes_viewer/ui/common/live.py`)  
**Status**: Ready for remote implementation & iterative experimental double-checking  
**Date**: 2026-12-30

---

## 1. Scientific & Beamline Context

On the SOLEIL ANTARES MBS A-1 hemispherical analyzer, raw NeXus angle axes recorded in the wide-angle **`L4Ang0d8`** lens mode exhibit a deterministic, non-magnetic **angular scale compression** whenever operated in acceleration mode ($R = E_k / E_p < 1$):

$$\theta_{\text{meas}} = S_{\text{defl}}(R)\,\theta_{\text{true}}, \qquad \varphi_{\text{meas}} = S_{\text{slit}}(R)\,\varphi_{\text{true}}, \qquad R = \frac{E_k}{E_p}$$

### Which Modes Need Correction (Important for Users!)
Users must be able to see clearly inside `Detector corrections` which analyzer modes are affected and supported:
- **`L4Ang0d8` (Supported & Calibrated — v1)**: Applies across all pass energies (`PE10`, `PE20`, `PE50`, `PE100`, `PE200`) via the universal ratio $R = E_k / E_p$.
  - $R < 0.70$: **Strong compression** (`-25%` to `-40%`, correction strongly recommended — e.g. `PE200 @ 95 eV` or `PE100 @ 50 eV`).
  - $0.70 \le R < 1.20$: **Moderate compression** (`-10%` to `-25%`, correction recommended — e.g. `PE100 @ 95 eV`).
  - $1.20 \le R \le 1.50$: **Mild compression** (`< 10%`, optional).
  - $R > 1.50$: **Near-unity / High-$R$ extrapolation** (outside current crystal benchmark range `[0.40, 1.50]`; double-check with a crystal reference).
- **Other angle modes (`L4MAng0d7`, `L4Ang1d6`, `L4Ang3d9`)**: Not yet benchmarked experimentally. The UI should display the detected `MBS.lens_mode`, state clearly that no automatic curve exists yet for that mode, and allow manual `(S_slit, S_defl)` entry for testing.
- **Spatial modes (`L4MSpat5`, etc., `scan.no_angle_axis = True`)**: Automatically blocked (slit axis is sample position in mm, not angle).

### Experimental Basis (Cross-Validated Across Two Crystals & Two Pass Energies)
1. **Universal $R = E_k / E_p$ Scaling**: By electrostatic trajectory invariance, compression collapses onto a single dimensionless curve of $R = E_k / E_p$ regardless of sample, photon energy, or pass energy individually.
2. **Slit Compression ($S_{\text{slit}}$)**: Under acceleration ($E_k < E_p$), the angular fan narrows at the entrance slit (Helmholtz–Lagrange conservation) while the recorded NeXus slit axis stays fixed at `[-18.615°, +17.574°]` (`36.189°`).
3. **Stronger Deflector Compression ($S_{\text{defl}} < S_{\text{slit}}$)**: Because transverse momentum scales as $p_\perp \propto \sqrt{E_k}$, slower electrons bend more strongly in the electrostatic octupole deflector, stretching circular pockets into vertical ellipses ($S_{\text{slit}}/S_{\text{defl}} \approx 1.14\text{–}1.20$ at $R \approx 0.44$).
4. **Benchmarked Datasets (`data/benchmark_datasets.json`)**:
   - **2H-WSe₂ (`PE100`, `hν = 50–150 eV`, May 2025)**: At `50 eV` ($R = 0.438$), $S_{\text{slit}} = 0.686$, $S_{\text{defl}} = 0.601$ (aspect `1.142`); approaches unity at `150 eV` ($R = 1.45$).
   - **30° Twisted Graphene (`S30TMG_2026-11-24_14-19-32.nxs`, `PE200`, `hν = 95 eV`, `center_ke = 85 eV`, `EF = 90.24 eV`, in-focus `SN = +0.10 mm`, Nov 2026)**: At $R = 0.425\text{–}0.451$, $S_{\text{slit}} = 0.685$ (angle) / `0.693` ($k$), $S_{\text{defl}} = 0.604$ (from $\pm 30^\circ$ twisted cones), $\Gamma$ $\sigma$-band ellipticity `1.19 ± 0.06`.
   - Zero-parameter restoration with `(0.601, 0.686)` restores both graphene and 2H-WSe₂ Brillouin zones, twist angles, circular $\Gamma$ rings, and Fermi velocity ($9.50 \to 6.51\text{ eV}\cdot\text{\AA}$).

---

## 2. Package Contents

| Path | Description |
|---|---|
| `data/antares_modes_reference.json` | MBS A-1 lens modes (`L4Ang0d8`, `L4MAng0d7`, `L4Ang1d6`, `L4Ang3d9`, `L4MSpat5`), NeXus metadata keys, and calibration status. |
| `data/benchmark_datasets.json` | All 7 experimentally measured crystal compression points (2H-WSe₂ `PE100` `50–150 eV` + raw graphene `PE200` `95 eV`). |
| `data/calibration_model_v1.json` | Versioned model parameters (`ANTARES_MBS_L4Ang0d8_v1`), formulas, validated $R$ range, and **10 golden pytest vectors**. |
| `scripts/reference_antares_angle_calib.py` | Standalone, pure-NumPy, Qt-free reference implementation + self-test (ready to port into `arpes_viewer/tools/processing/`). |
| `figures/*.png` | Visual verification figures (`vfig4`, `vfig8`, `vfig9`, `vfig10`). |

---

## 3. Mathematical Specification (`ANTARES_MBS_L4Ang0d8_v1`)

Given `MBS.lens_mode == "L4Ang0d8"`, pass energy $E_p > 0$, and reference kinetic energy $E_k > 0$:

$$R = \frac{E_k}{E_p}, \qquad R_{\text{eval}} = \mathrm{clip}(R,\; 0.20,\; 20.0)$$

1. **Slit compression factor** (`RMS = 0.0252`, strictly bounded in $(0, 1]$, smooth asymptote $\to 1.00$):
   $$S_{\text{slit}}(R) = \left[1 + \left(\frac{0.4557}{R_{\text{eval}}}\right)^{1.4531}\right]^{-1/2}$$
2. **Deflector compression factor** (`RMS = 0.0366`, $\sqrt{E_k}$ momentum scaling saturating cleanly at unity for $R > 1.45$):
   $$S_{\text{defl}}(R) = \min\!\big(1.0,\; 0.7820\,\sqrt{R_{\text{eval}} + 0.1692}\big)$$
3. **Axis restoration** (no intensity resampling needed; commutes cleanly with keystone & bad-region patching):
   $$\varphi_{\text{true}} = \varphi_0 + \frac{\varphi_{\text{meas}} - \varphi_0}{S_{\text{slit}}}, \qquad \theta_{\text{true}} = \theta_0 + \frac{\theta_{\text{meas}} - \theta_0}{S_{\text{defl}}}$$
   with $(\theta_0, \varphi_0) = (0, 0)$ by default (analyzer optical axis).
4. **Reference kinetic energy $E_k$ rule**:
   - `MBS.Acqui_mode == "Fixed"` $\Rightarrow$ use `MBS.center_ke` (e.g. `85.0 eV` for `S30TMG`, giving $R = 0.425$).
   - `Swept` mode (or missing `MBS.center_ke`) $\Rightarrow$ use `float(np.median(energy_axis))`.

---

## 4. Concrete Integration Plan in `ARPES-viewer`

### 4.1 Core Processing Layer (Qt-free)
- Port `scripts/reference_antares_angle_calib.py` to `arpes_viewer/tools/processing/antares_angle_calib.py` (pure NumPy, extensible `CALIBRATED_MODES` dict so future modes like `L4MAng0d7` / `L4Ang1d6` plug in cleanly).
- Re-export `AngleScale`, `antares_mbs_angle_scales`, `detect_antares_angle_scale`, `rescale_angle_axes`, `CALIBRATED_MODES` in `arpes_viewer/tools/processing/detector.py` (`__all__`).
- **Mandatory safety guards**:
  1. **Double-correction guard**: Refuse if `info.get("det.angle_scale.applied")` is already `True`.
  2. **Spatial-mode guard**: Return `None` / raise `ValueError` if `info.get("scan.no_angle_axis")` is set (`L4MSpat5`, etc.).
  3. **Axis-role guard**:
     - `cut`: rescale axis `0` (`slit`) only.
     - `map`: rescale axis `1` (`slit`), and rescale axis `0` (`deflector`) **only if** `info.get("axis0.role", "angle") == "angle"`.
     - `kz_map`: rescale axis `1` (`slit`) only.
  4. **Order of operations**: Patch bad regions & apply keystone on original pixel coordinates first, then apply `rescale_angle_axes` to the output axes tuple.

### 4.2 GUI Wizard (`arpes_viewer/ui/panels/detector.py`)
In `DetectorDialog`:
1. Add Step 3 **`self._step_angle_scale()`** between `_step_regions()` and `_step_apply()` (`Keystone` $\to$ `Bad regions` $\to$ `Angle scale` $\to$ `Apply`).
2. Controls & user clarity:
   - `QCheckBox("Correct analyzer angular scale compression")` (unchecked by default).
   - Preset combo: `SOLEIL ANTARES MBS A-1 — L4Ang0d8 (v1)` / `Manual scale factors`.
   - `"Auto-fill from MBS metadata"` button + clear status banner displaying detected **`MBS.lens_mode`**, **`MBS.passenergy`**, **`Ek_ref`**, **`R = Ek/Ep`**, and **severity badge** (e.g., *"Detected: L4Ang0d8, PE200, Ek = 85.0 eV → R = 0.425 (strong compression — correction strongly recommended)"*, OR if another mode like `L4MAng0d7` is detected: *"Detected: L4MAng0d7 — not yet calibrated; use manual factors to test"*).
   - Amber warning `QLabel` when `extrapolated=True` ($R \notin [0.40, 1.50]$) or if `det.angle_scale.applied` is already `True`.
   - Editable `QDoubleSpinBox`es for `S_slit` and `S_defl` (`0.20..2.00`, 4 decimals; `S_defl` disabled for `cut`, `kz_map`, or non-angle `axis0.role`).
   - Live before/after angular-span preview (`Slit: [-18.62°, +17.57°] → [-27.02°, +25.51°]`, `DeflX: [-6.00°, +6.00°] → [-9.95°, +9.95°]`).
3. Update `_step_apply()` readiness, `_summary()`, and `build()`:
   - Skip pixel-array loop when only `angle_scale` is enabled (instant zero-copy).
   - Write full provenance keys into `info`: `det.angle_scale.applied`, `.version`, `.preset`, `.lens_mode`, `.R_ek_ep`, `.s_slit`, `.s_defl`, `.severity`, `.extrapolated`, `.raw_slit_bounds`, `.raw_defl_bounds`, plus `P.record_step(info, P.Step("detector", ...))`.

### 4.3 Live / Scripting API (`arpes_viewer/ui/common/live.py`)
In `detector_correction(...)`:
- Add optional `angle_scale=None` (`None`, `"auto"`, `(s_slit, s_defl)`, or `dict`).
- Allow `detector_correction(name, angle_scale="auto")` even when `keystone=None, regions=None, find_bad=False`.

### 4.4 Unit Tests (`test/test_detector_angle_scale.py`)
1. Assert all 10 golden vectors from `data/calibration_model_v1.json` match to `< 1e-5`.
2. Test Fixed vs Swept energy selection, pass-energy parsing (`"PE200"`, `200`, `"PE50"`), spatial-mode rejection (`L4MSpat5`), uncalibrated mode handling (`L4MAng0d7`, `L4Ang1d6`).
3. Test `cut` / `map` (`angle` vs `photon_energy` vs `gate_voltage`) / `kz_map` axis rescaling, input immutability, and double-correction guard.
4. End-to-end synthetic compressed graphene test (`rescale_angle_axes` $\to$ `kspace.convert_map(..., geometry="mbs")` restores $|\Gamma K| = 1.703\text{ \AA}^{-1}$ within `0.02 Å⁻¹`).

---

## 5. Future Experimental Double-Check Checklist (`v2`)
- [ ] In-focus crystal map (`L4Ang0d8`) at **`PE50, hν = 95 eV`** ($R \approx 1.81$) to verify high-$R$ saturation.
- [ ] In-focus crystal map (`L4Ang0d8`) at **`PE20, hν = 95 eV`** ($R \approx 4.53$) to confirm $S_{\text{slit}}, S_{\text{defl}} \to 1.00$.
- [ ] Benchmark **`L4MAng0d7`** and **`L4Ang1d6`** on 2H-WSe₂ / graphene to add entries to `CALIBRATED_MODES` if needed.
