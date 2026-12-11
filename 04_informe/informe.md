---
title: "Proyecto Oráculo: búsqueda algorítmica y optimización bajo presupuesto limitado para la configuración de prompts"
subtitle: "Análisis y Diseño de Algoritmos · 2026-2 · Informe técnico"
author: "Luis Miguel Abad Hernández"
date: "11 de diciembre de 2026"
lang: es
documentclass: article
geometry: "margin=2.4cm"
fontsize: 11pt
mainfont: "DejaVu Serif"
sansfont: "DejaVu Sans"
monofont: "DejaVu Sans Mono"
linestretch: 1.12
toc: true
toc-depth: 2
numbersections: true
colorlinks: true
header-includes:
  - \usepackage{amsmath,amssymb,amsthm}
  - \usepackage{float}
  - \floatplacement{figure}{H}
  - \newtheorem{teorema}{Teorema}
  - \newtheorem{lema}{Lema}
  - \newtheorem{corolario}{Corolario}
  - \theoremstyle{definition}
  - \newtheorem{definicion}{Definición}
  - \renewcommand{\proofname}{Demostración}
  - \usepackage{fancyvrb}
  - \fvset{fontsize=\small}
  - \RecustomVerbatimEnvironment{verbatim}{Verbatim}{fontsize=\small}
---

\newpage

# Resumen

En este proyecto trabajé el problema de escoger una configuración de prompt: una instrucción por cada una de $R = 5$ categorías, con $k = 8$ opciones en cada una, lo que da $N = 8^5 = 32\,768$ configuraciones posibles. La idea es encontrar la que haga que un modelo de lenguaje acierte más veces sobre $n = 100$ instancias con restricciones verificables. El problema es que cada prueba (una consulta, es decir, un par configuración–instancia) es cara.

Primero formalicé el problema con un presupuesto de consultas $B$. Después implementé y analicé tres algoritmos: backtracking con poda por cota superior, que es exacto; Successive Halving, que va eliminando la mitad de las candidatas por rondas; y búsqueda local por coordenadas. Para cada uno deduje paso a paso su función de eficiencia. También demostré que el problema es NP-difícil con una reducción desde Cobertura Máxima y reuní las cotas de aproximación que se pueden demostrar o citar. Al final construí un oráculo sintético propio y medí tiempo y número de consultas con 6 o 7 tamaños de entrada. Las consultas medidas dieron exactamente lo que predicen las fórmulas, y el tiempo creció en línea recta con ellas ($R^2 \ge 0.998$).

La tabla resume lo que encontré:

| Algoritmo | Función de eficiencia (consultas) | Caso del proyecto | Garantía |
|---|---|---|---|
| Backtracking exhaustivo | $T(N,n) = N\cdot n$ | $3\,276\,800$ | óptimo exacto |
| Backtracking con poda (peor caso) | $n\sum_{\ell=1}^{R}k^\ell = \Theta(k^R n)$ | $3\,744\,800$ | óptimo exacto |
| Successive Halving | $N\, n_0 \log_2 N$ | $983\,040$ ($n_0=2$) | prob. de error $\le 3\log_2 N\, e^{-B/(8H_2\log_2 N)}$ |
| Coordenadas ($I$ pasadas) | $(1 + I\,R(k-1))\,n$ | $3\,600$ por pasada | óptimo local; $\ge \tfrac12$ OPT en la clase de cobertura |

# Introducción y fuentes

Un sistema conversacional tiene que responder peticiones con reglas estrictas de formato, como "responde en minúsculas", "exactamente tres párrafos" o "termina con la frase X". Para no tener que reentrenar el modelo, antes de la petición se le pega un texto con instrucciones sacadas de un catálogo organizado por categorías. Cada combinación de una opción por categoría es una configuración candidata. Probar una configuración en una petición obliga a generar texto en GPU, así que lo que se busca es una buena configuración gastando la menor cantidad posible de consultas.

Sobre las fuentes: la estructura del problema y los algoritmos que había que analizar vienen del enunciado del curso. Los números (5 categorías, 8 opciones por categoría, 100 instancias de búsqueda, 2 o 3 restricciones por instancia, un techo de precisión cercano al 24 % y menos del 5 % para una configuración al azar) los tomé como datos de consulta del repositorio que indicó la profesora (`github.com/JuManoel/ADA-2026-2-GP01`). Todo el código de este trabajo es mío: el oráculo sintético, los algoritmos, las pruebas y los experimentos. No ejecuté ni copié código de ese repositorio.

# Formalización del problema

## La idea en palabras

Tengo un catálogo de instrucciones dividido en 5 categorías (rol, estrategia, formato, estilo y cierre), y cada categoría tiene 8 opciones. Una **configuración** es escoger una opción de cada categoría, por ejemplo: rol 3, estrategia 1, formato 0, estilo 6, cierre 2.

Para saber si una configuración es buena, la pruebo en peticiones de ejemplo, que llamo **instancias**. Cada prueba de una configuración en una instancia es una **consulta**, y da 1 si el modelo cumplió todas las reglas de esa instancia o 0 si falló alguna. Quiero encontrar la configuración que más aciertos tenga, gastando pocas consultas, porque cada una cuesta tiempo de GPU.

## Los símbolos que uso

| Símbolo | Qué significa | Valor en el proyecto |
|---|---|---|
| $R$ | número de categorías | 5 |
| $k$ | opciones por categoría | 8 |
| $C$ | el conjunto de todas las configuraciones | — |
| $N = \lvert C\rvert$ | cuántas configuraciones hay | $8^5 = 32\,768$ |
| $I$ | las instancias de prueba | — |
| $n$ | cuántas instancias hay | 100 |
| $q(c,i)$ | resultado de probar la configuración $c$ en la instancia $i$ | 1 o 0 |
| $B$ | presupuesto: máximo de consultas que puedo gastar | — |

