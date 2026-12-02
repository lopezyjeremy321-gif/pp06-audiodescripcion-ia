"""Paso 4: genera las versiones con audiodescripción (se niega si falta una aprobación) y las copias para la web.
Uso: python scripts/finalizar.py [--expediente revision/review.json] [--salida salida] [--sin-web]
Salida (fuera de git): salida/<lang>/ video_ad.mp4, video_extendida.mp4, pista_ad.m4a, *.vtt, resultado.json
Web (en git): site/media/ versiones a 640 px, pistas WebVTT y póster."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from audiodesc import expediente as E  # noqa: E402
from audiodesc import render as Rn  # noqa: E402

VIDEO = ROOT / "fuente" / "clip.mov"
WEB_V = ["-vf", "scale=640:-2", "-c:v", "libx264", "-crf", "27", "-preset", "slow", "-profile:v", "high", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart"]
WEB_A = ["-c:a", "aac", "-b:a", "96k", "-ac", "2"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--expediente", default=str(E.REV / "review.json"))
    ap.add_argument("--salida", default=str(ROOT / "salida"))
    ap.add_argument("--sin-web", action="store_true")
    a = ap.parse_args()
    review = E.cargar(Path(a.expediente))
    Rn.exigir_aprobacion(review)
    out = Path(a.salida)
    web = ROOT / "site" / "media"
    t0 = time.time()
    resultado = {}
    for lang in ("en", "es"):
        d = out / lang
        for modo in ("estandar", "extendida"):
            r = Rn.render(review, VIDEO, d, lang, modo, out / "tmp" / lang / modo)
            vbase = Path(r.pop("video_base")) if r.get("video_base") else VIDEO
            nombre = "video_ad" if modo == "estandar" else "video_extendida"
            Rn.ff("-i", vbase, "-i", d / f"mezcla_{modo}.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy" if vbase.suffix == ".mkv" else "libx264",
                  *(["-crf", "18"] if vbase.suffix != ".mkv" else []), "-c:a", "aac", "-b:a", "192k",
                  "-metadata:s:a:0", f"language={'eng' if lang == 'en' else 'spa'}", "-metadata:s:a:0", "title=Audiodescripción",
                  "-movflags", "+faststart", d / f"{nombre}.mp4")
            Rn.ff("-i", d / f"pista_ad_{modo}.wav", "-c:a", "aac", "-b:a", "96k", d / f"pista_ad_{modo}.m4a")
            if not a.sin_web:
                web.mkdir(parents=True, exist_ok=True)
                Rn.ff("-i", d / f"{nombre}.mp4", *WEB_V, *WEB_A, web / f"{'ad' if modo == 'estandar' else 'ext'}_{lang}.mp4")
                shutil.copy(d / f"descripciones_{modo}.vtt", web / f"descripciones_{lang}_{modo}.vtt")
                for sl in ("en", "es"):
                    shutil.copy(d / f"subtitulos_{sl}_{modo}.vtt", web / f"subtitulos_{sl}_{'ext_' + lang if modo == 'extendida' else 'estandar'}.vtt")
            resultado[f"{lang}_{modo}"] = r
    if not a.sin_web:
        g = resultado["en_estandar"]["ganancia_web_db"]   # el original sube lo mismo que las versiones con descripción
        Rn.ff("-i", VIDEO, *WEB_V, "-af", f"volume={g:.2f}dB,alimiter=limit=0.89:level=disabled", *WEB_A, web / "original.mp4")
        Rn.ff("-ss", "187.1", "-i", VIDEO, "-frames:v", "1", "-vf", "scale=1280:-2", "-q:v", "3", web / "poster.jpg")
    resultado["segundos_de_maquina_render"] = round(time.time() - t0, 1)
    (out / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.rmtree(out / "tmp", ignore_errors=True)
    print(json.dumps({k: {x: v[x] for x in ("descripciones", "omitidas", "segundos_extra", "lufs_original", "lufs_dialogo", "voz_vs_dialogo_db", "lufs_mezcla")} if isinstance(v, dict) else v
                      for k, v in resultado.items()}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
