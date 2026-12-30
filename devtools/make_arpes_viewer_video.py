"""Generate South Park paper-cutout style animated User Guide videos (1080p MP4 + SRT)
for ARPES viewer (English ``en`` and French ``fr``).

Uses real screenshots from ``docs/images/`` inside a South Park paper-cutout desk/monitor scene
with two expressive characters (Alex & Dr. Soleil), natural neural voiceover, audio-synced mouth
animation, upbeat plucked acoustic background music, and burned-in + SRT subtitles.

Output:
  docs/video/ARPES_viewer_guide_<lang>.mp4  (1920x1080, 24 fps, H.264 + AAC)
  docs/video/ARPES_viewer_guide_<lang>.srt  (time-synced subtitles)

Usage:
  python3 devtools/make_arpes_viewer_video.py [en|fr|all]   (default: en)
"""

from __future__ import annotations

import asyncio
import math
import subprocess
import sys
import wave
from dataclasses import dataclass
from pathlib import Path

import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent.parent
IMG_DIR = HERE / "docs" / "images"
OUT_DIR = HERE / "docs" / "video"
CACHE_DIR = Path("/tmp/arpes_viewer_sp_video_cache")

W, H = 1920, 1080
FPS = 24
AUDIO_SR = 24000

VOICES = {
    "en": {
        "user": ("en-US-AndrewNeural", "+5%"),
        "sci": ("en-US-BrianMultilingualNeural", "+3%"),
    },
    "fr": {
        "user": ("fr-FR-YvesNeural", "+4%"),
        "sci": ("fr-FR-YvetteNeural", "+3%"),
    },
}


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


@dataclass
class Line:
    scene: str            # "office" | "monitor" | "outro"
    speaker: str          # "user" | "sci"
    text: str
    subtitle: str
    images: tuple[str, ...] = ()   # 1 or 2 filenames in docs/images/
    callout: str = ""
    mon_label: str = ""
    pose: str = "talk"
    pause_after: float = 0.35


