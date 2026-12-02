"""Paso 3: el expediente de revisión (revision/review.json) y sus reglas. Lógica pura, probada en tests/.
Reglas:
- Cada descripción tiene texto en inglés y en español, un momento de inicio dentro de un hueco y la duración real de su voz.
- "Cabe" = su voz, acelerada como mucho a MAX_TEMPO, termina antes del fin del hueco y antes de la siguiente descripción.
- Una descripción que no cabe solo puede aprobarse marcada como "solo extendida" (el video se pausa para ella).
- Editar texto, momento o modo de una descripción aprobada anula la aprobación. Todo queda en la bitácora.
- Los subtítulos en español también se revisan (los oficiales no traen ¿ ni ¡)."""
from __future__ import annotations

import re
import time

MAX_TEMPO = 1.15     # aceleración máxima aceptable de la voz en modo estándar
SEPARACION = 0.25    # s mínimos entre dos descripciones seguidas
LANGS = ("en", "es")


def ahora() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def hueco_de(t: float, huecos: list[dict]) -> dict | None:
    return next((h for h in huecos if h["start"] - 1e-6 <= t < h["end"]), None)


def descripciones(review: dict) -> list[dict]:
    return sorted((x for x in review["items"] if x["kind"] == "desc"), key=lambda x: x["t"])


def disponible(review: dict, it: dict) -> float:
    """Segundos libres desde el inicio de la descripción hasta el fin de su hueco o la siguiente descripción."""
    h = hueco_de(it["t"], review["huecos"])
    if h is None:
        return 0.0
    fin = h["end"]
    for d in descripciones(review):
        if d["t"] > it["t"] + 1e-6:
            fin = min(fin, d["t"] - SEPARACION)
            break
    return round(max(0.0, fin - it["t"]), 3)


def encaje(review: dict, it: dict) -> dict:
    disp = disponible(review, it)
    out = {"disponible": disp}
    for lang in LANGS:
        d = (it.get("dur") or {}).get(lang)
        if d is None:
            out[lang] = {"dur": None, "cabe": False, "tempo": None}
            continue
        tempo = max(1.0, d / disp) if disp > 0 else float("inf")
        out[lang] = {"dur": d, "cabe": tempo <= MAX_TEMPO, "tempo": round(tempo, 3) if disp > 0 else None,
                     "extra_extendida": round(max(0.0, d - disp), 3)}
    out["cabe"] = all(out[l]["cabe"] for l in LANGS)
    return out


def signos_es(texto: str) -> str:
    """Añade ¿ y ¡ de apertura a las oraciones que solo los cierran (los subtítulos oficiales no los traen)."""
    partes = re.split(r"((?<=[.?!…])\s+)", texto)   # conserva los separadores (espacios y saltos de línea)
    oraciones = partes[0::2]
    for k, o in enumerate(oraciones):
        if o.endswith("?") and "¿" not in o:
            oraciones[k] = "¿" + o
        elif o.endswith("!") and "¡" not in o:
            oraciones[k] = "¡" + o
    partes[0::2] = oraciones
    return "".join(partes)


def apply_change(review: dict, i: int, change: dict, reviewer: str) -> dict:
    it = next((x for x in review["items"] if x["i"] == i), None)
    if it is None:
        raise KeyError(i)
    entry = {"at": ahora(), "by": reviewer}
    invalida = False
    for lang in LANGS:
        if lang in change and (it["kind"] == "desc" or lang == "es"):
            new = re.sub(r"\s+\n", "\n", str(change[lang])).strip()
            if not new:
                raise ValueError("el texto no puede quedar vacío")
            if len(new) > 400:
                raise ValueError("texto demasiado largo")
            if new != it[lang]:
                entry[lang] = {"from": it[lang], "to": new}
                it[lang] = new
                invalida = True
                if it["kind"] == "desc":
                    it.setdefault("dur", {})[lang] = None   # hay que volver a medir la voz
    if it["kind"] == "desc" and "t" in change:
        t = round(float(change["t"]), 2)
        if hueco_de(t, review["huecos"]) is None:
            raise ValueError("ese momento no está dentro de un hueco sin diálogo")
        if abs(t - it["t"]) > 1e-6:
            entry["t"] = {"from": it["t"], "to": t}
            it["t"] = t
            invalida = True
    if it["kind"] == "desc" and "solo_extendida" in change:
        v = bool(change["solo_extendida"])
        if v != it.get("solo_extendida", False):
            entry["solo_extendida"] = v
            it["solo_extendida"] = v
            invalida = True
    if "comment" in change:
        c = str(change["comment"]).strip()[:500]
        if c != it.get("comment", ""):
            entry["comment"] = c
            it["comment"] = c
    if invalida and it.get("approved"):
        it["approved"] = False
        entry["approval_reset"] = True
    if "approved" in change:
        val = bool(change["approved"])
        if val and it["kind"] == "desc":
            if any((it.get("dur") or {}).get(l) is None for l in LANGS):
                raise ValueError("falta medir la voz de esta descripción; guarda y espera la medición")
            if not encaje(review, it)["cabe"] and not it.get("solo_extendida"):
                raise ValueError("no cabe en el hueco: acórtala, muévela o márcala como «solo extendida»")
        if val != bool(it.get("approved")):
            entry["approved"] = val
            it["approved"] = val
    if len(entry) > 2:
        it.setdefault("log", []).append(entry)
    return it


def sumar_tiempo(review: dict, reviewer: str, segundos: float):
    """Tiempo activo de revisión (el editor lo envía; pausas largas no cuentan). Sirve para fijar el precio por minuto."""
    s = max(0.0, min(float(segundos), 120.0))
    t = review.setdefault("tiempo_revision", {})
    t[reviewer] = round(t.get(reviewer, 0.0) + s, 1)


def resumen(review: dict) -> dict:
    items = review["items"]
    ds = [x for x in items if x["kind"] == "desc"]
    return {"total": len(items), "aprobadas": sum(1 for x in items if x.get("approved")),
            "descripciones": len(ds), "no_caben": sum(1 for x in ds if not encaje(review, x)["cabe"]),
            "solo_extendida": sum(1 for x in ds if x.get("solo_extendida")),
            "editadas": sum(1 for x in items if any(x.get(l) != (x.get("proposed") or {}).get(l) for l in (x.get("proposed") or {}))),
            "tiempo_revision": review.get("tiempo_revision", {})}
