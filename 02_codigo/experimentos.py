"""
experimentos.py — Validación experimental (Proyecto Oráculo, ADA 2026-2)

Mide tiempo real y consultas de cada algoritmo sobre instancias SINTÉTICAS de
tamaño creciente (oráculo simulado) y los compara con la T(n) teórica.

    python experimentos.py            # todo (≈ 1–3 min)

Escribe en ../03_experimentos/:
    resultados_*.csv     datos crudos de cada experimento
    resumen.md           tablas listas para el informe
    graficas/*.png       figuras
"""

import csv
import math
import os
import statistics
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from algoritmos import (backtracking_poda, busqueda_aleatoria,  # noqa: E402
                        busqueda_coordenadas, costo_teorico_sh, successive_halving)
from oraculo_simulado import OraculoSimulado  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(AQUI, "..", "03_experimentos")
GRAF = os.path.join(SALIDA, "graficas")
os.makedirs(GRAF, exist_ok=True)

# Paleta categórica (orden fijo) y tintas de texto.
AZUL, NARANJA, AQUA, AMARILLO = "#257de0", "#f47230", "#00b894", "#f2a600"
TEXTO, TEXTO2, GRILLA = "#1f1f1f", "#6b6b6b", "#e6e6e6"

plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 150, "font.size": 10,
    "axes.edgecolor": TEXTO2, "axes.labelcolor": TEXTO, "xtick.color": TEXTO2,
    "ytick.color": TEXTO2, "axes.grid": True, "grid.color": GRILLA,
    "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titleweight": "bold", "axes.titlesize": 11, "legend.frameon": False,
    "lines.linewidth": 2, "lines.markersize": 7,
})

resumen = []


