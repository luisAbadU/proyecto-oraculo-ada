"""
Pruebas de los algoritmos sobre el oráculo simulado. Correr con:

    python test_algoritmos.py
"""

import math

from algoritmos import (backtracking_poda, busqueda_coordenadas,
                        costo_teorico_sh, successive_halving)
from oraculo_simulado import OraculoSimulado


def _optimo_global(o):
    return max(o.evaluar(c).precision for c in o.espacio())


def test_exhaustivo_cuesta_N_por_n():
    o = OraculoSimulado(k=3, R=4, n_busqueda=40, semilla=1)
    inf = backtracking_poda(o, o.busqueda, podar=False)
    assert inf.consultas_totales == 3 ** 4 * 40           # N · n exacto
    assert inf.precision == _optimo_global(o)


def test_backtracking_con_poda_es_exacto():
    for s in range(6):
        o = OraculoSimulado(k=4, R=4, n_busqueda=60, semilla=s)
        inf = backtracking_poda(o, o.busqueda)
        assert inf.precision == _optimo_global(o), s
        # nunca evalúa más nodos que el peor caso Σ k^ℓ
        assert inf.detalles["nodos_evaluados"] <= inf.detalles["nodos_peor_caso"]
        assert inf.detalles["nodos_peor_caso"] == sum(4 ** l for l in range(1, 5))
        # cada hoja está evaluada o podada
        d = inf.detalles
        assert d["hojas_evaluadas"] + d["hojas_podadas"] == 4 ** 4


def test_costo_sh_formula_cerrada():
    """Sin tope y con N potencia de 2: N · n0 · log2 N exacto."""
    for N in (8, 64, 1024, 32768):
        for n0 in (1, 2, 4):
            assert costo_teorico_sh(N, n0) == N * n0 * int(math.log2(N))
    assert costo_teorico_sh(32768, 2) == 983_040


def test_sh_cuenta_lo_que_dice_la_teoria():
    o = OraculoSimulado(k=4, R=4, n_busqueda=1000, semilla=2)   # n grande: sin tope
    inf = successive_halving(o, o.busqueda, o.espacio(), n0=2)
    N = 4 ** 4
    # + n de la evaluación final del ganador sobre todas las instancias
    assert inf.consultas_totales == N * 2 * int(math.log2(N)) + 1000
    assert len(inf.detalles["rondas"]) == int(math.log2(N))


def test_sh_con_tope_en_n():
    o = OraculoSimulado(semilla=0)                              # N=32768, n=100
    inf = successive_halving(o, o.busqueda, o.espacio(), n0=2)
    assert inf.consultas_totales == costo_teorico_sh(32768, 2, 100) + 100
    assert all(r["n_r"] <= 100 for r in inf.detalles["rondas"])


def test_coordenadas_costo_por_pasada():
    o = OraculoSimulado(semilla=0)
    inf = busqueda_coordenadas(o, o.busqueda, max_pasadas=1)
    # 1 evaluación inicial + R·(k−1) por pasada
    assert inf.evaluaciones == 1 + 5 * 7
    assert inf.consultas_totales == (1 + 5 * 7) * 100


def test_coordenadas_termina_en_optimo_local():
    o = OraculoSimulado(semilla=3)
    inf = busqueda_coordenadas(o, o.busqueda, semilla_inicio=5)
    assert inf.detalles["convergio"]
    c = inf.config
    for r in o.ranuras:                    # ningún cambio de UNA ranura mejora
        for v in range(o.k):
            assert o.evaluar(dict(c, **{r: v}), o.busqueda).precision <= inf.precision


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for p in pruebas:
        p()
        print(f"ok   {p.__name__}")
    print(f"\n{len(pruebas)} pruebas pasaron")
