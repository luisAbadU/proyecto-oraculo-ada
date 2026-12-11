# Resultados experimentales (oráculo simulado)

Generado por `02_codigo/experimentos.py`. Tiempos en CPU (oráculo simulado); el costo real en GPU es proporcional a las consultas únicas.

### E1. Backtracking exhaustivo — T(N, n) = N · n

| serie | k | R | n | N | T teórica | consultas medidas | tiempo (s) |
|---|---|---|---|---|---|---|---|
| N crece (k=2..7, R=5, n=100) | 2 | 5 | 100 | 32 | 3 200 | 3 200 | 0.0069 |
| N crece (k=2..7, R=5, n=100) | 3 | 5 | 100 | 243 | 24 300 | 24 300 | 0.0575 |
| N crece (k=2..7, R=5, n=100) | 4 | 5 | 100 | 1 024 | 102 400 | 102 400 | 0.2879 |
| N crece (k=2..7, R=5, n=100) | 5 | 5 | 100 | 3 125 | 312 500 | 312 500 | 0.8953 |
| N crece (k=2..7, R=5, n=100) | 6 | 5 | 100 | 7 776 | 777 600 | 777 600 | 2.4302 |
| N crece (k=2..7, R=5, n=100) | 7 | 5 | 100 | 16 807 | 1 680 700 | 1 680 700 | 5.4472 |
| n crece (N=1024) | 4 | 5 | 25 | 1 024 | 25 600 | 25 600 | 0.0624 |
| n crece (N=1024) | 4 | 5 | 50 | 1 024 | 51 200 | 51 200 | 0.1234 |
| n crece (N=1024) | 4 | 5 | 100 | 1 024 | 102 400 | 102 400 | 0.2482 |
| n crece (N=1024) | 4 | 5 | 200 | 1 024 | 204 800 | 204 800 | 0.5923 |
| n crece (N=1024) | 4 | 5 | 400 | 1 024 | 409 600 | 409 600 | 1.1595 |
| n crece (N=1024) | 4 | 5 | 800 | 1 024 | 819 200 | 819 200 | 2.6221 |
| R crece (k=3, n=100) | 3 | 2 | 100 | 9 | 900 | 900 | 0.0019 |
| R crece (k=3, n=100) | 3 | 3 | 100 | 27 | 2 700 | 2 700 | 0.0057 |
| R crece (k=3, n=100) | 3 | 4 | 100 | 81 | 8 100 | 8 100 | 0.0192 |
| R crece (k=3, n=100) | 3 | 5 | 100 | 243 | 24 300 | 24 300 | 0.0567 |
| R crece (k=3, n=100) | 3 | 6 | 100 | 729 | 72 900 | 72 900 | 0.1769 |
| R crece (k=3, n=100) | 3 | 7 | 100 | 2 187 | 218 700 | 218 700 | 0.6475 |
| R crece (k=3, n=100) | 3 | 8 | 100 | 6 561 | 656 100 | 656 100 | 2.0027 |

Ajuste tiempo = c · N · n (series N y n): c = 3.188 µs por consulta, R² = 0.9981. Las consultas medidas coinciden EXACTAMENTE con N · n.

### E2. Backtracking con poda (R = 5, n = 100, media de 5 semillas)

| k | N = k⁵ | nodos peor caso Σkˡ | nodos evaluados (media) | hojas podadas (media %) | consultas (media) |
|---|---|---|---|---|---|
| 2 | 32 | 62 | 10 | 93.75 | 1 000 |
| 3 | 243 | 363 | 15 | 98.77 | 1 500 |
| 4 | 1 024 | 1 364 | 20 | 99.61 | 2 000 |
| 5 | 3 125 | 3 905 | 25 | 99.84 | 2 500 |
| 6 | 7 776 | 9 330 | 30 | 99.92 | 3 000 |
| 7 | 16 807 | 19 607 | 35 | 99.96 | 3 500 |
| 8 | 32 768 | 37 448 | 40 | 99.98 | 4 000 |

La poda es fuerte en el simulador porque la cota del prefijo es válida (lema 1.7). En el oráculo real la cota no está garantizada; el peor caso Σkˡ·n = O(kᴿ·n) es el que se reporta como T(n).

### E3. Successive Halving (n₀ = 2, sin tope)

| N | log₂N (rondas) | T teórica N·n₀·log₂N | consultas medidas | consultas únicas (caché) | tiempo (s) |
|---|---|---|---|---|---|
| 32 | 5 | 320 | 320 | 192 | 0.0008 |
| 128 | 7 | 1 792 | 1 792 | 1 024 | 0.0044 |
| 512 | 9 | 9 216 | 9 216 | 5 120 | 0.0256 |
| 2 048 | 11 | 45 056 | 45 056 | 24 576 | 0.1276 |
| 8 192 | 13 | 212 992 | 212 992 | 114 688 | 0.7129 |
| 32 768 | 15 | 983 040 | 983 040 | 524 288 | 3.6809 |

Ajuste tiempo = c · T: R² = 0.9992. Las consultas medidas coinciden EXACTAMENTE con N·n₀·log₂N. Con caché, las únicas son ≈ la mitad, porque las instancias de cada ronda son prefijo de las de la siguiente.

Caso del proyecto: N = 32 768, n₀ = 2 → sin tope 983 040 consultas; con tope n = 100 → 495 416.

### E4. Búsqueda por coordenadas (R = 5, n = 100; 5 semillas × 10 arranques)

| k | pasadas I (media) | consultas (media) | una pasada (1+R(k−1))·n | llega al óptimo global (%) |
|---|---|---|---|---|
| 2 | 2.02 | 1 110 | 600 | 58.0 |
| 3 | 2.2 | 2 300 | 1 100 | 92.0 |
| 4 | 2.08 | 3 220 | 1 600 | 88.0 |
| 5 | 2.26 | 4 620 | 2 100 | 88.0 |
| 6 | 2.2 | 5 600 | 2 600 | 82.0 |
| 7 | 2.18 | 6 640 | 3 100 | 90.0 |
| 8 | 2.34 | 8 290 | 3 600 | 96.0 |

Cuando no llega al óptimo global es porque quedó en un ÓPTIMO LOCAL: ningún cambio de una sola ranura mejora, pero cambiar dos a la vez sí (interacciones entre ranuras).

### E5. Calidad vs. presupuesto (escenario del proyecto, 6 semillas)

| algoritmo | consultas únicas (media) | % del óptimo (media) | llega al óptimo |
|---|---|---|---|
| aleatoria | 10 967 | 43.3 | 0/24 |
| coordenadas | 6 944 | 100.0 | 18/18 |
| backtracking+poda | 4 000 | 100.0 | 6/6 |
| successive halving | 194 048 | 81.9 | 6/12 |