¿Por qué $N = 8^5$? Porque escojo 5 veces, y cada vez tengo 8 opciones: $8 \times 8 \times 8 \times 8 \times 8 = 32\,768$. Si se agrega la temperatura como sexta decisión con 3 niveles, serían $3 \cdot 8^5 = 98\,304$.

La **precisión** de una configuración es el porcentaje de instancias en las que acierta:
$$\mathrm{Acc}(c) = \frac{\text{número de aciertos de } c}{n} = \frac{1}{n}\sum_{i\in I} q(c,i).$$
Por ejemplo, si acierta 24 de las 100 instancias, su precisión es 24 %. Cuando la mido solo en un grupo $S$ de instancias escribo $\mathrm{Acc}_S(c)$, y $\mathrm{Acc}_I(c)$ cuando uso todas.

## Tamaño de la entrada

El problema se vuelve más difícil por dos lados: si hay más configuraciones ($N$) o si hay más instancias ($n$). Por eso el tamaño de la entrada es el par $(N, n)$.

Algo importante: como $N = k^R$, si agrego opciones ($k$) el problema crece de forma polinomial, pero si agrego categorías ($R$) crece de forma exponencial. Con una categoría más serían $8^6 = 262\,144$ configuraciones, ocho veces más.

## Entrada, salida y objetivo

- **Entrada:** las configuraciones $C$, las instancias $I$, la posibilidad de hacer consultas $q$ (sin saber cómo funciona el modelo por dentro, solo viendo el 1 o el 0) y el presupuesto $B$.
- **Salida:** la configuración ganadora $c^{*}$ y, para cada configuración $c_j$, cuántas instancias gasté en ella ($m_j$).
- **Objetivo:** que la ganadora tenga la mayor precisión posible sin pasarme del presupuesto:
$$\text{maximizar } \mathrm{Acc}(c^{*}) \quad \text{sin pasarse de } B: \quad m_1 + m_2 + \dots + m_N \le B.$$

Si el presupuesto alcanza para probar todo ($B \ge N\cdot n$), basta con probar todas y escoger la mejor. Si no alcanza, toca decidir en qué configuraciones vale la pena gastar consultas, y para eso sirven los algoritmos de las secciones 5 a 7.

## Por qué cuento consultas y no segundos

Cada consulta es una generación de texto en GPU, y eso toma segundos (yo estimé unos 1.5 s). Lo demás que hace un algoritmo, como comparar números o guardar el mejor, es casi instantáneo. Por eso contar consultas es prácticamente lo mismo que medir el tiempo de GPU. Con esa estimación:

| Estrategia | Consultas | Tiempo estimado (1.5 s c/u) |
|---|---|---|
| Probar todo: $N\cdot n$ | $3\,276\,800$ | $\approx 57$ días |
| Successive Halving ($n_0=2$): $N n_0 \log_2 N$ | $983\,040$ | $\approx 17$ días |
| Una pasada de coordenadas: $(1+R(k-1))\,n$ | $3\,600$ | $\approx 1.5$ horas |

Si el oráculo guarda las respuestas (caché), repetir una consulta no gasta GPU. Por eso medí dos cosas: consultas totales (todo lo que pidió el algoritmo) y consultas únicas (solo las nuevas, que son el costo real).

## Un detalle: el todo-o-nada hace ruido

Como cada instancia vale 1 o 0, probar una configuración con pocas instancias da resultados engañosos. Por ejemplo, una configuración que acierta el 5 % de las veces, probada en solo 10 instancias, saca 0 aciertos el 60 % de las veces ($0.95^{10} \approx 0.60$). Es decir, con pocas instancias muchas configuraciones parecen iguales aunque no lo sean. Por eso decidir cuántas instancias darle a cada configuración también hace parte del problema.

# Oráculo sintético y modelo de costo

El enunciado pide medir tiempos con instancias sintéticas de tamaño creciente. Para eso programé mi propio oráculo (`02_codigo/oraculo_simulado.py`). Responde al instante, siempre da el mismo resultado para la misma consulta y deja cambiar $k$, $R$ y $n$. Funciona así:

- Cada ranura tiene $k$ opciones y solo una es "limpia". Esa opción limpia no está en el mismo índice en todas las ranuras.
- Cada ranura daña una *superficie* de la respuesta (prefijo, largo, estructura, caracteres, sufijo) que agrupa varias familias de restricciones; una opción no limpia rompe con cierta probabilidad las familias de su superficie y, más suave, las de la superficie vecina (solape parcial).
- Hay interacciones entre ranuras. En las *compensaciones*, una opción anula el daño de otra que va después; en las *amplificaciones*, un par de opciones rompe algo que ninguna rompe por separado. Con esto el problema deja de ser separable.
- El "modelo" falla algunas instancias aun con la mejor configuración, lo que fija un techo.
- Cada llamada suma en un contador de consultas totales y únicas.

Ajusté el simulador para que se pareciera a los datos de consulta. En promedio sobre 8 escenarios ($k=8$, $R=5$, $n=100$), la mejor configuración acierta el $25.9\,\%$ (el repositorio dice $\approx 24\,\%$) y una al azar el $3.1\,\%$ (el repositorio dice menos del $5\,\%$). Además escribí 16 pruebas automáticas (`test_oraculo_simulado.py` y `test_algoritmos.py`) que revisan el tamaño del espacio, la calibración, el contador, que los resultados se repitan y que los algoritmos den la respuesta correcta.

