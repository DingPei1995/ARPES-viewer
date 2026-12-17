# -*- coding: utf-8 -*-
"""
Schematic (paraxial, NOT the real A1 lens geometry): how R = Ek/PE, the lens voltages and the sample distance decide
where the electrons land on the entrance slit, and what that does to the angle (k) and energy resolution.

    python slit_focus_schematic.py   -> results/slit_focus/fig_S1_slit_focus_{en,zh}.png, fig_S2_chain_{en,zh}.png

Model (angle mode, along the slit):
  * sample at z = -dz (dz = sample-distance error), effective Fourier lens A whose front focal plane is the nominal
    sample plane: every emission angle theta is focused to ONE point of the angle-image plane, whatever the source
    position. This is the angle-mode condition (A1Soft AutoTune: image must not move when the source moves).
  * a retarding stage (Ek -> PE): transverse momentum conserved, so ray angles grow by sqrt(R) (Helmholtz-Lagrange).
  * lens B images the angle-image plane onto the entrance slit. Correct table voltages: image ON the slit.
    Wrong voltages (interpolation between table points, deflection correction L4Mod, field reaching the sample):
    image a distance delta before / after the slit.
  * at the slit, rays of the same angle are spread by delta x (their angle there), and that angle is proportional to
    sqrt(R) x (effective source offset): source size s plus the tilt of the line of sight dz*tan(DeflX).
"""
from __future__ import annotations

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt                       # noqa: E402
import numpy as np                                     # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle   # noqa: E402

import a1calib as a                                    # noqa: E402

OUT = os.path.join(a.HERE, "results", "slit_focus")
ANG = [-12.0, 0.0, 12.0]
ACOL = ["#257de0", "#191919", "#f47230"]          # emission angle colours
SRC = [-1.2, 0.0, 1.2]                              # source points (exaggerated)
Z_A, F_A, Z_RET, Z_B, Z_SLIT = 30.0, 30.0, 70.0, 95.0, 140.0
EK = 90.5
BEAM = 1.0        # tan(45 deg): an SN error dz slides the photon spot along ST (= along the slit) by dz

T = {
    "en": dict(
        title="Where the electrons land on the entrance slit (angle mode, side view along the slit; schematic, not to scale)",
        pan=["(a) PE100, R = 0.9: table point, voltages right", "(b) the same, sample 1.5 mm too far",
             "(c) PE20, R = 4.5: between table points, voltages off", "(d) PE20, DeflX 10° (L4Mod refocus), sample 1.5 mm off"],
        cap=["Each angle meets in one point ON the slit:\nangle scale fixed, source size irrelevant.",
             "The spot slid Δz along the slit (45° beam), but the\nangle image is on the slit: nothing changes.",
             "Image of the angles δ before the slit and rays\n√4.5/0.9 = 2.2× steeper: each angle smeared.",
             "The 45° spot slid Δz along the slit: a source offset;\nwith δ ≠ 0 the angles shift and rescale."],
        sample="sample", nose="nose\n(0 V)", lensA="L2\n(focus angles)", ret="L3–L5\nretard Ek→PE", lensB="imaging\n→ slit",
        slit="entrance\nslit", aimg="angle image", det="detector (along slit)", dz="Δz", delta="δ", delta_lab="δ  ← voltage error (what du estimates)", delta_lab_d="δ  ← DeflX refocus error (L4Mod)",
        legend=["θ = −12°", "θ = 0°", "θ = +12°"],
        volt="LV2 / LV4 at Ek 90.5 eV: {}"),
    "zh": dict(
        title="电子落在入口狭缝上的位置（角度模式，沿狭缝方向的侧视图；示意，非比例）",
        pan=["(a) PE100，R = 0.9：在表点上，电压正确", "(b) 同上，样品远了 1.5 mm",
             "(c) PE20，R = 4.5：在表点之间，电压偏离", "(d) PE20，DeflX 10°（L4Mod 重聚焦），样品偏 1.5 mm"],
        cap=["同一角度的电子汇聚到狭缝上的同一点：\n角度标尺确定，与光斑大小无关。",
             "光斑沿狭缝滑动了 Δz（45° 光束），\n但角度像在狭缝上：不变。",
             "角度像落在狭缝前 δ 处，且光线陡 √(4.5/0.9) = 2.2 倍：\n每个角度被拉宽。",
             "45° 光斑沿狭缝滑动 Δz，相当于光源偏移；\nδ ≠ 0 时角度平移并改变标尺。"],
        sample="样品", nose="nose\n(0 V)", lensA="L2\n(聚焦角度)", ret="L3–L5\n减速 Ek→PE", lensB="成像\n→ 狭缝",
        slit="入口\n狭缝", aimg="角度像", det="探测器（沿狭缝）", dz="Δz", delta="δ", delta_lab="δ ← 电压误差（du 估计的就是它）", delta_lab_d="δ ← DeflX 重聚焦误差（L4Mod）",
        legend=["θ = −12°", "θ = 0°", "θ = +12°"],
        volt="Ek 90.5 eV 时 LV2 / LV4：{}"),
}


