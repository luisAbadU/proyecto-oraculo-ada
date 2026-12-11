# ═════════════════════════════════════════════════════════════════════
#  SUSTENTACIÓN · Luis Miguel Abad Hernández · Proyecto Oráculo
#  Pegar en una celda NUEVA del notebook proyecto_oraculo.ipynb,
#  DESPUÉS de correr las celdas que crean `oraculo` y `busqueda`.
# ═════════════════════════════════════════════════════════════════════
import math, random, time

RANURAS = ["rol", "estrategia", "formato", "estilo", "cierre"]
K = 8                                   # índices 0..7
TEMPS = [0.0, 0.3, 0.7]
try:                                    # oráculo REAL del curso (Colab + GPU)
    INST = busqueda                     # las 100 instancias de búsqueda
    MODO = "oráculo REAL (Colab)"
except NameError:                       # respaldo: portátil sin Colab → simulador propio
    import os, sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "02_codigo"))
    from oraculo_simulado import OraculoSimulado
    oraculo = OraculoSimulado(semilla=0)
    INST = oraculo.busqueda
    MODO = "oráculo SIMULADO (respaldo, sin GPU)"
print("Usando:", MODO, "·", len(INST), "instancias de búsqueda")
SEMILLA = 1

# ---- límites para que alcance el tiempo de la sustentación ----------
N_COTA = 4          # instancias para evaluar las cotas (rápido); la final usa las 100
MAX_EVALS = 15      # tope de evaluaciones (el árbol siempre llega al menos a una hoja)

_evals = {"n": 0}
def acc(config, m=None):
    """Precisión de una config (completa o parcial) sobre las primeras m instancias."""
    _evals["n"] += 1
    inst = INST if m is None else INST[:m]
    cfg = dict(config); cfg.setdefault("temperatura", 0.0)   # el oráculo exige temperatura
    return oraculo.evaluar(cfg, inst, semilla=SEMILLA).precision

def mostrar(nombre, cfg, t0):
    p = acc(cfg)                        # precisión FINAL sobre las 100
    print("═" * 60)
    print(f"Luis Miguel Abad Hernández · {nombre}")
    print("configuración:", {r: cfg[r] for r in RANURAS + (['temperatura'] if 'temperatura' in cfg else [])})
    print(f"precisión sobre las 100 instancias de búsqueda: {p:.1%}")
    print(f"evaluaciones: {_evals['n']}   tiempo: {(time.time()-t0)/60:.1f} min")
    print("═" * 60)
    return p

# ═════════════════════════════════════════════════════════════════════
#  PARTE INDIVIDUAL · Variante 3 · Backtracking con temperatura
#  Árbol: rol → estrategia → formato → estilo → cierre → temperatura
#  (la temperatura es una decisión más: el espacio se triplica, 98 304).
#  ÚNICA FUNCIÓN QUE CAMBIA: elegir_opciones(prefijo, categoria, regla)
# ═════════════════════════════════════════════════════════════════════
CATEGORIAS = RANURAS + ["temperatura"]
OPCIONES = {**{r: list(range(K)) for r in RANURAS}, "temperatura": TEMPS}

def cota(prefijo):
    """Cota optimista: evaluar el prefijo (ranuras sin elegir = ausentes)."""
    return acc(prefijo, N_COTA)

def elegir_opciones(prefijo, categoria, regla, grupo=None):
    """Elige qué opciones de `categoria` expande el árbol, ordenadas por cota.
       regla 1 y 3: todas (ordenadas de mayor a menor cota; la poda corta).
       regla 2: solo las DOS de mejor cota.
       regla 3: en la primera categoría, solo los índices del `grupo`."""
    ops = OPCIONES[categoria]
    if regla == 3 and categoria == CATEGORIAS[0] and grupo is not None:
        ops = [o for o in ops if o in grupo]
    hijos = sorted(((cota({**prefijo, categoria: o}), o) for o in ops), key=lambda t: -t[0])
    if regla == 2:
        hijos = hijos[:2]
    return hijos

def backtracking(regla, grupo=None):
    mejor = {"p": -1.0, "c": None}
    def expandir(prefijo, nivel):
        if _evals["n"] >= MAX_EVALS and mejor["c"] is not None:
            return
        cat = CATEGORIAS[nivel]
        for u, o in elegir_opciones(prefijo, cat, regla, grupo):
            hijo = {**prefijo, cat: o}
            if nivel + 1 == len(CATEGORIAS):          # hoja
                if u > mejor["p"]:
                    mejor["p"], mejor["c"] = u, hijo
            elif u > mejor["p"]:                      # si no, PODA
                expandir(hijo, nivel + 1)
    expandir({}, 0)
    return mejor["c"]

def mejora_una_ranura(c):
    """Regla 1: cambiar UNA ranura (temperatura incluida) mientras la precisión suba."""
    p = acc(c, N_COTA); cambio = True; tope = _evals["n"] + MAX_EVALS
    while cambio and _evals["n"] < tope:
        cambio = False
        for cat in CATEGORIAS:
            for o in OPCIONES[cat]:
                if o == c[cat]: continue
                q = acc({**c, cat: o}, N_COTA)
                if q > p:
                    c, p, cambio = {**c, cat: o}, q, True
    return c

def correr_individual(regla):
    _evals["n"] = 0; t0 = time.time()
    if regla == 1:
        c = mejora_una_ranura(backtracking(1))
    elif regla == 2:
        c = backtracking(2)
    else:
        a = backtracking(3, grupo=[0, 1, 2, 3]); _evals["n"] = 0
        b = backtracking(3, grupo=[4, 5, 6, 7])
        c = max([a, b], key=lambda x: acc(x, N_COTA))
    return mostrar(f"Backtracking con temperatura · regla {regla}", c, t0)

# ─────────── EJECUCIÓN: una regla a la vez (descomenta la que toque) ───────────
correr_individual(1)
# correr_individual(2)
# correr_individual(3)