\begin{lema}[cota del prefijo]
Sea $c$ una configuración completa y $c|_\ell$ su prefijo con las ranuras $1,\dots,\ell$ asignadas y las demás ausentes. En el oráculo sintético, $\mathrm{Acc}_S(c|_\ell) \ge \mathrm{Acc}_S(c)$ para todo conjunto de instancias $S$ y todo $\ell$.
\end{lema}

\begin{proof}
Una instancia falla si alguna de sus restricciones falla por el modelo o por el daño de alguna ranura asignada. Una ranura ausente no produce daño, y cada interacción del simulador modifica solo el daño de la ranura \emph{posterior} del par, nunca el de una ranura ya asignada. Al extender $c|_\ell$ a $c|_{\ell+1}$ el conjunto de instancias que fallan solo puede crecer; por inducción en $\ell$, la precisión no sube.
\end{proof}

Hay que tener cuidado con esto: en un oráculo real la propiedad no está garantizada, porque una instrucción también podría *ayudar* a cumplir una restricción. Ahí la cota serviría solo como heurística.

# Algoritmo exacto: backtracking con poda por cota superior

## Descripción

El algoritmo recorre el árbol de decisiones de las $R$ categorías. La raíz es la configuración vacía y cada nodo del nivel $\ell$ es un prefijo $(c_1,\dots,c_\ell)$. En cada nodo calculo una cota optimista, $U(c|_\ell) = \mathrm{Acc}_I(c|_\ell)$, que consiste en evaluar el prefijo dejando vacías las ranuras que faltan. Si esa cota no supera la mejor precisión que llevo, descarto todo el subárbol. Los hijos los visito de mayor a menor cota, para encontrar rápido una buena solución.

```
BACKTRACKING(prefijo, nivel):                       ▷ mejor = −1 al inicio
  hijos ← []
  para o en 0..k−1:                              ▷ k evaluaciones
      h ← prefijo ∪ {ranura_nivel+1 = o}
      hijos.agregar( (Acc_I(h), h) )             ▷ n consultas cada una
  ordenar hijos por cota, de mayor a menor       ▷ O(k log k)
  para (u, h) en hijos:
      si nivel+1 = R:  si u > mejor: mejor ← u; c* ← h      ▷ hoja: cota exacta
      si no, si u ≤ mejor: PODAR                        ▷ por el lema 1
      si no: BACKTRACKING(h, nivel+1)
```

La versión exhaustiva, sin poda, solo evalúa las $N$ hojas.

## Deducción de la función de eficiencia

**Versión exhaustiva.** Cada una de las $N = k^R$ hojas se evalúa una vez sobre las $n$ instancias, y cada evaluación cuesta $n$ consultas más $n$ sumas para calcular la precisión. Llevar el máximo cuesta 1 comparación por hoja:
$$T_{\text{exh}}(N,n) = \underbrace{N\cdot n}_{\text{consultas}} + \underbrace{N\cdot n}_{\text{sumas}} + \underbrace{N}_{\text{comparaciones}} = 2Nn + N = \Theta(N\cdot n) = \Theta(k^R n).$$
Contando solo consultas: exactamente $N\cdot n$.

**Versión con poda, peor caso** (ninguna rama se descarta). Sea $T(\ell)$ el costo de explorar el subárbol de un nodo del nivel $\ell$. Un nodo interno evalúa sus $k$ hijos ($k\cdot n$ consultas), los ordena ($O(k\log k)$) y, en el peor caso, recorre los $k$ subárboles:
$$T(\ell) = k\,n + k\log k + k\,T(\ell+1), \qquad T(R-1) = k\,n + k\log k \ \ \text{(sus hijos son hojas)}.$$
Desenrollando, con $a = kn + k\log k$:
$$T(0) = a + k\,T(1) = a + k a + k^2 T(2) = \dots = a\sum_{j=0}^{R-1}k^{j} = (kn + k\log k)\,\frac{k^R-1}{k-1}.$$
Las consultas son $n\sum_{\ell=1}^{R}k^\ell = n\,\dfrac{k(k^R-1)}{k-1}$ (todos los nodos menos la raíz). Como $1 \le \frac{k}{k-1} \le 2$ para $k\ge2$:
$$N n \ \le\ T_{\text{poda}}^{\text{peor}}(N,n) \ \le\ 2Nn + O(N\log k) \quad\Longrightarrow\quad T_{\text{poda}}^{\text{peor}} = \Theta(k^R\, n) = \Theta(N\cdot n).$$
En el proyecto eso da $\sum_{\ell=1}^{5}8^\ell = 37\,448$ nodos, o sea $3\,744\,800$ consultas. Es un factor $8/7 \approx 1.14$ por encima de la exhaustiva, lo cual tiene sentido: si la poda no descarta nada, calcular las cotas es trabajo de más.

**Mejor caso.** Si el primer descenso (bajando siempre por el hijo de mayor cota) llega al óptimo y todas las demás ramas tienen cota menor o igual, solo se evalúan $k$ hijos por nivel: $R\cdot k$ nodos, es decir $R\,k\,n = 4\,000$ consultas. Fue justo lo que pasó en el experimento E2.

**Memoria:** $O(R)$ de profundidad de recursión más $O(kR)$ para las listas de hijos.

## Cota inferior: ningún algoritmo exacto puede hacerlo mejor en el peor caso

