"""Recorta el fragmento de la demo desde el original de Blender y extrae los subtítulos oficiales.
Entrada: descarga/ext/Sintel.2010.720p.mkv (md5 1f5de6a3822dc9ba4f1e273df9d23c2d, download.blender.org/durian/movies/)
Salida (fuera de git salvo los .srt): fuente/clip.mp4 (720p, estéreo), fuente/subs_en.srt, fuente/subs_es_oficial.srt
Sintel © Blender Foundation | durian.blender.org · CC-BY 3.0"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "descarga" / "ext" / "Sintel.2010.720p.mkv"
MD5 = "1f5de6a3822dc9ba4f1e273df9d23c2d"
END = 271.625  # corte de escena justo después de "Scales?" (4:31,6)


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    if md5(SRC) != MD5:
        sys.exit("el archivo no coincide con el md5 oficial de Blender")
    out = ROOT / "fuente"
    out.mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(SRC), "-t", f"{END}", "-map", "0:v:0", "-map", "0:a:0",
                    "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                    "-ac", "2",
                    "-c:a", "pcm_s16le", "-ar", "48000", str(out / "clip.mov")], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(SRC), "-map", "0:s:1", str(out / "subs_en.srt")], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(SRC), "-map", "0:s:2", str(out / "subs_es_oficial.srt")], check=True)
    print("ok", out / "clip.mov")


if __name__ == "__main__":
    main()