SCRIPTS: dict[str, list[Line]] = {
    "en": [
        Line(
            scene="office", speaker="user", pose="walk_in",
            callout="ARPES VIEWER · QUICK TOUR",
            text="I just got back from beamtime with hundreds of ARPES cuts, Fermi maps, and photon-energy scans! How do I ever turn all this raw data into a publication figure?!",
            subtitle="Alex: Hundreds of ARPES cuts, Fermi maps, and hv scans — how do I turn them into a paper figure?!",
        ),
        Line(
            scene="office", speaker="sci", pose="point",
            callout="INSTALL ONCE:  pip install arpes-viewer",
            text="Easy! Open ARPES viewer! Just run pip install arpes-viewer, and you can browse, clean, convert to momentum space, fit bands, compare with DFT, and compose paper-ready figures in one place.",
            subtitle="Dr. Soleil: Easy! Install ARPES viewer (pip install arpes-viewer) — one tool from raw data to paper figures.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="1. LOAD DATA FROM 10+ SYNCHROTRONS",
            images=("main_window.png", "loader_dialog.png"),
            mon_label="Main Window & Multi-Facility Loader (SOLEIL, Diamond, MAX IV, ALS, ALBA, BESSY...)",
            text="First, load your folder! ARPES viewer natively reads SOLEIL ANTARES and CASSIOPEE, Diamond, MAX IV, ALS, ALBA, Elettra, BESSY, and more — and lists every scan with its experiment log.",
            subtitle="1. Load data from SOLEIL, Diamond, MAX IV, ALS, ALBA, BESSY & more — browse all scans in the main panel.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="2. INTERACTIVE VIEWERS & LINKED CURSORS",
            images=("map_contour.png", "cut_viewer.png"),
            mon_label="Fermi-Surface Map Contour & Linked Energy-Angle Cut Viewers",
            text="Double-click any dataset to open its viewer: cuts, Fermi-surface maps, kz scans, and spin curves — each with linked cursors so you can slice through constant-energy contours in real time.",
            subtitle="2. Interactive viewers: cuts, Fermi maps, kz & spin scans with linked cursors.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="NANO-ARPES SPEM & ARBITRARY CUTS",
            images=("spatial_scan.png", "arbitrary_cut_path.png"),
            mon_label="Spatially Resolved Nano-ARPES (SPEM) & Arbitrary k-Path Cuts",
            text="Working on nano-ARPES? Inspect spatially resolved SPEM maps directly, click any spot on your flake to see its spectrum, or draw arbitrary cuts along any high-symmetry direction!",
            subtitle="Inspect nano-ARPES SPEM maps point-by-point, or slice Arbitrary Cuts along any direction!",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="3. BASIC TAB · DEGRID, FERMI EDGE & k-SPACE",
            images=("degrid_dialog.png", "fermi_dialog.png"),
            mon_label="Basic Tab · Detector De-gridding & Fermi-Edge Calibration",
            text="In the Basic tab, clean your data in a few clicks: remove detector grid lines first, fit the Fermi edge to calibrate zero binding energy, and apply Fermi-surface or background corrections.",
            subtitle="3. Basic tab: remove detector grid first, fit Fermi edge, and subtract background.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="MOMENTUM CONVERSION (kx, ky, kz) & BRILLOUIN ZONE",
            images=("k_map_with_bz.png", "kz_map_in_k.png"),
            mon_label="k-Space Map with Brillouin Zone Overlay & kz Dispersion Map",
            text="Then convert cuts, maps, and photon-energy scans directly into momentum space — kx, ky, and kz — and draw the exact Brillouin zone right on top of your Fermi surface!",
            subtitle="Convert cuts, maps & hv scans to kx, ky, kz and overlay the Brillouin zone!",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="4. ADVANCED TAB · CURVATURE, MDC/EDC FITS & 3D",
            images=("process_dialog.png", "mdc_fit_panel.png"),
            mon_label="Advanced Tab · 2D Curvature / Derivatives & MDC/EDC Fitting",
            text="Need to bring out faint bands? The Advanced tab gives you 2D curvature, second derivatives, minimum gradient, and quantitative MDC and EDC peak fitting — even self-energy extraction!",
            subtitle="4. Advanced tab: curvature, 2nd derivatives, MDC/EDC fitting & self-energy extraction.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="DICHROISM, CUT ARITHMETIC & 3D FERMI SURFACES",
            images=("cut_arithmetic.png", "volume_view.png"),
            mon_label="Cut Arithmetic (Circular/Linear Dichroism) & Interactive 3D Volume View",
            text="You can also compute circular or linear dichroism with Cut arithmetic, inspect stack plots, or rotate your full three-dimensional Fermi surface in the 3D volume viewer!",
            subtitle="Compute dichroism with Cut arithmetic, or explore 3D Fermi surfaces in Volume View!",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="5. FIGURE TAB · COMPARE WITH DFT & COMPOSE FIGURES",
            images=("bands_compare.png", "figure_composer.png"),
            mon_label="Theory Band Comparison (VASP, QE, Wannier90, Wien2k) & Figure Composer",
            text="Ready to publish? Overlay calculated bands from VASP, Quantum ESPRESSO, Wannier90, or Wien2k, then arrange your panels in the Figure Composer and export crisp PNG, PDF, or SVG figures!",
            subtitle="5. Figure tab: compare with DFT/Wannier bands and lay out manuscript figures (PNG/PDF/SVG).",
        ),
        Line(
            scene="monitor", speaker="user", pose="celebrate",
            callout="BONUS · BUILT-IN AI ASSISTANT & AUTOSAVE!",
            images=("assistant_setup.png", "example_figure_1.png"),
            mon_label="AI Assistant Panel (Step-by-Step Control + Pause) & Publication Output",
            text="Whoa, it even has an AI assistant panel that stays local on my data, lets me pause at any step, and autosaves every derived dataset so nothing is ever lost!",
            subtitle="Bonus: Built-in AI assistant (with live Pause control) + automatic crash recovery & autosave!",
        ),
        Line(
            scene="outro", speaker="sci", pose="celebrate",
            callout="ARPES VIEWER · 5-STEP ANALYSIS WORKFLOW",
            text="From raw synchrotron files to publication-ready figures in five clean steps. Happy analyzing with ARPES viewer!",
            subtitle="5 Steps: 1) Load data  2) Inspect viewers  3) Clean & k-space  4) Fit & 3D  5) DFT & Figure Composer!",
            pause_after=1.4,
        ),
    ],
    "fr": [
        Line(
            scene="office", speaker="user", pose="walk_in",
            callout="ARPES VIEWER · VISITE GUIDÉE",
            text="Je reviens de temps de faisceau avec des centaines de coupes ARPES, cartes de Fermi et scans en énergie de photon ! Comment transformer tout ça en figure pour mon article ?!",
            subtitle="Alex : Des centaines de fichiers ARPES — comment transformer ces données en figure publiable ?!",
        ),
        Line(
            scene="office", speaker="sci", pose="point",
            callout="INSTALLATION :  pip install arpes-viewer",
            text="Facile ! Ouvre ARPES viewer ! Un simple pip install arpes-viewer suffit pour parcourir, nettoyer, convertir en espace k, ajuster tes bandes, comparer à la DFT et composer tes figures.",
            subtitle="Dr Soleil : Installe ARPES viewer (pip install arpes-viewer) — des données brutes jusqu'aux figures.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="1. CHARGER LES DONNÉES DE 10+ SYNCHROTRONS",
            images=("main_window.png", "loader_dialog.png"),
            mon_label="Fenêtre principale & Chargeur multi-lignes (SOLEIL, Diamond, MAX IV, ALS, ALBA...)",
            text="D'abord, charge ton dossier ! ARPES viewer lit nativement SOLEIL ANTARES et CASSIOPEE, Diamond, MAX IV, ALS, ALBA, Elettra, BESSY et d'autres, avec le journal d'expérience complet.",
            subtitle="1. Charge tes données (SOLEIL, Diamond, MAX IV, ALS, ALBA, BESSY...) et le journal d'expérience.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="2. VISIONNEUSES INTERACTIVES ET CURSEURS LIÉS",
            images=("map_contour.png", "cut_viewer.png"),
            mon_label="Cartes de surface de Fermi & Coupes énergie-angle liées",
            text="Double-clique sur un jeu de données : coupes, cartes de Fermi, scans kz et courbes de spin s'ouvrent avec des curseurs liés pour explorer tes contours à énergie constante en direct.",
            subtitle="2. Visionneuses interactives : coupes, cartes de Fermi, kz et spin avec curseurs liés.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="NANO-ARPES SPEM ET COUPES ARBITRAIRES",
            images=("spatial_scan.png", "arbitrary_cut_path.png"),
            mon_label="Cartographie spatiale Nano-ARPES (SPEM) & Coupes arbitraires",
            text="Tu fais du nano-ARPES ? Explore tes cartes SPEM point par point sur ton feuillet, ou trace des coupes arbitraires le long de n'importe quelle direction de haute symétrie !",
            subtitle="Explore tes cartes nano-ARPES SPEM ou trace des coupes arbitraires selon n'importe quel axe !",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="3. ONGLET BASIC · DÉGRILLAGE, FERMI ET ESPACE k",
            images=("degrid_dialog.png", "fermi_dialog.png"),
            mon_label="Onglet Basic · Suppression de grille détecteur & Calibration du niveau de Fermi",
            text="Dans l'onglet Basic, nettoie tes spectres en quelques clics : enlève d'abord la grille du détecteur, ajuste le niveau de Fermi et applique la soustraction de fond.",
            subtitle="3. Onglet Basic : dégrillage détecteur d'abord, ajustement du niveau de Fermi et fond continu.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="CONVERSION EN IMPULSION (kx, ky, kz) ET ZONE DE BRILLOUIN",
            images=("k_map_with_bz.png", "kz_map_in_k.png"),
            mon_label="Carte en espace k avec Zone de Brillouin & Carte de dispersion kz",
            text="Ensuite, convertis tes coupes, cartes et scans en énergie de photon directement en espace k — kx, ky et kz — et superpose la zone de Brillouin exacte sur ta surface de Fermi !",
            subtitle="Convertis coupes, cartes et scans hv en kx, ky, kz et superpose la zone de Brillouin !",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="4. ONGLET ADVANCED · COURBURE, FITS MDC/EDC ET 3D",
            images=("process_dialog.png", "mdc_fit_panel.png"),
            mon_label="Onglet Advanced · Courbure 2D / Dérivées & Ajustements MDC/EDC",
            text="Besoin de révéler des bandes faibles ? L'onglet Advanced offre courbure 2D, dérivées secondes, gradient minimum, et ajustements quantitatifs MDC et EDC jusqu'à la self-énergie !",
            subtitle="4. Onglet Advanced : courbure 2D, dérivées, ajustements MDC/EDC et self-énergie.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="DICHROÏSME, ARITHMÉTIQUE ET SURFACES DE FERMI 3D",
            images=("cut_arithmetic.png", "volume_view.png"),
            mon_label="Arithmétique de coupes (Dichroïsme) & Vue volumique 3D interactive",
            text="Tu peux aussi calculer le dichroïsme circulaire ou linéaire, empiler des spectres, ou faire pivoter toute ta surface de Fermi en trois dimensions dans la vue volumique 3D !",
            subtitle="Calcule le dichroïsme ou explore tes surfaces de Fermi 3D dans la vue volumique !",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="5. ONGLET FIGURE · COMPARAISON DFT ET COMPOSITEUR",
            images=("bands_compare.png", "figure_composer.png"),
            mon_label="Comparaison bandes DFT (VASP, QE, Wannier90, Wien2k) & Compositeur de figures",
            text="Prêt à publier ? Superpose les bandes calculées depuis VASP, Quantum ESPRESSO, Wannier90 ou Wien2k, puis mets en page tes panneaux dans le Compositeur et exporte en PNG, PDF ou SVG !",
            subtitle="5. Onglet Figure : compare aux bandes DFT/Wannier et exporte tes figures (PNG/PDF/SVG).",
        ),
        Line(
            scene="monitor", speaker="user", pose="celebrate",
            callout="BONUS · ASSISTANT IA INTÉGRÉ ET SAUVEGARDE AUTO !",
            images=("assistant_setup.png", "example_figure_1.png"),
            mon_label="Panneau Assistant IA (Contrôle pas à pas + Pause) & Rendu publication",
            text="Génial, il y a même un panneau Assistant IA qui garde mes données en local, me laisse mettre en pause à tout moment, et sauvegarde automatiquement chaque étape !",
            subtitle="Bonus : Assistant IA intégré (avec bouton Pause) + sauvegarde automatique anti-crash !",
        ),
        Line(
            scene="outro", speaker="sci", pose="celebrate",
            callout="ARPES VIEWER · MÉMO D'ANALYSE EN 5 ÉTAPES",
            text="Des fichiers synchrotron bruts jusqu'aux figures prêtes pour publication en cinq étapes claires. Bonne analyse avec ARPES viewer !",
            subtitle="5 étapes : 1) Charger  2) Explorer  3) Nettoyer & espace k  4) Fitter & 3D  5) DFT & Compositeur !",
            pause_after=1.4,
        ),
    ],
}

