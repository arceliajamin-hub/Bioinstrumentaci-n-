#!/usr/bin/env python3
"""
Myonex - ver una grabacion: cruda (sin offset) y con el notch de la red.

Uso:  py ver.py data/raw/s00_r02.csv
Requiere (una sola vez):  py -m pip install matplotlib

Colores: azul = reposo, amarillo = aviso, rojo = movimiento, gris = descanso.
"""
import csv
import sys

import matplotlib.pyplot as plt

import config as cfg

if len(sys.argv) != 2:
    sys.exit("Uso: py ver.py data/raw/sXX_rYY.csv")

t, x, fase = [], [], []
with open(sys.argv[1], newline="", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        t.append(float(r["t_s"]))
        x.append(int(r[cfg.COLUMNA]))
        fase.append(r["phase"])

fs = cfg.fs_de(t)
m = sum(x) / len(x)
x = [v - m for v in x]  # quita el offset
y = cfg.notch(x, fs)

colores = {"rest": "#cfe8ff", "warning": "#ffe9a8", "move": "#ffc9c9", "between": "#e6e6e6"}
fig, ejes = plt.subplots(2, 1, sharex=True, figsize=(12, 6))
fig.suptitle(f"{cfg.PROYECTO} - {sys.argv[1]}")
for eje, senal, titulo in ((ejes[0], x, "Cruda (sin offset)"),
                           (ejes[1], y, f"Con notch de {cfg.NOTCH_F0:.0f} Hz")):
    ini = 0
    for i in range(1, len(fase) + 1):
        if i == len(fase) or fase[i] != fase[ini]:
            eje.axvspan(t[ini], t[i - 1], color=colores.get(fase[ini], "white"), alpha=0.6, lw=0)
            ini = i
    eje.plot(t, senal, lw=0.6, color="k")
    eje.set_ylabel("cuentas del ADC")
    eje.set_title(titulo)
ejes[1].set_xlabel("tiempo (s)")
plt.tight_layout()
plt.show()