\begin{teorema}
En el modelo de caja negra, todo algoritmo determinista que garantice devolver una configuración de precisión máxima sobre $I$ necesita, en el peor caso, al menos $(N-1)\cdot n$ consultas; es decir, $\Omega(N\cdot n)$.
\end{teorema}

\begin{proof}
Argumento del adversario: el adversario responde $0$ a toda consulta. Supongamos que el algoritmo termina y devuelve $c_{\text{out}}$ dejando sin consultar algún par $(c,i)$ con $c \ne c_{\text{out}}$. El adversario fija $q(c,i) = 1$ y $0$ en todo lo demás. Esta función es consistente con todas las respuestas dadas, y en ella $c$ es la única configuración con precisión $1/n > 0$, así que $c_{\text{out}}$ no es óptima: el algoritmo falla. Por tanto un algoritmo correcto debe consultar todos los pares de todas las configuraciones salvo, a lo sumo, la que devuelve: al menos $(N-1)\cdot n$ consultas.
\end{proof}

Si junto esto con la cota superior $N\cdot n$ de la búsqueda exhaustiva, la complejidad del problema exacto en el peor caso queda en $\Theta(N\cdot n) = \Theta(k^R n)$, que es exponencial en el número de categorías $R$. La poda ayuda solo cuando la cota da información útil.

# Successive Halving (divide y vencerás por rondas)

## Descripción

```
SUCCESSIVE-HALVING(C, I, n0):
  C_0 ← C ;  r ← 0
  mientras |C_r| > 1:
      n_r ← min(n0 · 2^r , n)
      evaluar cada c ∈ C_r en las primeras n_r instancias      ▷ |C_r|·n_r consultas
      C_{r+1} ← la mitad mejor (⌈|C_r|/2⌉) de C_r               ▷ ordenar: O(|C_r| log|C_r|)
      r ← r + 1
  devolver el único sobreviviente
```

## Deducción de la función de eficiencia

Supongo que $N$ es potencia de 2 y que no hay tope ($n_r = n_0 2^r$). En la ronda $r$ quedan $|C_r| = N/2^r$ candidatas y cada una se evalúa en $n_r = n_0 2^r$ instancias. Hay $\log_2 N$ rondas ($r = 0,\dots,\log_2 N - 1$), porque cada ronda parte el grupo a la mitad hasta que queda una. El costo de la ronda $r$ es
$$|C_r|\cdot n_r = \frac{N}{2^r}\cdot n_0 2^r = N\,n_0 \qquad \text{(¡constante, no depende de } r\text{!)}.$$
Sumando las rondas:
$$T(N, n_0) = \sum_{r=0}^{\log_2 N - 1}\frac{N}{2^r}\, n_0 2^r = \sum_{r=0}^{\log_2 N-1} N n_0 = N\,n_0\log_2 N.$$
El ordenamiento agrega $\sum_r \frac{N}{2^r}\log\frac{N}{2^r} \le \log N \sum_r \frac{N}{2^r} \le 2N\log N$ comparaciones. En total, $T = \Theta(N\, n_0 \log N)$, y si $n_0$ es constante, $T = O(N\log N)$, que no depende de $n$.

**Caso del proyecto** ($N = 32\,768 = 2^{15}$, $n_0 = 2$): $\log_2 N = 15$ rondas y
$$T(32\,768, 2) = 32\,768\cdot 2\cdot 15 = 983\,040 \text{ consultas},$$
que es un $30\,\%$ de la búsqueda exhaustiva. En el experimento E3 medí exactamente este número.

**Efecto del tope $n$.** Solo tengo $n = 100$ instancias, y desde la ronda $r^{*} = \lceil\log_2(n/n_0)\rceil = 6$ se pediría $n_0 2^6 = 128 > 100$. Con $n_r = \min(n_0 2^r, n)$:
$$T = \sum_{r<r^{*}} N n_0 + \sum_{r\ge r^{*}}\frac{N}{2^r}\,n \ \le\ N n_0 r^{*} + \frac{2Nn}{2^{r^{*}}} \ \le\ N n_0\,(r^{*} + 2) = O\!\left(N n_0\log\frac{n}{n_0}\right),$$
usando $2^{r^{*}} \ge n/n_0$. En el proyecto: $6\cdot 65\,536 + 100\cdot(512+256+\dots+2) = 393\,216 + 102\,200 = 495\,416$ consultas (medido exacto en las pruebas).

**Con caché.** Las instancias de la ronda $r$ son las primeras de la ronda $r+1$. Si el oráculo recuerda las respuestas, cada sobreviviente solo paga las $n_0 2^{r-1}$ instancias nuevas, y las consultas únicas bajan más o menos a la mitad (en E3: $524\,288$ únicas contra $983\,040$ totales).

## Garantía (resultado citado)

Successive Halving corresponde al algoritmo *Sequential Halving* de Karnin, Koren y Somekh (2013), que busca el mejor brazo de un bandido con presupuesto fijo. En mi problema, cada configuración es un brazo y cada consulta sobre una instancia al azar es una recompensa en $\{0,1\}$. Con presupuesto total $B$, el resultado principal de ese artículo garantiza que
$$\Pr[\text{no devolver la mejor}] \ \le\ 3\log_2 N\cdot \exp\!\left(-\frac{B}{8\,H_2\log_2 N}\right), \qquad H_2 = \max_{i}\frac{i}{\Delta_{(i)}^2},$$
donde $\Delta_{(i)}$ es la diferencia de precisión entre la mejor configuración y la $i$-ésima. La garantía funciona bien cuando esas diferencias son grandes. En este problema las mejores configuraciones se separan apenas entre 1 y 5 puntos, y con $n_0\in\{1,2\}$ instancias en la primera ronda el todo-o-nada termina eliminando configuraciones buenas por pura suerte. Eso fue lo que vi en el experimento E5: con $n_0 = 2$ llegó al óptimo en 5 de 6 escenarios, pero con $n_0 = 1$ solo en 1 de 6.

