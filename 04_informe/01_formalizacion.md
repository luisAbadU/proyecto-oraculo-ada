# 1. Formalización del problema

> Borrador para el informe (sección 1). Vale 10 % de la nota.
> Los valores numéricos son los del repo del curso (`JuManoel/ADA-2026-2-GP01`); la estructura del problema es la del enunciado.

## 1.1 Escenario

Un modelo de lenguaje (en Colab: `Qwen3-1.7B` en una GPU T4) recibe una petición que trae restricciones verificables de formato ("responde en minúsculas", "exactamente 3 párrafos", "termina con la frase X"…). Antes de la petición se concatenan instrucciones tomadas de un catálogo fijo, organizado en **5 categorías (ranuras)**. Cada ranura ofrece **8 opciones**, y elegir una opción por ranura define una **configuración de prompt**.

Evaluar una configuración sobre una petición exige **generar texto en la GPU**, y eso es lo caro. El problema es encontrar una configuración buena gastando la menor cantidad posible de esas evaluaciones.

| Ranura (repo) | Superficie que afecta | Equivalente en el enunciado |
|---|---|---|
| `rol` | prefijo de la respuesta | Rol |
| `estrategia` | largo | Estrategia |
| `formato` | estructura (párrafos, viñetas) | Formato |
| `estilo` | caracteres (puntuación, mayúsculas) | — |
| `cierre` | sufijo; su opción limpia repite las restricciones | Verificación + Recordatorio |

## 1.2 Definiciones

- **Ranuras:** R = 5. Para cada ranura r, el conjunto de opciones es Oᵣ = {0, 1, …, k − 1} con **k = 8**.
- **Espacio de configuraciones:**
  C = O₁ × O₂ × O₃ × O₄ × O₅,  N = |C| = kᴿ = 8⁵ = **32 768**.
  En la variante con temperatura, T = {0.0, 0.3, 0.7} y C' = C × T, con |C'| = 3 · 8⁵ = **98 304**.
- **Instancias:** I = {i₁, …, iₙ} es la partición de búsqueda, con **n = 100**. Además hay una partición de validación V con |V| = 87 y un conjunto de prueba privado P, con el que califica la profesora y que incluye familias de restricciones nuevas.
- **Restricciones:** cada instancia i trae un conjunto Φ(i) ⊆ F de restricciones, donde F es el conjunto de familias de restricciones. En las particiones curadas, 2 ≤ |Φ(i)| ≤ 3 (2.5 en promedio).
- **Oráculo:** q : C × I → {0, 1}, donde

  q(c, i) = 1 ⟺ la respuesta del modelo al prompt armado con c e i cumple **todas** las restricciones de Φ(i).

  La puntuación es **todo-o-nada**: basta con que falle una restricción para que la instancia valga 0. Con temperatura 0 la generación es determinista, así que q es una función bien definida.
- **Consulta:** cada evaluación de un par (c, i) que no estaba en caché. Es la **unidad de costo** del proyecto (ver 1.5).
- **Precisión** de c sobre un conjunto S de instancias:

  Acc_S(c) = (1 / |S|) · Σ_{i ∈ S} q(c, i)

## 1.3 Tamaño de la entrada

El problema crece en dos direcciones independientes:

1. **N = |C| = kᴿ**, el número de configuraciones candidatas. Crece **polinomialmente** con k (para R fijo) y **exponencialmente** con R. En el proyecto, N = 32 768.
2. **n = |I|**, el número de instancias disponibles para medir cada configuración. En el proyecto, n = 100.

Por eso el tamaño de la entrada es el par **(N, n)**, o de forma equivalente la tripla (k, R, n). Todas las funciones de eficiencia T se expresan en esas variables, y en los experimentos se hace crecer cada una por separado.

## 1.4 Entrada, salida y objetivo

**Entrada:** ⟨C, I, q, B⟩
- C: el espacio de configuraciones (dado por k y R).
- I: las n instancias de búsqueda.
- q: acceso al oráculo **solo por consultas** (caja negra; no se conoce su forma interna).
- B ∈ ℕ: el presupuesto máximo de consultas.

**Salida:**
- Una asignación m : C → {0, 1, …, n}, donde mⱼ = m(cⱼ) es el número de instancias en las que se evaluó la configuración cⱼ.
- Una configuración ganadora c* ∈ C.

**Restricción de presupuesto:**

Σ_{j=1}^{N} mⱼ ≤ B

**Objetivo:** maximizar la precisión de la configuración elegida,

maximizar Acc_P(c*)  sujeto a  Σⱼ mⱼ ≤ B,

donde c* se elige usando solo los valores de q que se consultaron. Como P es privado, en la práctica se maximiza su estimador Acc_I(c*) y se usa V para comprobar que el resultado generaliza.

**Casos extremos:**
- Si B ≥ N · n, se puede evaluar todo: la búsqueda exhaustiva da el óptimo exacto sobre I.
- Si B < N · n, no se puede ver todo el espacio y hace falta una heurística que decida **dónde gastar** las consultas.

## 1.5 Por qué contar consultas

