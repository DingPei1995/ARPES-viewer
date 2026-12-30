"""Unit and end-to-end tests for SOLEIL ANTARES MBS A-1 angular scale calibration."""
from __future__ import annotations

import numpy as np
import pytest

from arpes_viewer.tools.momentum import kspace
from arpes_viewer.tools.processing import degrid as DG
from arpes_viewer.tools.processing import detector as DT

# All 10 golden vectors from ANTARES_MBS_L4Ang0d8_v1 (embedded directly so
# tests do not depend on any external handoff directory).
GOLDEN_VECTORS = [
    ("PE200 @ 95eV (center_ke=85eV)", 200.0, 85.0, 0.425, 0.688974, 0.6028, True),
    ("PE200 @ 95eV (EF=90.24eV)", 200.0, 90.24, 0.4512, 0.704553, 0.615946, True),
    ("PE100 @ 50eV (Ek=43.8eV)", 100.0, 43.8, 0.438, 0.696859, 0.609358, True),
    ("PE100 @ 60eV (Ek=54.3eV)", 100.0, 54.3, 0.543, 0.750554, 0.659945, True),
    ("PE100 @ 95eV (Ek=89.4eV)", 100.0, 89.4, 0.894, 0.852614, 0.806333, True),
    ("PE100 @ 120eV (Ek=114.5eV)", 100.0, 114.5, 1.145, 0.890106, 0.896474, True),
    ("PE100 @ 150eV (Ek=144.6eV)", 100.0, 144.6, 1.446, 0.917949, 0.993848, True),
    ("PE50  @ 95eV (Ek=90.5eV)", 50.0, 90.5, 1.81, 0.938742, 1.0, False),
    ("PE20  @ 95eV (Ek=90.5eV)", 20.0, 90.5, 4.525, 0.982666, 1.0, False),
    ("PE20  @ 30eV (Ek=25.0eV)", 20.0, 25.0, 1.25, 0.901382, 0.931598, True),
]


@pytest.mark.parametrize(
    "label,pe,ek,r_exp,s_slit_exp,s_defl_exp,in_valid", GOLDEN_VECTORS
)
def test_golden_vectors_match_model_v1(
    label, pe, ek, r_exp, s_slit_exp, s_defl_exp, in_valid
):
    sc = DT.antares_mbs_angle_scales("L4Ang0d8", pe, ek, cap_high_r=True)
    assert sc.r_ek_ep == pytest.approx(r_exp, abs=1e-6), label
    assert sc.s_slit == pytest.approx(s_slit_exp, abs=1e-5), label
    assert sc.s_defl == pytest.approx(s_defl_exp, abs=1e-5), label
    assert sc.extrapolated is (not in_valid), label
    assert sc.version == DT.MODEL_VERSION
    assert sc.lens_mode == "L4Ang0d8"


def test_pass_energy_parsing_and_fixed_vs_swept_selection():
    assert DT.parse_pass_energy("PE200") == 200.0
    assert DT.parse_pass_energy("PE50") == 50.0
    assert DT.parse_pass_energy(100) == 100.0
    assert DT.parse_pass_energy("invalid") is None
    assert DT.parse_pass_energy(-10) is None

    en = np.linspace(77.0, 93.0, 201)  # median = 85.0 eV
    # Fixed mode prefers MBS.center_ke over median(energy_axis)
    info_fixed = {
        "MBS.lens_mode": "L4Ang0d8",
        "MBS.passenergy": "PE200",
        "MBS.Acqui_mode": "Fixed",
        "MBS.center_ke": 85.0,
    }
    sc_fixed = DT.detect_antares_angle_scale(info_fixed, np.linspace(80.0, 95.0, 50))
    assert sc_fixed is not None
    assert sc_fixed.ek_ref_eV == pytest.approx(85.0)
    assert sc_fixed.r_ek_ep == pytest.approx(0.425)

    # Swept mode uses median(energy_axis) when kinetic energy
    info_swept = {
        "MBS.lens_mode": "L4Ang0d8",
        "MBS.passenergy": "PE100",
        "MBS.Acqui_mode": "Swept",
        "MBS.center_ke": 50.0,
    }
    sc_swept = DT.detect_antares_angle_scale(info_swept, np.linspace(84.4, 94.4, 101))
    assert sc_swept is not None
    assert sc_swept.ek_ref_eV == pytest.approx(89.4)
    assert sc_swept.r_ek_ep == pytest.approx(0.894)

    # Binding energy axis does not fool Swept mode into negative Ek; falls back to center_ke
    sc_be = DT.detect_antares_angle_scale(
        info_swept, np.linspace(-2.0, 0.2, 50), energy_label="E - E_F (eV)"
    )
    assert sc_be is not None
    assert sc_be.ek_ref_eV == pytest.approx(50.0)

    # Bare lens_mode (e.g. CASSIOPEE) without MBS.* namespace is not auto-matched
    assert DT.detect_antares_angle_scale({"lens_mode": "L4Ang0d8", "pass_energy_eV": 100}, en) is None


