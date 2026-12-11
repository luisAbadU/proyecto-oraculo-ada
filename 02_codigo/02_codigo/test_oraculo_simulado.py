"""
Pruebas del oráculo simulado. Correr con:

    python test_oraculo_simulado.py

(También funcionan con pytest si está instalado.)
"""

import itertools
import random
import statistics

from oraculo_simulado import OraculoSimulado, espacio


def test_tamano_del_espacio():
    assert len(espacio(8, 5)) == 32_768
    assert len(espacio(8, 5, (0.0, 0.3, 0.7))) == 98_304
    assert len(espacio(3, 4)) == 81
    o = OraculoSimulado()
    assert o.n_configs == 32_768
    assert len(o.busqueda) == 100 and len(o.validacion) == 87


def test_calibracion_parecida_al_repo():
    """Techo ~24 % y config al azar < 5 %, como dice el README del repo."""
    techos, azar = [], []
    for s in range(8):
        o = OraculoSimulado(semilla=s)
        techos.append(o.evaluar(o._optimo()).precision)
        rng = random.Random(s)
        C = o.espacio()
        azar.append(statistics.mean(o.evaluar(rng.choice(C)).precision for _ in range(200)))
    assert 0.18 <= statistics.mean(techos) <= 0.35, techos
    assert statistics.mean(azar) < 0.05, azar


def test_optimo_es_el_maximo_global():
    """Con k y R chicos se puede recorrer todo: las limpias ganan."""
    for s in range(5):
        o = OraculoSimulado(k=3, R=4, semilla=s)
        mejor = max(o.evaluar(c).precision for c in o.espacio())
        assert o.evaluar(o._optimo()).precision == mejor


def test_cota_de_prefijo_es_valida():
    """Acc(prefijo) >= Acc(cualquier completación). Es lo que usa la poda."""
    for s in range(4):
        o = OraculoSimulado(k=4, R=4, semilla=s)
        for c in o.espacio():
            acc = o.evaluar(c).precision
            for largo in range(o.R):
                prefijo = {r: c[r] for r in o.ranuras[:largo]}
                assert o.cota_superior(prefijo) >= acc - 1e-12


def test_contador_y_cache():
    o = OraculoSimulado()
    c = o._optimo()
    o.evaluar(c, o.busqueda[:30])
    assert (o.contador.totales, o.contador.unicas, o.contador.llamadas) == (30, 30, 1)
    o.evaluar(c, o.busqueda[:50])        # 30 ya estaban en caché
    assert (o.contador.totales, o.contador.unicas) == (80, 50)
    o.reiniciar()
    assert o.contador.totales == 0 and not o.cache


def test_determinista():
    a, b = OraculoSimulado(semilla=3), OraculoSimulado(semilla=3)
    rng = random.Random(0)
    for c in rng.sample(a.espacio(), 50):
        assert a.evaluar(c).precision == b.evaluar(c).precision


def test_trazas_y_resultado():
    o = OraculoSimulado()
    r = o.evaluar(o._optimo())
    assert r.n == 100
    assert len(r.trazas) == round((1 - r.precision) * 100)
    assert all(t["violo"] in o.familias for t in r.trazas)


def test_temperatura_solo_puede_empeorar():
    o = OraculoSimulado()
    c0 = o._optimo()
    c7 = dict(c0, temperatura=0.7)
    assert o.evaluar(c7).precision <= o.evaluar(c0).precision


def test_hay_interacciones():
    """Que el problema no sea separable: existen pares que interactúan."""
    o = OraculoSimulado()
    assert o.compensa and o.amplifica


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for p in pruebas:
        p()
        print(f"ok   {p.__name__}")
    print(f"\n{len(pruebas)} pruebas pasaron")