# Búsqueda local por coordenadas

## Descripción

```
COORDENADAS(c_inicial, I_max):
  c ← c_inicial ;  p ← Acc_I(c)                          ▷ 1 evaluación
  repetir hasta I_max pasadas:
      cambió ← falso
      para cada ranura r = 1..R:                          ▷ una PASADA
          para cada opción o ≠ c_r:                       ▷ k − 1 evaluaciones
              si Acc_I(c con c_r = o) > p: recordar la mejor
          si hubo mejora estricta:
              c_r ← mejor opción ;  p ← su precisión ;  cambió ← verdadero
      si no cambió: terminar                              ▷ óptimo local
  devolver c
```

## Deducción de la función de eficiencia

Una pasada evalúa, en cada una de las $R$ ranuras, las $k-1$ opciones distintas de la actual: $R(k-1)$ evaluaciones de $n$ consultas. Con la evaluación inicial y $I$ pasadas:
$$T(k, R, n, I) = \big(1 + I\cdot R\,(k-1)\big)\cdot n = O(I\cdot R\cdot k\cdot n).$$
Si cada evaluación usa una muestra de $n_0$ instancias (como en el enunciado), queda $T = O(I\cdot R\cdot k_{\max}\cdot n_0)$. En el proyecto una pasada cuesta $(1 + 5\cdot 7)\cdot 100 = 3\,600$ consultas. En el experimento E4 el promedio fue de $I \approx 2.3$ pasadas ($8\,290$ consultas), unas 400 veces menos que la búsqueda exhaustiva. Lo importante es que el costo crece de forma lineal en $k$ y en $R$, no exponencial.

**¿Siempre termina?** Sí. Cada pasada en la que hay algún cambio sube la precisión por lo menos $1/n$, porque la precisión solo puede valer $\{0, \frac1n, \dots, 1\}$ y solo acepto mejoras estrictas. Entonces hay como máximo $n$ pasadas con cambios y una última sin cambios: $I \le n + 1$. En el peor caso, $T = O(R\,k\,n^2)$, que sigue siendo polinomial.

## Riesgo de óptimos locales

\begin{definicion}
$c$ es un \emph{óptimo local por coordenadas} si ningún cambio de \emph{una sola} ranura mejora $\mathrm{Acc}_I(c)$. La búsqueda por coordenadas termina siempre en uno.
\end{definicion}

**Si las ranuras no interactúan, llega al óptimo global.** Cuando $\mathrm{Acc}(c) = \sum_{r} g_r(c_r)$, mejorar una ranura con las demás fijas maximiza su término $g_r$ sin tocar los otros. Después de una pasada cada $c_r$ es $\arg\max g_r$, y por tanto $c$ es el óptimo global.

**Si interactúan, no hay garantía de aproximación.** Lo muestro con un contraejemplo de $R = 2$, $k = 2$ y $0<\varepsilon<1$:

| | $c_2 = 0$ | $c_2 = 1$ |
|---|---|---|
| $c_1 = 0$ | $\varepsilon$ | $0$ |
| $c_1 = 1$ | $0$ | $1$ |

Si arranco en $(0,0)$, cambiar cualquiera de las dos ranuras por separado baja la precisión a $0$. El algoritmo se queda en $(0,0)$ con valor $\varepsilon$, mientras que el óptimo $(1,1)$ vale $1$. Como $\varepsilon$ puede ser tan pequeño como quiera, la búsqueda por coordenadas no tiene una razón de aproximación constante en general. Esto pasa cuando las instrucciones no son independientes: con el todo-o-nada, a veces dos opciones solo sirven si van juntas. En mi oráculo sintético, que sí tiene interacciones, el algoritmo llegó al óptimo global entre el $58\,\%$ ($k=2$) y el $96\,\%$ ($k=8$) de los arranques (E4). Una forma fácil de mejorar esto es repetir desde varios puntos al azar: con $m$ arranques independientes, la probabilidad de encontrarlo es $1-(1-p)^m$. Por ejemplo, con $k=2$ y 3 arranques queda en $1-0.42^3 \approx 0.93$.

**En la clase de cobertura sí hay garantía.** Si las instrucciones funcionan por *cobertura*, es decir, una instancia queda resuelta cuando alguna de las instrucciones elegidas la resuelve (la misma clase de la sección 8), entonces la búsqueda por coordenadas sí tiene garantía:

\begin{teorema}
Si $f(c) = \bigl|\bigcup_{r} A_{r,c_r}\bigr|$ (cobertura) y $c$ es un óptimo local por coordenadas, entonces $f(c) \ge \tfrac12 f(c^{\mathrm{opt}})$.
\end{teorema}

\begin{proof}
Vemos $c$ como el conjunto de opciones elegidas (una por ranura); $f$ es monótona y submodular. Sea $o_r$ la opción de $c^{\mathrm{opt}}$ en la ranura $r$ y $c - c_r$ la configuración sin la ranura $r$. Por monotonía y submodularidad,
$$f(c^{\mathrm{opt}}) \le f(c\cup c^{\mathrm{opt}}) \le f(c) + \sum_r\big[f(c\cup\{o_r\}) - f(c)\big] \le f(c) + \sum_r\big[f(c - c_r + o_r) - f(c - c_r)\big].$$
Por optimalidad local, $f(c - c_r + o_r) \le f(c)$, así que cada término es $\le f(c) - f(c - c_r)$. Escribiendo $f(c)$ como suma telescópica de ganancias marginales en el orden de las ranuras y usando submodularidad, $\sum_r [f(c) - f(c-c_r)] \le f(c)$. Luego $f(c^{\mathrm{opt}}) \le 2 f(c)$.
\end{proof}

