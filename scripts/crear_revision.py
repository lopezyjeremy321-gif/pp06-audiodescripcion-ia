"""Paso 2→3: arma revision/review.json con los borradores, los huecos y los subtítulos, y mide la voz de cada descripción.
No pisa un expediente existente (tiene aprobaciones y bitácora) salvo con --reiniciar."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from audiodesc import expediente as E  # noqa: E402
from audiodesc import revision as R  # noqa: E402


def main():
    path = E.REV / "review.json"
    if path.exists() and "--reiniciar" not in sys.argv:
        sys.exit("revision/review.json ya existe (con su bitácora). Usa --reiniciar para empezar de cero.")
    huecos = json.loads((E.REV / "huecos.json").read_text(encoding="utf-8"))
    borr = json.loads((E.REV / "borradores_claude.json").read_text(encoding="utf-8"))
    rev = E.crear(huecos, borr, ROOT / "fuente" / "subs_en.srt", ROOT / "fuente" / "subs_es_oficial.srt")
    t0 = time.time()
    E.medir_pendientes(rev)
    rev["segundos_voz_borradores"] = round(time.time() - t0, 1)
    E.guardar(rev, path)
    s = R.resumen(rev)
    print(json.dumps(s, ensure_ascii=False))
    for it in R.descripciones(rev):
        e = R.encaje(rev, it)
        if not e["cabe"]:
            print(f"  no cabe #{it['i']} {it['t']} s: disp {e['disponible']} · en {e['en']['dur']} · es {e['es']['dur']}")


if __name__ == "__main__":
    main()
