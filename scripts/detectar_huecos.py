"""Paso 1: huecos sin diálogo y fotogramas clave de cada hueco.
Salida: revision/huecos.json y revision/fotogramas/*.jpg (+ hojas de contacto para quien redacta los borradores)."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from audiodesc import huecos as H  # noqa: E402

VIDEO = ROOT / "fuente" / "clip.mov"


def duracion(path: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                                capture_output=True, text=True, check=True).stdout)


def hojas(imgs: list[Path], dest: Path, por_hoja: int = 6):
    """Hojas de contacto 2×3 para revisar los fotogramas de un vistazo."""
    from PIL import Image
    dest.mkdir(exist_ok=True)
    for old in dest.glob("*.jpg"):
        old.unlink()
    for k in range(0, len(imgs), por_hoja):
        grupo = [Image.open(p) for p in imgs[k:k + por_hoja]]
        w, h = grupo[0].size
        hoja = Image.new("RGB", (w * 2, h * 3), "black")
        for j, im in enumerate(grupo):
            hoja.paste(im, ((j % 2) * w, (j // 2) * h))
        hoja.save(dest / f"hoja{k // por_hoja:02d}.jpg", quality=85)


def main():
    t0 = time.time()
    dur = duracion(VIDEO)
    res = H.detectar(VIDEO, VIDEO, ROOT / "fuente" / "subs_en.srt", dur)
    res["segundos_de_maquina"] = round(time.time() - t0, 1)
    out = ROOT / "revision"
    fotos = out / "fotogramas"
    fotos.mkdir(parents=True, exist_ok=True)
    for h in res["huecos"]:
        for t in h["fotogramas"]:
            f = fotos / f"h{h['n']:02d}_{t:07.2f}.jpg"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t}", "-i", str(VIDEO), "-frames:v", "1",
                            "-vf", f"scale=640:-2,drawtext=fontfile='C\:/Windows/Fonts/arial.ttf':text='h{h['n']} {t:.1f}s':x=8:y=8:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6",
                            "-q:v", "4", str(f)], check=True)
    hojas(sorted(fotos.glob("h*.jpg")), out / "hojas")
    (out / "huecos.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(res['huecos'])} huecos, {len(res['escenas'])} cortes, acuerdo {res['acuerdo']}, {res['segundos_de_maquina']} s")
    for h in res["huecos"]:
        print(f"  h{h['n']:02d} {h['start']:7.2f}–{h['end']:7.2f} ({h['dur']:.1f} s) fotos {len(h['fotogramas'])}")


if __name__ == "__main__":
    main()
