"""Paso 1: dónde se puede hablar sin pisar el diálogo.
- Diálogo = unión de (a) palabras que detecta Whisper con VAD y (b) los subtítulos del cliente, si los hay.
  Con las dos fuentes, un error de una no deja una descripción encima de una frase.
- Escenas = cortes de plano de FFmpeg (filtro scene). Cada hueco recibe fotogramas en sus cortes y en su centro.
- Hueco = tramo sin diálogo de al menos MIN_HUECO segundos, con un margen de MARGEN antes y después de cada frase."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

MARGEN = 0.30     # s de respeto antes y después de cada frase
MIN_HUECO = 1.5   # s; menos no alcanza ni para "Ella sonríe."
UMBRAL_ESCENA = 0.30


def leer_srt(path: Path) -> list[dict]:
    txt = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    out = []
    for bloque in re.split(r"\n\s*\n", txt.strip()):
        lineas = bloque.strip().split("\n")
        m = next((re.match(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", l) for l in lineas if "-->" in l), None)
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        a = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        b = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        texto = "\n".join(l for l in lineas[lineas.index(next(l for l in lineas if "-->" in l)) + 1:]).strip()
        out.append({"start": round(a, 3), "end": round(b, 3), "text": texto})
    return out


def unir(intervalos: list[tuple[float, float]], tolerancia: float = 0.0) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for a, b in sorted(intervalos):
        if out and a <= out[-1][1] + tolerancia:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(round(a, 3), round(b, 3)) for a, b in out]


def complemento(dialogo: list[tuple[float, float]], duracion: float, margen: float = MARGEN, minimo: float = MIN_HUECO):
    """Huecos libres entre frases (con margen) de al menos `minimo` segundos."""
    huecos, t = [], 0.0
    for a, b in unir([(a, min(b, duracion)) for a, b in dialogo if a < duracion]):
        ini, fin = t, max(0.0, a - margen)
        if fin - ini >= minimo:
            huecos.append((round(ini, 3), round(fin, 3)))
        t = min(duracion, b + margen)
    if duracion - t >= minimo:
        huecos.append((round(t, 3), round(duracion, 3)))
    return huecos


def solapa(a: tuple[float, float], intervalos: list[tuple[float, float]]) -> float:
    """Segundos de `a` que caen dentro de `intervalos`."""
    return round(sum(max(0.0, min(a[1], b) - max(a[0], x)) for x, b in intervalos), 3)


def palabras_asr(audio: Path) -> list[dict]:
    from .asr import transcribir
    return [w for s in transcribir(audio, "en") for w in s["words"]]


def voz_asr(palabras: list[dict]) -> list[tuple[float, float]]:
    return unir([(w["start"], w["end"]) for w in palabras], tolerancia=0.4)


def escenas(video: Path, umbral: float = UMBRAL_ESCENA) -> list[float]:
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-an", "-vf", f"scale=320:-2,select='gt(scene,{umbral})',showinfo",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    return [round(float(x), 3) for x in re.findall(r"pts_time:([0-9.]+)", err)]


def detectar(video: Path, audio: Path, subs: Path | None, duracion: float) -> dict:
    palabras = palabras_asr(audio)
    asr = voz_asr(palabras)
    sub = [(s["start"], s["end"]) for s in leer_srt(subs)] if subs else []
    dialogo = unir(asr + sub)
    cortes = escenas(video)
    huecos = []
    for n, (a, b) in enumerate(complemento(dialogo, duracion)):
        dentro = [c for c in cortes if a < c < b]
        fotos = sorted({round(a + 0.4, 2), round((a + b) / 2, 2)} | {round(c + 0.4, 2) for c in dentro if c + 0.4 < b})
        huecos.append({"n": n, "start": a, "end": b, "dur": round(b - a, 3), "cortes": dentro, "fotogramas": fotos})
    return {
        "duracion": duracion,
        "palabras_asr": palabras,
        "dialogo_asr": asr,
        "dialogo_subtitulos": sub,
        "dialogo": dialogo,
        "escenas": cortes,
        "huecos": huecos,
        "acuerdo": acuerdo(asr, sub, duracion) if sub else None,
    }


def acuerdo(asr: list[tuple[float, float]], sub: list[tuple[float, float]], duracion: float) -> dict:
    """¿Bastaría el reconocimiento de voz solo? Cuenta las frases subtituladas que Whisper no oyó
    y los huecos calculados solo con Whisper que caerían encima de una frase."""
    dentro = [s for s in sub if s[0] < duracion]
    oidas = sum(1 for s in dentro if solapa(s, asr) > 0)
    huecos_asr = complemento(asr, duracion)
    pisan = [h for h in huecos_asr if solapa(h, dentro) > 0]
    return {"frases_subtituladas": len(dentro), "frases_oidas_por_asr": oidas,
            "huecos_solo_asr": len(huecos_asr), "huecos_solo_asr_que_pisan_dialogo": len(pisan),
            "segundos_de_dialogo_dentro_de_esos_huecos": round(sum(solapa(h, dentro) for h in pisan), 2)}
