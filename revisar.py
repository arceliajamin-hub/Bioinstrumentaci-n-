#!/usr/bin/env python3
"""
Myonex - revision rapida de una grabacion cruda (sin instalar nada extra).

Uso:  py revisar.py data/raw/s00_r01.csv

Por canal y por fase (rest / warning / move / between) muestra:
  media, desv (de la senal cruda), desv_notch (despues de quitar el offset y
  el ruido de la red con el mismo notch del firmware), minimo, maximo y
  muestras saturadas.

Como leerlo: si el ruido de la red es grande, 'desv' casi no cambia entre
reposo y movimiento. 'desv_notch' lo quita y muestra mejor si hay actividad
muscular: en 'move' deberia ser claramente mayor que en 'rest'.
"""
import csv
import statistics
import sys

import config as cfg

SALTAR = 500  # muestras iniciales que se ignoran en desv_notch (el filtro se acomoda)

if len(sys.argv) != 2:
    sys.exit("Uso: py revisar.py data/raw/sXX_rYY.csv")

tiempos, fases, valores = [], [], {}
with open(sys.argv[1], newline="", encoding="utf-8-sig") as f:
    lector = csv.DictReader(f)
    canales = [c for c in lector.fieldnames if c.startswith("ch") and c.endswith("_raw")]
    for c in canales:
        valores[c] = []
    for fila in lector:
        tiempos.append(float(fila["t_s"]))
        fases.append(fila["phase"])
        for c in canales:
            valores[c].append(int(fila[c]))

FS = cfg.fs_de(tiempos)

for canal in canales:
    v = valores[canal]
    media_total = statistics.mean(v)
    y = cfg.notch([x - media_total for x in v], FS)
    print(f"\n{canal}  (fs = {FS} Hz)")
    print(f"{'fase':<9}{'n':>7}{'media':>8}{'desv':>8}{'desv_notch':>12}{'min':>6}{'max':>6}{'satur.':>8}")
    for fase in ("rest", "warning", "move", "between"):
        idx = [i for i, p in enumerate(fases) if p == fase]
        if not idx:
            continue
        crudo = [v[i] for i in idx]
        filtrado = [y[i] for i in idx if i >= SALTAR]
        sat = sum(1 for x in crudo if x <= cfg.SAT_LO or x >= cfg.SAT_HI)
        dn = statistics.pstdev(filtrado) if len(filtrado) > 1 else float("nan")
        print(f"{fase:<9}{len(crudo):>7}{statistics.mean(crudo):>8.1f}"
              f"{statistics.pstdev(crudo):>8.1f}{dn:>12.1f}{min(crudo):>6}{max(crudo):>6}{sat:>8}")