OUTRO_UI = {
    "en": {
        "title": "ARPES viewer — 5-Step Analysis Workflow",
        "steps": [
            ("1", "Load multi-facility data", "SOLEIL, Diamond, MAX IV, ALS, ALBA, BESSY — browse scans & experiment log"),
            ("2", "Explore with interactive viewers", "Linked cursors on cuts, Fermi maps, nano-ARPES SPEM & Arbitrary cuts"),
            ("3", "Clean & convert to k-space (Basic)", "Degrid first -> Fermi-edge fit -> kx, ky, kz conversion + Brillouin zone"),
            ("4", "Enhance, fit & visualize 3D (Advanced)", "2D curvature, MDC/EDC & self-energy fits, dichroism & 3D Fermi surface"),
            ("5", "Compare with theory & compose figures", "Overlay DFT/Wannier bands -> Figure Composer -> export PNG / PDF / SVG"),
        ],
    },
    "fr": {
        "title": "ARPES viewer — Mémo d'analyse en 5 étapes",
        "steps": [
            ("1", "Charger vos données multi-synchrotrons", "SOLEIL, Diamond, MAX IV, ALS, ALBA, BESSY — scans et journal d'expérience"),
            ("2", "Explorer avec les visionneuses interactives", "Curseurs liés sur coupes, cartes Fermi, nano-ARPES SPEM et coupes arbitraires"),
            ("3", "Nettoyer et convertir en espace k (Basic)", "Dégrillage d'abord -> niveau de Fermi -> kx, ky, kz + Zone de Brillouin"),
            ("4", "Affiner, fitter et explorer en 3D (Advanced)", "Courbure 2D, fits MDC/EDC et self-énergie, dichroïsme et vue 3D"),
            ("5", "Comparer à la théorie et publier (Figure)", "Bandes DFT/Wannier -> Compositeur de figures -> export PNG / PDF / SVG"),
        ],
    },
}