def guardar_csv(nombre, filas):
    with open(os.path.join(SALIDA, f"resultados_{nombre}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)


def cronometrar(fn, repeticiones=3):
    """Mínimo de varias corridas (reduce ruido del sistema). Devuelve (seg, informe)."""
    mejor, inf = math.inf, None
    for _ in range(repeticiones):
        t0 = time.perf_counter()
        inf = fn()
        mejor = min(mejor, time.perf_counter() - t0)
    return mejor, inf


def ajuste_lineal(xs, ys):
    """y ≈ a·x (por el origen) y R² del ajuste."""
    a = sum(x * y for x, y in zip(xs, ys)) / sum(x * x for x in xs)
    media = statistics.mean(ys)
    ss_tot = sum((y - media) ** 2 for y in ys)
    ss_res = sum((y - a * x) ** 2 for x, y in zip(xs, ys))
    return a, 1 - ss_res / ss_tot if ss_tot else 1.0


def tabla_md(titulo, cabeza, filas):
    resumen.append(f"\n### {titulo}\n")
    resumen.append("| " + " | ".join(cabeza) + " |")
    resumen.append("|" + "---|" * len(cabeza))
    for f in filas:
        resumen.append("| " + " | ".join(str(x) for x in f) + " |")


def miles(x):
    return f"{x:,}".replace(",", " ")


# ─────────────────────────────────────────────────────────────────────
#  E1. Backtracking exhaustivo (peor caso): T(N, n) = N · n
# ─────────────────────────────────────────────────────────────────────


def e1_exhaustivo():
    filas = []
    # (a) crece N: k = 2..7 con R = 5, n = 100
    for k in range(2, 8):
        o = OraculoSimulado(k=k, R=5, n_busqueda=100, semilla=0)
        seg, inf = cronometrar(lambda: (o.reiniciar(), backtracking_poda(o, o.busqueda, podar=False))[1])
        filas.append({"serie": "N crece (k=2..7, R=5, n=100)", "k": k, "R": 5, "n": 100,
                      "N": k ** 5, "teoria": k ** 5 * 100,
                      "consultas": inf.consultas_totales, "segundos": round(seg, 4)})
    # (b) crece n: N = 4^5 = 1024 fijo
    for n in (25, 50, 100, 200, 400, 800):
        o = OraculoSimulado(k=4, R=5, n_busqueda=n, semilla=0)
        seg, inf = cronometrar(lambda: (o.reiniciar(), backtracking_poda(o, o.busqueda, podar=False))[1])
        filas.append({"serie": "n crece (N=1024)", "k": 4, "R": 5, "n": n, "N": 1024,
                      "teoria": 1024 * n, "consultas": inf.consultas_totales,
                      "segundos": round(seg, 4)})
    # (c) crece R (exponencial): k = 3, R = 2..8, n = 100
    for R in range(2, 9):
        o = OraculoSimulado(k=3, R=R, n_busqueda=100, semilla=0)
        seg, inf = cronometrar(lambda: (o.reiniciar(), backtracking_poda(o, o.busqueda, podar=False))[1])
        filas.append({"serie": "R crece (k=3, n=100)", "k": 3, "R": R, "n": 100,
                      "N": 3 ** R, "teoria": 3 ** R * 100,
                      "consultas": inf.consultas_totales, "segundos": round(seg, 4)})
    guardar_csv("e1_exhaustivo", filas)
    assert all(f["consultas"] == f["teoria"] for f in filas)

    ab = [f for f in filas if not f["serie"].startswith("R")]
    a, r2 = ajuste_lineal([f["teoria"] for f in ab], [f["segundos"] for f in ab])

    # Figura 1: tiempo vs N·n (lineal)
    fig, ax = plt.subplots(figsize=(6.4, 4))
    for serie, color, marca in (("N crece", AZUL, "o"), ("n crece", NARANJA, "s")):
        pts = [f for f in ab if f["serie"].startswith(serie)]
        ax.plot([f["teoria"] / 1e6 for f in pts], [f["segundos"] for f in pts],
                marca, color=color, label=pts[0]["serie"], markeredgecolor="white",
                markeredgewidth=1.5)
    xmax = max(f["teoria"] for f in ab)
    ax.plot([0, xmax / 1e6], [0, a * xmax], "--", color=TEXTO2, lw=1.2,
            label=f"ajuste t = c·N·n   (R² = {r2:.4f})")
    ax.set_xlabel("consultas teóricas  T(N, n) = N · n   (millones)")
    ax.set_ylabel("tiempo medido (s)")
    ax.set_title("Backtracking exhaustivo: el tiempo crece lineal en N·n")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(GRAF, "e1_exhaustivo_tiempo_vs_Nn.png"))
    plt.close(fig)

    # Figura 2: crecimiento exponencial con R (escala log)
    pts = [f for f in filas if f["serie"].startswith("R")]
    fig, ax = plt.subplots(figsize=(6.4, 4))
    ax.semilogy([f["R"] for f in pts], [f["consultas"] for f in pts], "o-", color=AZUL,
                label="consultas medidas", markeredgecolor="white", markeredgewidth=1.5)
    c = pts[-1]["segundos"] / pts[-1]["teoria"]
    ax.semilogy([f["R"] for f in pts], [f["segundos"] / c for f in pts], "s--",
                color=NARANJA, label="tiempo medido (reescalado a consultas)",
                markeredgecolor="white", markeredgewidth=1.5)
    ax.set_xlabel("número de ranuras R  (k = 3, n = 100)")
    ax.set_ylabel("consultas  (escala log)")
    ax.set_title("Con R ranuras el costo es 3ᴿ·n: recta en escala log")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(GRAF, "e1_exhaustivo_exponencial_R.png"))
    plt.close(fig)

    tabla_md("E1. Backtracking exhaustivo — T(N, n) = N · n",
             ["serie", "k", "R", "n", "N", "T teórica", "consultas medidas", "tiempo (s)"],
             [[f["serie"], f["k"], f["R"], f["n"], miles(f["N"]), miles(f["teoria"]),
               miles(f["consultas"]), f["segundos"]] for f in filas])
    resumen.append(f"\nAjuste tiempo = c · N · n (series N y n): c = {a*1e6:.3f} µs por consulta, "
                   f"R² = {r2:.4f}. Las consultas medidas coinciden EXACTAMENTE con N · n.")


# ─────────────────────────────────────────────────────────────────────
#  E2. Backtracking con poda: nodos evaluados vs peor caso Σ k^ℓ
# ─────────────────────────────────────────────────────────────────────


