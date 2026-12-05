#!/usr/bin/env python3
"""
Myonex - ventanas y features a partir de data/processed/ (senal sin offset y con notch).

Uso:  py features.py
Requiere (una sola vez):  py -m pip install numpy scikit-learn emlearn

Que hace:
  1. Recorre cada grabacion de data/processed/ y toma los tramos de 'rest' y 'move'
     (el aviso y el descanso entre ensayos se descartan).
  2. Salta los primeros 0.25 s de la grabacion (el filtro se acomoda), los ensayos
     marcados como rechazados y los primeros --recorte-move-ms del movimiento
     (la actividad empieza unos 0.4 s despues del cue).
  3. Parte cada tramo en ventanas de --ventana-ms cada --paso-ms y calcula, por ventana:
       rms  = raiz del promedio de los cuadrados (tamano de la senal)
       mav  = promedio del valor absoluto
       wl   = longitud de onda (suma de |diferencias|)
       zc   = cruces por cero (solo si el salto es mayor que --zc-umbral cuentas)
       mdf  = frecuencia mediana entre 20 y 500 Hz
     Etiqueta: 0 = reposo, 1 = movimiento.
  4. Escribe DOS archivos separados, para no mezclar entrenamiento y prueba:
       data/features_train.csv   sesiones de entrenamiento (todas menos --test)
       data/features_test.csv    sesiones de prueba (--test, por defecto SESIONES_TEST de config.py)
     Solo probar_test.py debe leer el de prueba, y una sola vez.
"""
import argparse
import csv
import glob
import json
import os
import re

import numpy as np

import config as cfg

p = argparse.ArgumentParser()
p.add_argument("--ventana-ms", type=float, default=cfg.VENTANA_MS)
p.add_argument("--paso-ms", type=float, default=cfg.PASO_MS)
p.add_argument("--recorte-move-ms", type=float, default=cfg.RECORTE_MOVE_MS)
p.add_argument("--zc-umbral", type=float, default=cfg.ZC_UMBRAL)
p.add_argument("--test", type=int, nargs="+", default=cfg.SESIONES_TEST)
p.add_argument("--procesadas", default=cfg.PROCESADAS)
p.add_argument("--out", default="data")
args = p.parse_args()

SALTAR_S = 0.25
patron = re.compile(r"s(\d+)_r(\d+)\.csv$", re.IGNORECASE)
archivos = [r for r in sorted(glob.glob(os.path.join(args.procesadas, "*.csv")))
            if patron.search(os.path.basename(r))]
if not archivos:
    raise SystemExit(f"No hay archivos en {args.procesadas}. Corre primero: py procesar.py")


def caracteristicas(x, fs, zc_umbral):
    rms = float(np.sqrt(np.mean(x * x)))
    mav = float(np.mean(np.abs(x)))
    dx = np.abs(np.diff(x))
    wl = float(np.sum(dx))
    zc = int(np.sum((x[:-1] * x[1:] < 0) & (dx >= zc_umbral)))
    espectro = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    f = np.fft.rfftfreq(len(x), 1.0 / fs)
    banda = (f >= 20) & (f <= 500)
    acum = np.cumsum(espectro[banda])
    mdf = float(f[banda][np.searchsorted(acum, acum[-1] / 2)]) if acum[-1] > 0 else 0.0
    return rms, mav, wl, zc, mdf


columnas = ["file", "session", "rec", "trial", "label", "start_s", "rms", "mav", "wl", "zc", "mdf"]
filas = {"train": [], "test": []}
cuenta = {}
fs_global = None

for ruta in archivos:
    nombre = os.path.basename(ruta)
    m = patron.search(nombre)
    sesion, rec = int(m.group(1)), int(m.group(2))
    if sesion == cfg.SESION_PRUEBAS:
        continue
    destino = "test" if sesion in args.test else "train"
    t, x, trial, fase, rech = [], [], [], [], []
    with open(ruta, newline="") as f:
        for fila in csv.DictReader(f):
            t.append(float(fila["t_s"]))
            x.append(float(fila["ch2_clean"]))
            trial.append(int(fila["trial"]))
            fase.append(fila["phase"])
            rech.append(int(fila["rejected"]))
    x = np.array(x)
    fs = cfg.fs_de(t)
    fs_global = fs
    W = int(round(args.ventana_ms * fs / 1000))
    H = int(round(args.paso_ms * fs / 1000))
    saltar = int(round(SALTAR_S * fs))
    recorte = int(round(args.recorte_move_ms * fs / 1000))

    i = 0
    n = len(x)
    while i < n:
        j = i
        while j < n and trial[j] == trial[i] and fase[j] == fase[i]:
            j += 1
        if fase[i] in ("rest", "move") and not any(rech[i:j]):
            etiqueta = 1 if fase[i] == "move" else 0
            ini = max(i, saltar) + (recorte if etiqueta == 1 else 0)
            while ini + W <= j:
                rms, mav, wl, zc, mdf = caracteristicas(x[ini:ini + W], fs, args.zc_umbral)
                filas[destino].append([nombre, sesion, rec, trial[i], etiqueta,
                                       round(t[ini], 4), round(rms, 3), round(mav, 3),
                                       round(wl, 3), zc, round(mdf, 1)])
                clave = (destino, sesion, etiqueta)
                cuenta[clave] = cuenta.get(clave, 0) + 1
                ini += H
        i = j

os.makedirs(args.out, exist_ok=True)
for destino in ("train", "test"):
    with open(os.path.join(args.out, f"features_{destino}.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(columnas)
        w.writerows(filas[destino])

with open(os.path.join(args.out, "features_info.json"), "w") as f:
    json.dump({"ventana_ms": args.ventana_ms, "paso_ms": args.paso_ms,
               "recorte_move_ms": args.recorte_move_ms, "zc_umbral": args.zc_umbral,
               "fs_hz": fs_global, "saltar_s": SALTAR_S}, f, indent=2)

print(f"Ventanas de {args.ventana_ms:.0f} ms cada {args.paso_ms:.0f} ms (fs = {fs_global} Hz)")
print(f"{'conjunto':<10}{'sesion':>7}{'reposo':>8}{'movimiento':>12}")
for (destino, sesion) in sorted({(d, s) for d, s, _ in cuenta}):
    print(f"{destino:<10}{sesion:>7}{cuenta.get((destino, sesion, 0), 0):>8}"
          f"{cuenta.get((destino, sesion, 1), 0):>12}")
print(f"\nEscrito: {args.out}/features_train.csv ({len(filas['train'])} ventanas), "
      f"{args.out}/features_test.csv ({len(filas['test'])} ventanas), {args.out}/features_info.json")
print("Para decidir features y modelo usen SOLO features_train.csv (validar.py).")