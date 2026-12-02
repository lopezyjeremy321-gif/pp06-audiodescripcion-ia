"""Paso 4: voz, mezcla y exportación. NADA se genera si falta una aprobación humana.
Por idioma (en, es):
- pista_ad.wav: solo las descripciones, en su momento (para reproductores con pista de audiodescripción aparte).
- mezcla.wav: el audio original atenuado (-12 dB) mientras habla la descripción, más la voz; mismo volumen que el original.
- Modo estándar: las descripciones marcadas «solo extendida» no entran; las demás caben (acelerada como mucho ×1,15).
- Modo extendido: la voz va siempre a velocidad normal; el video se congela al final del hueco lo que le falte, y sigue.
- descripciones.vtt (kind="descriptions"), subtitulos.vtt, y las mismas para la versión extendida."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from . import expediente as E
from . import revision as R

ATENUACION_DB = -12.0
RAMPA = 0.25       # s de rampa de la atenuación
MARGEN_DUCK = 0.15
VOZ_SOBRE_DIALOGO_DB = 3.0   # la descripción suena un poco por encima del diálogo para entenderse sobre la música
OBJETIVO_LUFS = -20.0   # el original de Sintel está a unos -28 LUFS; original y versiones suben lo mismo


class NoAprobado(RuntimeError):
    pass


def exigir_aprobacion(review: dict):
    faltan = [it["i"] for it in review["items"] if not it.get("approved")]
    if faltan:
        raise NoAprobado(f"faltan {len(faltan)} aprobaciones humanas: {faltan[:12]}{'…' if len(faltan) > 12 else ''}")


def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, args)], check=True)


def ts(t: float) -> str:
    h, rem = divmod(max(0.0, t), 3600)
    m, s = divmod(rem, 60)
    ms = int(round((s - int(s)) * 1000))
    if ms == 1000:
        s, ms = int(s) + 1, 0
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d}.{ms:03d}"


def vtt(cues: list[tuple[float, float, str]]) -> str:
    return "WEBVTT\n\n" + "".join(f"{n + 1}\n{ts(a)} --> {ts(b)}\n{t}\n\n" for n, (a, b, t) in enumerate(cues))


def lufs(path: Path) -> float:
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    vals = [float(l.split("I:")[1].split("LUFS")[0]) for l in err.splitlines() if "I:" in l and "LUFS" in l]
    return vals[-1]


def lufs_tramos(video: Path, tramos: list[tuple[float, float]], tmp: Path) -> float:
    """Sonoridad del audio original solo durante el diálogo."""
    sel = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in tramos)
    ff("-i", video, "-vn", "-af", f"aselect='{sel}',asetpts=N/SR/TB", "-ac", "2", "-ar", "48000", tmp)
    return lufs(tmp)


def plan(review: dict, lang: str, modo: str) -> dict:
    """Dónde suena cada descripción y dónde se pausa el video (solo extendida). Lógica pura (probada)."""
    colocadas, pausas, fuera = [], [], []
    for it in R.descripciones(review):
        enc = R.encaje(review, it)
        d = it["dur"][lang]
        disp = enc["disponible"]
        if modo == "estandar":
            if it.get("solo_extendida"):
                fuera.append(it["i"])
                continue
            tempo = max(1.0, d / disp) if disp > 0 else 1.0
            if tempo > R.MAX_TEMPO + 1e-9:
                raise ValueError(f"la descripción {it['i']} no cabe y no está marcada como solo extendida")
            colocadas.append({"i": it["i"], "t": it["t"], "tempo": round(tempo, 4), "dur": round(d / tempo, 3), "texto": it[lang]})
        else:
            # extendida: la voz nunca se acelera; la imagen se congela lo que falte
            extra = max(0.0, d - disp)
            tempo = 1.0
            colocadas.append({"i": it["i"], "t": it["t"], "tempo": round(tempo, 4), "dur": round(d / tempo, 3), "texto": it[lang]})
            if extra > 0:
                pausas.append({"en": round(it["t"] + disp, 3), "dur": round(extra + 0.2, 3), "i": it["i"]})
    return {"colocadas": colocadas, "pausas": pausas, "omitidas": fuera}


def mapear(t: float, pausas: list[dict]) -> float:
    """Tiempo original → tiempo en la versión extendida."""
    return round(t + sum(p["dur"] for p in pausas if p["en"] <= t + 1e-9), 3)


def mapear_desc(c: dict, pausas: list[dict]) -> float:
    """Inicio de una descripción en la versión extendida (las pausas que caen dentro de ella no la mueven)."""
    return round(c["t"] + sum(p["dur"] for p in pausas if p["en"] <= c["t"] + 1e-9), 3)


def _envolvente(intervalos: list[tuple[float, float]]) -> str:
    """Expresión de volumen para FFmpeg: 1 fuera de las descripciones, ATENUACION dentro, con rampas."""
    g = 10 ** (ATENUACION_DB / 20)
    partes = []
    for a, b in intervalos:
        a0, b1 = a - MARGEN_DUCK, b + MARGEN_DUCK
        # forma trapezoidal: baja en [a0-RAMPA, a0], plana hasta b1, sube en [b1, b1+RAMPA]
        partes.append(f"if(between(t,{a0 - RAMPA:.3f},{b1 + RAMPA:.3f}),"
                      f"min(1,max(0,min((t-{a0 - RAMPA:.3f})/{RAMPA},({b1 + RAMPA:.3f}-t)/{RAMPA}))),0)")
    if not partes:
        return "1"
    k = "max(" * (len(partes) - 1) + partes[0] + "".join(f",{p})" for p in partes[1:])
    return f"1-({1 - g:.4f})*({k})"


def render(review: dict, video: Path, salida: Path, lang: str, modo: str, tmp: Path) -> dict:
    exigir_aprobacion(review)
    p = plan(review, lang, modo)
    pausas = p["pausas"]
    dur_total = review["duracion"] + sum(x["dur"] for x in pausas)
    tmp.mkdir(parents=True, exist_ok=True)
    salida.mkdir(parents=True, exist_ok=True)
    base_audio = tmp / f"orig_{modo}.wav"
    base_video = None
    if pausas:   # cortar y congelar
        puntos = [0.0] + [x["en"] for x in pausas] + [review["duracion"]]
        vparts, aparts, filt = [], [], []
        for k in range(len(puntos) - 1):
            a, b = puntos[k], puntos[k + 1]
            congelar = pausas[k]["dur"] if k < len(pausas) else 0
            filt.append(f"[0:v]trim={a}:{b},setpts=PTS-STARTPTS" + (f",tpad=stop_mode=clone:stop_duration={congelar}" if congelar else "") + f"[v{k}]")
            filt.append(f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS" + (f",apad=pad_dur={congelar}" if congelar else "") + f"[a{k}]")
            vparts.append(f"[v{k}]")
            aparts.append(f"[a{k}]")
        n = len(vparts)
        filt.append("".join(v + a for v, a in zip(vparts, aparts)) + f"concat=n={n}:v=1:a=1[v][a]")
        base_video = tmp / "video_extendido.mp4"
        ff("-i", video, "-filter_complex", ";".join(filt), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "20",
           "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", tmp / "video_extendido.mkv")
        ff("-i", tmp / "video_extendido.mkv", "-vn", "-ac", "2", "-ar", "48000", base_audio)
        base_video = tmp / "video_extendido.mkv"
    else:
        ff("-i", video, "-vn", "-ac", "2", "-ar", "48000", base_audio)
    # voces en su lugar
    voces, cues = [], []
    for c in p["colocadas"]:
        src = E.wav(lang, c["i"])
        fit = tmp / f"{lang}_{c['i']:03d}.wav"
        ff("-i", src, "-af", f"atempo={c['tempo']:.4f},aresample=48000", "-ac", "1", fit)
        t0 = mapear_desc(c, pausas) if modo == "extendida" else c["t"]
        voces.append((fit, t0))
        cues.append((t0, t0 + c["dur"], c["texto"]))
    ins = sum([["-i", str(f)] for f, _ in voces], [])
    delays = "".join(f"[{k}:a]adelay={int(t * 1000)}|{int(t * 1000)}[d{k}];" for k, (_, t) in enumerate(voces))
    mixv = "".join(f"[d{k}]" for k in range(len(voces))) + f"amix=inputs={len(voces)}:normalize=0,apad=whole_dur={dur_total:.3f},atrim=0:{dur_total:.3f}[voz]"
    pista = tmp / f"pista_ad_{lang}_{modo}.wav"
    ff(*ins, "-filter_complex", delays + mixv, "-map", "[voz]", "-ac", "1", "-ar", "48000", pista)
    # nivel: la voz suena como el diálogo del original; después todo sube junto a OBJETIVO_LUFS
    dialogo = [(it["start"], it["end"]) for it in review["items"] if it["kind"] == "sub"]
    nivel_dialogo = lufs_tramos(video, dialogo, tmp / "dialogo.wav")
    nivel_voz = lufs(pista)
    ajuste_voz = nivel_dialogo + VOZ_SOBRE_DIALOGO_DB - nivel_voz
    nivel_original = lufs(base_audio)
    ganancia = OBJETIVO_LUFS - nivel_original
    env = _envolvente([(a, b) for a, b, _ in cues])
    mezcla = salida / f"mezcla_{modo}.wav"
    ff("-i", base_audio, "-i", pista, "-filter_complex",
       f"[0:a]volume='{env}':eval=frame[o];[1:a]aformat=channel_layouts=stereo,volume={ajuste_voz:.2f}dB[v];"
       f"[o][v]amix=inputs=2:duration=first:normalize=0,volume={ganancia:.2f}dB,alimiter=limit=0.89:level=disabled[m]",
       "-map", "[m]", "-ar", "48000", mezcla)
    pista_norm = tmp / f"pista_norm_{lang}_{modo}.wav"
    ff("-i", pista, "-af", f"volume={ajuste_voz + ganancia:.2f}dB", pista_norm)
    pista = pista_norm
    (salida / f"pista_ad_{modo}.wav").write_bytes(pista.read_bytes())
    (salida / f"descripciones_{modo}.vtt").write_text(vtt(cues), encoding="utf-8")
    # subtítulos (en la versión extendida se desplazan con las pausas)
    for sub_lang in ("en", "es"):
        subs = [(mapear(it["start"], pausas), mapear(it["end"], pausas) if modo == "extendida" else it["end"], it[sub_lang])
                for it in review["items"] if it["kind"] == "sub"]
        (salida / f"subtitulos_{sub_lang}_{modo}.vtt").write_text(vtt(subs), encoding="utf-8")
    return {"lang": lang, "modo": modo, "descripciones": len(p["colocadas"]), "omitidas": p["omitidas"], "pausas": pausas,
            "segundos_extra": round(sum(x["dur"] for x in pausas), 2), "duracion": round(dur_total, 3),
            "lufs_original": nivel_original, "lufs_dialogo": nivel_dialogo, "voz_vs_dialogo_db": round(lufs(pista) - ganancia - nivel_dialogo, 2),
            "ganancia_web_db": round(ganancia, 2), "lufs_mezcla": round(lufs(mezcla), 2), "cues": cues,
            "video_base": str(base_video) if base_video else None}
