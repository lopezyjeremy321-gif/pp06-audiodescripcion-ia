"""Video de muestra de 60–90 s (redes, propuestas): la escena del dragón con audiodescripción en inglés y luego en español.
El texto de cada descripción va también escrito en pantalla (para quien no oye). Sale de salida/ (ya aprobado).
Uso: python scripts/video_demo.py [--salida salida]  →  site/media/demo.mp4"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from audiodesc import render as Rn  # noqa: E402

A, B = 176.0, 206.0          # Sintel encuentra al dragón: 30 s sin diálogo, 7 descripciones
FONT = "C\\:/Windows/Fonts/segoeui.ttf"
FONT_B = "C\\:/Windows/Fonts/segoeuib.ttf"
CARDS = [("Audio description · Audiodescripción", "English, then Spanish · Inglés y luego español", 3.5),
         ("Same scene, in Spanish", "La misma escena, en español", 2.5),
         ("pp06-audiodescripcion-ia.vercel.app", "Sintel © Blender Foundation · durian.blender.org · CC BY 3.0", 4.0)]


def card(tmp: Path, n: int, t1: str, t2: str, dur: float) -> Path:
    (tmp / f"c{n}a.txt").write_text(t1, encoding="utf-8")
    (tmp / f"c{n}b.txt").write_text(t2, encoding="utf-8")
    out = tmp / f"card{n}.mp4"
    vf = (f"drawtext=fontfile='{FONT_B}':textfile=c{n}a.txt:fontcolor=0xffc86b:fontsize=54:x=(w-tw)/2:y=h/2-70,"
          f"drawtext=fontfile='{FONT}':textfile=c{n}b.txt:fontcolor=0xf1eef7:fontsize=34:x=(w-tw)/2:y=h/2+10,fade=in:0:12,fade=out:st={dur - 0.5}:d=0.5")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=0x0e0d12:s=1280x720:r=24:d={dur}",
                    "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo", "-t", f"{dur}", "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "160k", out.name], cwd=tmp, check=True)
    return out


def tramo(tmp: Path, lang: str, video: Path, cues: list, etiqueta: str) -> Path:
    filtros = ["scale=1280:-2,pad=1280:720:0:(oh-ih)/2-60:color=0x0e0d12"]
    (tmp / f"et_{lang}.txt").write_text(etiqueta, encoding="utf-8")
    filtros.append(f"drawtext=fontfile='{FONT_B}':textfile=et_{lang}.txt:fontcolor=0xffc86b:fontsize=26:x=40:y=30")
    for k, (a, b, texto) in enumerate(c for c in cues if A <= c[0] < B):
        f = f"cue_{lang}_{k}.txt"
        (tmp / f).write_text(texto, encoding="utf-8")
        filtros.append(f"drawtext=fontfile='{FONT}':textfile={f}:fontcolor=0xf1eef7:fontsize=34:x=(w-tw)/2:y=h-110:"
                       f"enable='between(t,{a - A:.2f},{b - A + 0.4:.2f})'")
    out = tmp / f"tramo_{lang}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{A}", "-t", f"{B - A}", "-i", str(video), "-vf", ",".join(filtros),
                    "-r", "24", "-c:v", "libx264", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
                    out.name], cwd=tmp, check=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(ROOT / "salida"))
    a = ap.parse_args()
    sal = Path(a.salida)
    res = json.loads((sal / "resultado.json").read_text(encoding="utf-8"))
    tmp = sal / "tmp_demo"
    tmp.mkdir(parents=True, exist_ok=True)
    partes = [card(tmp, 0, *CARDS[0]),
              tramo(tmp, "en", sal / "en" / "video_ad.mp4", res["en_estandar"]["cues"], "English audio description"),
              card(tmp, 1, *CARDS[1]),
              tramo(tmp, "es", sal / "es" / "video_ad.mp4", res["es_estandar"]["cues"], "Audiodescripción en español"),
              card(tmp, 2, *CARDS[2])]
    (tmp / "lista.txt").write_text("".join(f"file '{p.name}'\n" for p in partes), encoding="utf-8")
    dest = ROOT / "site" / "media" / "demo.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "lista.txt", "-c:v", "libx264", "-crf", "24",
                    "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(dest)], cwd=tmp, check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(dest)],
                               capture_output=True, text=True).stdout)
    print(f"{dest} · {dur:.1f} s · {dest.stat().st_size / 1e6:.1f} MB · LUFS {Rn.lufs(dest)}")


if __name__ == "__main__":
    main()