def test_spatial_and_uncalibrated_mode_handling():
    en = np.linspace(80.0, 92.0, 50)
    # Spatial mode rejected
    spatial_info = {
        "MBS.lens_mode": "L4MSpat5",
        "MBS.passenergy": "PE100",
        "scan.no_angle_axis": "spatial lens mode",
    }
    assert DT.detect_antares_angle_scale(spatial_info, en) is None
    diag_sp = DT.inspect_antares_metadata(spatial_info, en)
    assert diag_sp["status"] == "spatial"
    with pytest.raises(ValueError, match="spatial"):
        DT.rescale_angle_axes(
            (np.linspace(-2, 2, 11), en), "cut", DT.AngleScale(0.7, 0.6), info=spatial_info
        )

    # Uncalibrated angle modes return None on auto-detect and raise clear ValueError on lookup
    for mode in ("L4MAng0d7", "L4Ang1d6", "L4Ang3d9"):
        info = {"MBS.lens_mode": mode, "MBS.passenergy": "PE100", "MBS.center_ke": 85.0}
        assert DT.detect_antares_angle_scale(info, en) is None
        diag = DT.inspect_antares_metadata(info, en)
        assert diag["status"] == "uncalibrated_mode"
        assert mode in diag["message"]
        with pytest.raises(ValueError, match=mode):
            DT.antares_mbs_angle_scales(mode, 100.0, 85.0)


def test_axis_rescaling_roles_immutability_and_double_correction_guard():
    sc = DT.antares_mbs_angle_scales("L4Ang0d8", 200.0, 85.0)
    th = np.linspace(-6.0, 6.0, 25)
    ph = np.linspace(-18.615, 17.574, 81)
    en = np.linspace(77.0, 93.0, 41)
    th_orig, ph_orig, en_orig = th.copy(), ph.copy(), en.copy()

    # cut: rescales axis 0 only
    ph_c, en_c = DT.rescale_angle_axes((ph, en), "cut", sc)
    assert np.allclose(ph, ph_orig) and np.allclose(en, en_orig)
    assert np.allclose(ph_c, ph_orig / sc.s_slit)
    assert np.allclose(en_c, en_orig)

    # map with axis0_role='angle': rescales both axis 0 and axis 1
    th_m, ph_m, en_m = DT.rescale_angle_axes((th, ph, en), "map", sc, axis0_role="angle")
    assert np.allclose(th_m, th_orig / sc.s_defl)
    assert np.allclose(ph_m, ph_orig / sc.s_slit)
    assert np.allclose(en_m, en_orig)

    # map with non-angle axis0_role (photon_energy / gate_voltage): rescales axis 1 only
    for role in ("photon_energy", "gate_voltage"):
        ax0_m, ph_r, en_r = DT.rescale_angle_axes((th, ph, en), "map", sc, axis0_role=role)
        assert np.allclose(ax0_m, th_orig)
        assert np.allclose(ph_r, ph_orig / sc.s_slit)
        assert np.allclose(en_r, en_orig)

    # kz_map: rescales axis 1 only
    hv = np.linspace(50.0, 100.0, 11)
    hv_c, ph_k, en_k = DT.rescale_angle_axes((hv, ph, en), "kz_map", sc)
    assert np.allclose(hv_c, hv)
    assert np.allclose(ph_k, ph_orig / sc.s_slit)
    assert np.allclose(en_k, en_orig)

    # Double-correction guard
    prov = DT.angle_scale_provenance(sc, (th, ph, en), "map", axis0_role="angle")
    assert prov["det.angle_scale.applied"] is True
    with pytest.raises(ValueError, match="already applied"):
        DT.rescale_angle_axes((th_m, ph_m, en_m), "map", sc, info=prov)

    # Degrid-first guard: degrid refuses data after angular scale calibration,
    # while detector corrections still allow data after degrid.
    assert DG.not_pixel_locked(prov) is not None
    assert DT.not_on_detector({"degrid.contrast": 0.5, "proc.step.1": "degrid(x=1)"}) is None


