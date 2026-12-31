"""Generate South Park paper-cutout style animated User Guide videos (1080p MP4 + SRT)
for ARPES viewer (English ``en`` and French ``fr``).

Narrative structure (focused & goal-driven):
  1. Hook: Show the finished demo publication figure (example_figure_1.png) first — how do we get there?
  2. Visual Map of Europe (+ US ALS inset): animated synchrotron pins across Europe instead of a laundry list.
  3. Core pipeline to build the publication figure (4 prioritized steps):
     Raw data -> k-space & BZ -> DFT/Wannier band comparison & 3D views -> Figure Composer (PNG/PDF/SVG/.afig).
  4. Deep-dive: How an AI agent runs the exact same pipeline end-to-end from raw data to publication figure
     while raw data stay local (AI assistant... button -> folders & rules -> Copy prompt -> Live steps + Pause).
  5. Outro: Two-track cheat sheet (By Hand vs. With AI Agent).

Output:
  docs/video/ARPES_viewer_guide_<lang>.mp4  (1920x1080, 24 fps, H.264 + AAC)
  docs/video/ARPES_viewer_guide_<lang>.srt  (time-synced subtitles)

Usage:
  python3 devtools/make_arpes_viewer_video.py [en|fr|all]   (default: all)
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
CACHE_DIR = Path("/tmp/arpes_viewer_sp_video_cache_v2")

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
    scene: str            # "hook" | "europe_map" | "monitor" | "outro"
    speaker: str          # "user" | "sci"
    text: str
    subtitle: str
    images: tuple[str, ...] = ()
    callout: str = ""
    mon_label: str = ""
    pose: str = "talk"
    pause_after: float = 0.35


SCRIPTS: dict[str, list[Line]] = {
    "en": [
        # 1. Hook — show the finished publication figure first!
        Line(
            scene="monitor", speaker="user", pose="panic",
            callout="FROM RAW ARPES DATA TO THIS PUBLICATION FIGURE?",
            images=("example_figure_1.png",),
            mon_label="Demo Target: 3D Notched Fermi Cube (a), Measured vs. DFT Contours (b), Stacked Slices (c)",
            text="Whoa! Look at this manuscript figure — a 3D Fermi-surface cube, measured versus calculated contours, and stacked slices! How do I turn my raw beamtime folder into something like that?!",
            subtitle="Alex: Look at that publication figure! How do I turn my raw beamtime folder into THIS?!",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="ARPES VIEWER · BY HAND OR WITH AN AI AGENT",
            images=("example_figure_1.png",),
            mon_label="Install once:  pip install arpes-viewer   (Python 3.9+, open-source)",
            text="With ARPES viewer! Install it with pip install arpes-viewer. You can build this exact figure step by step by hand — or let an AI agent run the entire pipeline for you while you watch!",
            subtitle="Dr. Soleil: With ARPES viewer! Build it step-by-step by hand — or let an AI agent drive it live!",
        ),

        # 2. Visual Map of Europe — supported beamlines
        Line(
            scene="europe_map", speaker="sci", pose="point",
            callout="NATIVE SUPPORT ACROSS EUROPEAN SYNCHROTRONS (+ ALS)",
            mon_label="Native beamline loaders — zero manual file conversion",
            text="First, wherever you measured, ARPES viewer reads your raw files natively — across Europe's major ARPES beamlines from SOLEIL, Diamond, and ALBA to MAX IV, BESSY, Elettra, SOLARIS, and ASTRID2, plus ALS in the US!",
            subtitle="Reads raw files natively across Europe's ARPES synchrotrons (SOLEIL, Diamond, ALBA, MAX IV, BESSY, Elettra, SOLARIS, ASTRID2) + ALS!",
        ),

        # 3. Core Pipeline — How to build Example Figure 1 (clear priority!)
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="STEP 1 · LOAD RAW DATA & CONVERT TO MOMENTUM (k)",
            images=("main_window_advanced.png", "map_k_contour.png"),
            mon_label="Main Panel (datasets & tools)  ->  Fermi-Surface Map Converted to k-Space",
            text="Here is how you build that publication figure in three focused stages. Stage one: open your folder, degrid and fit the Fermi edge if needed, and convert your Fermi-surface map into momentum space.",
            subtitle="Stage 1: Load raw scans -> clean (degrid & Fermi edge) -> convert Fermi map to k-space.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="STEP 2 · COMPARE WITH THEORY & GRAB 3D VIEWS",
            images=("bands_compare.png", "volume_view.png"),
            mon_label="Calculated Bands (Wannier90 / VASP / QE: fit Z & shift)  +  3D Notched Cube",
            text="Stage two: load your DFT or Wannier Hamiltonian in Calculated bands — ARPES viewer fits the renormalization Z and energy shift onto your cut, overlays orbital-weighted contours, and renders the 3D notched cube and stacked slices!",
            subtitle="Stage 2: Fit DFT/Wannier bands (Z & shift) onto your data + generate 3D notched cube & stacked contours.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="STEP 3 · ARRANGE & EXPORT IN FIGURE COMPOSER",
            images=("composer_colour_bar.png", "example_figure_1.png"),
            mon_label="Figure Composer (layout, labels, colour bars)  ->  Manuscript PNG / PDF / SVG + .afig",
            text="Stage three: open the Figure Composer! Arrange panels a, b, and c like a manuscript page, unify colour bars and labels, export crisp PNG, PDF, or SVG, and save a dot-afig project linked to your raw data.",
            subtitle="Stage 3: Arrange panels (a, b, c) in Figure Composer -> export PNG / PDF / SVG & save .afig.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="PLUS: CURVATURE, MDC/EDC FITS, DICHROISM & SPEM",
            images=("mdc_fit_panel.png", "spatial_scan.png"),
            mon_label="Extra tools when you need them: 2D curvature, MDC/EDC & self-energy fits, nano-ARPES SPEM",
            text="Of course, whenever you need deeper analysis — 2D curvature, MDC and EDC peak fits, dichroism, or nano-ARPES SPEM maps — they are all one click away.",
            subtitle="Need deeper analysis? 2D curvature, MDC/EDC fits, dichroism & nano-ARPES SPEM are one click away.",
        ),

        # 4. Centerpiece — How an AI Agent does Raw Data -> Publication Figure!
        Line(
            scene="monitor", speaker="user", pose="panic",
            callout="HOW DOES THE AI AGENT DO THIS END-TO-END?!",
            images=("assistant_button.png", "assistant_setup.png"),
            mon_label="Step A: Click 'AI assistant...' -> Pick Data (read-only) & Results Folders + Guardrails",
            text="Okay, that's super clear! Now show me the magic: how do I let an AI agent take my raw data all the way to a publication figure — safely?!",
            subtitle="Alex: How do I let an AI agent go from raw data to a publication figure safely?!",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="AI STEP 1 · SET FOLDERS, RULES & COPY THE PROMPT",
            images=("assistant_setup.png",),
            mon_label="1. Data folder (read-only) & Results folder   2. Tick rules   3. Copy the prompt and start",
            text="Click AI assistant at the top of the tool panel. Pick your read-only data folder and a results folder, tick your guardrails — like ask before physical parameters or hide sample identity — describe your goal in plain words, and click Copy the prompt and start!",
            subtitle="AI Step 1: Pick Data (read-only) & Results folders, tick guardrails, type your request & Copy prompt.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="AI STEP 2 · PASTE IN YOUR AI APP & WATCH IT RUN LIVE",
            images=("assistant_running.png", "agent_fermi_fit.png"),
            mon_label="Live step log (check marks) + Pause button · Calls documented API.md functions locally!",
            text="Paste that prompt into Claude Desktop, Claude Code, or any MCP agent. Your raw files stay on your computer! The agent reads API dot md and calls ARPES viewer's own functions — Fermi fit, k-conversion, BZ overlay — while you watch every step live and can hit Pause anytime!",
            subtitle="AI Step 2: Paste into Claude/MCP app -> runs locally via API.md -> watch live check marks & Pause anytime!",
        ),
        Line(
            scene="monitor", speaker="user", pose="celebrate",
            callout="AI STEP 3 · REPRODUCIBLE PUBLICATION FIGURE DELIVERED!",
            images=("agent_isoenergy_example.png", "agent_figure.png"),
            mon_label="Every derived dataset stays in the main list + finished figure saved in Results folder",
            text="Awesome! Every intermediate step stays in the dataset list so nothing is overwritten, the finished publication figure lands in my results folder, and every number is 100 percent reproducible by hand!",
            subtitle="AI Step 3: Intermediate datasets preserved + publication figure saved in Results — 100% reproducible!",
        ),

        # 5. Outro — Two-Track Cheat Sheet
        Line(
            scene="outro", speaker="sci", pose="celebrate",
            callout="ARPES VIEWER · BY HAND OR AI-ASSISTED",
            text="Whether you craft every panel by hand or team up with an AI agent, ARPES viewer takes you cleanly from synchrotron files to publication figures. Happy analyzing!",
            subtitle="Two smooth paths: By Hand (Load -> k-Space -> DFT & 3D -> Composer) or AI Agent (Setup -> Paste -> Watch & Verify)!",
            pause_after=1.4,
        ),
    ],
    "fr": [
        Line(
            scene="monitor", speaker="user", pose="panic",
            callout="DES DONNÉES BRUTES À CETTE FIGURE DE PUBLICATION ?",
            images=("example_figure_1.png",),
            mon_label="Objectif démo : Cube de Fermi 3D (a), Contours mesurés vs DFT (b), Coupes empilées (c)",
            text="Waouh ! Regarde cette figure d'article : un cube de surface de Fermi 3D, des contours mesurés comparés à la DFT, et des tranches empilées ! Comment transformer mes fichiers bruts en une figure pareille ?!",
            subtitle="Alex : Regarde cette figure publiable ! Comment passer de mes données brutes à ÇA ?!",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="ARPES VIEWER · À LA MAIN OU AVEC UN AGENT IA",
            images=("example_figure_1.png",),
            mon_label="Installation :  pip install arpes-viewer   (Python 3.9+, open-source)",
            text="Avec ARPES viewer ! Un simple pip install arpes-viewer suffit. Tu peux construire cette figure étape par étape à la main — ou laisser un agent IA piloter toute la chaîne sous tes yeux !",
            subtitle="Dr Soleil : Avec ARPES viewer ! Construis-la étape par étape — ou laisse un agent IA la piloter en direct !",
        ),
        Line(
            scene="europe_map", speaker="sci", pose="point",
            callout="COMPATIBLE AVEC LES SYNCHROTRONS EUROPÉENS (+ ALS)",
            mon_label="Lecture native des formats de ligne — aucune conversion manuelle",
            text="D'abord, quel que soit ton synchrotron, ARPES viewer lit tes fichiers nativement : partout en Europe — SOLEIL, Diamond, ALBA, MAX IV, BESSY, Elettra, SOLARIS et ASTRID2 — ainsi qu'ALS aux États-Unis !",
            subtitle="Lecture native sur les grands synchrotrons européens (SOLEIL, Diamond, ALBA, MAX IV, BESSY, Elettra, SOLARIS, ASTRID2) + ALS !",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="ÉTAPE 1 · CHARGER ET CONVERTIR EN ESPACE k",
            images=("main_window_advanced.png", "map_k_contour.png"),
            mon_label="Panneau principal (jeux de données)  ->  Carte de Fermi convertie en espace k",
            text="Voici comment bâtir cette figure en trois grandes étapes. Étape une : charge ton dossier, retire la grille et ajuste le niveau de Fermi si besoin, puis convertis ta carte en espace k.",
            subtitle="Étape 1 : Charger les données -> nettoyer (dégrillage & Fermi) -> convertir la carte en espace k.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="ÉTAPE 2 · COMPARER À LA THÉORIE ET VUES 3D",
            images=("bands_compare.png", "volume_view.png"),
            mon_label="Bandes calculées (Wannier90 / VASP / QE : fit Z & décalage)  +  Cube 3D",
            text="Étape deux : ouvre ton calcul DFT ou Wannier dans Calculated bands. Le logiciel ajuste le facteur Z et le décalage énergétique sur ta coupe, superpose les contours orbitaux et génère le cube 3D et les coupes empilées !",
            subtitle="Étape 2 : Ajuster les bandes DFT/Wannier (Z & décalage) + générer le cube 3D et les contours empilés.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="ÉTAPE 3 · METTRE EN PAGE DANS LE FIGURE COMPOSER",
            images=("composer_colour_bar.png", "example_figure_1.png"),
            mon_label="Figure Composer (mise en page, barres de couleur)  ->  PNG / PDF / SVG + .afig",
            text="Étape trois : ouvre le Figure Composer ! Dispose les panneaux a, b et c comme une page de manuscrit, unifie barres de couleur et légendes, exporte en PNG, PDF ou SVG, et sauve ton projet point-afig lié aux données brutes.",
            subtitle="Étape 3 : Disposer les panneaux (a, b, c) dans Figure Composer -> exporter PNG / PDF / SVG et .afig.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="ET AUSSI : COURBURE, FITS MDC/EDC, DICHROÏSME & SPEM",
            images=("mdc_fit_panel.png", "spatial_scan.png"),
            mon_label="Outils complémentaires : courbure 2D, fits MDC/EDC & self-énergie, nano-ARPES SPEM",
            text="Bien sûr, dès que tu as besoin d'analyses avancées — courbure 2D, fits MDC et EDC, dichroïsme ou cartes SPEM nano-ARPES — tout est accessible en un clic.",
            subtitle="Besoin d'aller plus loin ? Courbure 2D, fits MDC/EDC, dichroïsme et nano-ARPES SPEM sont en un clic.",
        ),
        Line(
            scene="monitor", speaker="user", pose="panic",
            callout="COMMENT L'AGENT IA FAIT-IL TOUT DE A À Z ?!",
            images=("assistant_button.png", "assistant_setup.png"),
            mon_label="Étape A : Cliquer 'AI assistant...' -> Dossiers Data (lecture seule) & Results + règles",
            text="Super clair ! Maintenant montre-moi la magie : comment laisser un agent IA transformer mes données brutes en figure publiable, en toute sécurité ?!",
            subtitle="Alex : Comment laisser un agent IA passer des données brutes à la figure publiable en sécurité ?!",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="IA ÉTAPE 1 · DOSSIERS, GARDE-FOUS ET PROMPT",
            images=("assistant_setup.png",),
            mon_label="1. Data (lecture seule) & Results   2. Cocher les règles   3. Copy the prompt and start",
            text="Clique sur AI assistant en haut du panneau. Choisis ton dossier de données en lecture seule et un dossier résultats, coche tes garde-fous — comme demander avant chaque paramètre physique ou masquer le nom de l'échantillon — décris ton besoin et clique sur Copy the prompt and start !",
            subtitle="IA Étape 1 : Dossiers Data (lecture seule) & Results, garde-fous, demande en clair -> Copy prompt.",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="IA ÉTAPE 2 · COLLER DANS L'APPLI IA ET SUIVRE EN DIRECT",
            images=("assistant_running.png", "agent_fermi_fit.png"),
            mon_label="Suivi pas à pas (coches vertes) + bouton Pause · Appels locaux via API.md !",
            text="Colle ce prompt dans Claude Desktop, Claude Code ou un client MCP. Tes données brutes restent sur ton ordinateur ! L'agent lit API point md et appelle les fonctions officielles d'ARPES viewer — niveau de Fermi, conversion k, zone de Brillouin — pendant que tu surveilles chaque étape avec le bouton Pause !",
            subtitle="IA Étape 2 : Coller dans Claude/MCP -> exécution locale via API.md -> suivi en direct + bouton Pause !",
        ),
        Line(
            scene="monitor", speaker="user", pose="celebrate",
            callout="IA ÉTAPE 3 · FIGURE PUBLIABLE ET 100 % REPRODUCTIBLE !",
            images=("agent_isoenergy_example.png", "agent_figure.png"),
            mon_label="Tous les résultats intermédiaires conservés + figure finale dans le dossier Results",
            text="Génial ! Chaque étape intermédiaire reste dans la liste sans rien écraser, la figure finale arrive dans mon dossier résultats, et chaque chiffre reste cent pour cent reproductible à la main !",
            subtitle="IA Étape 3 : Étapes intermédiaires conservées + figure finale dans Results — 100 % reproductible !",
        ),
        Line(
            scene="outro", speaker="sci", pose="celebrate",
            callout="ARPES VIEWER · À LA MAIN OU ASSISTÉ PAR IA",
            text="Que tu construises chaque panneau à la main ou avec un agent IA, ARPES viewer t'accompagne proprement des fichiers synchrotron jusqu'à la publication. Bonne analyse !",
            subtitle="Deux voies fluides : À la main (Charger -> k -> DFT & 3D -> Composer) ou Agent IA (Configurer -> Coller -> Vérifier) !",
            pause_after=1.4,
        ),
    ],
}

OUTRO_CARDS = {
    "en": {
        "left_title": "Path A · By Hand (Step by Step)",
        "left_steps": [
            ("1", "Load raw files (Europe + ALS)", "Native beamline readers, degrid & Fermi-edge fit"),
            ("2", "Convert to momentum (kx, ky, kz)", "Overlay Brillouin zone & inspect linked views"),
            ("3", "Compare DFT & grab 3D views", "Fit Z & energy shift, notched cube & stacked slices"),
            ("4", "Polish in Figure Composer", "Layout (a, b, c), colorbars -> PNG / PDF / SVG / .afig"),
        ],
        "right_title": "Path B · With AI Agent (Local & Safe)",
        "right_steps": [
            ("1", "Click 'AI assistant...' button", "Choose Data folder (read-only) & Results folder"),
            ("2", "Tick guardrails & type request", "Ask before physical params, hide sample ID if needed"),
            ("3", "Copy prompt -> Paste in AI app", "Agent calls API.md functions locally on your PC"),
            ("4", "Watch live, Pause & Verify", "Every step logged; finished figure saved in Results!"),
        ],
    },
    "fr": {
        "left_title": "Voie A · À la main (Pas à pas)",
        "left_steps": [
            ("1", "Charger les fichiers (Europe + ALS)", "Lecture native, dégrillage & ajustement Fermi"),
            ("2", "Convertir en impulsion (kx, ky, kz)", "Superposer la Zone de Brillouin & explorer"),
            ("3", "Comparer DFT & vues 3D", "Fit Z & décalage, cube 3D et tranches empilées"),
            ("4", "Finaliser dans Figure Composer", "Mise en page (a, b, c) -> PNG / PDF / SVG / .afig"),
        ],
        "right_title": "Voie B · Avec Agent IA (Local & Sûr)",
        "right_steps": [
            ("1", "Cliquer sur 'AI assistant...'", "Dossier Data (lecture seule) & dossier Results"),
            ("2", "Cocher les garde-fous & demander", "Validation des paramètres, anonymisation si voulu"),
            ("3", "Copier le prompt -> Appli IA", "L'agent appelle API.md en local sur votre PC"),
            ("4", "Suivre en direct, Pause & Vérifier", "Journal complet ; figure finale dans Results !"),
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

    if arm_pose == "panic":
        d.polygon([(cx - 64, 234), (cx - 120, 178), (cx - 98, 162), (cx - 54, 212)], fill=coat, outline=outline)
        d.polygon([(cx + 64, 234), (cx + 120, 178), (cx + 98, 162), (cx + 54, 212)], fill=coat, outline=outline)
        d.ellipse((cx - 132, 152, cx - 94, 190), fill=mitten, outline=outline, width=3)
        d.ellipse((cx + 94, 152, cx + 132, 190), fill=mitten, outline=outline, width=3)
    elif arm_pose == "point":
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
    if arm_pose == "panic" and m_state >= 1:
        d.ellipse((cx - 20, my - 16, cx + 20, my + 20), fill=(32, 16, 18, 255), outline=outline, width=3)
        d.rectangle((cx - 12, my - 14, cx + 12, my - 6), fill=(255, 255, 255, 255))
    elif m_state == 2:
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


def build_studio_bg(grain: Image.Image) -> Image.Image:
    im = Image.new("RGBA", (W, H), (232, 226, 212, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 680, W, H), fill=(176, 158, 134, 255), outline=(88, 74, 58, 255), width=4)
    d.rectangle((0, 860, W, H), fill=(122, 132, 146, 255), outline=(58, 66, 76, 255), width=4)
    d.rectangle((42, 140, 226, 340), fill=(246, 248, 252, 255), outline=(72, 84, 102, 255), width=4)
    d.rectangle((56, 156, 212, 204), fill=(176, 86, 44, 255))
    d.text((134, 180), "ARPES", font=load_font(22), fill=(255, 255, 255, 255), anchor="mm")
    d.text((134, 240), "k-space & BZ", font=load_font(16, False), fill=(40, 50, 66, 255), anchor="mm")
    d.text((134, 272), "DFT & AI", font=load_font(16, False), fill=(40, 50, 66, 255), anchor="mm")
    d.text((134, 304), "Figures", font=load_font(18, True), fill=(176, 86, 44, 255), anchor="mm")
    d.rectangle((430, 790, 1760, 880), fill=(142, 102, 66, 255), outline=(66, 44, 26, 255), width=4)
    return _apply_grain(im, grain)


def build_office_bg(grain: Image.Image) -> Image.Image:
    im = Image.new("RGBA", (W, H), (224, 232, 242, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 680, W, H), fill=(182, 168, 148, 255), outline=(92, 78, 62, 255), width=4)
    d.rectangle((0, 855, W, H), fill=(124, 134, 148, 255), outline=(58, 66, 76, 255), width=4)
    return _apply_grain(im, grain)


# ---------------------------------------------------------------------------------------------------------------------
# South Park Construction-Paper Map of Europe with Animated Glowing Synchrotron Pins!
# ---------------------------------------------------------------------------------------------------------------------

EUROPE_BEAMLINES = [
    # (px, py on 1120x620 map, name, beamlines, label_offset_dx, label_offset_dy, delay_s)
    (430, 345, "SOLEIL", "ANTARES · CASSIOPEE", -165, 18, 0.3),
    (365, 270, "Diamond", "I05 · I05-1", -155, -24, 1.2),
    (395, 475, "ALBA", "LOREA", -125, 12, 2.1),
    (605, 180, "MAX IV", "Bloch", 22, -26, 3.0),
    (615, 275, "BESSY II", "One Cube · Square", 22, -16, 3.9),
    (620, 415, "Elettra", "APE", 22, 10, 4.8),
    (730, 330, "SOLARIS", "URANOS", 22, -14, 5.7),
    (550, 210, "ASTRID2", "SGM4", -148, -28, 6.6),
]


def build_europe_map_base(lang: str) -> Image.Image:
    """Stylized South Park construction-paper map of Europe (1120x620)."""
    sw, sh = 1120, 620
    im = Image.new("RGB", (sw, sh), (144, 196, 228))  # soft ocean blue
    d = ImageDraw.Draw(im)

    # Subtle wave lines on ocean
    for wy in range(45, sh, 75):
        for wx in range(30, sw - 60, 180):
            d.arc((wx, wy, wx + 55, wy + 18), 10, 170, fill=(122, 178, 214), width=2)

    land = (166, 206, 134)
    land_alt = (154, 196, 124)
    coast = (58, 86, 54)

    # Helper for land polygon with paper shadow
    def land_poly(pts, fill=land):
        sh_pts = [(x + 4, y + 5) for x, y in pts]
        d.polygon(sh_pts, fill=(104, 152, 184))
        d.polygon(pts, fill=fill, outline=coast)
        d.line(pts + [pts[0]], fill=coast, width=3)

    # Iberian Peninsula (Spain + Portugal)
    land_poly([(245, 455), (370, 430), (430, 455), (410, 515), (345, 558), (260, 550), (240, 500)], land_alt)
    # France + Benelux + Central Europe + Poland + Balkans landmass
    land_poly([
        (360, 340), (430, 305), (505, 290), (545, 240), (630, 235), (725, 240),
        (830, 255), (890, 345), (850, 430), (775, 480), (720, 450), (655, 415),
        (600, 395), (520, 405), (470, 440), (415, 448), (370, 425), (345, 378),
    ], land)
    # Italy (boot)
    land_poly([
        (560, 400), (625, 405), (670, 470), (710, 520), (685, 555),
        (650, 535), (630, 485), (575, 440),
    ], land_alt)
    # UK & Ireland
    land_poly([(325, 200), (375, 205), (400, 265), (390, 300), (320, 302), (312, 255)], land_alt)
    land_poly([(255, 235), (300, 235), (296, 285), (255, 282)], land)
    # Denmark (Jutland)
    land_poly([(530, 195), (566, 192), (572, 242), (536, 242)], land_alt)
    # Scandinavia (Norway + Sweden + Finland)
    land_poly([
        (525, 130), (585, 55), (670, 35), (755, 65), (785, 145),
        (730, 190), (685, 165), (640, 205), (588, 205), (555, 165),
    ], land)

    # Map title pill
    title = "European ARPES Synchrotrons" if lang == "en" else "Synchrotrons ARPES en Europe"
    d.rounded_rectangle((22, 18, 430, 68), radius=10, fill=(22, 54, 95), outline=(255, 255, 255), width=3)
    d.text((226, 43), title, font=load_font(23, True), fill=(255, 255, 255), anchor="mm")

    # Trans-Atlantic USA inset badge on bottom-left
    d.rounded_rectangle((22, 518, 300, 598), radius=12, fill=(252, 250, 242), outline=(47, 109, 179), width=3)
    d.text((161, 542), "←  USA · Berkeley", font=load_font(19, True), fill=(47, 109, 179), anchor="mm")
    d.text((161, 572), "ALS · MAESTRO", font=load_font(20, True), fill=(22, 54, 95), anchor="mm")

    return im


def render_europe_map_frame(base_map: Image.Image, t_local: float) -> Image.Image:
    im = base_map.copy()
    d = ImageDraw.Draw(im)
    f_name = load_font(18, True)
    f_sub = load_font(14, False)

    for px, py, name, sub, dx, dy, delay in EUROPE_BEAMLINES:
        if t_local < delay:
            continue
        age = t_local - delay
        # Pop-in pulse ring
        if age < 0.7:
            r_pulse = int(10 + age * 46)
            d.ellipse((px - r_pulse, py - r_pulse, px + r_pulse, py + r_pulse),
                      outline=(228, 62, 52), width=3)
        # Connector line to label
        lx, ly = px + dx, py + dy
        d.line((px, py, lx + (70 if dx < 0 else 0), ly + 18), fill=(28, 36, 48), width=2)
        # Label pill
        bw = max(d.textbbox((0, 0), name, font=f_name)[2], d.textbbox((0, 0), sub, font=f_sub)[2]) + 18
        d.rounded_rectangle((lx + 2, ly + 3, lx + bw + 2, ly + 43), radius=7, fill=(40, 56, 74))
        is_soleil = name == "SOLEIL"
        bg = (22, 54, 95) if is_soleil else (255, 253, 248)
        fg = (255, 255, 255) if is_soleil else (22, 54, 95)
        fg2 = (212, 232, 255) if is_soleil else (84, 96, 114)
        d.rounded_rectangle((lx, ly, lx + bw, ly + 40), radius=7, fill=bg, outline=(22, 54, 95), width=2)
        d.text((lx + 9, ly + 4), name, font=f_name, fill=fg)
        d.text((lx + 9, ly + 22), sub, font=f_sub, fill=fg2)
        # Pin dot
        col = (244, 196, 40) if is_soleil else (224, 54, 46)
        d.ellipse((px - 9, py - 9, px + 9, py + 9), fill=col, outline=(255, 255, 255), width=3)

    return im


# ---------------------------------------------------------------------------------------------------------------------
# Overlays: Top Banner, Monitor, Dual Images, Two-Track Outro
# ---------------------------------------------------------------------------------------------------------------------

MON_RECT = (510, 112, 1160, 676)
SCREEN_RECT = (530, 132, 1120, 620)


def draw_top_callout(canvas: Image.Image, text: str) -> None:
    if not text:
        return
    d = ImageDraw.Draw(canvas)
    f = load_font(29, True)
    bbox = d.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 26, 13
    x0, y0 = (W - tw) // 2 - pad_x, 24
    x1, y1 = x0 + tw + 2 * pad_x, y0 + th + 2 * pad_y
    d.rounded_rectangle((x0 + 5, y0 + 6, x1 + 5, y1 + 6), radius=14, fill=(18, 24, 34))
    d.rounded_rectangle((x0, y0, x1, y1), radius=14, fill=(142, 64, 30), outline=(255, 255, 255), width=3)
    d.text((W // 2, (y0 + y1) // 2), text, font=f, fill=(255, 255, 255), anchor="mm")


def draw_subtitle(canvas: Image.Image, text: str) -> None:
    if not text:
        return
    d = ImageDraw.Draw(canvas)
    f = load_font(27, True)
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
    line_h = 37
    box_h = len(lines_out) * line_h + 24
    y0 = H - box_h - 18
    d.rounded_rectangle((70, y0, W - 70, H - 14), radius=12, fill=(16, 22, 32), outline=(120, 134, 156), width=2)
    for i, ln in enumerate(lines_out):
        d.text((W // 2, y0 + 14 + i * line_h + line_h // 2), ln, font=f, fill=(255, 252, 235), anchor="mm")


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


def draw_two_track_outro(canvas: Image.Image, lang: str) -> None:
    ui = OUTRO_CARDS[lang]
    cw, ch = 590, 490
    gap = 40
    x0 = (W - (2 * cw + gap)) // 2
    y0 = 148
    for side, (title, steps, col) in enumerate([
        (ui["left_title"], ui["left_steps"], (142, 64, 30)),
        (ui["right_title"], ui["right_steps"], (38, 126, 94)),
    ]):
        card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        d = ImageDraw.Draw(card)
        d.rounded_rectangle((4, 4, cw - 4, ch - 4), radius=18, fill=(252, 253, 255, 248), outline=(*col, 255), width=5)
        d.rounded_rectangle((4, 4, cw - 4, 78), radius=18, fill=(*col, 255))
        d.rectangle((4, 54, cw - 4, 78), fill=(*col, 255))
        d.text((cw // 2, 42), title, font=load_font(25, True), fill=(255, 255, 255, 255), anchor="mm")
        for i, (num, st, desc) in enumerate(steps):
            y = 102 + i * 94
            d.ellipse((24, y + 6, 70, y + 52), fill=(*col, 255))
            d.text((47, y + 29), num, font=load_font(24, True), fill=(255, 255, 255, 255), anchor="mm")
            d.text((88, y + 10), st, font=load_font(21, True), fill=(22, 54, 95, 255))
            d.text((88, y + 40), desc, font=load_font(16, False), fill=(72, 86, 108, 255))
        paste_cutout_shadow(canvas, card, x0 + side * (cw + gap), y0)


def fmt_srt_time(sec: float) -> str:
    ms = int(round(sec * 1000))
    hh, rem = divmod(ms, 3600_000)
    mm, rem = divmod(rem, 60_000)
    ss, ms = divmod(rem, 1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def render_video(lang: str) -> tuple[Path, Path]:
    script = SCRIPTS[lang]
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[ARPES-viewer v2 {lang}] 1/4 Synthesizing neural voiceover...")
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
    print(f"[ARPES-viewer v2 {lang}]     Duration: {cursor_s:.1f} s ({total_frames} frames @ {FPS} fps)")

    print(f"[ARPES-viewer v2 {lang}] 2/4 Mixing audio...")
    voice_track = np.concatenate(voice_chunks)
    bgm = synthesize_bgm(len(voice_track) / AUDIO_SR)[: len(voice_track)]
    master_wav = CACHE_DIR / f"master_audio_{lang}.wav"
    write_wav_mono(master_wav, voice_track * 0.92 + bgm * 0.11)

    srt_path = OUT_DIR / f"ARPES_viewer_guide_{lang}.srt"
    srt_path.write_text("\n".join(srt_entries), encoding="utf-8")

    print(f"[ARPES-viewer v2 {lang}] 3/4 Building South Park studio & Europe map...")
    grain = make_paper_grain(W, H)
    bg_studio = build_studio_bg(grain)
    bg_office = build_office_bg(grain)
    europe_base = build_europe_map_base(lang)

    mp4_path = OUT_DIR / f"ARPES_viewer_guide_{lang}.mp4"
    print(f"[ARPES-viewer v2 {lang}] 4/4 Rendering 1080p MP4 -> {mp4_path.relative_to(HERE)} ...")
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
        base = (bg_office if line.scene == "outro" else bg_studio).copy()
        draw_top_callout(base, line.callout)
        draw_subtitle(base, line.subtitle)

        if line.scene == "monitor":
            draw_monitor_frame(base, line.mon_label)
            paste_images_on_screen(base, line.images)
        elif line.scene == "europe_map":
            draw_monitor_frame(base, line.mon_label)
        elif line.scene == "outro":
            draw_two_track_outro(base, lang)

        for fi in range(len(rms_env)):
            t_local = fi / FPS
            t_glob = frame_global / FPS
            canvas = base.copy()

            if line.scene == "europe_map":
                map_im = render_europe_map_frame(europe_base, t_local)
                canvas.paste(map_im, (SCREEN_RECT[0], SCREEN_RECT[1]))

            sp_mouth = float(rms_env[fi])
            user_mouth = sp_mouth if line.speaker == "user" else 0.0
            sci_mouth = sp_mouth if line.speaker == "sci" else 0.0
            user_pose = line.pose if line.speaker == "user" else ("celebrate" if line.scene == "outro" else "idle")
            sci_pose = line.pose if line.speaker == "sci" else ("celebrate" if line.scene == "outro" else "idle")
            talk_hop = int(abs(math.sin(t_glob * 14.0)) * 10) if sp_mouth > 0.16 else 0
            u_hop = talk_hop if line.speaker == "user" else 0
            s_hop = talk_hop if line.speaker == "sci" else 0

            if line.scene == "outro":
                u_hop = int(abs(math.sin(t_glob * 10.0)) * 18)
                s_hop = int(abs(math.sin(t_glob * 10.0 + 1.5)) * 18)
                u_ch = draw_character("user", user_mouth, look_dx=5, arm_pose="celebrate", scale=0.92)
                s_ch = draw_character("sci", sci_mouth, look_dx=-5, arm_pose="celebrate", scale=0.95)
                paste_cutout_shadow(canvas, u_ch, 50, 560 - u_hop)
                paste_cutout_shadow(canvas, s_ch, 1575, 550 - s_hop)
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
    print(f"[ARPES-viewer v2 {lang}] Done! Wrote {mp4_path.relative_to(HERE)} ({mb:.1f} MB) and {srt_path.relative_to(HERE)}")
    return mp4_path, srt_path


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    langs = ["en", "fr"] if arg == "all" else [arg]
    for lg in langs:
        render_video(lg)