# ---------------------------------------------------------------------------------------------------------------------
# Audio & Fast Paper-Cutout Engine
# ---------------------------------------------------------------------------------------------------------------------

async def _synth_all_tts(lang: str, lines: list[Line]) -> list[Path]:
    lang_cache = CACHE_DIR / lang
    lang_cache.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for i, line in enumerate(lines):
        mp3 = lang_cache / f"line_{i:02d}.mp3"
        wav = lang_cache / f"line_{i:02d}.wav"
        txt_cache = lang_cache / f"line_{i:02d}.txt"
        voice, rate = VOICES[lang][line.speaker]
        key = f"{voice}|{rate}|{line.text}"
        if not wav.exists() or not txt_cache.exists() or txt_cache.read_text(encoding="utf-8") != key:
            for attempt in range(5):
                try:
                    comm = edge_tts.Communicate(line.text, voice, rate=rate)
                    await comm.save(str(mp3))
                    break
                except Exception:
                    if attempt == 4:
                        raise
                    await asyncio.sleep(1.2 * (attempt + 1))
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ar", str(AUDIO_SR), "-ac", "1", str(wav)],
                check=True,
            )
            txt_cache.write_text(key, encoding="utf-8")
            await asyncio.sleep(0.3)
        paths.append(wav)
    return paths


