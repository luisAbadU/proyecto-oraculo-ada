"""
oraculo_simulado.py — Proyecto Oráculo (ADA 2026-2)

Un oráculo SINTÉTICO con la misma interfaz que `oraculo.Oraculo` del repo,
pero sin GPU: responde al instante y es reproducible. Sirve para:

  1. Probar los algoritmos de búsqueda antes de gastar GPU en Colab.
  2. Generar instancias de tamaño creciente (k opciones, R ranuras, n
     instancias) y medir tiempo y consultas contra la T(n) teórica.

Modelo del simulador (imita la estructura descrita en el repo)
--------------------------------------------------------------
- Hay R ranuras; cada ranura tiene k opciones y UNA sola es "limpia".
- Cada ranura ataca una "superficie" de la respuesta (prefijo, largo,
  estructura, caracteres, sufijo). Cada superficie agrupa varias familias de
  restricciones. Una opción no limpia rompe con cierta intensidad las familias
  de su superficie y, más suave, las de la superficie vecina (solape parcial).
- Cada instancia trae 2–3 restricciones (familias), como las particiones
  curadas del repo, y se puntúa TODO-O-NADA.
- Aun con la config perfecta el "modelo" falla algunas instancias: eso fija
  un techo cercano al 24 % que reporta el repo.
- Interacciones entre ranuras:
    * compensación: una opción de una ranura anterior anula el daño de una
      opción de una ranura posterior;
    * amplificación: un par de opciones rompe algo que ninguna rompe sola.
  Las dos solo tocan el daño de la ranura POSTERIOR; por eso evaluar un
  prefijo (ranuras sin asignar = vacías) es una cota superior válida
  (ver `cota_superior` y la prueba en el informe).

Contador de consultas
---------------------
`contador.totales` suma 1 por cada par (config, instancia) que se pide.
`contador.unicas` suma solo los pares que no estaban en caché: es lo que
costaría en GPU con el oráculo real (que también cachea).

Uso
---
    from oraculo_simulado import OraculoSimulado

    o = OraculoSimulado(k=8, R=5, n_busqueda=100, n_validacion=87, semilla=0)
    r = o.evaluar({"rol": 5, "estrategia": 2, ...}, o.busqueda)
    r.precision, r.trazas, r.n
    o.contador.unicas
"""

import hashlib
import itertools
import random

RANURAS_REPO = ["rol", "estrategia", "formato", "estilo", "cierre"]
SUPERFICIES_REPO = ["PREFIJO", "LARGO", "ESTRUCTURA", "CARACTERES", "SUFIJO"]


# ─────────────────────────────────────────────────────────────────────
#  Utilidades
# ─────────────────────────────────────────────────────────────────────


def _u(*partes):
    """Número pseudoaleatorio en [0, 1) determinista a partir de las partes.

    Se usa en lugar de `random` para que el resultado de una consulta no
    dependa del orden en que se hacen (como el decode greedy del real).
    """
    h = hashlib.blake2b("|".join(map(str, partes)).encode(), digest_size=8)
    return int.from_bytes(h.digest(), "big") / 2**64


def nombres_ranuras(R):
    """Nombres de las ranuras: los del repo si R <= 5, si no r0, r1, ..."""
    if R <= len(RANURAS_REPO):
        return RANURAS_REPO[:R]
    return [f"r{i}" for i in range(R)]


def espacio(k=8, R=5, temperaturas=(0.0,)):
    """Producto cartesiano de las opciones: k^R × |temperaturas| configs."""
    ranuras = nombres_ranuras(R)
    return [
        dict(zip(ranuras, combo), temperatura=t)
        for *combo, t in itertools.product(*[range(k)] * R, temperaturas)
    ]


class Resultado:
    """Igual que el del repo: precisión, trazas de fallos y tamaño del lote."""

    def __init__(self, precision, trazas, n):
        self.precision = precision
        self.trazas = trazas
        self.n = n

    def __repr__(self):
        return f"Resultado(precision={self.precision:.1%}, fallos={len(self.trazas)}/{self.n})"


class Contador:
    """Cuenta consultas al oráculo. Es la medida de costo del proyecto."""

    def __init__(self):
        self.reiniciar()

    def reiniciar(self):
        self.totales = 0   # pares (config, instancia) pedidos
        self.unicas = 0    # pares nuevos (no estaban en caché) = costo GPU
        self.llamadas = 0  # llamadas a evaluar()

    def __repr__(self):
        return f"Contador(totales={self.totales}, unicas={self.unicas}, llamadas={self.llamadas})"


# ─────────────────────────────────────────────────────────────────────
#  El oráculo simulado
# ─────────────────────────────────────────────────────────────────────