def e2_poda():
    filas = []
    for k in range(2, 9):
        for s in range(5):
            o = OraculoSimulado(k=k, R=5, n_busqueda=100, semilla=s)
            optimo = max(o.evaluar(c).precision for c in o.espacio()) if k <= 5 else None
            o.reiniciar()
            t0 = time.perf_counter()
            inf = backtracking_poda(o, o.busqueda)
            seg = time.perf_counter() - t0
            if optimo is not None:
                assert inf.precision == optimo
            d = inf.detalles
            filas.append({"k": k, "semilla": s, "N": k ** 5,
                          "nodos_peor_caso": d["nodos_peor_caso"],
                          "nodos_evaluados": d["nodos_evaluados"],
                          "hojas_podadas_pct": round(100 * d["hojas_podadas"] / k ** 5, 2),
                          "consultas": inf.consultas_totales,
                          "consultas_peor_caso": d["nodos_peor_caso"] * 100,
                          "segundos": round(seg, 4), "precision": inf.precision})
    guardar_csv("e2_poda", filas)

    ks = sorted({f["k"] for f in filas})
    peor = [next(f["nodos_peor_caso"] for f in filas if f["k"] == k) for k in ks]
    medios = [statistics.mean(f["nodos_evaluados"] for f in filas if f["k"] == k) for k in ks]
    mins = [min(f["nodos_evaluados"] for f in filas if f["k"] == k) for k in ks]
    maxs = [max(f["nodos_evaluados"] for f in filas if f["k"] == k) for k in ks]

    fig, ax = plt.subplots(figsize=(6.4, 4))
    ax.semilogy(ks, peor, "o-", color=AZUL, label="peor caso  Σ kˡ  (sin podar nada)",
                markeredgecolor="white", markeredgewidth=1.5)
    ax.fill_between(ks, mins, maxs, color=NARANJA, alpha=0.18, lw=0)
    ax.semilogy(ks, medios, "s-", color=NARANJA, label="medido con poda\n(media de 5 semillas; banda = mín–máx)",
                markeredgecolor="white", markeredgewidth=1.5)
    ax.set_xlabel("opciones por ranura k  (R = 5, n = 100)")
    ax.set_ylabel("nodos evaluados  (escala log)")
    ax.set_title("La poda evita casi todo el árbol en el simulador")
    ax.legend(loc="center right")
    fig.tight_layout()
    fig.savefig(os.path.join(GRAF, "e2_poda_vs_peor_caso.png"))
    plt.close(fig)

    tabla_md("E2. Backtracking con poda (R = 5, n = 100, media de 5 semillas)",
             ["k", "N = k⁵", "nodos peor caso Σkˡ", "nodos evaluados (media)",
              "hojas podadas (media %)", "consultas (media)"],
             [[k, miles(k ** 5), miles(p), round(m, 1),
               round(statistics.mean(f["hojas_podadas_pct"] for f in filas if f["k"] == k), 2),
               miles(round(statistics.mean(f["consultas"] for f in filas if f["k"] == k)))]
              for k, p, m in zip(ks, peor, medios)])
    resumen.append("\nLa poda es fuerte en el simulador porque la cota del prefijo es válida "
                   "(lema 1.7). En el oráculo real la cota no está garantizada; el peor caso "
                   "Σkˡ·n = O(kᴿ·n) es el que se reporta como T(n).")


# ─────────────────────────────────────────────────────────────────────
#  E3. Successive Halving: T(N, n0) = N · n0 · log2 N
# ─────────────────────────────────────────────────────────────────────


def e3_sh():
    filas = []
    n0 = 2
    for R in (5, 7, 9, 11, 13, 15):          # k = 2 → N = 2^R (potencia de 2)
        N = 2 ** R
        o = OraculoSimulado(k=2, R=R, n_busqueda=N, n_validacion=0,
                            familias_por_superficie=3, semilla=0)   # n = N: sin tope
        configs = o.espacio()
        seg, inf = cronometrar(lambda: (o.reiniciar(), successive_halving(o, o.busqueda, configs, n0=n0))[1],
                               repeticiones=2 if N > 5000 else 3)
        teoria = N * n0 * R
        filas.append({"N": N, "log2N": R, "n0": n0, "teoria": teoria,
                      "consultas_rondas": inf.consultas_totales - N,  # sin la eval. final
                      "consultas_unicas": inf.consultas_unicas,
                      "segundos": round(seg, 4)})
    guardar_csv("e3_successive_halving", filas)
    assert all(f["consultas_rondas"] == f["teoria"] for f in filas)
    a, r2 = ajuste_lineal([f["teoria"] for f in filas], [f["segundos"] for f in filas])

    fig, ax = plt.subplots(figsize=(6.4, 4))
    Ns = [f["N"] for f in filas]
    ax.loglog(Ns, [f["consultas_rondas"] for f in filas], "o", color=AZUL,
              label="consultas medidas (totales)", markeredgecolor="white", markeredgewidth=1.5)
    ax.loglog(Ns, [f["teoria"] for f in filas], "-", color=AZUL, lw=1.2, alpha=0.7,
              label="teoría  N · n₀ · log₂N")
    ax.loglog(Ns, [f["consultas_unicas"] for f in filas], "s", color=NARANJA,
              label="consultas únicas (con caché)", markeredgecolor="white", markeredgewidth=1.5)
    ax.loglog(Ns, [n0 * N for N in Ns], ":", color=TEXTO2, lw=1.2, label="referencia lineal  n₀ · N")
    ax.set_xlabel("configuraciones N  (escala log)")
    ax.set_ylabel("consultas  (escala log)")
    ax.set_title("Successive Halving: costo N·n₀·log₂N")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(GRAF, "e3_sh_consultas_vs_N.png"))
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.4, 4))
    ax.plot([f["teoria"] / 1e6 for f in filas], [f["segundos"] for f in filas], "o", color=AZUL,
            label="tiempo medido", markeredgecolor="white", markeredgewidth=1.5)
    xmax = max(f["teoria"] for f in filas)
    ax.plot([0, xmax / 1e6], [0, a * xmax], "--", color=TEXTO2, lw=1.2,
            label=f"ajuste t = c·N·n₀·log₂N   (R² = {r2:.4f})")
    ax.set_xlabel("consultas teóricas  N · n₀ · log₂N   (millones)")
    ax.set_ylabel("tiempo medido (s)")
    ax.set_title("Successive Halving: tiempo lineal en la T teórica")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(GRAF, "e3_sh_tiempo_vs_teoria.png"))
    plt.close(fig)

    tabla_md("E3. Successive Halving (n₀ = 2, sin tope)",
             ["N", "log₂N (rondas)", "T teórica N·n₀·log₂N", "consultas medidas",
              "consultas únicas (caché)", "tiempo (s)"],
             [[miles(f["N"]), f["log2N"], miles(f["teoria"]), miles(f["consultas_rondas"]),
               miles(f["consultas_unicas"]), f["segundos"]] for f in filas])
    resumen.append(f"\nAjuste tiempo = c · T: R² = {r2:.4f}. Las consultas medidas coinciden "
                   "EXACTAMENTE con N·n₀·log₂N. Con caché, las únicas son "
                   "≈ la mitad, porque las instancias de cada ronda son prefijo de las de la siguiente.")
    resumen.append(f"\nCaso del proyecto: N = 32 768, n₀ = 2 → sin tope {miles(costo_teorico_sh(32768, 2))} "
                   f"consultas; con tope n = 100 → {miles(costo_teorico_sh(32768, 2, 100))}.")