def read_wav_mono(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def synthesize_bgm(duration_s: float, sr: int = AUDIO_SR) -> np.ndarray:
    n_total = int(duration_s * sr) + sr
    out = np.zeros(n_total, dtype=np.float32)
    rng = np.random.default_rng(19)

    def pluck(freq: float, dur: float, amp: float = 0.24, decay: float = 0.994) -> np.ndarray:
        n = int(dur * sr)
        period = max(2, int(round(sr / freq)))
        buf = rng.uniform(-1.0, 1.0, period).astype(np.float32)
        buf -= buf.mean()
        y = np.zeros(n, dtype=np.float32)
        for i in range(n):
            val = buf[i % period]
            y[i] = val
            buf[i % period] = decay * 0.5 * (val + buf[(i + 1) % period])
        return y * amp

    step = 0.25
    pattern = [
        (110.0, 440.0), (0, 554.37), (164.81, 659.25), (0, 554.37),
        (110.0, 440.0), (0, 493.88), (164.81, 554.37), (0, 440.0),
        (146.83, 587.33), (0, 739.99), (110.0, 659.25), (0, 587.33),
        (164.81, 659.25), (0, 739.99), (123.47, 659.25), (0, 554.37),
    ]
    cache: dict[tuple[float, float], np.ndarray] = {}
    t, idx = 0.0, 0
    while t < duration_s:
        bass_f, high_f = pattern[idx % len(pattern)]
        pos = int(t * sr)
        if bass_f > 0:
            key = (bass_f, 0.45)
            if key not in cache:
                cache[key] = pluck(bass_f, 0.45, amp=0.22, decay=0.996)
            seg = cache[key]
            end = min(n_total, pos + len(seg))
            out[pos:end] += seg[: end - pos]
        if high_f > 0:
            key = (high_f, 0.24)
            if key not in cache:
                cache[key] = pluck(high_f, 0.24, amp=0.14, decay=0.990)
            seg = cache[key]
            end = min(n_total, pos + len(seg))
            out[pos:end] += seg[: end - pos]
        t += step
        idx += 1

    fade = min(int(1.2 * sr), n_total // 4)
    out[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
    out[n_total - fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return out[: int(duration_s * sr)]


def write_wav_mono(path: Path, samples: np.ndarray, sr: int = AUDIO_SR) -> None:
    pcm = (np.clip(samples, -0.98, 0.98) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def make_paper_grain(w: int, h: int) -> Image.Image:
    rng = np.random.default_rng(11)
    noise = rng.normal(128, 7, (h // 2, w // 2)).clip(105, 150).astype(np.uint8)
    return Image.fromarray(noise, mode="L").resize((w, h), Image.BILINEAR)


def _apply_grain(im: Image.Image, grain: Image.Image) -> Image.Image:
    rgb = np.asarray(im.convert("RGB"), dtype=np.int16)
    g = np.asarray(grain, dtype=np.int16) - 128
    return Image.fromarray(np.clip(rgb + g[:, :, None], 0, 255).astype(np.uint8), mode="RGB")


def paste_cutout_shadow(canvas: Image.Image, img: Image.Image, x: int, y: int,
                        offset: tuple[int, int] = (7, 9), alpha: int = 85) -> None:
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    mask = img.split()[3]
    shadow_alpha = mask.point(lambda p: int(p * (alpha / 255.0)))
    shadow = Image.new("RGB", img.size, (18, 20, 26))
    canvas.paste(shadow, (x + offset[0], y + offset[1]), shadow_alpha)
    canvas.paste(img, (x, y), mask)


_CHAR_CACHE: dict[tuple, Image.Image] = {}


def draw_character(role: str, mouth_open: float = 0.0, look_dx: float = 0.0,
                   arm_pose: str = "idle", scale: float = 1.0) -> Image.Image:
    m_state = 2 if mouth_open > 0.38 else (1 if mouth_open > 0.14 else 0)
    key = (role, m_state, int(round(look_dx)), arm_pose, round(scale, 2))
    if key in _CHAR_CACHE:
        return _CHAR_CACHE[key]

    cw, ch = 320, 420
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = cw // 2
    outline = (28, 24, 22, 255)

    if role == "user":
        coat, coat_dark, pants, mitten, skin = (
            (36, 158, 168, 255), (26, 120, 128, 255), (58, 76, 118, 255),
            (196, 62, 52, 255), (255, 214, 184, 255),
        )
    else:
        coat, coat_dark, pants, mitten, skin = (
            (242, 244, 248, 255), (205, 212, 222, 255), (54, 62, 74, 255),
            (255, 214, 184, 255), (250, 206, 176, 255),
        )

    d.ellipse((cx - 72, 362, cx - 8, 398), fill=(26, 26, 30, 255), outline=outline, width=3)
    d.ellipse((cx + 8, 362, cx + 72, 398), fill=(26, 26, 30, 255), outline=outline, width=3)
    d.rectangle((cx - 56, 326, cx + 56, 374), fill=pants, outline=outline, width=3)
    d.line((cx, 336, cx, 374), fill=outline, width=3)

    body_poly = [(cx - 78, 338), (cx - 64, 208), (cx + 64, 208), (cx + 78, 338)]
    d.polygon(body_poly, fill=coat, outline=outline)
    d.line(body_poly + [body_poly[0]], fill=outline, width=4)

    if role == "user":
        d.line((cx, 214, cx, 336), fill=coat_dark, width=4)
        d.rectangle((cx - 52, 272, cx - 20, 304), fill=coat_dark, outline=outline, width=2)
        d.rectangle((cx + 20, 272, cx + 52, 304), fill=coat_dark, outline=outline, width=2)
    else:
        d.polygon([(cx - 24, 212), (cx + 24, 212), (cx + 16, 334), (cx - 16, 334)],
                  fill=(46, 128, 86, 255), outline=outline)
        d.polygon([(cx - 24, 212), (cx - 48, 252), (cx - 20, 262)], fill=coat_dark, outline=outline)
        d.polygon([(cx + 24, 212), (cx + 48, 252), (cx + 20, 262)], fill=coat_dark, outline=outline)
        d.line([(cx - 14, 212), (cx + 4, 268), (cx + 14, 212)], fill=(38, 108, 196, 255), width=4)
        d.rectangle((cx - 10, 266, cx + 18, 294), fill=(255, 255, 255, 255), outline=(38, 108, 196, 255), width=3)
        d.rectangle((cx - 7, 269, cx + 15, 277), fill=(38, 108, 196, 255))

    if arm_pose == "point":
        d.polygon([(cx - 64, 224), (cx - 98, 286), (cx - 72, 298), (cx - 52, 248)], fill=coat, outline=outline)
        d.ellipse((cx - 104, 274, cx - 68, 310), fill=mitten, outline=outline, width=3)
        d.polygon([(cx + 58, 226), (cx + 124, 196), (cx + 134, 222), (cx + 66, 252)], fill=coat, outline=outline)
        d.ellipse((cx + 114, 186, cx + 150, 222), fill=mitten, outline=outline, width=3)
        if role == "sci":
            d.line((cx + 134, 200, cx + 158, 128), fill=(120, 74, 34, 255), width=5)
            d.ellipse((cx + 153, 120, cx + 164, 131), fill=(228, 46, 46, 255))
    elif arm_pose == "celebrate":
        d.polygon([(cx - 62, 230), (cx - 118, 168), (cx - 96, 152), (cx - 50, 212)], fill=coat, outline=outline)
        d.polygon([(cx + 62, 230), (cx + 118, 168), (cx + 96, 152), (cx + 50, 212)], fill=coat, outline=outline)
        d.ellipse((cx - 130, 142, cx - 92, 180), fill=mitten, outline=outline, width=3)
        d.ellipse((cx + 92, 142, cx + 130, 180), fill=mitten, outline=outline, width=3)
    else:
        d.polygon([(cx - 64, 224), (cx - 98, 286), (cx - 72, 298), (cx - 52, 248)], fill=coat, outline=outline)
        d.polygon([(cx + 64, 224), (cx + 98, 286), (cx + 72, 298), (cx + 52, 248)], fill=coat, outline=outline)
        d.ellipse((cx - 104, 274, cx - 68, 310), fill=mitten, outline=outline, width=3)
        d.ellipse((cx + 68, 274, cx + 104, 310), fill=mitten, outline=outline, width=3)

    hy, hr = 136, 82
    d.ellipse((cx - hr, hy - hr, cx + hr, hy + hr), fill=skin, outline=outline, width=4)

    if role == "user":
        d.pieslice((cx - hr - 3, hy - hr - 14, cx + hr + 3, hy + hr - 10), 185, 355,
                   fill=(206, 46, 46, 255), outline=outline, width=4)
        d.rounded_rectangle((cx - hr - 6, hy - 34, cx + hr + 6, hy - 8), radius=10,
                            fill=(38, 92, 178, 255), outline=outline, width=4)
        d.ellipse((cx - 22, hy - hr - 34, cx + 22, hy - hr + 6),
                  fill=(244, 206, 52, 255), outline=outline, width=4)
    else:
        for ox, oy, rx, ry in [(-56, -54, 30, 26), (-22, -72, 34, 26), (18, -74, 34, 26),
                               (54, -56, 30, 26), (-70, -24, 18, 26), (70, -24, 18, 26)]:
            d.ellipse((cx + ox - rx, hy + oy - ry, cx + ox + rx, hy + oy + ry),
                      fill=(74, 52, 38, 255), outline=outline, width=3)

    ey = hy + 6
    d.ellipse((cx - 46, ey - 28, cx + 2, ey + 24), fill=(255, 255, 255, 255), outline=outline, width=3)
    d.ellipse((cx - 2, ey - 28, cx + 46, ey + 24), fill=(255, 255, 255, 255), outline=outline, width=3)
    px = int(np.clip(look_dx, -8, 8))
    d.ellipse((cx - 24 + px, ey - 6, cx - 12 + px, ey + 6), fill=(16, 18, 22, 255))
    d.ellipse((cx + 12 + px, ey - 6, cx + 24 + px, ey + 6), fill=(16, 18, 22, 255))

    if role == "sci":
        d.ellipse((cx - 50, ey - 31, cx + 3, ey + 27), outline=(42, 48, 60, 255), width=4)
        d.ellipse((cx - 3, ey - 31, cx + 50, ey + 27), outline=(42, 48, 60, 255), width=4)
        d.line((cx - 78, ey - 6, cx - 50, ey - 4), fill=(42, 48, 60, 255), width=4)
        d.line((cx + 50, ey - 4, cx + 78, ey - 6), fill=(42, 48, 60, 255), width=4)

    my = hy + 48
    if m_state == 2:
        d.polygon([(cx - 22, my - 6), (cx + 22, my - 6), (cx + 14, my + 18), (cx - 14, my + 18)],
                  fill=(44, 18, 20, 255), outline=outline)
        d.rectangle((cx - 15, my - 5, cx + 15, my + 2), fill=(255, 255, 255, 255))
        d.ellipse((cx - 10, my + 8, cx + 10, my + 17), fill=(216, 86, 94, 255))
    elif m_state == 1:
        d.ellipse((cx - 14, my - 5, cx + 14, my + 12), fill=(44, 18, 20, 255), outline=outline, width=3)
    else:
        d.arc((cx - 18, my - 10, cx + 18, my + 12), 15, 165, fill=outline, width=4)

    if scale != 1.0:
        im = im.resize((int(cw * scale), int(ch * scale)), Image.LANCZOS)
    _CHAR_CACHE[key] = im
    return im


def build_office_bg(grain: Image.Image) -> Image.Image:
    im = Image.new("RGBA", (W, H), (226, 232, 240, 255))
    d = ImageDraw.Draw(im)
    # Large sunny window showing blue sky & band-structure whiteboard
    d.rectangle((220, 140, 740, 520), fill=(154, 204, 240, 255), outline=(92, 74, 58, 255), width=8)
    d.line((480, 140, 480, 520), fill=(92, 74, 58, 255), width=6)
    d.line((220, 330, 740, 330), fill=(92, 74, 58, 255), width=6)
    # Whiteboard with cute Fermi surface sketch
    d.rectangle((960, 150, 1680, 530), fill=(250, 252, 255, 255), outline=(72, 84, 102, 255), width=6)
    d.text((1320, 196), "ARPES viewer v1.5", font=load_font(34, True), fill=(22, 54, 95, 255), anchor="mm")
    # Mini Dirac cone & hexagon BZ doodle on whiteboard
    d.polygon([(1120, 360), (1160, 290), (1240, 290), (1280, 360), (1240, 430), (1160, 430)],
              outline=(47, 109, 179, 255), width=4)
    d.text((1200, 360), "BZ", font=load_font(26, True), fill=(47, 109, 179, 255), anchor="mm")
    d.line([(1390, 440), (1470, 290), (1550, 440)], fill=(196, 62, 52, 255), width=5)
    d.line([(1380, 320), (1560, 320)], fill=(46, 128, 86, 255), width=3)
    d.text((1585, 320), "EF", font=load_font(22, True), fill=(46, 128, 86, 255), anchor="mm")
    # Lower wall & floor
    d.rectangle((0, 680, W, H), fill=(182, 168, 148, 255), outline=(92, 78, 62, 255), width=4)
    d.rectangle((0, 855, W, H), fill=(124, 134, 148, 255), outline=(58, 66, 76, 255), width=4)
    return _apply_grain(im, grain)


def build_studio_bg(grain: Image.Image) -> Image.Image:
    im = Image.new("RGBA", (W, H), (232, 226, 212, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 680, W, H), fill=(176, 158, 134, 255), outline=(88, 74, 58, 255), width=4)
    d.rectangle((0, 860, W, H), fill=(122, 132, 146, 255), outline=(58, 66, 76, 255), width=4)
    # Mini poster on left wall
    d.rectangle((42, 140, 226, 340), fill=(246, 248, 252, 255), outline=(72, 84, 102, 255), width=4)
    d.rectangle((56, 156, 212, 204), fill=(176, 86, 44, 255))
    d.text((134, 180), "ARPES", font=load_font(22), fill=(255, 255, 255, 255), anchor="mm")
    d.text((134, 240), "k-space & BZ", font=load_font(16, False), fill=(40, 50, 66, 255), anchor="mm")
    d.text((134, 272), "DFT & Fits", font=load_font(16, False), fill=(40, 50, 66, 255), anchor="mm")
    d.text((134, 304), "Figures", font=load_font(18, True), fill=(176, 86, 44, 255), anchor="mm")
    d.rectangle((430, 790, 1760, 880), fill=(142, 102, 66, 255), outline=(66, 44, 26, 255), width=4)
    return _apply_grain(im, grain)


def draw_top_callout(canvas: Image.Image, text: str) -> None:
    if not text:
        return
    d = ImageDraw.Draw(canvas)
    f = load_font(30, True)
    bbox = d.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 28, 14
    x0, y0 = (W - tw) // 2 - pad_x, 24
    x1, y1 = x0 + tw + 2 * pad_x, y0 + th + 2 * pad_y
    d.rounded_rectangle((x0 + 5, y0 + 6, x1 + 5, y1 + 6), radius=14, fill=(18, 24, 34))
    d.rounded_rectangle((x0, y0, x1, y1), radius=14, fill=(142, 64, 30), outline=(255, 255, 255), width=3)
    d.text((W // 2, (y0 + y1) // 2), text, font=f, fill=(255, 255, 255), anchor="mm")


def draw_subtitle(canvas: Image.Image, text: str) -> None:
    if not text:
        return
    d = ImageDraw.Draw(canvas)
    f = load_font(28, True)
    words = text.split()
    lines_out, cur = [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if d.textbbox((0, 0), cand, font=f)[2] > W - 180 and cur:
            lines_out.append(cur)
            cur = w
        else:
            cur = cand
    if cur:
        lines_out.append(cur)
    line_h = 38
    box_h = len(lines_out) * line_h + 24
    y0 = H - box_h - 18
    d.rounded_rectangle((70, y0, W - 70, H - 14), radius=12, fill=(16, 22, 32), outline=(120, 134, 156), width=2)
    for i, ln in enumerate(lines_out):
        d.text((W // 2, y0 + 14 + i * line_h + line_h // 2), ln, font=f, fill=(255, 252, 235), anchor="mm")


MON_RECT = (510, 112, 1160, 676)
SCREEN_RECT = (530, 132, 1120, 620)


def draw_monitor_frame(canvas: Image.Image, label: str = "") -> None:
    mx, my, mw, mh = MON_RECT
    sx, sy, sw, sh = SCREEN_RECT
    d = ImageDraw.Draw(canvas)
    d.rectangle((mx + mw // 2 - 42, my + mh, mx + mw // 2 + 42, my + mh + 36),
                fill=(54, 62, 74), outline=(24, 28, 34), width=4)
    d.rounded_rectangle((mx + mw // 2 - 120, my + mh + 26, mx + mw // 2 + 120, my + mh + 52),
                        radius=8, fill=(72, 82, 96), outline=(24, 28, 34), width=4)
    d.rounded_rectangle((mx + 9, my + 11, mx + mw + 9, my + mh + 11), radius=18, fill=(32, 36, 44))
    d.rounded_rectangle((mx, my, mx + mw, my + mh), radius=18, fill=(44, 52, 64), outline=(20, 24, 30), width=5)
    d.rectangle((sx, sy, sx + sw, sy + sh), fill=(248, 250, 254), outline=(20, 24, 30), width=2)
    d.ellipse((mx + mw - 38, my + mh - 24, mx + mw - 24, my + mh - 10), fill=(56, 214, 96))
    if label:
        d.text((mx + mw // 2, my + mh - 18), label, font=load_font(19, True), fill=(216, 226, 240), anchor="mm")


def fit_image(path: Path, max_w: int, max_h: int) -> Image.Image:
    with Image.open(path) as im:
        im = im.convert("RGB")
        scale = min(max_w / im.width, max_h / im.height)
        return im.resize((max(2, int(im.width * scale)), max(2, int(im.height * scale))), Image.LANCZOS)


def paste_images_on_screen(canvas: Image.Image, filenames: tuple[str, ...]) -> None:
    sx, sy, sw, sh = SCREEN_RECT
    valid = [IMG_DIR / f for f in filenames if (IMG_DIR / f).exists()]
    if not valid:
        return
    if len(valid) == 1:
        im = fit_image(valid[0], sw - 20, sh - 20)
        canvas.paste(im, (sx + (sw - im.width) // 2, sy + (sh - im.height) // 2))
    else:
        half_w = (sw - 36) // 2
        for i, p in enumerate(valid[:2]):
            im = fit_image(p, half_w, sh - 24)
            bx = sx + 12 + i * (half_w + 12)
            px = bx + (half_w - im.width) // 2
            py = sy + (sh - im.height) // 2
            canvas.paste(im, (px, py))
            ImageDraw.Draw(canvas).rectangle((px, py, px + im.width, py + im.height), outline=(180, 190, 206), width=2)


def draw_outro_cheatsheet(canvas: Image.Image, lang: str) -> None:
    ui = OUTRO_UI[lang]
    cw, ch = 1020, 530
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((4, 4, cw - 4, ch - 4), radius=20, fill=(252, 253, 255, 248), outline=(142, 64, 30, 255), width=6)
    d.rounded_rectangle((4, 4, cw - 4, 86), radius=20, fill=(142, 64, 30, 255))
    d.rectangle((4, 60, cw - 4, 86), fill=(142, 64, 30, 255))
    d.text((cw // 2, 46), ui["title"], font=load_font(32, True), fill=(255, 255, 255, 255), anchor="mm")
    for i, (num, title, desc) in enumerate(ui["steps"]):
        y = 112 + i * 80
        d.ellipse((32, y + 6, 84, y + 58), fill=(176, 86, 44, 255), outline=(120, 52, 24, 255), width=3)
        d.text((58, y + 32), num, font=load_font(28, True), fill=(255, 255, 255, 255), anchor="mm")
        d.text((106, y + 18), title, font=load_font(23, True), fill=(22, 54, 95, 255))
        d.text((106, y + 48), desc, font=load_font(17, False), fill=(72, 86, 108, 255))
    paste_cutout_shadow(canvas, card, (W - cw) // 2, 130)


def fmt_srt_time(sec: float) -> str:
    ms = int(round(sec * 1000))
    hh, rem = divmod(ms, 3600_000)
    mm, rem = divmod(rem, 60_000)
    ss, ms = divmod(rem, 1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def render_video(lang: str) -> tuple[Path, Path]:
    script = SCRIPTS[lang]
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[ARPES-viewer {lang}] 1/4 Synthesizing neural voiceover...")
    wav_paths = asyncio.run(_synth_all_tts(lang, script))

    voice_chunks: list[np.ndarray] = []
    timings: list[tuple[float, float, np.ndarray]] = []
    cursor_s = 0.0
    srt_entries: list[str] = []

    for i, (line, wp) in enumerate(zip(script, wav_paths)):
        sig = read_wav_mono(wp)
        pad = np.zeros(int(line.pause_after * AUDIO_SR), dtype=np.float32)
        full = np.concatenate([sig, pad])
        dur = len(full) / AUDIO_SR
        start_s, end_s = cursor_s, cursor_s + dur
        n_frames = max(1, int(round(dur * FPS)))
        spf = AUDIO_SR / FPS
        rms = np.zeros(n_frames, dtype=np.float32)
        for fi in range(n_frames):
            a, b = int(fi * spf), min(len(sig), int((fi + 1) * spf))
            if b > a:
                rms[fi] = float(np.sqrt(np.mean(sig[a:b] ** 2)))
        if rms.max() > 1e-4:
            rms = np.clip(rms / (np.percentile(rms, 90) + 1e-5), 0.0, 1.0)
        timings.append((start_s, end_s, rms))
        voice_chunks.append(full)
        srt_entries.append(f"{i + 1}\n{fmt_srt_time(start_s)} --> {fmt_srt_time(end_s - 0.1)}\n{line.subtitle}\n")
        cursor_s = end_s

    total_frames = sum(len(r) for _, _, r in timings)
    print(f"[ARPES-viewer {lang}]     Duration: {cursor_s:.1f} s ({total_frames} frames @ {FPS} fps)")

    print(f"[ARPES-viewer {lang}] 2/4 Mixing audio track...")
    voice_track = np.concatenate(voice_chunks)
    bgm = synthesize_bgm(len(voice_track) / AUDIO_SR)[: len(voice_track)]
    master_wav = CACHE_DIR / f"master_audio_{lang}.wav"
    write_wav_mono(master_wav, voice_track * 0.92 + bgm * 0.11)

    srt_path = OUT_DIR / f"ARPES_viewer_guide_{lang}.srt"
    srt_path.write_text("\n".join(srt_entries), encoding="utf-8")

    print(f"[ARPES-viewer {lang}] 3/4 Building South Park scenes...")
    grain = make_paper_grain(W, H)
    bgs = {
        "office": build_office_bg(grain),
        "outro": build_office_bg(grain),
        "monitor": build_studio_bg(grain),
    }

    mp4_path = OUT_DIR / f"ARPES_viewer_guide_{lang}.mp4"
    print(f"[ARPES-viewer {lang}] 4/4 Rendering 1080p MP4 -> {mp4_path.relative_to(HERE)} ...")
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(master_wav),
        "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        "-shortest",
        str(mp4_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    frame_global = 0
    for line, (_, _, rms_env) in zip(script, timings):
        base = bgs[line.scene].copy()
        draw_top_callout(base, line.callout)
        draw_subtitle(base, line.subtitle)
        if line.scene == "monitor":
            draw_monitor_frame(base, line.mon_label)
            paste_images_on_screen(base, line.images)
        elif line.scene == "outro":
            draw_outro_cheatsheet(base, lang)

        for fi in range(len(rms_env)):
            t_local = fi / FPS
            t_glob = frame_global / FPS
            canvas = base.copy()

            sp_mouth = float(rms_env[fi])
            user_mouth = sp_mouth if line.speaker == "user" else 0.0
            sci_mouth = sp_mouth if line.speaker == "sci" else 0.0
            user_pose = line.pose if line.speaker == "user" else ("celebrate" if line.scene == "outro" else "idle")
            sci_pose = line.pose if line.speaker == "sci" else ("celebrate" if line.scene == "outro" else "idle")
            talk_hop = int(abs(math.sin(t_glob * 14.0)) * 10) if sp_mouth > 0.16 else 0
            u_hop = talk_hop if line.speaker == "user" else 0
            s_hop = talk_hop if line.speaker == "sci" else 0

            if line.scene == "office":
                if line.pose == "walk_in":
                    prog = min(1.0, t_local / 1.8)
                    ux = int(-160 + (540 + 160) * prog)
                    u_hop = int(abs(math.sin(t_local * 18.0)) * 22) if prog < 1.0 else u_hop
                else:
                    ux = 540
                u_ch = draw_character("user", user_mouth, look_dx=6, arm_pose=user_pose, scale=1.02)
                s_ch = draw_character("sci", sci_mouth, look_dx=-6, arm_pose=sci_pose, scale=1.06)
                paste_cutout_shadow(canvas, u_ch, ux, 560 - u_hop)
                paste_cutout_shadow(canvas, s_ch, 1120, 545 - s_hop)
            elif line.scene == "outro":
                u_hop = int(abs(math.sin(t_glob * 10.0)) * 18)
                s_hop = int(abs(math.sin(t_glob * 10.0 + 1.5)) * 18)
                u_ch = draw_character("user", user_mouth, look_dx=5, arm_pose="celebrate", scale=0.95)
                s_ch = draw_character("sci", sci_mouth, look_dx=-5, arm_pose="celebrate", scale=0.98)
                paste_cutout_shadow(canvas, u_ch, 110, 560 - u_hop)
                paste_cutout_shadow(canvas, s_ch, 1510, 550 - s_hop)
            else:
                u_ch = draw_character("user", user_mouth, look_dx=7, arm_pose=user_pose, scale=0.92)
                s_ch = draw_character("sci", sci_mouth, look_dx=7, arm_pose=sci_pose, scale=0.96)
                paste_cutout_shadow(canvas, u_ch, 26, 560 - u_hop)
                paste_cutout_shadow(canvas, s_ch, 224, 542 - s_hop)

            proc.stdin.write(canvas.tobytes())
            frame_global += 1

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed for ARPES viewer ({lang})")
    mb = mp4_path.stat().st_size / (1024 * 1024)
    print(f"[ARPES-viewer {lang}] Done! Wrote {mp4_path.relative_to(HERE)} ({mb:.1f} MB) and {srt_path.relative_to(HERE)}")
    return mp4_path, srt_path


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "en"
    langs = ["en", "fr"] if arg == "all" else [arg]
    for lg in langs:
        render_video(lg)