def trace(theta_deg, y0, dz, R, eps, tilt_deg=0.0):
    """Polyline (z, y) of one ray. eps: relative error of lens B power (moves the angle image off the slit).
    tilt: line-of-sight tilt from the deflector; it shifts the effective source by dz*tan(tilt)."""
    th = np.radians(theta_deg)
    y0e = y0 + (-dz) * np.tan(np.radians(tilt_deg)) * 0      # source at the sample
    pts = [(-dz, y0e)]
    slope = np.tan(th) + np.tan(np.radians(tilt_deg)) * 0
    y = y0e + slope * (Z_A + dz)
    pts.append((Z_A, y))
    slope = slope - y / F_A                                    # thin lens A
    y = y + slope * (Z_RET - Z_A)
    pts.append((Z_RET, y))
    slope = slope * np.sqrt(R)                                 # retardation: angles grow by sqrt(R)
    # lens B images the angle plane (z = Z_A + F_A) onto the slit; required power for the tuned case
    y_ret, s_ret = y, slope
    y = y_ret + s_ret * (Z_B - Z_RET)
    pts.append((Z_B, y))
    fB = focal_B(R) * (1 + eps)
    slope = s_ret - y / fB
    y = y + slope * (Z_SLIT - Z_B)
    pts.append((Z_SLIT, y))
    return np.array(pts)


def focal_B(R):
    """Focal length of lens B that puts the angle image exactly on the slit (found from two rays)."""
    from scipy.optimize import brentq

    def miss(f):
        ys = []
        for y0 in (-1.0, 1.0):
            th = np.radians(8.0)
            y = y0 + np.tan(th) * Z_A
            s = np.tan(th) - y / F_A
            y = y + s * (Z_RET - Z_A)
            s = s * np.sqrt(R)
            y = y + s * (Z_B - Z_RET)
            s = s - y / f
            ys.append(y + s * (Z_SLIT - Z_B))
        return ys[1] - ys[0]
    return brentq(miss, 5, 200)


def y_at(path, z):
    return np.interp(z, path[:, 0], path[:, 1])


