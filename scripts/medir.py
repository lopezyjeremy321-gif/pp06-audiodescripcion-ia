"""Mide el resultado y guarda verificacion/resultados.json (las cifras del README salen solo de aquí).
Uso: python scripts/medir.py [--expediente ...] [--salida ...]"""
from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from audiodesc import expediente as E  # noqa: E402
from audiodesc import huecos as H  # noqa: E402
from audiodesc import revision as R  # noqa: E402
from audiodesc import render as Rn  # noqa: E402

TARIFA_SUPUESTA = 35.0  # US$/h, solo para traducir minutos a costo; la tarifa real la fija Jeremy


def separacion(c: tuple[float, float], dl: list[tuple[float, float]]) -> float:
    """Segundos entre una descripción y la frase más cercana (0 si se tocan)."""
    return min(max(0.0, x - c[1], c[0] - y) for x, y in dl)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--expediente", default=str(E.REV / "review.json"))
    ap.add_argument("--salida", default=str(ROOT / "salida"))
    a = ap.parse_args()
    rev = E.cargar(Path(a.expediente))
    ini = E.cargar(E.REV / "review.inicial.json")
    hu = json.loads((E.REV / "huecos.json").read_text(encoding="utf-8"))
    res = json.loads((Path(a.salida) / "resultado.json").read_text(encoding="utf-8"))
    dur_min = rev["duracion"] / 60
    # diálogo "real" para la prueba de solapamiento: subtítulos ∪ voz detectada, sin margen
    dialogo = H.unir([tuple(x) for x in hu["dialogo_subtitulos"]] + [tuple(x) for x in hu["dialogo_asr"]])
    dialogo = [(x, min(y, rev["duracion"])) for x, y in dialogo if x < rev["duracion"]]
    solapes = {}
    for lang in ("en", "es"):
        for modo in ("estandar", "extendida"):
            r = res[f"{lang}_{modo}"]
            dl = dialogo if modo == "estandar" else [(Rn.mapear(x, r["pausas"]), Rn.mapear(y, r["pausas"])) for x, y in dialogo]
            cues = [(c[0], c[1]) for c in r["cues"]]
            total = round(sum(H.solapa(c, dl) for c in cues), 3)
            distancia = round(min(separacion(c, dl) for c in cues), 3)
            solapes[f"{lang}_{modo}"] = {"segundos_encima_del_dialogo": total, "descripciones": len(cues),
                                         "separacion_minima_s": distancia,
                                         "pausas": len(r["pausas"]), "segundos_extra": r["segundos_extra"]}
    ds, ds0 = R.descripciones(rev), {x["i"]: x for x in R.descripciones(ini)}
    editadas = {l: sum(1 for d in ds if d[l] != d["proposed"][l]) for l in ("en", "es")}
    parecido = {l: round(sum(difflib.SequenceMatcher(None, d["proposed"][l], d[l]).ratio() for d in ds) / len(ds), 3) for l in ("en", "es")}
    subs = [x for x in rev["items"] if x["kind"] == "sub"]
    revisores = sorted({e["by"] for it in rev["items"] for e in it.get("log", []) if e.get("approved")})
    seg_rev = sum(rev.get("tiempo_revision", {}).values())
    maquina = hu["segundos_de_maquina"] + ini.get("segundos_voz_borradores", 0) + res["segundos_de_maquina_render"]
    out = {
        "video": {"titulo": rev["proyecto"], "duracion_s": rev["duracion"], "licencia": "CC-BY 3.0, Blender Foundation (durian.blender.org)"},
        "huecos": {"n": len(rev["huecos"]), "segundos_libres": round(sum(h["dur"] for h in rev["huecos"]), 1),
                   "cortes_de_escena": len(hu["escenas"]), "solo_whisper": hu["acuerdo"]},
        "borradores": {"n": len(ds), "autor": ini["items"][0]["fuente"],
                       "no_cabian_al_principio": sum(1 for d in ds0.values() if not R.encaje(ini, d)["cabe"])},
        "revision": {"aprobadas": sum(1 for x in rev["items"] if x.get("approved")), "total": len(rev["items"]),
                     "revisores": revisores, "descripciones_editadas": editadas, "parecido_medio_con_el_borrador": parecido,
                     "solo_extendida": sum(1 for d in ds if d.get("solo_extendida")),
                     "subtitulos_es_corregidos_respecto_al_oficial": sum(1 for s in subs if s["es"] != s["es_oficial"]),
                     "minutos_de_revision": round(seg_rev / 60, 1),
                     "minutos_de_revision_por_minuto_de_video": round(seg_rev / 60 / dur_min, 2) if seg_rev else None},
        "solapamiento_con_dialogo": solapes,
        "sonido": {k: {x: res[k][x] for x in ("lufs_original", "lufs_dialogo", "voz_vs_dialogo_db", "ganancia_web_db", "lufs_mezcla")}
                   for k in res if isinstance(res[k], dict)},
        "tiempo_de_maquina": {"segundos": round(maquina, 1), "segundos_por_minuto_de_video": round(maquina / dur_min, 1)},
        "costo": {"tarifa_supuesta_usd_hora": TARIFA_SUPUESTA,
                  "usd_por_minuto_de_video_en_revision": round(seg_rev / 3600 * TARIFA_SUPUESTA / dur_min, 2) if seg_rev else None,
                  "precio_de_mercado_usd_minuto": "6,50–11,50 (Tape Territory, proveedor)",
                  "costo_de_ia_y_voces": "0: borradores redactados en la sesión de Claude Code; voces locales (Windows y Piper)"},
    }
    (ROOT / "verificacion").mkdir(exist_ok=True)
    (ROOT / "verificacion" / "resultados.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if any(v["segundos_encima_del_dialogo"] > 0 for k, v in solapes.items() if k.endswith("estandar")):
        sys.exit("FALLO: una descripción pisa el diálogo en modo estándar")


if __name__ == "__main__":
    main()
