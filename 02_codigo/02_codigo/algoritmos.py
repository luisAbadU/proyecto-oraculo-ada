"""
algoritmos.py — Proyecto Oráculo (ADA 2026-2)

Los tres algoritmos del proyecto. Funcionan con cualquier oráculo que
ofrezca `evaluar(config, instancias, semilla)` → objeto con `.precision`
(en el proyecto: `oraculo_simulado.OraculoSimulado`).

  1. backtracking_poda      → exacto (con poda por cota superior)
  2. successive_halving     → divide y vencerás por rondas
  3. busqueda_coordenadas   → búsqueda local, una ranura a la vez
  (+) busqueda_aleatoria    → línea base para comparar

Todos devuelven un `Informe` con la mejor config, su precisión y el costo
medido en consultas (totales = pares pedidos; únicas = pares nuevos, que es
lo que cuesta GPU con caché).

Notación (igual que en el informe):
  R = número de ranuras, k = opciones por ranura, N = |C| = k^R,
  n = número de instancias, n0 = instancias de la primera ronda de SH.
"""

import math
import random
import time


# ─────────────────────────────────────────────────────────────────────
#  Medición de costo
# ─────────────────────────────────────────────────────────────────────


class Medidor:
    """Envuelve un oráculo y cuenta las consultas que hace un algoritmo.

    - totales: Σ |instancias| de cada llamada a evaluar (trabajo pedido).
    - unicas: pares (config, instancia) que no estaban en caché (costo GPU).
      Se lee del contador del simulado o del tamaño del caché del real.
    """

    def __init__(self, oraculo, instancias, semilla=1, temperatura=0.0):
        self.o = oraculo
        self.instancias = instancias
        self.semilla = semilla
        self.temperatura = temperatura
        self.totales = 0
        self.evaluaciones = 0
        self._unicas0 = self._unicas_oraculo()
        self.t0 = time.perf_counter()

    def _unicas_oraculo(self):
        c = getattr(self.o, "contador", None)
        if c is not None:
            return c.unicas
        return len(getattr(self.o, "cache", {}))

    @property
    def unicas(self):
        return self._unicas_oraculo() - self._unicas0

    @property
    def segundos(self):
        return time.perf_counter() - self.t0

    def precision(self, config, instancias=None):
        inst = self.instancias if instancias is None else instancias
        cfg = dict(config, temperatura=self.temperatura)
        self.totales += len(inst)
        self.evaluaciones += 1
        return self.o.evaluar(cfg, inst, semilla=self.semilla).precision


class Informe:
    """Resultado de un algoritmo (mejor config + costo + detalles)."""

    def __init__(self, nombre, config, precision, medidor, **detalles):
        self.nombre = nombre
        self.config = config
        self.precision = precision
        self.consultas_totales = medidor.totales
        self.consultas_unicas = medidor.unicas
        self.evaluaciones = medidor.evaluaciones
        self.segundos = medidor.segundos
        self.detalles = detalles

    def __repr__(self):
        return (f"{self.nombre}: {self.precision:.1%}  config={self.config}  "
                f"consultas={self.consultas_totales} (únicas {self.consultas_unicas})  "
                f"evals={self.evaluaciones}  {self.segundos:.3f}s")


def _ranuras_y_k(oraculo, ranuras=None, opciones=None):
    """Ranuras y número de opciones por ranura, del simulado o del real."""
    if ranuras is None:
        ranuras = list(getattr(oraculo, "ranuras", None)
                       or ["rol", "estrategia", "formato", "estilo", "cierre"])
    if opciones is None:
        if not hasattr(oraculo, "k"):
            raise ValueError("pasa `opciones` (int o dict ranura -> k) para este oráculo")
        opciones = {r: oraculo.k for r in ranuras}
    elif isinstance(opciones, int):
        opciones = {r: opciones for r in ranuras}
    return ranuras, opciones


# ─────────────────────────────────────────────────────────────────────
#  1. Backtracking con poda por cota superior (exacto)
# ─────────────────────────────────────────────────────────────────────


