"""Crear, leer, guardar el expediente y medir las voces que falten."""
from __future__ import annotations

import json
from pathlib import Path

from . import revision as R
from . import voz
from .huecos import leer_srt

ROOT = Path(__file__).resolve().parent.parent
REV = ROOT / "revision"
VOCES = REV / "voces"   # revision/voces/<lang>/<i>.wav (para escuchar en el editor y para la mezcla)


def cargar(path: Path = REV / "review.json") -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def guardar(review: dict, path: Path = REV / "review.json"):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(review, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def wav(lang: str, i: int) -> Path:
    return VOCES / lang / f"{i:03d}.wav"


def medir_pendientes(review: dict) -> int:
    """Sintetiza y mide las descripciones sin duración (nuevas o editadas). Devuelve cuántas midió."""
    n = 0
    for lang in R.LANGS:
        trabajos = [(it, wav(lang, it["i"])) for it in R.descripciones(review) if (it.get("dur") or {}).get(lang) is None]
        if not trabajos:
            continue
        (VOCES / lang).mkdir(parents=True, exist_ok=True)
        voz.sintetizar(lang, [(it[lang], p) for it, p in trabajos])
        for it, p in trabajos:
            it.setdefault("dur", {})[lang] = round(voz.segundos(p), 3)
            n += 1
    return n


def crear(huecos: dict, borradores: dict, subs_en: Path, subs_es: Path) -> dict:
    items = []
    for d in sorted(borradores["descripciones"], key=lambda x: x["t"]):
        if R.hueco_de(d["t"], huecos["huecos"]) is None:
            raise ValueError(f"el borrador de {d['t']} s no cae en un hueco")
        items.append({"i": len(items), "kind": "desc", "t": d["t"], "en": d["en"], "es": d["es"],
                      "proposed": {"en": d["en"], "es": d["es"]}, "fuente": borradores["autor"],
                      "dur": {}, "approved": False, "solo_extendida": False, "log": []})
    dur = huecos["duracion"]
    en = [s for s in leer_srt(subs_en) if s["start"] < dur]
    es = [s for s in leer_srt(subs_es) if s["start"] < dur]
    for a, b in zip(en, es):
        prop = R.signos_es(b["text"]).replace("Hey,", "Oye,").replace("¡Si!", "¡Sí!")
        items.append({"i": len(items), "kind": "sub", "start": b["start"], "end": b["end"], "en": a["text"],
                      "es_oficial": b["text"], "es": prop, "proposed": {"es": prop},
                      "fuente": "subtítulo oficial de Blender; signos ¿ ¡ añadidos por la máquina", "approved": False, "log": []})
    return {"proyecto": "Sintel (Blender Foundation, CC-BY 3.0) · fragmento 0:00–4:31", "duracion": dur,
            "dialogo": huecos["dialogo"], "huecos": huecos["huecos"], "items": items, "tiempo_revision": {}}