Este es el resultado clásico de búsqueda local para funciones submodulares sobre un matroide (Fisher, Nemhauser y Wolsey, 1978). Aquí lo apliqué al matroide de partición "una opción por ranura".

# Dificultad computacional: reducción desde Cobertura Máxima

\begin{definicion}[Cobertura Máxima, versión de decisión]
Dado un universo $U$, una colección de subconjuntos $S_1,\dots,S_m\subseteq U$ y enteros $K, t$, ¿existen $K$ subconjuntos cuya unión tenga al menos $t$ elementos? Es NP-completo (Karp, 1972, vía Cobertura de Conjuntos).
\end{definicion}

\begin{definicion}[Configuración de prompt, versión explícita de decisión]
Dados $R$ ranuras con $k$ opciones, un conjunto de instancias $I$ y, para cada ranura $r$ y opción $o$, el conjunto $A_{r,o}\subseteq I$ de instancias cuyas restricciones esa instrucción logra satisfacer, con $q(c,i) = 1 \iff i \in \bigcup_r A_{r,c_r}$, y un umbral $\theta$: ¿existe $c\in C$ con $\mathrm{Acc}_I(c) \ge \theta$?
\end{definicion}

Esto es un caso particular de mi problema: cada instancia tiene una sola regla, y se cumple si alguna de las instrucciones elegidas la satisface. Con una sola regla por instancia, el todo-o-nada es lo mismo que "la regla se cumple". Y si un caso particular ya es difícil, el problema general también lo es.

\begin{teorema}
La configuración de prompt (versión explícita) es NP-completa; por tanto, la versión de optimización es NP-difícil.
\end{teorema}

\begin{proof}
\emph{Pertenece a NP:} un certificado es la configuración $c$; verificar $\mathrm{Acc}_I(c) \ge \theta$ cuesta $O(R\,|I|)$.

\emph{Reducción} $\textsc{MaxCov} \le_p \textsc{Prompt}$. Dada $(U, S_1,\dots,S_m, K, t)$ construimos:
\begin{itemize}
\item instancias $I = U$ (las reglas a cubrir son el universo), $n = |U|$;
\item $R = K$ ranuras, cada una con $k = m$ opciones; la opción $j$ de cualquier ranura es "elegir $S_j$": $A_{r,j} = S_j$;
\item umbral $\theta = t/|U|$.
\end{itemize}
La construcción escribe $K\cdot m$ conjuntos de tamaño $\le |U|$: tiempo $O(K\,m\,|U|)$, polinomial.

\emph{($\Rightarrow$)} Si $S_{j_1},\dots,S_{j_K}$ cubren $\ge t$ elementos, la configuración $c = (j_1,\dots,j_K)$ cumple $\mathrm{Acc}_I(c) = |\bigcup_r S_{j_r}|/|U| \ge \theta$.

\emph{($\Leftarrow$)} Si $\mathrm{Acc}_I(c) \ge \theta$, los conjuntos $S_{c_1},\dots,S_{c_K}$ cubren $\ge t$ elementos. Si alguno se repite, se reemplazan los repetidos por conjuntos no usados (si $K\le m$); la unión no disminuye, y quedan $K$ conjuntos distintos con cobertura $\ge t$.

Ambas instancias tienen la misma respuesta, así que \textsc{Prompt} es NP-completo y su optimización es NP-difícil.
\end{proof}

De esta reducción salen tres cosas:

1. La reducción conserva el valor objetivo ($\mathrm{Acc} = \text{cobertura}/|U|$). Feige (1998) demostró que, a menos que P = NP, ningún algoritmo polinomial aproxima Cobertura Máxima mejor que $1 - 1/e \approx 0.632$. Así que, en general, la configuración de prompt tampoco se puede aproximar mejor que eso.
2. Esa dificultad es *computacional*, porque ahí el oráculo es explícito. En el modelo de caja negra hay además una dificultad de *información*: por el teorema 1, un algoritmo exacto necesita $\Omega(N\cdot n)$ consultas aunque cada una fuera instantánea.
3. Por eso tiene sentido usar heurísticas con presupuesto: Successive Halving, que da una garantía probabilística, y coordenadas, que tiene costo lineal y garantía de $\tfrac12$ en la clase de cobertura.

# Variante con temperatura

Si la temperatura se vuelve una decisión más con 3 niveles, el espacio se multiplica por 3: $N' = 3\cdot 8^5 = 98\,304$, que ya no es potencia de 2. Los costos cambian así:

- **Exhaustiva:** $T = N' n = 9\,830\,400$ consultas.
- **Successive Halving:** el número de rondas pasa a ser $\lceil\log_2 N'\rceil = 17$ y $|C_r| = \lceil N'/2^r\rceil$. Sin tope: $\sum_r \lceil N'/2^r\rceil\, n_0 2^r = 3\,407\,872$ consultas ($\approx N' n_0 \lceil\log_2 N'\rceil$; la fórmula con $\log_2 N' \approx 16.58$ da $3\,260\,736$). Con tope $n=100$: $1\,486\,748$.
- **Coordenadas:** la temperatura es una ranura más con 3 opciones: $T = (1 + I\,(5\cdot 7 + 2))\,n$, es decir $3\,800$ consultas por pasada.