def backtracking_poda(oraculo, instancias, ranuras=None, opciones=None,
                      podar=True, cota_inicial=-1.0, semilla=1, temperatura=0.0):
    """Recorre el árbol de decisiones: nivel ℓ = elegir la opción de la ranura ℓ.

    En cada nodo hijo (un prefijo de la config) se evalúa el prefijo con las
    ranuras restantes AUSENTES. Esa precisión es una cota superior de todas
    las configs completas de ese subárbol (lema de la cota del prefijo), así
    que si no supera a la mejor encontrada, el subárbol se poda.

    Los hijos se recorren de mayor a menor cota (primero el más prometedor):
    así se encuentra pronto una buena solución y se poda más.

    Con podar=False es la búsqueda exhaustiva: solo evalúa las N hojas.

    Peor caso con poda (ninguna rama se descarta): se evalúan todos los nodos
    del árbol salvo la raíz, Σ_{ℓ=1..R} k^ℓ = k(k^R − 1)/(k − 1) prefijos,
    cada uno sobre n instancias → O(k^R · n).
    """
    ranuras, k = _ranuras_y_k(oraculo, ranuras, opciones)
    m = Medidor(oraculo, instancias, semilla, temperatura)
    R = len(ranuras)
    estado = {"mejor": cota_inicial, "config": None,
              "nodos": 0, "podados": 0, "hojas_podadas": 0, "hojas": 0}

    def hojas_bajo(nivel):  # hojas del subárbol de un nodo del nivel dado
        return math.prod(k[r] for r in ranuras[nivel:])

    if not podar:
        # Exhaustiva: N hojas × n instancias.
        def recorrer(prefijo, nivel):
            if nivel == R:
                estado["hojas"] += 1
                p = m.precision(prefijo)
                if p > estado["mejor"]:
                    estado["mejor"], estado["config"] = p, dict(prefijo)
                return
            r = ranuras[nivel]
            for o in range(k[r]):
                recorrer({**prefijo, r: o}, nivel + 1)

        recorrer({}, 0)
    else:
        def recorrer(prefijo, nivel):
            r = ranuras[nivel]
            hijos = []
            for o in range(k[r]):
                hijo = {**prefijo, r: o}
                estado["nodos"] += 1
                hijos.append((m.precision(hijo), o, hijo))
            hijos.sort(key=lambda t: -t[0])          # el más prometedor primero
            for cota, _, hijo in hijos:
                if nivel + 1 == R:                   # hoja: la cota es exacta
                    estado["hojas"] += 1
                    if cota > estado["mejor"]:
                        estado["mejor"], estado["config"] = cota, dict(hijo)
                elif cota <= estado["mejor"]:        # PODA
                    estado["podados"] += 1
                    estado["hojas_podadas"] += hojas_bajo(nivel + 1)
                else:
                    recorrer(hijo, nivel + 1)

        recorrer({}, 0)

    return Informe(
        "backtracking" + ("+poda" if podar else " (exhaustivo)"),
        estado["config"], estado["mejor"], m,
        nodos_evaluados=estado["nodos"] if podar else estado["hojas"],
        nodos_podados=estado["podados"], hojas_podadas=estado["hojas_podadas"],
        hojas_evaluadas=estado["hojas"],
        nodos_peor_caso=sum(math.prod(k[r] for r in ranuras[:l]) for l in range(1, R + 1)),
        N=hojas_bajo(0),
    )


# ─────────────────────────────────────────────────────────────────────
#  2. Successive Halving (divide y vencerás por rondas)
# ─────────────────────────────────────────────────────────────────────


def costo_teorico_sh(N, n0, n=None):
    """Σ_{r=0}^{⌈log2 N⌉−1} |C_r| · n_r, con |C_r| = ⌈N/2^r⌉ y n_r = n0·2^r.

    Si n (instancias disponibles) se da, n_r se topa en n. Cuando N es potencia
    de 2 y no hay tope, da exactamente N · n0 · log2 N.
    """
    total, vivos, r = 0, N, 0
    while vivos > 1:
        nr = n0 * 2 ** r if n is None else min(n0 * 2 ** r, n)
        total += vivos * nr
        vivos = math.ceil(vivos / 2)
        r += 1
    return total