class OraculoSimulado:
    """Oráculo sintético con la interfaz de `oraculo.Oraculo`.

    Parameters
    ----------
    k : opciones por ranura (repo: 8).
    R : número de ranuras (repo: 5).
    n_busqueda, n_validacion : tamaños de las particiones (repo: 100 y 87).
    familias_por_superficie : familias de restricciones por superficie.
    restricciones : posibles números de restricciones por instancia.
    p_modelo : rango de la probabilidad de que el "modelo" cumpla una
        familia aun con la config perfecta (fija el techo).
    n_compensaciones, n_amplificaciones : interacciones entre ranuras.
    semilla : fija TODO el escenario (catálogo, daños, instancias).
    """

    def __init__(
        self, k=8, R=5, n_busqueda=100, n_validacion=87,
        familias_por_superficie=5, restricciones=(2, 3),
        p_modelo=(0.42, 0.78), n_compensaciones=2, n_amplificaciones=3,
        semilla=0,
    ):
        if k < 2 or R < 1:
            raise ValueError("se necesita k >= 2 y R >= 1")
        self.k, self.R, self.semilla = k, R, semilla
        rng = random.Random(semilla)

        self.ranuras = nombres_ranuras(R)
        self.superficies = (
            SUPERFICIES_REPO[:R] if R <= len(SUPERFICIES_REPO)
            else [f"S{i}" for i in range(R)]
        )

        # Familias de restricciones, agrupadas por superficie.
        self.familias = []
        self.superficie_de = {}
        for s in self.superficies:
            for j in range(familias_por_superficie):
                f = f"{s.lower()}:{j}"
                self.familias.append(f)
                self.superficie_de[f] = s
        # Probabilidad base de que el modelo cumpla cada familia.
        self.p_base = {f: rng.uniform(*p_modelo) for f in self.familias}

        # Opción limpia: un índice por ranura, no todos iguales.
        self.limpia = {r: rng.randrange(k) for r in self.ranuras}
        if R > 1 and len(set(self.limpia.values())) == 1:
            r0 = self.ranuras[0]
            self.limpia[r0] = (self.limpia[r0] + 1) % k

        # Daño de cada opción: intensidad por familia en [0, 1].
        #   limpia → 0; una "pesada" por ranura; el resto "medias".
        self.dano = {}   # (ranura, opcion) -> {familia: intensidad}
        self.tipo = {}   # (ranura, opcion) -> "limpia" | "pesada" | "media"
        for idx, r in enumerate(self.ranuras):
            no_limpias = [o for o in range(k) if o != self.limpia[r]]
            pesada = rng.choice(no_limpias)
            propia = [f for f in self.familias if self.superficie_de[f] == self.superficies[idx]]
            vecina = [
                f for f in self.familias
                if self.superficie_de[f] == self.superficies[(idx + 1) % R]
            ] if R > 1 else []
            for o in range(k):
                if o == self.limpia[r]:
                    self.dano[(r, o)], self.tipo[(r, o)] = {}, "limpia"
                    continue
                es_pesada = o == pesada
                d = {}
                for f in propia:
                    if rng.random() < (1.0 if es_pesada else 0.75):
                        d[f] = rng.uniform(0.85, 1.0) if es_pesada else rng.uniform(0.55, 0.9)
                for f in vecina:
                    if rng.random() < (0.6 if es_pesada else 0.35):
                        d[f] = rng.uniform(0.4, 0.8)
                if not d:  # toda opción no limpia hace algún daño
                    d[rng.choice(propia)] = rng.uniform(0.3, 0.6)
                self.dano[(r, o)] = d
                self.tipo[(r, o)] = "pesada" if es_pesada else "media"

        # Interacciones (solo entre ranuras i < j; afectan el daño de j).
        self.compensa = set()     # (ri, oi, rj, oj): oi anula el daño de oj
        self.amplifica = {}       # (ri, oi, rj, oj) -> {familia: intensidad}
        if R > 1:
            for _ in range(n_compensaciones):
                i, j = sorted(rng.sample(range(R), 2))
                ri, rj = self.ranuras[i], self.ranuras[j]
                oi = rng.choice([o for o in range(k) if o != self.limpia[ri]])
                oj = rng.choice([o for o in range(k) if o != self.limpia[rj]])
                self.compensa.add((ri, oi, rj, oj))
            for _ in range(n_amplificaciones):
                i, j = sorted(rng.sample(range(R), 2))
                ri, rj = self.ranuras[i], self.ranuras[j]
                oi = rng.choice([o for o in range(k) if o != self.limpia[ri]])
                oj = rng.choice([o for o in range(k) if o != self.limpia[rj]])
                fams = rng.sample(self.familias, 2)
                self.amplifica[(ri, oi, rj, oj)] = {f: rng.uniform(0.4, 0.8) for f in fams}

        # Instancias sintéticas.
        total = n_busqueda + n_validacion
        instancias = []
        for i in range(total):
            m = rng.choice(restricciones)
            instancias.append({
                "id": f"sim-{semilla}-{i}",
                "ids": rng.sample(self.familias, min(m, len(self.familias))),
                "split": "busqueda" if i < n_busqueda else "validacion",
            })
        self.busqueda = [x for x in instancias if x["split"] == "busqueda"]
        self.validacion = [x for x in instancias if x["split"] == "validacion"]
        self.datos = self.busqueda

        self.cache = {}
        self.contador = Contador()

    # ---- consulta ----------------------------------------------------

    def _clave_config(self, config):
        return tuple((r, config[r]) for r in self.ranuras if r in config) + (
            ("temperatura", config.get("temperatura", 0.0)),
        )

    def _dano_efectivo(self, config):
        """Daño de cada ranura asignada, ya con las interacciones aplicadas.

        Devuelve una lista de (ranura, {familia: intensidad}). Una ranura
        ausente del dict no aporta daño (igual que en el oráculo real, donde
        una ranura ausente no pega texto).
        """
        asignadas = [r for r in self.ranuras if r in config]
        efectivo = []
        for j, rj in enumerate(asignadas):
            oj = config[rj]
            d = dict(self.dano[(rj, oj)])
            for ri in asignadas[:j]:
                oi = config[ri]
                if (ri, oi, rj, oj) in self.compensa:
                    d = {}
                extra = self.amplifica.get((ri, oi, rj, oj))
                if extra:
                    for f, v in extra.items():
                        d[f] = max(d.get(f, 0.0), v)
            efectivo.append((rj, d))
        return efectivo

    def _consultar(self, config, efectivo, instancia, semilla):
        """Una consulta: ¿la respuesta cumple TODAS las restricciones?

        Devuelve (1, None) o (0, familia_que_fallo).
        """
        iid = instancia["id"]
        for f in instancia["ids"]:
            # 1) el modelo, aun con la mejor config, puede fallar la familia
            if _u(self.semilla, "base", iid, f) >= self.p_base[f]:
                return 0, f
            # 2) alguna opción elegida la rompe
            for r, d in efectivo:
                v = d.get(f)
                if v and _u(self.semilla, "dano", iid, f, r, config[r]) < v:
                    return 0, f
        # 3) temperatura > 0: ruido de muestreo
        t = config.get("temperatura", 0.0)
        if t > 0 and _u(self.semilla, "temp", iid, semilla, self._clave_config(config)) < 0.5 * t:
            return 0, instancia["ids"][0]
        return 1, None

    def evaluar(self, config, instancias=None, semilla=1, **_):
        """Misma firma que `Oraculo.evaluar` del repo."""
        if instancias is None:
            instancias = self.datos
        clave_c = self._clave_config(config)
        efectivo = self._dano_efectivo(config)
        aciertos, trazas = 0, []
        self.contador.llamadas += 1
        for x in instancias:
            self.contador.totales += 1
            clave = (clave_c, x["id"], semilla)
            res = self.cache.get(clave)
            if res is None:
                self.contador.unicas += 1
                res = self._consultar(config, efectivo, x, semilla)
                self.cache[clave] = res
            ok, violo = res
            aciertos += ok
            if not ok:
                trazas.append({"id": x["id"], "violo": violo, "salida": None})
        n = len(instancias)
        return Resultado(aciertos / n if n else 0.0, trazas, n)

    def validar(self, config, n=None, semilla=1, imprimir=False):
        conjunto = self.validacion if n is None else self.validacion[:n]
        r = self.evaluar(config, conjunto, semilla=semilla)
        if imprimir:
            print(f"validación: {r.precision:.1%}  ({r.n} inst)")
        return r

    # ---- ayudas para los algoritmos ----------------------------------

    def cota_superior(self, prefijo, instancias=None, semilla=1):
        """Cota optimista de un nodo del árbol: evaluar solo el prefijo.

        Las ranuras sin asignar no aportan daño, y las interacciones solo
        modifican el daño de la ranura posterior, así que asignar más
        ranuras nunca sube la precisión: Acc(prefijo) >= Acc(cualquier
        completación). Cuesta consultas como cualquier evaluación.
        """
        return self.evaluar(prefijo, instancias, semilla=semilla).precision

    def espacio(self, temperaturas=(0.0,)):
        return espacio(self.k, self.R, temperaturas)

    @property
    def n_configs(self):
        return self.k ** self.R

    # ---- solo para pruebas e informe (los algoritmos NO deben usarlo) --

    def _optimo(self):
        """Config con todas las opciones limpias (techo del simulador)."""
        return dict(self.limpia, temperatura=0.0)

    def reiniciar(self, cache=True):
        """Pone el contador en cero (y opcionalmente vacía el caché)."""
        self.contador.reiniciar()
        if cache:
            self.cache = {}