En el oráculo real, cada consulta es una generación de hasta 384 tokens en la T4. Medir una configuración sobre las 100 instancias toma unos 2–3 minutos, es decir, alrededor de **1.5 s por consulta** (estimación; se medirá en Colab). Todo lo demás que hace un algoritmo (comparar precisiones, ordenar, actualizar el mejor) cuesta O(1) por consulta, o menos. La consulta domina el tiempo, así que contar consultas equivale, salvo una constante, a medir tiempo de GPU.

| Estrategia | Consultas | Tiempo de GPU estimado (1.5 s c/u) |
|---|---|---|
| Exhaustiva: N · n = 32 768 × 100 | 3 276 800 | ≈ 57 días |
| Successive Halving con n₀ = 2: N · n₀ · log₂N = 32 768 × 2 × 15 | 983 040 | ≈ 17 días |
| Una pasada de coordenadas: R · k · n = 5 × 8 × 100 | 4 000 | ≈ 1.7 horas |

Esta tabla es la motivación del proyecto: la búsqueda exacta es inviable en Colab, y hay que demostrar qué se pierde al usar una heurística.

**El caché del oráculo:** la clave del caché es (modelo, config, instancia, semilla). Repetir una consulta ya hecha no cuesta GPU. Por eso se cuentan dos cosas:
- **consultas totales:** pares pedidos (mide el trabajo del algoritmo);
- **consultas únicas:** pares nuevos (mide el costo real de GPU).

## 1.6 Observaciones que usan los algoritmos

1. **Todo-o-nada y ruido de muestreo.** Para una configuración fija, q(c, i) sobre instancias tomadas al azar se comporta como una variable de Bernoulli con parámetro p = Acc(c). El error estándar de estimar p con m instancias es √(p(1 − p)/m):
   - con p = 0.24 y m = 100, el error estándar es ≈ 4.3 puntos;
   - con p = 0.05 y m = 10, la probabilidad de ver **0.0** aunque la configuración no sea mala es 0.95¹⁰ ≈ 60 %.

   Por eso, con pocas instancias, muchas configuraciones "parecen iguales". Elegir cuántas instancias usar es parte del problema, y es justo lo que decide un esquema de reparto de presupuesto (uniforme vs. adaptativo).
2. **Ranuras ausentes.** El oráculo real acepta configuraciones parciales: una ranura que no está en el diccionario no agrega texto al prompt. Eso permite evaluar un **prefijo** de la configuración, que es la base de la cota superior del backtracking.
3. **No separabilidad.** Las ranuras actúan sobre superficies que se solapan a medias, así que el efecto de una opción depende de las demás. Por eso optimizar ranura por ranura puede quedar atrapado en óptimos locales (análisis en la sección de búsqueda por coordenadas).

## 1.7 Oráculo simulado (para los experimentos)

El enunciado pide medir tiempos con instancias sintéticas de tamaño creciente, y eso no requiere el modelo real. Para eso está `02_codigo/oraculo_simulado.py`, que tiene la **misma interfaz** que el oráculo del repo (`evaluar`, `validar`, `Resultado` con `precision`, `trazas` y `n`) pero responde al instante y de forma reproducible.

**Cómo funciona:**
- R ranuras con k opciones; una sola es "limpia" por ranura, y no está en el mismo índice en todas.
- Cada ranura daña una superficie de familias de restricciones y, más suave, la superficie vecina.
- Hay interacciones entre ranuras (compensaciones y amplificaciones), así que el problema no es separable.
- El "modelo" falla algunas instancias aun con la mejor configuración, lo que fija un techo.
- Se puede variar k, R y n para generar instancias de tamaño creciente.

**Calibración** (promedio sobre 8 semillas, con k = 8, R = 5, n = 100):

| Medida | Simulado | Repo (README) |
|---|---|---|
| Techo (todas las opciones limpias) | 25.9 % | ≈ 24 % |
| Configuración al azar (promedio) | 3.1 % | < 5 % |
| Búsqueda por coordenadas que queda en un óptimo local (200 arranques al azar) | 7 % | — |

**Lema (cota del prefijo).** En el simulador, sea c una configuración completa y c|ₗ su prefijo con las primeras ℓ ranuras (las demás ausentes). Entonces Acc_S(c|ₗ) ≥ Acc_S(c) para todo S.

*Idea de la prueba:* una instancia falla si alguna de sus restricciones falla por el modelo o por el daño de alguna ranura asignada. Una ranura ausente no hace daño, y las interacciones del simulador solo modifican el daño de la ranura **posterior** del par, nunca el de una ranura ya asignada. Al extender el prefijo, el conjunto de instancias que fallan solo puede crecer, así que la precisión no sube. ∎

Este lema justifica la poda del backtracking: si Acc(c|ₗ) ≤ mejor precisión encontrada hasta ahora, ninguna completación de c|ₗ puede superarla. En el oráculo real la propiedad **no está garantizada** (por ejemplo, la opción limpia de `cierre` podría ayudar), así que allá la cota se usa como heurística. Esto se discute en la sección del backtracking.