def test_end_to_end_synthetic_compressed_graphene_kspace_restoration():
    """Compressed graphene map (PE200 @ 95 eV, Ek = 90.24 eV) restored via
    rescale_angle_axes -> kspace.convert_map(..., geometry='mbs') recovers
    |Gamma-K| = 1.7028 A^-1 within 0.02 A^-1 along both slit and deflector."""
    ek_ef = 90.24
    k_gk_true = 4.0 * np.pi / (3.0 * 2.460)  # 1.70276 A^-1
    k0 = 0.5123167 * np.sqrt(ek_ef)
    # True emission angle for K along slit (theta=0) and along deflector (phi=0)
    ang_true = float(np.degrees(np.arcsin(k_gk_true / k0)))

    # Compress using PE200 @ center_ke=85 eV (exact experimental working point)
    sc = DT.antares_mbs_angle_scales("L4Ang0d8", 200.0, 85.0)
    phi_k_meas = ang_true * sc.s_slit
    theta_k_meas = ang_true * sc.s_defl

    theta_meas = np.linspace(-18.0, 18.0, 121)
    phi_meas = np.linspace(-20.0, 20.0, 121)
    energy = np.array([ek_ef - 0.1, ek_ef, ek_ef + 0.1])

    tt, pp = np.meshgrid(theta_meas, phi_meas, indexing="ij")
    sigma = 0.35
    # Place three peaks: Gamma at (0, 0), K_slit at (0, phi_k_meas), K_defl at (theta_k_meas, 0)
    frame = (
        np.exp(-(tt ** 2 + pp ** 2) / (2 * sigma ** 2))
        + np.exp(-(tt ** 2 + (pp - phi_k_meas) ** 2) / (2 * sigma ** 2))
        + np.exp(-((tt - theta_k_meas) ** 2 + pp ** 2) / (2 * sigma ** 2))
    )
    cube = np.repeat(frame[:, :, None], len(energy), axis=2)

    # Without correction: K appears compressed (~1.18 A^-1)
    kx_raw, ky_raw, _e, ck_raw = kspace.convert_map(
        theta_meas, phi_meas, energy, cube, n_kx=141, n_ky=141, geometry="mbs"
    )
    slc_raw = np.nan_to_num(ck_raw[:, :, 1])
    iy_raw = int(np.argmax(slc_raw[np.argmin(np.abs(kx_raw)), ky_raw > 0.5]))
    ky_k_raw = ky_raw[ky_raw > 0.5][iy_raw]
    assert ky_k_raw < 1.30  # compressed

    # With rescale_angle_axes -> convert_map(geometry='mbs')
    th_corr, ph_corr, en_corr = DT.rescale_angle_axes(
        (theta_meas, phi_meas, energy), "map", sc, axis0_role="angle"
    )
    kx, ky, _e, ck = kspace.convert_map(
        th_corr, ph_corr, en_corr, cube, n_kx=161, n_ky=161, geometry="mbs"
    )
    slc = np.nan_to_num(ck[:, :, 1])
    ix0 = int(np.argmin(np.abs(kx)))
    iy0 = int(np.argmin(np.abs(ky)))
    ky_pos = ky > 0.5
    kx_pos = kx > 0.5
    k_slit_rec = float(ky[ky_pos][int(np.argmax(slc[ix0, ky_pos]))])
    k_defl_rec = float(kx[kx_pos][int(np.argmax(slc[kx_pos, iy0]))])
    assert k_slit_rec == pytest.approx(k_gk_true, abs=0.02)
    assert k_defl_rec == pytest.approx(k_gk_true, abs=0.02)
