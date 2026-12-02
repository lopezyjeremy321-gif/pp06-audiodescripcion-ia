import pytest

from audiodesc import render as Rn
from tests.test_revision import base


def aprobado(r):
    for it in r["items"]:
        it["approved"] = True
    return r


def test_no_se_genera_nada_sin_aprobacion():
    with pytest.raises(Rn.NoAprobado):
        Rn.exigir_aprobacion(base())


def test_estandar_omite_las_solo_extendidas_y_no_acelera_de_mas():
    r = base()
    r["items"][1]["solo_extendida"] = True
    p = Rn.plan(aprobado(r), "es", "estandar")
    assert p["omitidas"] == [1]
    assert all(c["tempo"] <= 1.15 for c in p["colocadas"])
    assert p["pausas"] == []


def test_estandar_falla_si_algo_no_cabe_sin_marcar():
    with pytest.raises(ValueError):
        Rn.plan(aprobado(base()), "es", "estandar")


def test_extendida_pausa_al_final_del_hueco_lo_que_falta():
    r = base()
    r["items"][1]["solo_extendida"] = True
    p = Rn.plan(aprobado(r), "es", "extendida")
    # la 1 empieza en 9.0, tiene 2.75 s libres (hasta 12.0 - 0.25) y su voz dura 5.0
    assert p["pausas"] == [{"en": 11.75, "dur": round(5.0 - 2.75 + 0.2, 3), "i": 1}]
    assert next(c for c in p["colocadas"] if c["i"] == 1)["tempo"] == 1.0
    # en inglés cabe: sin pausas
    assert Rn.plan(aprobado(r), "en", "extendida")["pausas"] == []


def test_mapeo_de_tiempos_extendidos():
    pausas = [{"en": 10.0, "dur": 2.0}, {"en": 20.0, "dur": 1.0}]
    assert Rn.mapear(5.0, pausas) == 5.0
    assert Rn.mapear(15.0, pausas) == 17.0
    assert Rn.mapear(25.0, pausas) == 28.0
    assert Rn.mapear_desc({"t": 9.0}, pausas) == 9.0   # la pausa cae dentro de su descripción: no la mueve


def test_vtt():
    v = Rn.vtt([(1.0, 2.5, "Hola"), (61.0, 62.0, "Adiós")])
    assert v.startswith("WEBVTT\n\n1\n00:00:01.000 --> 00:00:02.500\nHola")
    assert "00:01:01.000 --> 00:01:02.000" in v


def test_envolvente_baja_solo_durante_las_descripciones():
    env = Rn._envolvente([(10.0, 12.0)])
    assert env.startswith("1-(")
    assert "between(t,9.600,12.400)" in env
    assert Rn._envolvente([]) == "1"