# ─────────────────────────────────────────────────────────────────────
#  E4. Búsqueda por coordenadas: T = (1 + I·R(k−1)) · n
# ─────────────────────────────────────────────────────────────────────


def e4_coordenadas():
    filas = []
    for k in range(2, 9):
        for s in range(5):
            o = OraculoSimulado(k=k, R=5, n_busqueda=100, semilla=s)
            techo = o.evaluar(o._optimo()).precision
            for inicio in range(10):
                o.reiniciar()
                t0 = time.perf_counter()
                inf = busqueda_coordenadas(o, o.busqueda, semilla_inicio=inicio)
                seg = time.perf_counter() - t0
                I = inf.detalles["pasadas"]
                filas.append({"k": k, "semilla": s, "inicio": inicio, "pasadas": I,
                              "teoria": (1 + I * 5 * (k - 1)) * 100,
                              "consultas": inf.consultas_totales,
                              "unicas": inf.consultas_unicas, "segundos": round(seg, 5),
                              "precision": inf.precision, "techo": techo,
                              "optimo_global": int(abs(inf.precision - techo) < 1e-12)})
    guardar_csv("e4_coordenadas", filas)
    assert all(f["consultas"] == f["teoria"] for f in filas)

    ks = sorted({f["k"] for f in filas})
    med = lambda k, c: statistics.mean(f[c] for f in filas if f["k"] == k)  # noqa: E731

    fig, ax = plt.subplots(figsize=(6.4, 4))
    ax.plot(ks, [med(k, "consultas") for k in ks], "o-", color=AZUL,
            label="consultas medidas (media)", markeredgecolor="white", markeredgewidth=1.5)
    ax.plot(ks, [(1 + 5 * (k - 1)) * 100 for k in ks], "--", color=TEXTO2, lw=1.2,
            label="una pasada  (1 + R(k−1))·n")
    ax.plot(ks, [(1 + 3 * 5 * (k - 1)) * 100 for k in ks], ":", color=TEXTO2, lw=1.2,
            label="tres pasadas")
    ax.set_xlabel("opciones por ranura k  (R = 5, n = 100)")
    ax.set_ylabel("consultas")
    ax.set_title("Coordenadas: costo lineal en k (no exponencial)")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(os.path.join(GRAF, "e4_coordenadas_consultas.png"))
    plt.close(fig)

    tabla_md("E4. Búsqueda por coordenadas (R = 5, n = 100; 5 semillas × 10 arranques)",
             ["k", "pasadas I (media)", "consultas (media)", "una pasada (1+R(k−1))·n",
              "llega al óptimo global (%)"],
             [[k, round(med(k, "pasadas"), 2), miles(round(med(k, "consultas"))),
               miles((1 + 5 * (k - 1)) * 100), round(100 * med(k, "optimo_global"), 1)]
              for k in ks])
    resumen.append("\nCuando no llega al óptimo global es porque quedó en un ÓPTIMO LOCAL: "
                   "ningún cambio de una sola ranura mejora, pero cambiar dos a la vez sí "
                   "(interacciones entre ranuras).")