def panel(ax, lang, k, R, dz, eps, tilt, volts):
    t = T[lang]
    ax.set_xlim(-12, 182)
    ax.set_ylim(-34, 30)
    ax.axis("off")
    ax.set_title(t["pan"][k], loc="left", fontsize=10.5, fontweight="bold")
    # sample, nose, elements
    ax.add_patch(Rectangle((-dz - 2.5, -22), 2.5, 44, color="#d0d0d0", ec="#555", lw=0.8))
    ax.text(-dz - 1.3, -25.5, t["sample"], ha="center", va="top", fontsize=8)
    if dz:
        ax.annotate("", xy=(0, 23.5), xytext=(-dz, 23.5), arrowprops=dict(arrowstyle="<->", color="#c0392b", lw=1))
        ax.text(-dz / 2, 24.5, "%s = %.1f mm" % (t["dz"], dz), color="#c0392b", fontsize=8, ha="center", va="bottom")
    ax.plot([0, 0], [-22, 22], color="#c0392b", lw=0.8, ls=":")
    for z0, h, lab, col in ((22, 18, t["nose"], "#191919"),):
        ax.plot([z0, z0 + 3], [h, h - 13], color=col, lw=2)
        ax.plot([z0, z0 + 3], [-h, -h + 13], color=col, lw=2)
    ax.add_patch(Rectangle((Z_A - 1.2, -17), 2.4, 34, color="#8e6bd8", alpha=0.35, lw=0))
    ax.text(Z_A, 18, t["lensA"], ha="center", va="bottom", fontsize=7.5, color="#5b3fa8")
    for zz in (Z_RET - 6, Z_RET, Z_RET + 6):
        ax.add_patch(Rectangle((zz - 1, -17), 2, 34, color="#00a888", alpha=0.25, lw=0))
    ax.text(Z_RET, 18, t["ret"], ha="center", va="bottom", fontsize=7.5, color="#00775f")
    ax.add_patch(Rectangle((Z_B - 1.2, -17), 2.4, 34, color="#8e6bd8", alpha=0.35, lw=0))
    ax.text(Z_B, 18, t["lensB"], ha="center", va="bottom", fontsize=7.5, color="#5b3fa8")
    ax.text(Z_RET, 25.5, t["volt"].format(volts), ha="center", fontsize=7.8, color="#555")
    # rays
    img_z = []
    for th, col in zip(ANG, ACOL):
        for y0 in SRC:
            p = trace(th, y0 + BEAM * dz, dz, R, eps)
            ax.plot(p[:, 0], p[:, 1], color=col, lw=0.9, alpha=0.85)
    # slit
    ax.plot([Z_SLIT, Z_SLIT], [-17, 17], color="#191919", lw=2.5)
    ax.text(Z_SLIT + 1.5, 17.5, t["slit"], fontsize=8, va="bottom")
    if eps:
        # angle-image position: where rays of theta=12 from two sources cross
        p1 = trace(12, -1 + BEAM * dz, dz, R, eps)
        p2 = trace(12, 1 + BEAM * dz, dz, R, eps)
        zz = np.linspace(Z_B, Z_SLIT, 2000)
        d = np.abs(np.interp(zz, p1[:, 0], p1[:, 1]) - np.interp(zz, p2[:, 0], p2[:, 1]))
        zi = zz[np.argmin(d)]
        ax.plot([zi, zi], [-15, 15], color="#c0392b", lw=1, ls="--")
        ax.text(zi, -16.5, T[lang]["aimg"], color="#c0392b", fontsize=7.5, ha="center", va="top")
        ax.annotate("", xy=(Z_SLIT, -20.5), xytext=(zi, -20.5), arrowprops=dict(arrowstyle="<->", color="#c0392b"))
        ax.text((zi + Z_SLIT) / 2, -22, T[lang]["delta_lab_d" if k == 3 else "delta_lab"], color="#c0392b", fontsize=8.5, ha="center", va="top")
    else:
        ax.text(Z_SLIT - 1, -16.5, T[lang]["aimg"], color="#c0392b", fontsize=7.5, ha="right", va="top")
    # detector inset: landing points on the slit for each angle
    ins = ax.inset_axes([0.875, 0.2, 0.12, 0.62])
    for th, col in zip(ANG, ACOL):
        ys = [y_at(trace(th, y0 + BEAM * dz, dz, R, eps), Z_SLIT) for y0 in
              np.linspace(-1.2, 1.2, 25)]
        for yv in ys:
            ins.plot([0, 1], [yv, yv], color=col, lw=1.2, alpha=0.35)
    ins.set_ylim(-17, 17)
    ins.set_xticks([])
    ins.set_yticks([])
    ins.set_facecolor("#f4f4f4")
    ins.set_title(T[lang]["det"], fontsize=7)
    ax.text(0, -27.5, T[lang]["cap"][k], fontsize=8.2, va="top", ha="left")