# Validación experimental

Todos los experimentos salen de `02_codigo/experimentos.py` y corren sobre el oráculo sintético. Los tiempos son de CPU, y para cada medida tomé el mínimo de 2 o 3 repeticiones para quitar algo de ruido. Los datos crudos quedaron en `03_experimentos/resultados_*.csv`.

## E1. Backtracking exhaustivo: $T(N,n) = N\cdot n$

Hice crecer $N$ (con $k = 2,\dots,7$, $R = 5$ y $n = 100$), $n$ (de 25 a 800, con $N = 1024$) y $R$ (de 2 a 8, con $k = 3$), para un total de 19 tamaños. En los 19 las consultas medidas dieron exactamente $N\cdot n$. El tiempo se ajusta a $t = c\cdot N n$ con $c = 3.2\ \mu$s por consulta y $R^2 = 0.9981$ (figura 1). Cuando crece $R$, el costo $3^R n$ sale como una recta en escala logarítmica, que es como se ve un crecimiento exponencial (figura 2).

| $k$ | $N = k^5$ | $T = N\cdot n$ | consultas medidas | tiempo (s) |
|---|---|---|---|---|
| 2 | 32 | 3 200 | 3 200 | 0.007 |
| 3 | 243 | 24 300 | 24 300 | 0.058 |
| 4 | 1 024 | 102 400 | 102 400 | 0.288 |
| 5 | 3 125 | 312 500 | 312 500 | 0.895 |
| 6 | 7 776 | 777 600 | 777 600 | 2.430 |
| 7 | 16 807 | 1 680 700 | 1 680 700 | 5.447 |

![Tiempo medido contra $T(N,n) = N\cdot n$: crecimiento lineal.](../03_experimentos/graficas/e1_exhaustivo_tiempo_vs_Nn.png){width=78%}

![Crecimiento exponencial con el número de ranuras $R$ ($k=3$).](../03_experimentos/graficas/e1_exhaustivo_exponencial_R.png){width=78%}

## E2. Backtracking con poda frente al peor caso

Con $R = 5$, $n=100$ y $k = 2,\dots,8$ (5 escenarios por tamaño), la poda evaluó siempre exactamente $R\cdot k$ nodos, que es el mejor caso, contra los $\sum_\ell k^\ell$ del peor caso. Con $k = 8$ fueron 40 nodos de 37 448 (se podó el $99.98\,\%$ de las hojas), y siempre devolvió el óptimo; eso lo comprobé contra la búsqueda exhaustiva para $k\le5$. Me sorprendió lo fuerte que fue la poda, pero tiene explicación: en el oráculo sintético la cota del prefijo es válida (lema 1) y además muy ajustada. En un oráculo sin esa propiedad la poda puede fallar, y por eso la función de eficiencia que reporto es la del peor caso, $\Theta(k^R n)$.

![Nodos evaluados con poda frente al peor caso $\sum_\ell k^\ell$.](../03_experimentos/graficas/e2_poda_vs_peor_caso.png){width=78%}

## E3. Successive Halving: $T(N,n_0) = N\,n_0\log_2 N$

Con $N = 2^5,\dots,2^{15}$ (6 tamaños), $n_0 = 2$ y suficientes instancias para no llegar al tope, las consultas medidas coincidieron exactamente con $N n_0\log_2 N$, incluido el caso del proyecto ($983\,040$). El tiempo se ajusta de forma lineal a la fórmula con $R^2 = 0.9992$. En escala log-log la curva sube un poco más rápido que la referencia lineal $n_0 N$; esa diferencia es el factor $\log_2 N$.

| $N$ | rondas | $N n_0\log_2 N$ | medidas | únicas (caché) | tiempo (s) |
|---|---|---|---|---|---|
| 32 | 5 | 320 | 320 | 192 | 0.001 |
| 128 | 7 | 1 792 | 1 792 | 1 024 | 0.004 |
| 512 | 9 | 9 216 | 9 216 | 5 120 | 0.026 |
| 2 048 | 11 | 45 056 | 45 056 | 24 576 | 0.128 |
| 8 192 | 13 | 212 992 | 212 992 | 114 688 | 0.713 |
| 32 768 | 15 | 983 040 | 983 040 | 524 288 | 3.681 |

![Consultas de Successive Halving contra $N$ (log-log).](../03_experimentos/graficas/e3_sh_consultas_vs_N.png){width=78%}

![Tiempo de Successive Halving contra la $T$ teórica.](../03_experimentos/graficas/e3_sh_tiempo_vs_teoria.png){width=78%}

## E4. Búsqueda por coordenadas

Con $R = 5$, $n=100$ y $k = 2,\dots,8$ (7 tamaños, con 5 escenarios y 10 arranques cada uno), las consultas coincidieron exactamente con $(1 + I\,R(k-1))\,n$, usando el número de pasadas $I$ de cada corrida. El costo crece de forma lineal con $k$.

| $k$ | pasadas $I$ (media) | consultas (media) | una pasada | llega al óptimo global |
|---|---|---|---|---|
| 2 | 2.02 | 1 110 | 600 | 58 % |
| 3 | 2.20 | 2 300 | 1 100 | 92 % |
| 4 | 2.08 | 3 220 | 1 600 | 88 % |
| 5 | 2.26 | 4 620 | 2 100 | 88 % |
| 6 | 2.20 | 5 600 | 2 600 | 82 % |
| 7 | 2.18 | 6 640 | 3 100 | 90 % |
| 8 | 2.34 | 8 290 | 3 600 | 96 % |