# ─────────────────────────────────────────────────────────────────────
#  E5. Calidad vs presupuesto (escenario del proyecto: N = 32 768, n = 100)
# ─────────────────────────────────────────────────────────────────────


def e5_presupuesto():
    filas = []
    for s in range(6):
        o = OraculoSimulado(semilla=s)
        techo = o.evaluar(o._optimo()).precision
        configs = o.espacio()
        corridas = []
        for ev in (10, 30, 100, 300):
            corridas.append((f"aleatoria", lambda ev=ev: busqueda_aleatoria(o, o.busqueda, configs, ev, semilla_azar=s)))
        for inicio in range(3):
            corridas.append(("coordenadas", lambda i=inicio: busqueda_coordenadas(o, o.busqueda, semilla_inicio=100 + i)))
        corridas.append(("backtracking+poda", lambda: backtracking_poda(o, o.busqueda)))
        for n0 in (1, 2):
            corridas.append(("successive halving", lambda n0=n0: successive_halving(o, o.busqueda, configs, n0=n0, mezclar=s + 1)))
        for nombre, fn in corridas:
            o.reiniciar()
            inf = fn()
            filas.append({"semilla": s, "algoritmo": nombre, "unicas": inf.consultas_unicas,
                          "totales": inf.consultas_totales,
                          "precision": inf.precision, "techo": techo,
                          "pct_techo": round(100 * inf.precision / techo, 1)})
    guardar_csv("e5_presupuesto", filas)

    fig, ax = plt.subplots(figsize=(6.8, 4.2))
    for nombre, color, marca in (("aleatoria", AMARILLO, "D"), ("coordenadas", AZUL, "o"),
                                 ("backtracking+poda", AQUA, "^"), ("successive halving", NARANJA, "s")):
        pts = [f for f in filas if f["algoritmo"] == nombre]
        ax.semilogx([f["unicas"] for f in pts], [f["pct_techo"] for f in pts], marca,
                    color=color, label=nombre, alpha=0.85, markeredgecolor="white",
                    markeredgewidth=1.2)
    ax.axhline(100, color=TEXTO2, lw=1, ls="--")
    ax.text(ax.get_xlim()[0] * 1.15, 101.5, "óptimo (techo)", color=TEXTO2, fontsize=9)
    ax.set_xlabel("consultas únicas = costo de GPU  (escala log)")
    ax.set_ylabel("precisión encontrada (% del óptimo)")
    ax.set_title("Calidad vs. presupuesto (N = 32 768, n = 100, 6 escenarios)")
    ax.set_ylim(0, 112)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=4, fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(GRAF, "e5_calidad_vs_presupuesto.png"))
    plt.close(fig)

    algs = ["aleatoria", "coordenadas", "backtracking+poda", "successive halving"]
    tabla_md("E5. Calidad vs. presupuesto (escenario del proyecto, 6 semillas)",
             ["algoritmo", "consultas únicas (media)", "% del óptimo (media)", "llega al óptimo"],
             [[a, miles(round(statistics.mean(f["unicas"] for f in filas if f["algoritmo"] == a))),
               round(statistics.mean(f["pct_techo"] for f in filas if f["algoritmo"] == a), 1),
               f"{sum(f['pct_techo'] >= 100 for f in filas if f['algoritmo'] == a)}/"
               f"{sum(1 for f in filas if f['algoritmo'] == a)}"] for a in algs])


if __name__ == "__main__":
    t0 = time.perf_counter()
    resumen.append("# Resultados experimentales (oráculo simulado)\n")
    resumen.append("Generado por `02_codigo/experimentos.py`. Tiempos en CPU (oráculo simulado); "
                   "el costo real en GPU es proporcional a las consultas únicas.")
    for paso in (e1_exhaustivo, e2_poda, e3_sh, e4_coordenadas, e5_presupuesto):
        t = time.perf_counter()
        paso()
        print(f"{paso.__name__:16s} {time.perf_counter() - t:6.1f} s")
    with open(os.path.join(SALIDA, "resumen.md"), "w", encoding="utf8") as f:
        f.write("\n".join(resumen) + "\n")
    print(f"listo en {time.perf_counter() - t0:.1f} s → {os.path.abspath(SALIDA)}")
