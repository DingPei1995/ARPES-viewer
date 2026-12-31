"""Generate South Park paper-cutout style animated User Guide videos (1080p MP4 + SRT)
for ARPES viewer (English ``en`` and French ``fr``) — v3.

Key highlights:
  1. Hook: Show the finished demo publication figure (a, b, c) upfront.
  2. Visual Map of Europe (+ US ALS inset) with natural spoken pronunciation ("Alba", "Soleil", "Solaris").
  3. Extensibility: Any lab can add a custom loader or custom analysis tool without touching core code.
  4. Clear Tool Bar hierarchy (Basic / Advanced / Figure) tied directly to publication figures:
     - 2D BZ (mapping cuts directly into k-space) & 3D BZ (pinpointing kz planes from photon-energy scans).
     - Advanced 3D Views: how demo panel (a) notched cube and panel (c) stacked slices are created.
     - Figure tab: how demo panel (b) DFT/Wannier band comparison and final Figure Composer layout are created.
  5. Animated step-by-step AI Agent workflow:
     - Choosing model size (Frontier / Small 7B-14B / Nano 3B-4B) -> generating tailored prompt -> copying to your AI app
     - Connection test passing (green status light)
     - Multi-turn conversation with the agent -> live local processing -> finished experiment update & publication figure!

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
CACHE_DIR = Path("/tmp/arpes_viewer_sp_video_cache_v3")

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
    scene: str            # "monitor" | "europe_map" | "toolbar_map" | "ai_tier" | "ai_connect" | "ai_chat" | "outro"
    speaker: str          # "user" | "sci"
    text: str             # TTS spoken text (natural pronunciation, e.g. "Alba" not "ALBA")
    subtitle: str         # On-screen subtitle text
    images: tuple[str, ...] = ()
    callout: str = ""
    mon_label: str = ""
    pose: str = "talk"
    pause_after: float = 0.35


SCRIPTS: dict[str, list[Line]] = {
    "en": [
        # 1. Hook
        Line(
            scene="monitor", speaker="user", pose="panic",
            callout="FROM RAW ARPES DATA TO THIS PUBLICATION FIGURE?",
            images=("example_figure_1.png",),
            mon_label="Demo Publication Figure: 3D Notched Cube (a) · Measured vs. DFT (b) · Stacked Slices (c)",
            text="Whoa! Look at this publication figure — a 3D notched Fermi-surface cube in panel a, measured versus calculated contours in panel b, and stacked constant-energy slices in panel c! How do you build all three from raw ARPES files?!",
            subtitle="Alex: 3D notched cube (a), measured vs. DFT (b), stacked slices (c) — how do you build THAT from raw files?!",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="ARPES VIEWER · BY HAND OR WITH YOUR AI AGENT",
            images=("example_figure_1.png",),
            mon_label="Install once:  pip install arpes-viewer   (Python 3.9+, open-source)",
            text="With ARPES viewer! Install it with pip install arpes-viewer. Let's see how its Basic, Advanced, and Figure tools create every panel — and how your own AI agent can run the whole workflow through a live conversation!",
            subtitle="Dr. Soleil: With ARPES viewer! Let's see how Basic, Advanced & Figure tools build every panel — or let an AI agent do it!",
        ),

        # 2. Europe Map (fixed pronunciation: Alba, Soleil, Solaris!)
        Line(
            scene="europe_map", speaker="sci", pose="point",
            callout="NATIVE LOADERS ACROSS EUROPE (+ ALS)",
            mon_label="Built-in native readers — open your beamtime folder directly",
            text="First, ARPES viewer natively reads raw data from major European synchrotrons — Soleil, Diamond, Alba, Max Four, Bessy Two, Elettra, Solaris, and Astrid Two — plus A L S in the US!",
            subtitle="Native readers across Europe (SOLEIL, Diamond, ALBA, MAX IV, BESSY II, Elettra, SOLARIS, ASTRID2) + ALS (USA)!",
        ),

        # 3. Extensibility: Custom Loaders & Custom Tools for ANY lab
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="OPEN & EXTENSIBLE · ADD YOUR OWN LAB LOADER OR TOOLS!",
            images=("extending_loader_flow.png", "extending_tool_panel.png"),
            mon_label="Add a new synchrotron/lab loader (1 small file) or plug in custom analysis tools — no core edits!",
            text="Not on the map, or running a home-lab ARPES system? You can add your own custom file loader in one tiny Python file, or plug your own analysis tools straight into the toolbar — without touching the core code!",
            subtitle="Not on the map? Add a custom lab loader (1 small file) or your own analysis tools — no core edits needed!",
        ),

        # 4. Clear Tool Bar Structure: Basic vs Advanced vs Figure
        Line(
            scene="toolbar_map", speaker="sci", pose="point",
            callout="THREE CLEAR TOOL TABS: BASIC · ADVANCED · FIGURE",
            mon_label="Clear separation of roles from raw data cleanup to manuscript layout",
            text="Everything in the toolbar is split cleanly into three tabs: Basic cleans your data and maps angles to k-space; Advanced handles derivatives, fits, and 3D views; and Figure brings in DFT bands, 3D Brillouin zones, and the Figure Composer.",
            subtitle="3 clear tabs: Basic (clean, k-space, 2D BZ) · Advanced (fits, 3D views) · Figure (3D BZ, DFT, Composer).",
        ),

        # 5. Highlight: 2D BZ (Cut <-> k-space) & 3D BZ (pinpointing kz!)
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="BRILLOUIN ZONE · 2D CUT-TO-k MAPPING & 3D kz POSITIONING",
            images=("cut_k_line.png", "crystal_zone.png"),
            mon_label="Left: Exact 2D BZ line for any cut in k-space  |  Right: 3D BZ to pinpoint your kz plane",
            text="A standout feature is the Brillouin-zone toolkit! In 2D, you overlay the exact Brillouin zone and see precisely which k-space line every energy-angle cut slices through. In 3D, you inspect the full 3D Brillouin zone from your crystal structure to pinpoint the exact kz plane of your photon-energy scan!",
            subtitle="BZ Toolkit: map every cut onto its exact 2D BZ k-line (left) and pinpoint kz planes inside the 3D BZ (right)!",
        ),

        # 6. How Demo Panels (a) and (c) Are Made (Advanced -> 3D Views!)
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="HOW PANELS (a) & (c) ARE MADE · ADVANCED 3D VIEWS",
            images=("volume_view.png", "stacked_slices.png"),
            mon_label="Advanced -> 3D Volume View (notched cube = panel a) & Stacked Slices (contours = panel c)",
            text="Now, how do we make panels a and c of the demo figure? From your k-converted 3D map, open the 3D views in the Advanced tab: carve a cutaway notch in the 3D volume viewer to get panel a, and switch to Stacked Slices to generate the stacked constant-energy contours of panel c!",
            subtitle="Panels (a) & (c): in Advanced -> 3D Views, carve the notched Fermi cube (a) and export Stacked Slices (c)!",
        ),

        # 7. How Demo Panel (b) & Final Figure Are Made (Figure Tab!)
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="HOW PANEL (b) & THE FINAL FIGURE ARE MADE · FIGURE TAB",
            images=("bands_compare.png", "composer_colour_bar.png"),
            mon_label="Figure Tab -> Calculated Bands (fit Z & shift = panel b) -> Figure Composer (PNG / PDF / SVG)",
            text="For panel b, open Calculated bands in the Figure tab, load your Wannier or DFT calculation, and let ARPES viewer fit the band renormalization Z and energy shift onto your data. Then send panels a, b, and c to the Figure Composer to align labels, unify color bars, and export publication-ready PDF or PNG!",
            subtitle="Panel (b) & Final Figure: fit DFT/Wannier bands (b), then arrange (a, b, c) in Figure Composer -> PDF/PNG/SVG!",
        ),

        # 8. AI Agent Animation Step 1 — Choose Model Size & Generate Prompt
        Line(
            scene="ai_tier", speaker="sci", pose="point",
            callout="AI AGENT STEP 1 · PICK MODEL SIZE & GENERATE PROMPT",
            mon_label="Tailored prompt & toolset for Frontier, Small (7B-14B), or Nano (3B-4B) local models!",
            text="Want an AI agent to run this for you? Click AI assistant, pick your read-only data folder and results folder, and choose your model size — Frontier, Small 7B to 14B, or even a Nano 3B local model! ARPES viewer tailors the tool list and generates the exact prompt to copy.",
            subtitle="AI Step 1: Pick model tier (Frontier / Small 7B-14B / Nano 3B-4B) -> tailored prompt generated & copied!",
        ),

        # 9. AI Agent Animation Step 2 — Paste into Your AI App & Test Connection
        Line(
            scene="ai_connect", speaker="sci", pose="point",
            callout="AI AGENT STEP 2 · PASTE IN YOUR AI APP & TEST CONNECTION",
            mon_label="Paste prompt into Claude / MCP / local AI -> Handshake test passes -> Status light turns GREEN!",
            text="Next, paste that prompt into your own AI app — like Claude Desktop, Claude Code, or a local MCP client. The agent runs a quick connection test against your local viewer; once the status light turns green and your datasets are listed, you're ready to analyze — with all raw data staying on your computer!",
            subtitle="AI Step 2: Paste into your AI app -> connection test passes (green light!) -> raw data stays 100% local!",
        ),

        # 10. AI Agent Animation Step 3 — Multi-Turn Chat -> Experiment Update / Figure!
        Line(
            scene="ai_chat", speaker="user", pose="celebrate",
            callout="AI AGENT STEP 3 · CHAT ITERATIVELY -> UPDATE OR FIGURE!",
            mon_label="Multi-turn conversation with your agent -> Live processing + Pause anytime -> Figure & Update!",
            text="Then I just chat back and forth with the agent! It fits the Fermi edge, checks Γ and the Brillouin zone with me, refines the energy slices as we talk, and exports both a clean experiment update and a publication-ready figure right into my results folder!",
            subtitle="AI Step 3: Chat iteratively with your agent -> confirm parameters -> generate Experiment Update & Figure!",
        ),

        # 11. Outro
        Line(
            scene="outro", speaker="sci", pose="celebrate",
            callout="ARPES VIEWER · EXTENSIBLE, BZ-READY & AI-POWERED",
            text="Open to any lab, built around crystal Brillouin zones and 3D publication figures, and ready to team up with any AI model from Nano to Frontier. Happy analyzing with ARPES viewer!",
            subtitle="Extend with custom loaders/tools · Master 2D/3D BZ & 3D figures · Chat with any AI model (Nano -> Frontier)!",
            pause_after=1.4,
        ),
    ],
    "fr": [
        Line(
            scene="monitor", speaker="user", pose="panic",
            callout="DES FICHIERS BRUTS À CETTE FIGURE DE PUBLICATION ?",
            images=("example_figure_1.png",),
            mon_label="Figure démo : Cube 3D entaillé (a) · Mesuré vs DFT (b) · Tranches empilées (c)",
            text="Waouh ! Regarde cette figure d'article : un cube de Fermi 3D entaillé en panneau a, des contours mesurés comparés à la DFT en panneau b, et des tranches empilées en panneau c ! Comment construire tout ça depuis mes fichiers bruts ?!",
            subtitle="Alex : Cube 3D (a), mesuré vs DFT (b), tranches empilées (c) — comment bâtir ÇA depuis mes fichiers bruts ?!",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="ARPES VIEWER · À LA MAIN OU AVEC VOTRE AGENT IA",
            images=("example_figure_1.png",),
            mon_label="Installation :  pip install arpes-viewer   (Python 3.9+, open-source)",
            text="Avec ARPES viewer ! Installe-le avec pip install arpes-viewer. Voyons comment les onglets Basic, Advanced et Figure créent chaque panneau — et comment ton propre agent IA peut tout piloter au fil d'une vraie conversation !",
            subtitle="Dr Soleil : Voyons comment Basic, Advanced et Figure créent chaque panneau — ou laisse ton agent IA le faire !",
        ),
        Line(
            scene="europe_map", speaker="sci", pose="point",
            callout="LECTURE NATIVE SUR LES SYNCHROTRONS EUROPÉENS (+ ALS)",
            mon_label="Chargeurs natifs intégrés — ouvrez directement votre dossier de temps de faisceau",
            text="D'abord, ARPES viewer lit nativement les données des grands synchrotrons européens — Soleil, Diamond, Alba, Max Quatre, Bessy Deux, Elettra, Solaris et Astrid Deux — plus A L S aux États-Unis !",
            subtitle="Lecture native en Europe (SOLEIL, Diamond, ALBA, MAX IV, BESSY II, Elettra, SOLARIS, ASTRID2) + ALS (USA) !",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="OUVERT ET EXTENSIBLE · AJOUTEZ VOS LOADERS ET OUTILS !",
            images=("extending_loader_flow.png", "extending_tool_panel.png"),
            mon_label="Ajoutez un chargeur pour votre labo (1 petit fichier) ou vos propres outils sans toucher au cœur !",
            text="Votre ligne n'est pas sur la carte, ou vous avez un montage ARPES de laboratoire ? Vous pouvez ajouter votre propre chargeur de fichiers en un seul petit script Python, ou intégrer vos propres outils d'analyse directement dans la barre d'outils !",
            subtitle="Pas sur la carte ? Ajoutez un loader pour votre labo (1 petit fichier) ou vos propres outils d'analyse !",
        ),
        Line(
            scene="toolbar_map", speaker="sci", pose="point",
            callout="TROIS ONGLETS CLAIRS : BASIC · ADVANCED · FIGURE",
            mon_label="Une séparation nette du nettoyage brut jusqu'à la mise en page publication",
            text="La barre d'outils est divisée clairement en trois onglets : Basic nettoie les données et convertit en espace k ; Advanced gère dérivées, fits et vues 3D ; et Figure réunit bandes DFT, zones de Brillouin 3D et le Compositeur de figures.",
            subtitle="3 onglets clairs : Basic (nettoyage, k, BZ 2D) · Advanced (fits, vues 3D) · Figure (BZ 3D, DFT, Compositeur).",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="ZONE DE BRILLOUIN · COUPE EN BZ 2D ET POSITION kz EN BZ 3D",
            images=("cut_k_line.png", "crystal_zone.png"),
            mon_label="Gauche : Trajectoire exacte d'une coupe dans la BZ 2D  |  Droite : Position kz dans la BZ 3D",
            text="Point fort du logiciel : les outils de zone de Brillouin ! En 2D, tu superposes la zone exacte et vois sur quelle ligne k passe chaque coupe énergie-angle. En 3D, tu affiches la zone de Brillouin complète du cristal pour repérer exactement ton plan kz en énergie de photon !",
            subtitle="Outils BZ : situe chaque coupe dans la BZ 2D (gauche) et identifie exactement ton plan kz dans la BZ 3D (droite) !",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="COMMENT CRÉER LES PANNEAUX (a) ET (c) · VUES 3D (ADVANCED)",
            images=("volume_view.png", "stacked_slices.png"),
            mon_label="Advanced -> Vue volumique 3D (cube entaillé = panneau a) & Stacked Slices (panneau c)",
            text="Comment créer les panneaux a et c de la figure démo ? Depuis ta carte 3D en espace k, ouvre les vues 3D dans l'onglet Advanced : découpe une entaille dans le cube volumique 3D pour obtenir le panneau a, puis passe en Stacked Slices pour les contours empilés du panneau c !",
            subtitle="Panneaux (a) & (c) : dans Advanced -> Vues 3D, entaille le cube 3D (a) et génère les Stacked Slices (c) !",
        ),
        Line(
            scene="monitor", speaker="sci", pose="point",
            callout="COMMENT CRÉER LE PANNEAU (b) ET LA FIGURE FINALE · FIGURE",
            images=("bands_compare.png", "composer_colour_bar.png"),
            mon_label="Figure -> Calculated Bands (fit Z & décalage = panneau b) -> Figure Composer (PDF / PNG / SVG)",
            text="Pour le panneau b, ouvre Calculated bands dans l'onglet Figure, charge ton calcul Wannier ou DFT, et laisse ARPES viewer ajuster le facteur Z et le décalage énergétique. Puis envoie a, b et c au Figure Composer pour unifier légendes et barres de couleur et exporter en PDF ou PNG !",
            subtitle="Panneau (b) & Figure finale : fit DFT/Wannier (b), puis mise en page (a, b, c) dans Figure Composer -> PDF/PNG !",
        ),
        Line(
            scene="ai_tier", speaker="sci", pose="point",
            callout="AGENT IA ÉTAPE 1 · CHOISIR LA TAILLE DU MODÈLE ET LE PROMPT",
            mon_label="Prompt et outils adaptés : Frontier, Small (7B-14B) ou Nano (3B-4B) local !",
            text="Envie qu'un agent IA pilote tout ça ? Clique sur AI assistant, choisis ton dossier de données en lecture seule et ton dossier résultats, puis sélectionne la taille de ton modèle — Frontier, Small 7 à 14 milliards, ou même un modèle local Nano ! Le logiciel génère aussitôt le prompt adapté à copier.",
            subtitle="IA Étape 1 : Choisis la taille du modèle (Frontier / Small 7B-14B / Nano 3B-4B) -> prompt adapté généré et copié !",
        ),
        Line(
            scene="ai_connect", speaker="sci", pose="point",
            callout="AGENT IA ÉTAPE 2 · COLLER DANS VOTRE IA ET TESTER LE LIEN",
            mon_label="Coller dans Claude / MCP / IA locale -> Test de connexion réussi -> Voyant VERT !",
            text="Ensuite, colle ce prompt dans ton propre client IA — Claude Desktop, Claude Code ou un agent MCP local. L'agent lance un test de connexion avec le logiciel : dès que le voyant passe au vert et que tes fichiers apparaissent, tout est prêt — tes données brutes restant sur ton PC !",
            subtitle="IA Étape 2 : Colle dans ton appli IA -> test de connexion validé (voyant vert !) -> données 100 % locales !",
        ),
        Line(
            scene="ai_chat", speaker="user", pose="celebrate",
            callout="AGENT IA ÉTAPE 3 · DIALOGUER -> COMPTE-RENDU OU FIGURE !",
            mon_label="Dialogue multi-tours avec votre agent -> Traitement en direct + Pause -> Figure & Update !",
            text="Ensuite je discute simplement avec l'agent ! Il ajuste le niveau de Fermi, valide Gamma et la zone de Brillouin avec moi, affine les tranches au fil de nos échanges, et génère un compte-rendu d'expérience complet ainsi que ma figure publiable dans le dossier résultats !",
            subtitle="IA Étape 3 : Dialogue pas à pas avec l'agent -> valide les paramètres -> génère ton Update et ta Figure !",
        ),
        Line(
            scene="outro", speaker="sci", pose="celebrate",
            callout="ARPES VIEWER · EXTENSIBLE, EXPERT BZ ET ASSISTÉ PAR IA",
            text="Extensible à tout laboratoire, pensé pour les zones de Brillouin 2D et 3D et les figures de publication, et compatible avec tout modèle IA du Nano au Frontier. Bonne analyse avec ARPES viewer !",
            subtitle="Loaders/outils sur mesure · BZ 2D/3D & figures 3D · Dialogue avec tout agent IA (Nano -> Frontier) !",
            pause_after=1.4,
        ),
    ],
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
    d.text((134, 240), "2D / 3D BZ", font=load_font(16, False), fill=(40, 50, 66, 255), anchor="mm")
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
# Custom Visual Scenes: Europe Map, Tool Bar Architecture, Animated AI Agent (Tier -> Connect -> Multi-Turn Chat)
# ---------------------------------------------------------------------------------------------------------------------

MON_RECT = (510, 112, 1160, 676)
SCREEN_RECT = (530, 132, 1120, 620)
SW, SH = SCREEN_RECT[2], SCREEN_RECT[3]


EUROPE_BEAMLINES = [
    (430, 345, "SOLEIL", "ANTARES · CASSIOPEE", -165, 18, 0.3),
    (365, 270, "Diamond", "I05 · I05-1", -155, -24, 1.1),
    (395, 475, "ALBA", "LOREA", -125, 12, 1.9),
    (605, 180, "MAX IV", "Bloch", 22, -26, 2.7),
    (615, 275, "BESSY II", "One Cube · Square", 22, -16, 3.5),
    (620, 415, "Elettra", "APE", 22, 10, 4.3),
    (730, 330, "SOLARIS", "URANOS", 22, -14, 5.1),
    (550, 210, "ASTRID2", "SGM4", -148, -28, 5.9),
]


def build_europe_map_base(lang: str) -> Image.Image:
    im = Image.new("RGB", (SW, SH), (144, 196, 228))
    d = ImageDraw.Draw(im)
    for wy in range(45, SH, 75):
        for wx in range(30, SW - 60, 180):
            d.arc((wx, wy, wx + 55, wy + 18), 10, 170, fill=(122, 178, 214), width=2)
    land, land_alt, coast = (166, 206, 134), (154, 196, 124), (58, 86, 54)

    def land_poly(pts, fill=land):
        d.polygon([(x + 4, y + 5) for x, y in pts], fill=(104, 152, 184))
        d.polygon(pts, fill=fill, outline=coast)
        d.line(pts + [pts[0]], fill=coast, width=3)

    land_poly([(245, 455), (370, 430), (430, 455), (410, 515), (345, 558), (260, 550), (240, 500)], land_alt)
    land_poly([
        (360, 340), (430, 305), (505, 290), (545, 240), (630, 235), (725, 240),
        (830, 255), (890, 345), (850, 430), (775, 480), (720, 450), (655, 415),
        (600, 395), (520, 405), (470, 440), (415, 448), (370, 425), (345, 378),
    ], land)
    land_poly([(560, 400), (625, 405), (670, 470), (710, 520), (685, 555), (650, 535), (630, 485), (575, 440)], land_alt)
    land_poly([(325, 200), (375, 205), (400, 265), (390, 300), (320, 302), (312, 255)], land_alt)
    land_poly([(255, 235), (300, 235), (296, 285), (255, 282)], land)
    land_poly([(530, 195), (566, 192), (572, 242), (536, 242)], land_alt)
    land_poly([(525, 130), (585, 55), (670, 35), (755, 65), (785, 145), (730, 190), (685, 165), (640, 205), (588, 205), (555, 165)], land)

    title = "European ARPES Synchrotrons" if lang == "en" else "Synchrotrons ARPES en Europe"
    d.rounded_rectangle((22, 18, 430, 68), radius=10, fill=(22, 54, 95), outline=(255, 255, 255), width=3)
    d.text((226, 43), title, font=load_font(23, True), fill=(255, 255, 255), anchor="mm")

    d.rounded_rectangle((22, 518, 300, 598), radius=12, fill=(252, 250, 242), outline=(47, 109, 179), width=3)
    d.text((161, 542), "←  USA · Berkeley", font=load_font(19, True), fill=(47, 109, 179), anchor="mm")
    d.text((161, 572), "ALS · MAESTRO", font=load_font(20, True), fill=(22, 54, 95), anchor="mm")
    return im


def render_europe_map_frame(base_map: Image.Image, t_local: float) -> Image.Image:
    im = base_map.copy()
    d = ImageDraw.Draw(im)
    f_name, f_sub = load_font(18, True), load_font(14, False)
    for px, py, name, sub, dx, dy, delay in EUROPE_BEAMLINES:
        if t_local < delay:
            continue
        age = t_local - delay
        if age < 0.7:
            r_pulse = int(10 + age * 46)
            d.ellipse((px - r_pulse, py - r_pulse, px + r_pulse, py + r_pulse), outline=(228, 62, 52), width=3)
        lx, ly = px + dx, py + dy
        d.line((px, py, lx + (70 if dx < 0 else 0), ly + 18), fill=(28, 36, 48), width=2)
        bw = max(d.textbbox((0, 0), name, font=f_name)[2], d.textbbox((0, 0), sub, font=f_sub)[2]) + 18
        d.rounded_rectangle((lx + 2, ly + 3, lx + bw + 2, ly + 43), radius=7, fill=(40, 56, 74))
        is_soleil = name == "SOLEIL"
        bg = (22, 54, 95) if is_soleil else (255, 253, 248)
        fg = (255, 255, 255) if is_soleil else (22, 54, 95)
        fg2 = (212, 232, 255) if is_soleil else (84, 96, 114)
        d.rounded_rectangle((lx, ly, lx + bw, ly + 40), radius=7, fill=bg, outline=(22, 54, 95), width=2)
        d.text((lx + 9, ly + 4), name, font=f_name, fill=fg)
        d.text((lx + 9, ly + 22), sub, font=f_sub, fill=fg2)
        col = (244, 196, 40) if is_soleil else (224, 54, 46)
        d.ellipse((px - 9, py - 9, px + 9, py + 9), fill=col, outline=(255, 255, 255), width=3)
    return im


def render_toolbar_map(lang: str) -> Image.Image:
    """Clean 3-tab toolbar architecture card (Basic / Advanced / Figure)."""
    im = Image.new("RGB", (SW, SH), (246, 249, 253))
    d = ImageDraw.Draw(im)
    cols = (
        [
            ("1. Basic Tab", "Clean & Convert to k-Space", (47, 109, 179), [
                "Degrid detector lines (first!)",
                "Fermi-edge & FS calibration",
                "Background subtraction",
                "Cut / Map / kz -> k-space",
                "2D Brillouin zone overlay",
            ]),
            ("2. Advanced Tab", "Enhance, Fit & 3D Views", (38, 136, 98), [
                "2D curvature & 2nd derivatives",
                "MDC / EDC fits & self-energy",
                "Dichroism & cut arithmetic",
                "3D Volume View -> Panel (a)",
                "Stacked Slices -> Panel (c)",
            ]),
            ("3. Figure Tab", "3D BZ, Theory & Publish", (176, 86, 44), [
                "Crystal structure & 3D BZ",
                "Pinpoint kz plane in 3D BZ",
                "DFT / Wannier bands -> Panel (b)",
                "Tight-binding band fitting",
                "Figure Composer -> PDF/PNG/SVG",
            ]),
        ]
        if lang == "en"
        else [
            ("1. Onglet Basic", "Nettoyer & Espace k", (47, 109, 179), [
                "Dégrillage détecteur d'abord",
                "Calibration niveau de Fermi",
                "Soustraction de fond continu",
                "Coupes / Cartes / kz -> k",
                "Superposition BZ 2D",
            ]),
            ("2. Onglet Advanced", "Affiner, Fitter & Vues 3D", (38, 136, 98), [
                "Courbure 2D & dérivées 2ndes",
                "Fits MDC / EDC & self-énergie",
                "Dichroïsme & arithmétique",
                "Vue 3D -> Panneau (a)",
                "Stacked Slices -> Panneau (c)",
            ]),
            ("3. Onglet Figure", "BZ 3D, Théorie & Publier", (176, 86, 44), [
                "Structure cristalline & BZ 3D",
                "Plan kz dans la BZ 3D",
                "Bandes DFT -> Panneau (b)",
                "Ajustement Tight-Binding",
                "Figure Composer -> PDF/PNG",
            ]),
        ]
    )
    cw, ch, gap = 338, 550, 24
    x0 = (SW - (3 * cw + 2 * gap)) // 2
    y0 = 34
    for idx, (title, sub, col, items) in enumerate(cols):
        x = x0 + idx * (cw + gap)
        d.rounded_rectangle((x + 5, y0 + 6, x + cw + 5, y0 + ch + 6), radius=14, fill=(214, 222, 234))
        d.rounded_rectangle((x, y0, x + cw, y0 + ch), radius=14, fill=(255, 255, 255), outline=col, width=4)
        d.rounded_rectangle((x, y0, x + cw, y0 + 92), radius=14, fill=col)
        d.rectangle((x, y0 + 64, x + cw, y0 + 92), fill=col)
        d.text((x + cw // 2, y0 + 34), title, font=load_font(24, True), fill=(255, 255, 255), anchor="mm")
        d.text((x + cw // 2, y0 + 68), sub, font=load_font(16, False), fill=(235, 245, 255), anchor="mm")
        for bi, it in enumerate(items):
            yy = y0 + 122 + bi * 80
            d.rounded_rectangle((x + 14, yy, x + cw - 14, yy + 62), radius=9, fill=(244, 248, 254), outline=(210, 220, 234), width=2)
            d.text((x + 24, yy + 31), f"•  {it}", font=load_font(15, True), fill=(26, 38, 58), anchor="lm")
    return im


def fit_image(path: Path, max_w: int, max_h: int) -> Image.Image:
    with Image.open(path) as im:
        im = im.convert("RGB")
        scale = min(max_w / im.width, max_h / im.height)
        return im.resize((max(2, int(im.width * scale)), max(2, int(im.height * scale))), Image.LANCZOS)


def render_ai_tier_frame(lang: str, t_local: float, setup_img: Image.Image) -> Image.Image:
    """Animated AI Step 1: Choose model tier (Frontier / Small 7B-14B / Nano 3B-4B) -> tailored prompt & Copy!"""
    im = Image.new("RGB", (SW, SH), (245, 248, 253))
    d = ImageDraw.Draw(im)
    # Left: real AI assistant setup panel
    im.paste(setup_img, (18, (SH - setup_img.height) // 2))
    d.rectangle((18, (SH - setup_img.height) // 2, 18 + setup_img.width, (SH - setup_img.height) // 2 + setup_img.height),
                outline=(168, 180, 198), width=2)

    # Right: Animated Model Tier Selector + Clipboard Prompt Card
    rx = 595
    rw = SW - rx - 22
    hdr = "Select Your AI Model Size" if lang == "en" else "Choisissez la taille du modèle IA"
    d.text((rx + rw // 2, 34), hdr, font=load_font(24, True), fill=(22, 54, 95), anchor="mm")

    tiers = (
        [
            ("Frontier (Claude / GPT / Gemini)", "Folder mode or full MCP · ~50 API.md tools", (47, 109, 179)),
            ("Small Local (7B – 14B)", "--tools small · 44 curated tools + shorter prompt", (38, 136, 98)),
            ("Nano Local (3B – 4B)", "--tools nano · 26 core tools + JSON examples", (176, 86, 44)),
        ]
        if lang == "en"
        else [
            ("Frontier (Claude / GPT / Gemini)", "Mode dossiers ou MCP complet · ~50 outils API.md", (47, 109, 179)),
            ("Small Local (7B – 14B)", "--tools small · 44 outils ciblés + prompt court", (38, 136, 98)),
            ("Nano Local (3B – 4B)", "--tools nano · 26 outils clés + exemples JSON", (176, 86, 44)),
        ]
    )
    active_tier = int((t_local / 2.2) % 3)
    for i, (t_title, t_desc, col) in enumerate(tiers):
        yy = 70 + i * 116
        is_sel = i == active_tier
        bg = (255, 255, 255) if is_sel else (238, 242, 248)
        bw = 5 if is_sel else 2
        d.rounded_rectangle((rx, yy, rx + rw, yy + 98), radius=12, fill=bg, outline=col if is_sel else (180, 190, 206), width=bw)
        d.ellipse((rx + 18, yy + 32, rx + 46, yy + 60), fill=col if is_sel else (200, 208, 220), outline=col, width=3)
        if is_sel:
            d.ellipse((rx + 26, yy + 40, rx + 38, yy + 52), fill=(255, 255, 255))
        d.text((rx + 62, yy + 22), t_title, font=load_font(20, True), fill=(22, 54, 95))
        d.text((rx + 62, yy + 54), t_desc, font=load_font(15, False), fill=(74, 88, 108))

    # Bottom: Animated "Copy the prompt and start" button pulsing!
    pulse = 0.5 + 0.5 * math.sin(t_local * 5.0)
    by = 446
    btn_col = (26, int(112 + 34 * pulse), 78)
    d.rounded_rectangle((rx + 16, by, rx + rw - 16, by + 68), radius=12, fill=btn_col, outline=(255, 255, 255), width=3)
    btxt = "»  Copy the prompt and start  →"
    d.text((rx + rw // 2, by + 34), btxt, font=load_font(21, True), fill=(255, 255, 255), anchor="mm")
    note = ("Auto-writes Data (read-only), Results, API.md & rules"
            if lang == "en" else "Inclut Data (lecture seule), Results, API.md et règles")
    d.text((rx + rw // 2, by + 98), note, font=load_font(16, True), fill=(68, 82, 104), anchor="mm")
    return im


def render_ai_connect_frame(lang: str, t_local: float) -> Image.Image:
    """Animated AI Step 2: Paste prompt into user's AI app -> Connection handshake test -> GREEN Ready!"""
    im = Image.new("RGB", (SW, SH), (244, 248, 253))
    d = ImageDraw.Draw(im)

    # Left box: User's AI App (Claude Desktop / Claude Code / Local MCP)
    lx, ly, lw, lh = 34, 48, 440, 520
    d.rounded_rectangle((lx, ly, lx + lw, ly + lh), radius=16, fill=(32, 38, 50), outline=(22, 54, 95), width=4)
    d.rounded_rectangle((lx, ly, lx + lw, ly + 62), radius=16, fill=(47, 109, 179))
    d.rectangle((lx, ly + 40, lx + lw, ly + 62), fill=(47, 109, 179))
    ai_title = "Your AI App (Claude / MCP)" if lang == "en" else "Votre Appli IA (Claude / MCP)"
    d.text((lx + lw // 2, ly + 31), ai_title, font=load_font(21, True), fill=(255, 255, 255), anchor="mm")

    # Pasted prompt bubble appears at t > 0.5s
    if t_local > 0.4:
        d.rounded_rectangle((lx + 20, ly + 86, lx + lw - 20, ly + 250), radius=12, fill=(52, 64, 84), outline=(116, 176, 236), width=2)
        p_lines = (
            ["[Pasted Prompt]", "• Data: /data/beamtime (read-only)", "• Results: /results/_agent", "• Read API.md & test connection!"]
            if lang == "en"
            else ["[Prompt collé]", "• Data : /data/beamtime (lecture seule)", "• Results : /results/_agent", "• Lire API.md & tester la connexion !"]
        )
        for i, ln in enumerate(p_lines):
            d.text((lx + 34, ly + 102 + i * 34), ln, font=load_font(16, i == 0), fill=(230, 242, 255))

    # Agent reply appears after handshake (t > 3.2s)
    if t_local > 3.2:
        d.rounded_rectangle((lx + 20, ly + 278, lx + lw - 20, ly + 478), radius=12, fill=(36, 98, 72), outline=(96, 224, 152), width=2)
        r_lines = (
            ["✓ Connection test PASSED!", "• Live viewer heartbeat: OK", "• 8 raw ARPES files listed", "• Ready for your instructions!"]
            if lang == "en"
            else ["✓ Test de connexion RÉUSSI !", "• Viewer en direct : OK", "• 8 fichiers ARPES détectés", "• Prêt pour vos instructions !"]
        )
        for i, ln in enumerate(r_lines):
            d.text((lx + 34, ly + 298 + i * 38), ln, font=load_font(17, i == 0), fill=(240, 255, 246))

    # Center animated handshake arrows
    cx0, cx1, cy = 486, 634, 308
    connected = t_local > 3.0
    arrow_col = (38, 168, 92) if connected else (228, 146, 36)
    d.line((cx0, cy - 22, cx1, cy - 22), fill=arrow_col, width=6)
    d.polygon([(cx1, cy - 22), (cx1 - 16, cy - 32), (cx1 - 16, cy - 12)], fill=arrow_col)
    d.line((cx1, cy + 22, cx0, cy + 22), fill=arrow_col, width=6)
    d.polygon([(cx0, cy + 22), (cx0 + 16, cy + 12), (cx0 + 16, cy + 32)], fill=arrow_col)
    if not connected:
        dot_x = int(cx0 + ((t_local * 120) % (cx1 - cx0)))
        d.ellipse((dot_x - 8, cy - 30, dot_x + 8, cy - 14), fill=(255, 255, 255), outline=arrow_col, width=3)
    mid_txt = ("CONNECTED ✓" if connected else "TESTING...") if lang == "en" else ("CONNECTÉ ✓" if connected else "TEST...")
    d.text(((cx0 + cx1) // 2, cy - 58), mid_txt, font=load_font(18, True), fill=arrow_col, anchor="mm")

    # Right box: Local ARPES viewer (100% on your PC!)
    rx, ry, rw, rh = 646, 48, 440, 520
    d.rounded_rectangle((rx, ry, rx + rw, ry + rh), radius=16, fill=(255, 255, 255), outline=(22, 54, 95), width=4)
    d.rounded_rectangle((rx, ry, rx + rw, ry + 62), radius=16, fill=(22, 54, 95))
    d.rectangle((rx, ry + 40, rx + rw, ry + 62), fill=(22, 54, 95))
    v_title = "ARPES viewer (Your Local PC)" if lang == "en" else "ARPES viewer (Votre PC local)"
    d.text((rx + rw // 2, ry + 31), v_title, font=load_font(21, True), fill=(255, 255, 255), anchor="mm")

    # Status light badge
    light_col = (38, 178, 92) if connected else (232, 162, 36)
    light_txt = (
        ("● GREEN: Agent Connected" if connected else "● Connecting to agent...")
        if lang == "en"
        else ("● VERT : Agent connecté" if connected else "● Connexion à l'agent...")
    )
    d.rounded_rectangle((rx + 28, ry + 92, rx + rw - 28, ry + 150), radius=10, fill=(242, 250, 244) if connected else (255, 248, 232), outline=light_col, width=3)
    d.text((rx + rw // 2, ry + 121), light_txt, font=load_font(19, True), fill=light_col, anchor="mm")

    # Local privacy & dataset list card
    info = (
        [
            "✓ Raw data stays 100% local",
            "✓ Data folder: read-only",
            "✓ Calls documented API.md",
            "✓ Pause button ready anytime",
        ]
        if lang == "en"
        else [
            "✓ Données brutes 100 % locales",
            "✓ Dossier Data : lecture seule",
            "✓ Appels locaux via API.md",
            "✓ Bouton Pause à tout moment",
        ]
    )
    for i, line_t in enumerate(info):
        yy = ry + 186 + i * 74
        d.rounded_rectangle((rx + 28, yy, rx + rw - 28, yy + 56), radius=8, fill=(246, 249, 254), outline=(210, 220, 234), width=2)
        d.text((rx + 44, yy + 28), line_t, font=load_font(17, True), fill=(28, 42, 62), anchor="lm")
    return im


def render_ai_chat_frame(lang: str, t_local: float, running_img: Image.Image, fig_img: Image.Image) -> Image.Image:
    """Animated AI Step 3: Multi-turn conversation with your agent -> Experiment Update & Publication Figure!"""
    im = Image.new("RGB", (SW, SH), (244, 248, 253))
    d = ImageDraw.Draw(im)

    # Left: Animated multi-turn chat bubbles
    lx, lw = 20, 520
    d.rounded_rectangle((lx, 18, lx + lw, SH - 18), radius=14, fill=(28, 34, 46), outline=(47, 109, 179), width=3)
    hdr = "Interactive Chat with Your AI Agent" if lang == "en" else "Dialogue interactif avec votre Agent IA"
    d.text((lx + lw // 2, 46), hdr, font=load_font(20, True), fill=(220, 236, 255), anchor="mm")

    msgs = (
        [
            (0.2, "user", "You: Fit E_F on the 79 eV map and convert to k-space."),
            (2.2, "ai", "Agent: Done! E_F = 74.340 eV. Overlay the 2D BZ with Γ at 0°?"),
            (4.8, "user", "You: Yes! Build a 4×2 iso-energy figure + experiment update."),
            (7.2, "ai", "Agent: Done! Saved Fig1_IsoEnergy.png & update_report.md!"),
        ]
        if lang == "en"
        else [
            (0.2, "user", "Vous : Ajuste E_F sur la carte 79 eV et passe en espace k."),
            (2.2, "ai", "Agent : Fait ! E_F = 74.340 eV. Superposer la BZ 2D (Γ = 0°) ?"),
            (4.8, "user", "Vous : Oui ! Crée une figure 4×2 + un compte-rendu d'expérience."),
            (7.2, "ai", "Agent : Terminé ! Fig1_IsoEnergy.png et rapport sauvés !"),
        ]
    )
    yy = 78
    for delay, who, text in msgs:
        if t_local < delay:
            continue
        is_u = who == "user"
        bg = (47, 109, 179) if is_u else (38, 122, 86)
        bx0 = lx + (42 if is_u else 18)
        bx1 = lx + lw - (18 if is_u else 42)
        # Wrap text cleanly
        f = load_font(16, True)
        words, lns, cur = text.split(), [], ""
        for w in words:
            cand = (cur + " " + w).strip()
            if d.textbbox((0, 0), cand, font=f)[2] > (bx1 - bx0 - 28) and cur:
                lns.append(cur)
                cur = w
            else:
                cur = cand
        if cur:
            lns.append(cur)
        bh = len(lns) * 26 + 24
        d.rounded_rectangle((bx0, yy, bx1, yy + bh), radius=12, fill=bg, outline=(255, 255, 255), width=2)
        for li, ln in enumerate(lns):
            d.text((bx0 + 14, yy + 12 + li * 26), ln, font=f, fill=(255, 255, 255))
        yy += bh + 18

    # Right: Live viewer output transitions from running log -> final figure + update badge!
    rx, rw = 556, SW - 576
    show_final = t_local >= 6.8
    right_img = fig_img if show_final else running_img
    d.rounded_rectangle((rx, 18, rx + rw, SH - 18), radius=14, fill=(255, 255, 255), outline=(38, 136, 98) if show_final else (160, 174, 194), width=3)
    cap = (
        ("✓ Delivered: Publication Figure + Update!" if show_final else "Live Viewer: Executing Steps Locally...")
        if lang == "en"
        else ("✓ Livré : Figure publiable + Rapport !" if show_final else "Viewer en direct : exécution locale...")
    )
    d.text((rx + rw // 2, 46), cap, font=load_font(18, True), fill=(26, 128, 78) if show_final else (22, 54, 95), anchor="mm")
    px = rx + (rw - right_img.width) // 2
    py = 74 + (SH - 108 - right_img.height) // 2
    im.paste(right_img, (px, py))
    return im


def draw_top_callout(canvas: Image.Image, text: str) -> None:
    if not text:
        return
    d = ImageDraw.Draw(canvas)
    f = load_font(28, True)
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


OUTRO_CARDS = {
    "en": {
        "left_title": "By Hand · Basic -> Advanced -> Figure",
        "left_steps": [
            ("1", "Load (or add your lab's loader)", "Europe + ALS native readers; custom tools welcome"),
            ("2", "Basic: Clean, k-space & 2D BZ", "Map cuts directly onto exact 2D BZ k-lines"),
            ("3", "Advanced: 3D Views (a) & (c)", "Notched 3D Fermi cube (a) + Stacked slices (c)"),
            ("4", "Figure: 3D BZ, DFT (b) & Composer", "Pinpoint kz in 3D BZ -> PDF / PNG / SVG / .afig"),
        ],
        "right_title": "With AI Agent · Any Model Size",
        "right_steps": [
            ("1", "Pick Model Tier & Copy Prompt", "Frontier, Small (7B-14B), or Nano (3B-4B) local"),
            ("2", "Paste in Your AI App & Test Link", "Handshake passes -> green light (data stays local!)"),
            ("3", "Chat Iteratively Step by Step", "Confirm EF, Γ, BZ & slices with live Pause control"),
            ("4", "Export Update & Publication Figure", "Clean report + 100% reproducible manuscript figure!"),
        ],
    },
    "fr": {
        "left_title": "À la main · Basic -> Advanced -> Figure",
        "left_steps": [
            ("1", "Charger (ou ajouter votre loader)", "Europe + ALS natifs ; loaders & outils sur mesure"),
            ("2", "Basic : Nettoyage, k & BZ 2D", "Situer chaque coupe sur sa ligne k dans la BZ 2D"),
            ("3", "Advanced : Vues 3D (a) & (c)", "Cube 3D entaillé (a) + Tranches empilées (c)"),
            ("4", "Figure : BZ 3D, DFT (b) & Composer", "Position kz en BZ 3D -> PDF / PNG / SVG / .afig"),
        ],
        "right_title": "Avec Agent IA · Toute taille de modèle",
        "right_steps": [
            ("1", "Choisir le modèle & Copier le prompt", "Frontier, Small (7B-14B) ou Nano (3B-4B) local"),
            ("2", "Coller dans votre IA & Tester le lien", "Test réussi -> voyant vert (données 100 % locales)"),
            ("3", "Dialoguer pas à pas en direct", "Valider EF, Γ, BZ et tranches avec bouton Pause"),
            ("4", "Générer Compte-rendu & Figure", "Rapport clair + figure 100 % reproductible !"),
        ],
    },
}


def draw_two_track_outro(canvas: Image.Image, lang: str) -> None:
    ui = OUTRO_CARDS[lang]
    cw, ch, gap = 590, 490, 40
    x0, y0 = (W - (2 * cw + gap)) // 2, 148
    for side, (title, steps, col) in enumerate([
        (ui["left_title"], ui["left_steps"], (142, 64, 30)),
        (ui["right_title"], ui["right_steps"], (38, 126, 94)),
    ]):
        card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        d = ImageDraw.Draw(card)
        d.rounded_rectangle((4, 4, cw - 4, ch - 4), radius=18, fill=(252, 253, 255, 248), outline=(*col, 255), width=5)
        d.rounded_rectangle((4, 4, cw - 4, 78), radius=18, fill=(*col, 255))
        d.rectangle((4, 54, cw - 4, 78), fill=(*col, 255))
        d.text((cw // 2, 42), title, font=load_font(24, True), fill=(255, 255, 255, 255), anchor="mm")
        for i, (num, st, desc) in enumerate(steps):
            y = 102 + i * 94
            d.ellipse((24, y + 6, 70, y + 52), fill=(*col, 255))
            d.text((47, y + 29), num, font=load_font(24, True), fill=(255, 255, 255, 255), anchor="mm")
            d.text((88, y + 10), st, font=load_font(20, True), fill=(22, 54, 95, 255))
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

    print(f"[ARPES-viewer v3 {lang}] 1/4 Synthesizing neural voiceover...")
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
    print(f"[ARPES-viewer v3 {lang}]     Duration: {cursor_s:.1f} s ({total_frames} frames @ {FPS} fps)")

    print(f"[ARPES-viewer v3 {lang}] 2/4 Mixing audio...")
    voice_track = np.concatenate(voice_chunks)
    bgm = synthesize_bgm(len(voice_track) / AUDIO_SR)[: len(voice_track)]
    master_wav = CACHE_DIR / f"master_audio_{lang}.wav"
    write_wav_mono(master_wav, voice_track * 0.92 + bgm * 0.11)

    srt_path = OUT_DIR / f"ARPES_viewer_guide_{lang}.srt"
    srt_path.write_text("\n".join(srt_entries), encoding="utf-8")

    print(f"[ARPES-viewer v3 {lang}] 3/4 Building South Park scenes & AI animations...")
    grain = make_paper_grain(W, H)
    bg_studio = build_studio_bg(grain)
    bg_office = build_office_bg(grain)
    europe_base = build_europe_map_base(lang)
    toolbar_img = render_toolbar_map(lang)
    setup_img = fit_image(IMG_DIR / "assistant_setup.png", 560, SH - 36)
    running_img = fit_image(IMG_DIR / "assistant_running.png", 520, SH - 120)
    agent_fig_img = fit_image(IMG_DIR / "agent_isoenergy_example.png", 520, SH - 120)

    mp4_path = OUT_DIR / f"ARPES_viewer_guide_{lang}.mp4"
    print(f"[ARPES-viewer v3 {lang}] 4/4 Rendering 1080p MP4 -> {mp4_path.relative_to(HERE)} ...")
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
        elif line.scene == "toolbar_map":
            draw_monitor_frame(base, line.mon_label)
            base.paste(toolbar_img, (SCREEN_RECT[0], SCREEN_RECT[1]))
        elif line.scene in ("europe_map", "ai_tier", "ai_connect", "ai_chat"):
            draw_monitor_frame(base, line.mon_label)
        elif line.scene == "outro":
            draw_two_track_outro(base, lang)

        for fi in range(len(rms_env)):
            t_local = fi / FPS
            t_glob = frame_global / FPS
            canvas = base.copy()

            if line.scene == "europe_map":
                canvas.paste(render_europe_map_frame(europe_base, t_local), (SCREEN_RECT[0], SCREEN_RECT[1]))
            elif line.scene == "ai_tier":
                canvas.paste(render_ai_tier_frame(lang, t_local, setup_img), (SCREEN_RECT[0], SCREEN_RECT[1]))
            elif line.scene == "ai_connect":
                canvas.paste(render_ai_connect_frame(lang, t_local), (SCREEN_RECT[0], SCREEN_RECT[1]))
            elif line.scene == "ai_chat":
                canvas.paste(render_ai_chat_frame(lang, t_local, running_img, agent_fig_img), (SCREEN_RECT[0], SCREEN_RECT[1]))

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
        raise RuntimeError(f"ffmpeg failed for ARPES viewer v3 ({lang})")
    mb = mp4_path.stat().st_size / (1024 * 1024)
    print(f"[ARPES-viewer v3 {lang}] Done! Wrote {mp4_path.relative_to(HERE)} ({mb:.1f} MB) and {srt_path.relative_to(HERE)}")
    return mp4_path, srt_path


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    langs = ["en", "fr"] if arg == "all" else [arg]
    for lg in langs:
        render_video(lg)
