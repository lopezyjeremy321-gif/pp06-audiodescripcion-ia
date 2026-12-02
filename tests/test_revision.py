import copy

import pytest

from audiodesc import huecos as H
from audiodesc import revision as R


def base():
    return {"duracion": 30.0, "dialogo": [(5.0, 8.0)],
            "huecos": [{"n": 0, "start": 0.0, "end": 4.7}, {"n": 1, "start": 8.3, "end": 30.0}],
            "items": [
                {"i": 0, "kind": "desc", "t": 1.0, "en": "A", "es": "A", "proposed": {"en": "A", "es": "A"}, "dur": {"en": 2.0, "es": 2.0}, "approved": False},
                {"i": 1, "kind": "desc", "t": 9.0, "en": "B", "es": "B", "proposed": {"en": "B", "es": "B"}, "dur": {"en": 2.0, "es": 5.0}, "approved": False},
                {"i": 2, "kind": "desc", "t": 12.0, "en": "C", "es": "C", "proposed": {"en": "C", "es": "C"}, "dur": {"en": 1.0, "es": 1.0}, "approved": False},
                {"i": 3, "kind": "sub", "start": 5.0, "end": 8.0, "en": "Hi?", "es_oficial": "Hola?", "es": "¿Hola?", "proposed": {"es": "¿Hola?"}, "approved": False},
            ]}


def test_huecos_respetan_el_margen_y_el_minimo():
    gaps = H.complemento([(2.0, 3.0), (3.5, 4.0), (10.0, 12.0)], 20.0, margen=0.3, minimo=1.5)
    assert gaps == [(0.0, 1.7), (4.3, 9.7), (12.3, 20.0)]


def test_dialogo_fuera_del_fragmento_no_crea_huecos_fantasma():
    assert H.complemento([(2.0, 3.0), (25.0, 26.0)], 10.0) == [(0.0, 1.7), (3.3, 10.0)]


def test_solapa():
    assert H.solapa((0, 10), [(2, 3), (9, 12)]) == 2.0


def test_disponible_termina_en_la_siguiente_descripcion():
    r = base()
    b = r["items"][1]
    assert R.disponible(r, b) == pytest.approx(12.0 - R.SEPARACION - 9.0)
    assert R.disponible(r, r["items"][0]) == pytest.approx(3.7)


def test_no_se_aprueba_lo_que_no_cabe():
    r = base()
    assert not R.encaje(r, r["items"][1])["cabe"]
    with pytest.raises(ValueError):
        R.apply_change(r, 1, {"approved": True}, "Ana")
    R.apply_change(r, 1, {"solo_extendida": True}, "Ana")
    assert R.apply_change(r, 1, {"approved": True}, "Ana")["approved"]


def test_editar_anula_la_aprobacion_y_pide_medir_otra_vez():
    r = base()
    R.apply_change(r, 0, {"approved": True}, "Ana")
    it = R.apply_change(r, 0, {"es": "Otra cosa"}, "Ana")
    assert it["approved"] is False and it["dur"]["es"] is None
    assert it["log"][-1]["approval_reset"] is True
    with pytest.raises(ValueError):
        R.apply_change(r, 0, {"approved": True}, "Ana")   # sin medir la voz nueva


def test_mover_fuera_de_un_hueco_se_rechaza():
    r = base()
    with pytest.raises(ValueError):
        R.apply_change(r, 0, {"t": 6.0}, "Ana")
    it = R.apply_change(r, 0, {"t": 0.5}, "Ana")
    assert it["t"] == 0.5 and it["log"][-1]["t"] == {"from": 1.0, "to": 0.5}


def test_subtitulo_solo_cambia_el_espanol():
    r = base()
    it = R.apply_change(r, 3, {"en": "X", "es": "¿Hola, amigo?"}, "Ana")
    assert it["en"] == "Hi?" and it["es"] == "¿Hola, amigo?"


def test_texto_vacio_se_rechaza():
    with pytest.raises(ValueError):
        R.apply_change(base(), 0, {"en": "   "}, "Ana")


def test_signos_de_apertura():
    assert R.signos_es("Qué te trae a la tierra\nde los guardianes?") == "¿Qué te trae a la tierra\nde los guardianes?"
    assert R.signos_es("Alguien muy querido?\nUn alma gemela?") == "¿Alguien muy querido?\n¿Un alma gemela?"
    assert R.signos_es("Atrápalo, Scales! Vamos!") == "¡Atrápalo, Scales! ¡Vamos!"
    assert R.signos_es("Ya casi terminamos. Shhh...") == "Ya casi terminamos. Shhh..."


def test_tiempo_de_revision_tiene_tope():
    r = base()
    R.sumar_tiempo(r, "Ana", 15)
    R.sumar_tiempo(r, "Ana", 10_000)
    assert r["tiempo_revision"]["Ana"] == 135.0


def test_resumen_cuenta_editadas():
    r = copy.deepcopy(base())
    R.apply_change(r, 2, {"en": "C2"}, "Ana")
    assert R.resumen(r)["editadas"] == 1
