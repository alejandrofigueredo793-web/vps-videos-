#!/usr/bin/env python3
"""Generador sencillo de shorts stickman verticales (9:16) 100% gratis.
Usa edge-tts (voz en español gratis sin API key), Pillow y ffmpeg.

Instalación en Codespaces / Ubuntu:
    sudo apt-get update && sudo apt-get install -y ffmpeg fonts-dejavu-core
    pip install edge-tts pillow

Uso:
    python3 stickman_video.py
"""

import asyncio
import math
import os
import subprocess
import textwrap
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 720, 1280
FPS = 24
VOICE = "es-ES-AlvaroNeural"  # Voz natural en español, gratis y sin clave API

ESCENAS = [
    {
        "texto": "La mayoría piensa que necesita pagar servidores caros para crear videos.",
        "pose": "pensar",
        "fondo": (245, 247, 250),
    },
    {
        "texto": "Pero con un simple script en Python puedes animar personajes stickman gratis.",
        "pose": "saludar",
        "fondo": (235, 243, 255),
    },
    {
        "texto": "Solo escribes tu guion, generas la voz automática y exportas tu video listo para subir.",
        "pose": "celebrar",
        "fondo": (240, 250, 242),
    },
]

OUT_DIR = Path("salida_video")
OUT_DIR.mkdir(exist_ok=True)


def cargar_fuente(tamano: int) -> ImageFont.FreeTypeFont:
    rutas = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for ruta in rutas:
        if os.path.exists(ruta):
            return ImageFont.truetype(ruta, tamano)
    return ImageFont.load_default()


def dibujar_stickman(draw: ImageDraw.ImageDraw, cx: int, cy: int, t: float, pose: str) -> None:
    color = (24, 24, 28)
    grosor = 12
    rebote = int(12 * math.sin(t * 5.0))
    cy += rebote

    # Cabeza
    r_cab = 58
    draw.ellipse((cx - r_cab, cy - 220 - r_cab, cx + r_cab, cy - 220 + r_cab), outline=color, width=grosor)

    # Ojos y boca expresiva
    draw.ellipse((cx - 26, cy - 235, cx - 14, cy - 223), fill=color)
    draw.ellipse((cx + 14, cy - 235, cx + 26, cy - 223), fill=color)
    if math.sin(t * 10) > 0:
        draw.ellipse((cx - 14, cy - 202, cx + 14, cy - 180), fill=color)
    else:
        draw.arc((cx - 20, cy - 205, cx + 20, cy - 180), 0, 180, fill=color, width=6)

    # Tronco
    cuello = (cx, cy - 162)
    cadera = (cx, cy + 40)
    draw.line([cuello, cadera], fill=color, width=grosor)

    # Brazos según pose
    hombro = (cx, cy - 120)
    if pose == "pensar":
        draw.line([hombro, (cx - 85, cy - 30)], fill=color, width=grosor)
        mano_d = (cx + 55 + int(8 * math.sin(t * 3)), cy - 190)
        draw.line([hombro, (cx + 90, cy - 110), mano_d], fill=color, width=grosor)
    elif pose == "saludar":
        onda = int(35 * math.sin(t * 9))
        draw.line([hombro, (cx - 95, cy - 10)], fill=color, width=grosor)
        draw.line([hombro, (cx + 100, cy - 150), (cx + 145 + onda, cy - 250)], fill=color, width=grosor)
    else:  # celebrar
        salto = int(20 * math.sin(t * 8))
        draw.line([hombro, (cx - 120, cy - 220 + salto)], fill=color, width=grosor)
        draw.line([hombro, (cx + 120, cy - 220 - salto)], fill=color, width=grosor)

    # Piernas
    paso = int(20 * math.sin(t * 5))
    draw.line([cadera, (cx - 65 - paso, cy + 210)], fill=color, width=grosor)
    draw.line([cadera, (cx + 65 + paso, cy + 210)], fill=color, width=grosor)


def obtener_duracion(audio_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


async def generar_audio(texto: str, destino: Path) -> None:
    communicate = edge_tts.Communicate(texto, VOICE)
    await communicate.save(str(destino))


def crear_escena(idx: int, escena: dict, fuente: ImageFont.FreeTypeFont) -> Path:
    audio_path = OUT_DIR / f"escena_{idx}.mp3"
    asyncio.run(generar_audio(escena["texto"], audio_path))
    duracion = obtener_duracion(audio_path)
    total_frames = max(1, int(duracion * FPS))

    frames_dir = OUT_DIR / f"frames_{idx}"
    frames_dir.mkdir(exist_ok=True)
    lineas = textwrap.wrap(escena["texto"], width=24)

    for f in range(total_frames):
        t = f / FPS
        img = Image.new("RGB", (WIDTH, HEIGHT), escena["fondo"])
        draw = ImageDraw.Draw(img)

        # Suelo minimalista
        draw.line([(80, 900), (WIDTH - 80, 900)], fill=(180, 185, 195), width=6)
        dibujar_stickman(draw, WIDTH // 2, 680, t, escena["pose"])

        # Subtítulos grandes abajo
        y_texto = 970
        for linea in lineas:
            bbox = draw.textbbox((0, 0), linea, font=fuente)
            tw = bbox[2] - bbox[0]
            draw.text(((WIDTH - tw) // 2, y_texto), linea, font=fuente, fill=(20, 20, 25))
            y_texto += 56

        img.save(frames_dir / f"frame_{f:04d}.png")

    clip_path = OUT_DIR / f"clip_{idx}.mp4"
    cmd = [
        "ffmpeg",
        "-y",
        "-framerate",
        str(FPS),
        "-i",
        str(frames_dir / "frame_%04d.png"),
        "-i",
        str(audio_path),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        str(clip_path),
    ]
    subprocess.run(cmd, check=True)
    return clip_path


def main() -> None:
    fuente = cargar_fuente(42)
    clips = [crear_escena(i, e, fuente) for i, e in enumerate(ESCENAS)]

    lista = OUT_DIR / "lista.txt"
    lista.write_text("\n".join(f"file '{c.resolve()}'" for c in clips), encoding="utf-8")

    salida_final = Path("video_stickman.mp4")
    cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(salida_final)]
    subprocess.run(cmd, check=True)
    print(f"Listo! Video guardado en: {salida_final.resolve()}")


if __name__ == "__main__":
    main()