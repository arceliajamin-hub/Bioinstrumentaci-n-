#!/usr/bin/env python3
"""
Myonex - aplica el preprocesamiento de PROTOCOL.md (seccion 4) a las grabaciones de
data/raw/ y escribe el resultado en data/processed/. NO modifica data/raw/.

Pasos (los mismos que muestran revisar.py y ver.py):
  1. Resta la media de la grabacion (quita el offset).
  2. Notch IIR de 2.o orden, el mismo del firmware (frecuencia y r en config.py).
No hay filtro pasa-banda digital: ya lo hace el hardware.
Las ventanas y las features se deciden despues, solo con las sesiones de entrenamiento.

Uso:
    py procesar.py                          # todas las grabaciones de data/raw/
    py procesar.py data/raw/s01_r01.csv     # una sola

Salida: data/processed/sXX_rYY.csv con las columnas
    sample, t_s, ch2_clean, trial, phase, rejected
  rejected = 1 si ese ensayo esta marcado como 'rechazar' en data/quality_trials.csv
  (lo genera armar_tablas.py; si no existe, rejected = 0 en todo).
Los primeros ~0.25 s de cada grabacion (el filtro se acomoda) caen en el reposo inicial.
La sesion 0 (pruebas) se ignora.
"""
import csv
import glob
import os
import re
import sys

import config as cfg

CALIDAD = "data/quality_trials.csv"

if len(sys.argv) > 2:
    sys.exit("Uso: py procesar.py [data/raw/sXX_rYY.csv]")

patron = re.compile(r"s(\d+)_r(\d+)\.csv$", re.IGNORECASE)
if len(sys.argv) == 2:
    archivos = [sys.argv[1]]
else:
    archivos = []
    for r in sorted(glob.glob(os.path.join(cfg.RAW, "*.csv"))):
        m = patron.search(os.path.basename(r))
        if m and int(m.group(1)) != cfg.SESION_PRUEBAS:
            archivos.append(r)
if not archivos:
    sys.exit(f"No hay grabaciones sXX_rYY.csv (sesion 1 o mayor) en {cfg.RAW}")

rechazados = set()
if os.path.exists(CALIDAD):
    with open(CALIDAD, newline="") as f:
        for fila in csv.DictReader(f):
            if fila["suggestion"] == "rechazar":
                rechazados.add((fila["file"], int(fila["trial"])))
else:
    print("AVISO: no existe data/quality_trials.csv (corre primero armar_tablas.py): rejected = 0")

os.makedirs(cfg.PROCESADAS, exist_ok=True)
total = 0
for ruta in archivos:
    nombre = os.path.basename(ruta)
    muestra, tiempo, valor, ensayo, fase = [], [], [], [], []
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        for fila in csv.DictReader(f):
            muestra.append(int(fila["sample"]))
            tiempo.append(float(fila["t_s"]))
            valor.append(int(fila[cfg.COLUMNA]))
            ensayo.append(int(fila["trial"]))
            fase.append(fila["phase"])
    if len(valor) < 2:
        print(f"AVISO: {nombre} esta vacio; se omite.")
        continue
    fs = cfg.fs_de(tiempo)
    media = sum(valor) / len(valor)
    limpio = cfg.notch([v - media for v in valor], fs)
    with open(os.path.join(cfg.PROCESADAS, nombre), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sample", "t_s", "ch2_clean", "trial", "phase", "rejected"])
        for i in range(len(valor)):
            w.writerow([muestra[i], f"{tiempo[i]:.4f}", f"{limpio[i]:.2f}", ensayo[i], fase[i],
                        1 if (nombre, ensayo[i]) in rechazados else 0])
    total += 1
    print(f"{nombre}: {len(valor)} muestras, offset restado = {media:.1f} cuentas")

print(f"\nListo: {total} grabaciones procesadas en {cfg.PROCESADAS}/ ({cfg.RAW}/ no se modifico).")