def fig_s1(lang, cal):
    def volts(pe):
        v = cal.lens[("L4Ang0d8", pe)].voltages(EK, "spline")
        return "%.0f V / %.0f V" % (v["LV2"][0], v["LV4"][0])
    fig, axes = plt.subplots(2, 2, figsize=(15, 9.6))
    eps = -0.12
    cases = [(0.905, 0.0, 0.0, 0.0, volts(100.0)), (0.905, 1.5, 0.0, 0.0, volts(100.0)),
             (4.525, 0.0, eps, 0.0, volts(20.0)), (4.525, 1.5, eps, 10.0, volts(20.0))]
    for k, (ax, (R, dz, e, tilt, vv)) in enumerate(zip(axes.flat, cases)):
        panel(ax, lang, k, R, dz, e, tilt, vv)
    from matplotlib.lines import Line2D
    fig.legend([Line2D([0], [0], color=c, lw=2) for c in ACOL], T[lang]["legend"], loc="upper right", ncol=3,
               frameon=False, fontsize=9)
    fig.suptitle(T[lang]["title"], x=0.01, ha="left", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(os.path.join(OUT, "fig_S1_slit_focus_%s.png" % lang), dpi=150)
    plt.close(fig)


# --------------------------------------------------------------------------- figure 2: the chain + numbers
C2 = {
    "en": dict(title="From the lens table to the resolution: what each quantity does (L4Ang0d8, Ek 90.5 eV)",
               boxes=["Lens voltages\n(table point or\ninterpolated: du)", "Deflection refocus\nL4Mod·|DeflX|\n(jump → error)",
                      "Field at the sample,\nsample distance Δz", "Angle-image plane\noff the slit by δ",
                      "Ray angle at slit\nα ∝ √R · x_eff\nalong slit: x_eff = s + Δz (45° beam)",
                      "Along the slit (k):\nblur Δθ ≈ δ·α / D\nscale error ∝ δ·Δz·√R",
                      "Across the slit (E):\nslit sets ΔE = PE·w/2R0;\nα adds PE·α²/4, transmission ↓"],
               bars_t="Relative focus-error factors at the same Ek", lab=["√R = √(Ek/PE)\nray steepness at the slit",
                                                                           "du = |V_spline − V_linear| / Ek (%)\n= proxy of the voltage error → δ",
                                                                           "deflection refocus on L4\nat DeflX ±10° (V)"],
               note="Factors are relative (no lens geometry). Along the slit the 45° beam slides the spot by Δz (1 mm per mm); "
                    "it only matters where δ ≠ 0, e.g. where the DeflX refocus (L4Mod) is mis-interpolated.",
               res_t="Nominal ΔE, slit term only\n(w = 0.2 mm assumed, R0 = 200 mm)", tilt="45° beam: spot slides Δz along the slit",
               res=["ΔE ≈ {:.0f} meV", "1° ≈ 0.085 1/Å at Ek 90.5 eV"]),
    "zh": dict(title="从 lens 表到分辨率：每个量起什么作用（L4Ang0d8，Ek 90.5 eV）",
               boxes=["透镜电压\n（表点，或插值：du）", "偏转重聚焦\nL4Mod·|DeflX|\n（跳变 → 误差）",
                      "样品处的电场、\n样品距离 Δz", "角度像平面\n偏离狭缝 δ",
                      "狭缝处光线角度\nα ∝ √R · x_eff\n沿狭缝：x_eff = s + Δz（45° 光束）",
                      "沿狭缝（k）：\n展宽 Δθ ≈ δ·α / D\n标尺误差 ∝ δ·Δz·√R",
                      "垂直狭缝（E）：\n狭缝决定 ΔE = PE·w/2R0；\nα 增加 PE·α²/4，透过率下降"],
               bars_t="同一 Ek 下的相对聚焦误差因子", lab=["√R = √(Ek/PE)\n狭缝处光线的陡度", "du = |V_样条 − V_线性| / Ek (%)\n= 电压误差的估计 → δ",
                                                     "DeflX ±10° 时加在 L4 上的\n重聚焦电压 (V)"],
               note="因子是相对的（没有透镜几何）。沿狭缝方向，45° 光束使光斑滑动 Δz（每 mm 1 mm）；"
                    "只有 δ ≠ 0 时才起作用，例如 DeflX 重聚焦（L4Mod）插值不准时。",
               res_t="名义 ΔE（仅狭缝项，\n假设 w = 0.2 mm，R0 = 200 mm）", tilt="45° 光束：光斑沿狭缝滑动 Δz",
               res=["ΔE ≈ {:.0f} meV", "Ek 90.5 eV 时 1° ≈ 0.085 1/Å"]),
}


def fig_s2(lang, cal):
    import deflector as d
    c = C2[lang]
    if lang == "zh":
        plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
        plt.rcParams["axes.unicode_minus"] = False
    fig = plt.figure(figsize=(15, 8.6))
    ax = fig.add_axes([0.01, 0.42, 0.98, 0.5])
    ax.axis("off")
    ax.set_xlim(0, 100)
    ax.set_ylim(-3, 40)
    pos = [(10, 34), (10, 20), (10, 5), (37, 20), (61, 20), (88, 31), (88, 8)]
    cols = ["#e8f0fb", "#fdebe1", "#eaf7f3", "#fbe9e9", "#f3eefc", "#eef5e8", "#eef5e8"]
    boxes = [ax.text(x, y, txt, ha="center", va="center", fontsize=9.5,
                     bbox=dict(boxstyle="round,pad=0.6", fc=col, ec="#888", lw=0.8))
             for (x, y), txt, col in zip(pos, c["boxes"], cols)]
    fig.canvas.draw()

    def link(i, j, col="#555", ls="-", rad=0.0, a=(1.0, 0.5), b=(0.0, 0.5)):
        ax.annotate("", xy=b, xycoords=boxes[j], xytext=a, textcoords=boxes[i],
                    arrowprops=dict(arrowstyle="-|>", color=col, lw=1.3, ls=ls, shrinkA=4, shrinkB=4,
                                    connectionstyle="arc3,rad=%g" % rad))
    link(0, 3, rad=-0.15)
    link(1, 3)
    link(2, 3, rad=0.15)
    link(3, 4)
    link(4, 5, rad=-0.15)
    link(4, 6, rad=0.15)
    link(2, 4, col="#c0392b", ls="--", rad=0.25, a=(1.0, 0.2), b=(0.5, 0.0))
    ax.text(30, -1.5, c["tilt"], color="#c0392b", fontsize=8.5, ha="center")
    ax.set_title(c["title"], loc="left", fontsize=12)

    # factor bars for PE20/50/100
    pes = [20.0, 50.0, 100.0]
    R = [EK / p for p in pes]
    du = []
    dl4 = []
    for pe in pes:
        t = cal.lens[("L4Ang0d8", pe)]
        s, l = t.voltages(EK, "spline"), t.voltages(EK, "linear")
        du.append(100 * max(abs(s[k][0] - l[k][0]) for k in ("LV2", "LV3", "LV4", "LV5")) / EK)
        r = d.applied(cal, "L4Ang0d8", pe, EK, 10.0, "spline")
        rl = d.applied(cal, "L4Ang0d8", pe, EK, 10.0, "linear")
        dl4.append(abs(r["dV_L4"][0]))
    vals = [np.sqrt(R), du, dl4]
    axes = [fig.add_axes([0.05 + 0.24 * i, 0.1, 0.19, 0.24]) for i in range(3)]
    for ax2, v, lab in zip(axes, vals, c["lab"]):
        ax2.bar(["PE20", "PE50", "PE100"], v, color=["#ec4647", "#00a888", "#f2a600"], width=0.6)
        for i, x in enumerate(v):
            ax2.text(i, x, "%.2g" % x, ha="center", va="bottom", fontsize=9)
        ax2.set_title(lab, fontsize=9.5, loc="left")
        for s_ in ("top", "right"):
            ax2.spines[s_].set_visible(False)
        ax2.set_ylim(0, max(v) * 1.25)
    ax3 = fig.add_axes([0.78, 0.1, 0.2, 0.24])
    dE = [p * 0.2 / 400 * 1000 for p in pes]
    ax3.bar(["PE20", "PE50", "PE100"], dE, color="#999", width=0.6)
    for i, x in enumerate(dE):
        ax3.text(i, x, "%.0f meV" % x, ha="center", va="bottom", fontsize=9)
    ax3.set_title(c["res_t"], fontsize=8.5, loc="left")
    ax3.set_ylim(0, max(dE) * 1.3)
    for s_ in ("top", "right"):
        ax3.spines[s_].set_visible(False)
    ax3.text(0.0, -0.2, c["res"][1], transform=ax3.transAxes, fontsize=8.5)
    fig.text(0.05, 0.385, c["bars_t"], fontsize=10.5)
    fig.text(0.05, 0.015, c["note"], fontsize=9, color="#444")
    fig.savefig(os.path.join(OUT, "fig_S2_chain_%s.png" % lang), dpi=150)
    plt.close(fig)


# --------------------------------------------------------------------------- figure 3: stage moves and DeflX
# Geometry (ANTARES): slit horizontal, along ST. Photon beam at 45 deg in the ST-SN plane. DeflX tilts the line of
# sight across the slit, i.e. along SZ. DeflY is not used.
C3 = {
    "en": dict(
        title="Stage moves (ST, SZ, SN) and DeflX: where the analyser looks on the sample "
              "(slit along ST, DeflX along SZ; schematic)",
        pa="(a) top view (ST–SN): ST or SZ move", pb="(b) top view (ST–SN): SN off by Δz",
        pc="(c) side view (SZ–SN): DeflX with SN off by Δz",
        pd="(d) macro footprint: SZ position of an edge vs DeflX", pe="(e) micro spot: intensity vs DeflX",
        ca="The sample slides under the fixed photon spot:\nthe emission point does not move relative to the\n"
           "analyser, for every DeflX. Only the sample area\nchanges (SPEM positions are set by the spot).",
        cb="The 45° beam is fixed in space: the spot slides along\nST, i.e. ALONG THE SLIT, by Δz (1 mm per mm), for\n"
           "every DeflX. With δ = 0 harmless; with δ ≠ 0 it shifts\nand rescales the angles along the slit.",
        cc="DeflX lines of sight pivot at the lens focal point. On a\nsurface Δz away they hit at Δz·tanθ along SZ, ACROSS\n"
           "the slit (0.18 mm per mm at 10°): field of view moves\nin SZ; energy direction and transmission affected.",
        cd="Scan SZ across an edge with a macro footprint at DeflX −10, 0, +10°:\nthe edge appears at Δz·tanθ. "
           "Slope = SN error; common offset = LAC residual.",
        ce="Micro spot: SZ/ST positions fixed by the spot; the field of view\n(≈ 126 µm PE20, 282 µm PE100 at Ek 90.5) "
           "leaves the spot by Δz·tanθ.",
        sample="sample", beam="X-ray beam (45°)", lens="analyser", spot="photon spot", fp="focal point",
        slit="slit ∥ ST", defl=["DeflX −10°", "DeflX 0°", "DeflX +10°"], dz="Δz",
        slide="spot slides Δz along ST", xc="DeflX θ (deg)", yc="apparent SZ of the edge (mm)",
        yd="relative intensity", lab_dz="Δz = {:+.1f} mm", lac="Δz = +0.5 mm, LAC residual 0.05 mm"),
    "zh": dict(
        title="样品台移动（ST、SZ、SN）与 DeflX：分析器在样品上看哪里（狭缝沿 ST，DeflX 沿 SZ；示意）",
        pa="(a) 俯视（ST–SN）：ST 或 SZ 移动", pb="(b) 俯视（ST–SN）：SN 偏 Δz",
        pc="(c) 侧视（SZ–SN）：SN 偏 Δz 时的 DeflX",
        pd="(d) 大光斑：边缘的 SZ 位置随 DeflX 变化", pe="(e) 微光斑：强度随 DeflX 变化",
        ca="样品在固定的光斑下滑动：\n发射点相对分析器不动，对任何 DeflX 都一样。\n只改变看到的样品区域（SPEM 位置由光斑决定）。",
        cb="45° 光束在空间中固定：光斑沿 ST、也就是\n沿狭缝滑动 Δz（每 mm 1 mm），与 DeflX 无关。\n"
           "δ = 0 时无害；δ ≠ 0 时沿狭缝的角度平移并改变标尺。",
        cc="DeflX 的视线绕透镜焦点转动。表面偏 Δz 时，\n它们沿 SZ、即垂直于狭缝落在 Δz·tanθ 处（10° 时\n"
           "每 mm 0.18 mm）：视场沿 SZ 移动，影响能量方向和透过率。",
        cd="用大光斑在 DeflX −10、0、+10° 下沿 SZ 扫一条边：\n边缘出现在 Δz·tanθ 处。斜率 = SN 误差；共同偏移 = LAC 残差。",
        ce="微光斑：SZ/ST 位置由光斑决定；视场（Ek 90.5 时 PE20 约 126 µm，\nPE100 约 282 µm）偏离光斑 Δz·tanθ。",
        sample="样品", beam="X 射线（45°）", lens="分析器", spot="光斑", fp="焦点",
        slit="狭缝 ∥ ST", defl=["DeflX −10°", "DeflX 0°", "DeflX +10°"], dz="Δz",
        slide="光斑沿 ST 滑动 Δz", xc="DeflX θ (°)", yc="边缘的表观 SZ 位置 (mm)",
        yd="相对强度", lab_dz="Δz = {:+.1f} mm", lac="Δz = +0.5 mm，LAC 残差 0.05 mm"),
}
DCOL = ["#257de0", "#191919", "#f47230"]


def _frame(ax, c, dz, horiz):
    """Common drawing: analyser nose, axis, sample at SN = -dz. horiz: label of the horizontal stage axis."""
    ax.set_xlim(-9, 9)
    ax.set_ylim(-3.5, 12.8)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.plot([-4, -1.2, 1.2, 4], [11.5, 9, 9, 11.5], color="#191919", lw=2)
    ax.text(0, 12.0, c["lens"], ha="center", fontsize=8.5)
    ax.plot([0, 0], [-2.8, 9], color="#c0392b", lw=0.8, ls="--")
    ax.add_patch(Rectangle((-7.5, -dz - 0.6), 15, 0.6, color="#d8d8d8", ec="#555", lw=0.8))
    ax.text(-7.3, -dz - 1.4, c["sample"], fontsize=8)
    ax.plot([0], [0], "+", color="#c0392b", ms=11, mew=1.6)
    ax.text(0.35, 0.35, c["fp"], color="#c0392b", fontsize=7.5)
    ax.annotate("", xy=(-7.8, 11.6), xytext=(-7.8, 9.4), arrowprops=dict(arrowstyle="->", color="#555"))
    ax.text(-7.5, 11.0, "SN", fontsize=8)
    ax.annotate("", xy=(-5.4, 9.4), xytext=(-7.8, 9.4), arrowprops=dict(arrowstyle="->", color="#555"))
    ax.text(-6.2, 8.6, horiz, fontsize=8)


def fig_s3(lang):
    c = C3[lang]
    fig = plt.figure(figsize=(15, 10.5))
    axa = fig.add_axes([0.01, 0.50, 0.31, 0.42])
    axb = fig.add_axes([0.345, 0.50, 0.31, 0.42])
    axc = fig.add_axes([0.68, 0.50, 0.31, 0.42])
    axd = fig.add_axes([0.07, 0.11, 0.38, 0.22])
    axe = fig.add_axes([0.57, 0.11, 0.38, 0.22])

    # (a) ST / SZ move
    _frame(axa, c, 0.0, "ST (∥ slit)")
    axa.plot([-7, 0], [7, 0], color="#1aa0d0", lw=2)
    axa.text(-7, 7.4, c["beam"], color="#1aa0d0", fontsize=8)
    axa.plot([0], [0], "o", ms=9, mfc="none", mec="#f39c12", mew=2)
    axa.plot([0, 0], [0, 9], color="#191919", lw=1.4)
    axa.annotate("", xy=(6.5, -1.6), xytext=(2.5, -1.6), arrowprops=dict(arrowstyle="<->", color="#555", lw=1.2))
    axa.text(4.5, -1.2, "ST / SZ", ha="center", fontsize=8)
    axa.set_title(c["pa"], loc="left", fontsize=10.5, fontweight="bold")

    # (b) SN error in the beam plane: spot slides along ST
    dz = 2.0
    _frame(axb, c, dz, "ST (∥ slit)")
    axb.plot([-7, dz], [7, -dz], color="#1aa0d0", lw=2)                       # fixed beam line y = -x
    axb.text(-7, 7.4, c["beam"], color="#1aa0d0", fontsize=8)
    axb.plot([dz], [-dz], "o", ms=9, mfc="none", mec="#f39c12", mew=2)
    axb.plot([0, 0], [-dz, 9], color="#191919", lw=1.4)
    axb.annotate("", xy=(dz, -dz - 1.0), xytext=(0, -dz - 1.0), arrowprops=dict(arrowstyle="<->", color="#f39c12"))
    axb.text(dz + 0.4, -dz - 1.35, c["slide"], color="#d68910", fontsize=8)
    axb.annotate("", xy=(-0.5, -dz), xytext=(-0.5, 0), arrowprops=dict(arrowstyle="<->", color="#c0392b"))
    axb.text(-1.8, -1.2, c["dz"], color="#c0392b", fontsize=9)
    axb.set_title(c["pb"], loc="left", fontsize=10.5, fontweight="bold")

    # (c) DeflX fan in the SZ-SN plane
    _frame(axc, c, dz, "SZ (across slit)")
    for th, col in zip((-10, 0, 10), DCOL):
        t = np.tan(np.radians(th))
        axc.plot([t * 9, -t * dz], [9, -dz], color=col, lw=1.5)
    axc.plot([0], [-dz], "o", ms=9, mfc="none", mec="#f39c12", mew=2)
    axc.annotate("", xy=(-0.5, -dz), xytext=(-0.5, 0), arrowprops=dict(arrowstyle="<->", color="#c0392b"))
    axc.text(-1.8, -1.2, c["dz"], color="#c0392b", fontsize=9)
    from matplotlib.lines import Line2D
    axc.legend([Line2D([0], [0], color=k, lw=2) for k in DCOL], c["defl"], loc="upper right", fontsize=8,
               frameon=False)
    axc.set_title(c["pc"], loc="left", fontsize=10.5, fontweight="bold")

    for x, txt in ((0.015, c["ca"]), (0.35, c["cb"]), (0.685, c["cc"])):
        fig.text(x, 0.47, txt, fontsize=8.6, va="top")

    # (d) SZ parallax of an edge
    th = np.linspace(-15, 15, 61)
    for dzv, col in ((-0.5, "#257de0"), (0.0, "#191919"), (0.5, "#f47230")):
        axd.plot(th, dzv * np.tan(np.radians(th)), color=col, lw=2, label=c["lab_dz"].format(dzv))
    axd.plot(th, 0.5 * np.tan(np.radians(th)) + 0.05, color="#f47230", lw=1.2, ls=":", label=c["lac"])
    axd.set_xlabel(c["xc"])
    axd.set_ylabel(c["yc"], fontsize=8.5)
    axd.set_title(c["pd"], loc="left", fontsize=10.5, fontweight="bold")
    axd.legend(fontsize=8, frameon=False)
    axd.grid(True, color="#e6e6e6")
    fig.text(0.07, 0.035, c["cd"], fontsize=8.6, va="top")

    # (e) micro spot: intensity vs DeflX (field of view ~ exp(-(r/R)^6), ElectronDeflection model)
    for pe, rf, ls in ((20, 0.126, "-"), (100, 0.282, "--")):
        for dzv, col in ((0.3, "#00a888"), (0.6, "#ec4647")):
            r = np.abs(dzv * np.tan(np.radians(th)))
            axe.plot(th, np.exp(-(r / rf) ** 6), color=col, ls=ls, lw=2,
                     label="PE%d, %s" % (pe, c["lab_dz"].format(dzv)))
    axe.set_xlabel(c["xc"])
    axe.set_ylabel(c["yd"])
    axe.set_ylim(0, 1.08)
    axe.set_title(c["pe"], loc="left", fontsize=10.5, fontweight="bold")
    axe.legend(fontsize=7.5, frameon=False, ncol=2, loc="lower center")
    axe.grid(True, color="#e6e6e6")
    fig.text(0.57, 0.035, c["ce"], fontsize=8.6, va="top")
    for ax_ in (axd, axe):
        for s_ in ("top", "right"):
            ax_.spines[s_].set_visible(False)
    fig.suptitle(c["title"], x=0.01, ha="left", fontsize=12)
    fig.savefig(os.path.join(OUT, "fig_S3_stage_deflection_%s.png" % lang), dpi=150)
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    cal = a.load()
    for lang in ("en", "zh"):
        if lang == "zh":
            plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
            plt.rcParams["axes.unicode_minus"] = False
        else:
            plt.rcParams["font.sans-serif"] = ["DejaVu Sans"]
        fig_s1(lang, cal)
        fig_s2(lang, cal)
        fig_s3(lang)
    print("written to", OUT)


if __name__ == "__main__":
    main()

