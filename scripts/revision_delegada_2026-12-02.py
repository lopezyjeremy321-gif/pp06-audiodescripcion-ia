"""Revisión de esta demo, delegada por Jeremy en el chat el 2026-12-02 ("Revísalas tú").
Claude comparó cada borrador con los fotogramas (revision/hojas, revision/extra*) y con la guía de estilo,
corrigió lo que estaba mal visto o interpretaba emociones, acortó lo que no cabía y aprobó.
Lo que sigue sin caber después de acortar queda como «solo extendida» (es para lo que existe ese modo).
Todo pasa por revision.apply_change, así que queda en la bitácora de cada elemento con este revisor."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from audiodesc import expediente as E  # noqa: E402
from audiodesc import revision as R  # noqa: E402

REVISOR = "Claude (delegado por Jeremy en el chat, 2026-12-02)"

# índice → cambios (motivo en el comentario)
CAMBIOS = {
    7: {"en": "A man leaps at her. She swings her staff.", "es": "Un hombre la ataca. Ella blande el bastón.",
        "comment": "41,8 s: un hombre salta hacia ella; no son «restos oscuros»."},
    8: {"en": "His blade sweeps past her face.", "es": "La hoja pasa junto a su cara.",
        "comment": "44,8 s: es la hoja del atacante, no una «sombra»; además no cabía en español."},
    18: {"en": "A hand grips her spear in the snow.", "es": "Una mano agarra su lanza en la nieve.",
         "comment": "87 s: una mano agarra la lanza; más corto, ahora cabe."},
    21: {"en": "Far off, Sintel lies face down in the snow.", "es": "A lo lejos, Sintel yace boca abajo en la nieve.",
         "comment": "98,5 s: ya está caída cuando empieza la descripción."},
    28: {"en": "She looks up.", "es": "Alza la vista.",
         "comment": "«Sobresaltada» interpreta una emoción (guía de estilo) y no cabía."},
    35: {"en": "The dragon opens its beak wide.", "es": "El dragón abre el pico.",
         "comment": "«Bajo techo» no se ve con claridad en ese plano; más corto."},
    40: {"en": "The dragon curls up on the floor.", "es": "El dragón se acurruca en el suelo.",
         "comment": "No se distingue a Sintel en la cama en ese plano oscuro; no cabía."},
    44: {"es": "Una gallina corre por la calle.", "comment": "Acortada para que quepa."},
    45: {"es": "Sintel corre. La gallina sube a una viga.", "comment": "Acortada para que quepa."},
}


def main():
    rev = E.cargar()
    for i, ch in CAMBIOS.items():
        R.apply_change(rev, i, ch, REVISOR)
    E.medir_pendientes(rev)
    extendidas = []
    for it in rev["items"]:
        if it["kind"] == "desc" and not R.encaje(rev, it)["cabe"]:
            R.apply_change(rev, it["i"], {"solo_extendida": True,
                                          "comment": (it.get("comment", "") + " Sigue sin caber: solo en la versión extendida.").strip()}, REVISOR)
            extendidas.append(it["i"])
        R.apply_change(rev, it["i"], {"approved": True}, REVISOR)
    E.guardar(rev)
    print(R.resumen(rev), "solo extendida:", extendidas)
    for i in extendidas:
        it = next(x for x in rev["items"] if x["i"] == i)
        print(i, it["t"], R.encaje(rev, it))


if __name__ == "__main__":
    main()
