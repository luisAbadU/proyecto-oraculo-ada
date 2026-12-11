"""
demo.py — Demostración en vivo para la sustentación (Proyecto Oráculo)

    python demo.py

Corre los tres algoritmos sobre el escenario del proyecto
(N = 8^5 = 32 768 configuraciones, n = 100 instancias) con el oráculo
sintético, y compara las consultas medidas contra las fórmulas del informe.
Tarda menos de 1 minuto. Solo usa la librería estándar de Python.
"""

import math
import time

from algoritmos import (backtracking_poda, busqueda_aleatoria,
                        busqueda_coordenadas, costo_teorico_sh, successive_halving)
from oraculo_simulado import OraculoSimulado


def linea(c="─"):
    print(c * 72)


def miles(x):
    return f"{x:,}".replace(",", " ")


def main(semilla=0):
    o = OraculoSimulado(semilla=semilla)
    k, R, n = o.k, o.R, len(o.busqueda)
    N = k ** R
    configs = o.espacio()
    techo = o.evaluar(o._optimo()).precision
    o.reiniciar()

    linea("═")
    print("PROYECTO ORÁCULO · demo en vivo")
    print(f"k = {k} opciones, R = {R} ranuras  →  N = k^R = {miles(N)} configuraciones;  n = {n} instancias")
    print(f"Búsqueda exhaustiva costaría N·n = {miles(N * n)} consultas")
    print(f"(solo para comparar) precisión de la mejor config del simulador: {techo:.0%}")
    linea("═")

    corridas = [
        ("Aleatoria (100 evaluaciones)",
         lambda: busqueda_aleatoria(o, o.busqueda, configs, 100, semilla_azar=1),
         lambda inf: 100 * n, "100 · n"),
        ("Coordenadas",
         lambda: busqueda_coordenadas(o, o.busqueda, semilla_inicio=7),
         lambda inf: (1 + inf.detalles["pasadas"] * R * (k - 1)) * n, "(1 + I·R(k−1))·n"),
        ("Backtracking + poda",
         lambda: backtracking_poda(o, o.busqueda),
         lambda inf: inf.detalles["nodos_evaluados"] * n, "nodos evaluados · n"),
        ("Successive Halving (n0 = 2)",
         lambda: successive_halving(o, o.busqueda, configs, n0=2, mezclar=1),
         lambda inf: costo_teorico_sh(N, 2, n) + n, "Σ|C_r|·min(n0·2^r, n) + n"),
    ]

    resultados = []
    for nombre, correr, teoria, formula in corridas:
        o.reiniciar()
        t0 = time.perf_counter()
        inf = correr()
        seg = time.perf_counter() - t0
        esperado = teoria(inf)
        ok = "✓" if inf.consultas_totales == esperado else "✗"
        print(f"\n▶ {nombre}")
        print(f"   config encontrada: {inf.config}")
        print(f"   precisión: {inf.precision:.0%}   ({inf.precision / techo:.0%} del óptimo)")
        print(f"   consultas medidas: {miles(inf.consultas_totales):>9}   "
              f"fórmula {formula} = {miles(esperado):>9}  {ok}")
        if nombre.startswith("Coordenadas"):
            print(f"   pasadas I = {inf.detalles['pasadas']}  (convergió: {inf.detalles['convergio']})")
        if nombre.startswith("Backtracking"):
            d = inf.detalles
            print(f"   nodos evaluados: {d['nodos_evaluados']} de {miles(d['nodos_peor_caso'])} "
                  f"del peor caso  (podó {d['hojas_podadas'] / N:.2%} de las hojas)")
        if nombre.startswith("Successive"):
            print(f"   rondas: {len(inf.detalles['rondas'])} = ⌈log2 N⌉ = {math.ceil(math.log2(N))};"
                  f"  sin tope serían N·n0·log2N = {miles(N * 2 * int(math.log2(N)))}")
        print(f"   tiempo: {seg:.2f} s")
        resultados.append((nombre, inf, seg))

    linea("═")
    print(f"{'algoritmo':32s}{'consultas':>12s}{'% del óptimo':>15s}")
    for nombre, inf, _ in resultados:
        print(f"{nombre:32s}{miles(inf.consultas_totales):>12s}{inf.precision / techo:>15.0%}")
    linea("═")


if __name__ == "__main__":
    main()