def successive_halving(oraculo, instancias, configs, n0=2, semilla=1,
                       temperatura=0.0, mezclar=0):
    """Rondas r = 0, 1, ...: evaluar los |C_r| sobrevivientes en n_r = n0·2^r
    instancias (topado en n = len(instancias)), quedarse con la mitad mejor
    (⌈|C_r|/2⌉) y repetir hasta que quede una.

    Las instancias de la ronda r son un PREFIJO de las de la ronda r+1, así
    que con caché solo se pagan las nuevas (ver consultas_unicas).
    `mezclar` != 0 baraja las instancias con esa semilla antes de empezar.
    """
    inst = list(instancias)
    if mezclar:
        random.Random(mezclar).shuffle(inst)
    n = len(inst)
    m = Medidor(oraculo, inst, semilla, temperatura)
    vivos = [dict(c) for c in configs]
    N = len(vivos)
    rondas = []
    r = 0
    ultimo = {}
    while len(vivos) > 1:
        nr = min(n0 * 2 ** r, n)
        punt = [(m.precision(c, inst[:nr]), i, c) for i, c in enumerate(vivos)]
        punt.sort(key=lambda t: (-t[0], t[1]))      # empate: orden original
        rondas.append({"ronda": r, "candidatos": len(vivos), "n_r": nr,
                       "consultas_ronda": len(vivos) * nr, "mejor_ronda": punt[0][0]})
        vivos = [c for _, _, c in punt[: math.ceil(len(vivos) / 2)]]
        ultimo = {"precision_estimada": punt[0][0], "n_r": nr}
        r += 1
    ganador = vivos[0]
    # Precisión del ganador sobre TODAS las instancias (para comparar parejo).
    p_final = m.precision(ganador)
    return Informe("successive_halving", ganador, p_final, m, rondas=rondas,
                   N=N, n0=n0, costo_teorico=costo_teorico_sh(N, n0, n),
                   costo_teorico_sin_tope=costo_teorico_sh(N, n0), **ultimo)


# ─────────────────────────────────────────────────────────────────────
#  3. Búsqueda local por coordenadas
# ─────────────────────────────────────────────────────────────────────


def busqueda_coordenadas(oraculo, instancias, ranuras=None, opciones=None,
                         inicial=None, max_pasadas=10, semilla_inicio=0,
                         semilla=1, temperatura=0.0):
    """Fija R−1 ranuras y prueba todas las opciones de la restante; se queda
    con la mejor (solo si mejora estrictamente) y pasa a la siguiente ranura.
    Una pasada recorre las R ranuras. Para cuando una pasada no cambia nada
    (óptimo local: ningún cambio de UNA ranura mejora) o tras max_pasadas.

    Costo de una pasada: Σ_r (k_r − 1) evaluaciones nuevas → R(k−1)·n
    consultas; con I pasadas, O(I · R · k · n).
    """
    ranuras, k = _ranuras_y_k(oraculo, ranuras, opciones)
    m = Medidor(oraculo, instancias, semilla, temperatura)
    if inicial is None:
        rng = random.Random(semilla_inicio)
        inicial = {r: rng.randrange(k[r]) for r in ranuras}
    actual = {r: inicial[r] for r in ranuras}
    p_actual = m.precision(actual)
    trayectoria = [p_actual]
    pasadas = 0
    convergio = False
    for _ in range(max_pasadas):
        pasadas += 1
        cambio = False
        for r in ranuras:
            mejor_o, mejor_p = actual[r], p_actual
            for o in range(k[r]):
                if o == actual[r]:
                    continue
                p = m.precision({**actual, r: o})
                if p > mejor_p:
                    mejor_o, mejor_p = o, p
            if mejor_o != actual[r]:
                actual[r], p_actual, cambio = mejor_o, mejor_p, True
            trayectoria.append(p_actual)
        if not cambio:
            convergio = True
            break
    return Informe("coordenadas", dict(actual), p_actual, m, pasadas=pasadas,
                   convergio=convergio, inicial=inicial, trayectoria=trayectoria)


# ─────────────────────────────────────────────────────────────────────
#  Línea base
# ─────────────────────────────────────────────────────────────────────


def busqueda_aleatoria(oraculo, instancias, configs, evaluaciones=100, semilla_azar=0,
                       semilla=1, temperatura=0.0):
    """Sortea `evaluaciones` configs y se queda con la mejor. O(evals · n)."""
    rng = random.Random(semilla_azar)
    m = Medidor(oraculo, instancias, semilla, temperatura)
    mejor, mejor_p = None, -1.0
    for _ in range(evaluaciones):
        c = rng.choice(configs)
        p = m.precision(c)
        if p > mejor_p:
            mejor, mejor_p = dict(c), p
    return Informe("aleatoria", mejor, mejor_p, m)