Cuando no llegó al óptimo global fue porque se quedó en un óptimo local, tal como se esperaba por la sección 7.3.

![Consultas de la búsqueda por coordenadas contra $k$.](../03_experimentos/graficas/e4_coordenadas_consultas.png){width=78%}

## E5. Calidad frente a presupuesto (escenario del proyecto)

Aquí usé el escenario del proyecto ($N = 32\,768$, $n = 100$) con 6 semillas, y comparé la precisión que encontró cada algoritmo (como porcentaje del óptimo) contra las consultas únicas que gastó, que son el costo de GPU:

| Algoritmo | consultas únicas (media) | % del óptimo (media) | llega al óptimo |
|---|---|---|---|
| Aleatoria (10–300 evaluaciones) | 10 967 | 43.3 | 0/24 |
| Coordenadas | 6 944 | 100.0 | 18/18 |
| Backtracking con poda | 4 000 | 100.0 | 6/6 |
| Successive Halving ($n_0 = 1, 2$) | 194 048 | 81.9 | 6/12 |

![Precisión encontrada contra costo en consultas únicas.](../03_experimentos/graficas/e5_calidad_vs_presupuesto.png){width=82%}

Lo que saco de esta gráfica: en el oráculo sintético, los métodos que aprovechan la estructura del problema (coordenadas y el backtracking con una cota válida) encuentran el óptimo con unos pocos miles de consultas. Successive Halving gasta entre 30 y 50 veces más y aun así falla cuando la primera ronda usa muy pocas instancias, por el ruido del todo-o-nada. La búsqueda aleatoria no llega al óptimo con este presupuesto.

# Comparación analítica

| | Backtracking + poda | Successive Halving | Coordenadas |
|---|---|---|---|
| Tipo | exacto | adaptativo (bandidos) | búsqueda local |
| Consultas, peor caso | $\Theta(k^R n)$ | $N n_0\log_2 N$ | $(1+I R(k-1))n$, $I\le n+1$ |
| Crecimiento con $R$ | exponencial | exponencial ($N = k^R$) | lineal |
| Proyecto | 3 744 800 (peor) / 4 000 (medido) | 983 040 (495 416 con tope) | 3 600 por pasada |
| Calidad | óptimo exacto | prob. de error acotada (Karnin et al.) | óptimo local; $\ge\frac12$ en cobertura |
| Riesgo | la poda depende de la cota | ruido con $n_0$ pequeño | interacciones entre ranuras |

# Conclusiones

1. El tamaño de la entrada es $(N, n)$ con $N = k^R$. Resolver el problema de forma exacta cuesta $\Theta(N\cdot n) = \Theta(k^R n)$ consultas, que en el proyecto son unos 3.3 millones de generaciones de texto. Con el argumento del adversario mostré que ningún algoritmo exacto de caja negra puede bajar de $(N-1)\,n$ consultas en el peor caso.
2. El problema es NP-difícil (por la reducción desde Cobertura Máxima) y, en general, no se puede aproximar mejor que $1-1/e$ (Feige, 1998).
3. Successive Halving baja el costo a $N n_0\log_2 N$ ($983\,040$, o $495\,416$ con el tope de 100 instancias) y tiene garantía probabilística. Su punto débil es el todo-o-nada: con $n_0$ pequeño se equivoca seguido.
4. La búsqueda por coordenadas cuesta $O(I\,R\,k\,n)$, que es lineal en $R$ y en $k$, y en la práctica converge en unas 2 pasadas. Su riesgo son los óptimos locales cuando las instrucciones interactúan, aunque eso se mejora bastante repitiendo desde varios puntos de partida. Si tuviera que escoger un método para este problema, escogería este.
5. Los experimentos confirmaron las deducciones. En todos los tamaños que medí, las consultas coincidieron exactamente con las fórmulas y el tiempo creció en línea recta con ellas ($R^2\ge0.998$).

# Referencias

- Feige, U. (1998). A threshold of $\ln n$ for approximating set cover. *Journal of the ACM*, 45(4), 634–652.
- Fisher, M. L., Nemhauser, G. L., y Wolsey, L. A. (1978). An analysis of approximations for maximizing submodular set functions—II. *Mathematical Programming Study*, 8, 73–87.
- Jamieson, K., y Talwalkar, A. (2016). Non-stochastic best arm identification and hyperparameter optimization. *AISTATS*.
- Karnin, Z., Koren, T., y Somekh, O. (2013). Almost optimal exploration in multi-armed bandits. *ICML*, PMLR 28(3), 1238–1246.
- Karp, R. M. (1972). Reducibility among combinatorial problems. En *Complexity of Computer Computations*, 85–103.
- Repositorio de consulta de datos del proyecto: `https://github.com/JuManoel/ADA-2026-2-GP01`.

# Anexo: reproducibilidad

Requisitos: Python 3.10+, `matplotlib`. Desde `02_codigo/`:

```
python test_oraculo_simulado.py     # 9 pruebas del oráculo sintético
python test_algoritmos.py           # 7 pruebas de los algoritmos
python experimentos.py              # regenera 03_experimentos/ (≈ 1.5 min)
```

| Archivo | Contenido |
|---|---|
| `oraculo_simulado.py` | oráculo sintético con contador de consultas y generador de instancias |
| `algoritmos.py` | backtracking con poda, Successive Halving, coordenadas, aleatoria |
| `experimentos.py` | experimentos E1–E5, tablas y gráficas |
| `test_*.py` | 16 pruebas automáticas |
