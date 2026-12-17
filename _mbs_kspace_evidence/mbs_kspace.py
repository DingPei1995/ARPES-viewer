# -*- coding: utf-8 -*-
"""
MBS A1 deflector-mode angle <-> momentum conversion (analyser frame), for ARPES-viewer kspace.py (geometry="mbs").

theta = DeflX (deg, perpendicular to the slit; octupole deflector)
phi   = angle along the slit (deg, A1Soft "Y Angle" / XScale axis, centre pixel = 0)

Radially symmetric definition (inferred, see README.md section 2.3 / 5):
    alpha = sqrt(theta^2 + phi^2)
    kx/k0 = sin(alpha) * theta / alpha     (perpendicular to slit)
    ky/k0 = sin(alpha) * phi   / alpha     (along slit)
    kz/k0 = cos(alpha)
    k0 = 0.5123 * sqrt(Ek[eV])  1/Angstrom

Sample rotations (polar / tilt / azimuth) are to be applied afterwards.
Free parameters: scale (LensScale uncertainty), theta0/phi0 (zero offsets), sign flips (not determinable from files).
"""
import numpy as np

K_FACTOR = 0.5123  # 1/Angstrom per sqrt(eV)
ACCEPTANCE_HALF_ANGLE_DEG = 15.0  # real lens acceptance cone (A-1 manual / technical note), vignetting not distortion


def mbs_angles_to_k(theta_deg, phi_deg, ek, scale=1.0, theta0=0.0, phi0=0.0,
                    theta_sign=1.0, phi_sign=1.0, mask_cone=False):
    """Return kx, ky, kz (1/Angstrom) in the analyser frame."""
    th = np.radians(theta_sign * scale * (np.asarray(theta_deg, float) - theta0))
    ph = np.radians(phi_sign * scale * (np.asarray(phi_deg, float) - phi0))
    a = np.hypot(th, ph)
    sinc = np.sinc(a / np.pi)  # sin(a)/a, safe at a = 0
    k0 = K_FACTOR * np.sqrt(ek)
    kx, ky, kz = k0 * sinc * th, k0 * sinc * ph, k0 * np.cos(a)
    if mask_cone:
        out = np.degrees(a) > ACCEPTANCE_HALF_ANGLE_DEG
        kx, ky, kz = (np.where(out, np.nan, v) for v in (kx, ky, kz))
    return kx, ky, kz


def mbs_k_to_angles(kx, ky, ek, scale=1.0, theta0=0.0, phi0=0.0, theta_sign=1.0, phi_sign=1.0):
    """Inverse: (kx, ky) -> (theta=DeflX, phi=slit angle) in degrees."""
    kx = np.asarray(kx, float)
    ky = np.asarray(ky, float)
    k0 = K_FACTOR * np.sqrt(ek)
    kp = np.hypot(kx, ky)
    a = np.arcsin(np.clip(kp / k0, 0.0, 1.0))
    f = np.where(kp > 0, a / np.where(kp > 0, kp, 1.0), 1.0 / k0)
    th = np.degrees(f * kx) / scale
    ph = np.degrees(f * ky) / scale
    return theta_sign * th + theta0, phi_sign * ph + phi0


def slit_pixel_to_angle(j, j_centre, lens_scale, cmagn=30.2446970):
    """phi (deg) = (j - j_centre) / (CMagn[px/mm] * LensScale[mm/deg]); CALIB#28 values, see README."""
    return (np.asarray(j, float) - j_centre) / (cmagn * lens_scale)


if __name__ == "__main__":
    for th, ph in [(0, 0), (0, 10), (10, 0), (10, 10)]:
        k = mbs_angles_to_k(th, ph, 90.5)
        back = mbs_k_to_angles(k[0], k[1], 90.5)
        print(th, ph, np.round(k, 4), np.round(back, 6))
