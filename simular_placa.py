#!/usr/bin/env python3
"""
Myonex - simula, muestra por muestra, lo que hara la placa y lo compara con el modelo entrenado.

Uso:  py simular_placa.py                 # sesiones 1 a 4 (entrenamiento)
      py simular_placa.py --alfa 0.001    # otra velocidad para seguir el offset
Requiere haber corrido: procesar.py, features.py y entrenar.py (con --features A).

Algoritmo de la placa (el mismo de placa_emg.ino), causal y muestra por muestra:
  1. offset: promedio movil exponencial (dc += alfa * (muestra - dc)); arranca con el promedio
     de las primeras 64 muestras (la persona debe estar en reposo al encender)
  2. notch (el mismo del firmware; frecuencia en config.py)
  3. RMS de las ultimas 400 muestras (200 ms)
  4. el arbol (emg_model_predict) decide: 0 = reposo, 1 = movimiento

Compara, sobre las mismas ventanas etiquetadas de features.py:
  - 'offline': RMS calculado como en el entrenamiento (offset = promedio de TODA la grabacion)
  - 'placa'  : RMS calculado como lo hara la placa (offset que se va siguiendo)
Si 'placa' acierta casi igual que 'offline', el algoritmo de la placa es valido.
Se niega a leer las sesiones de prueba (SESIONES_TEST de config.py).
"""
import argparse
import csv
import glob
import json
import math
import os
import re

import joblib
import numpy as np

import config as cfg

p = argparse.ArgumentParser()
p.add_argument("--sesiones", type=int, nargs="+", default=None,
               help="por defecto: todas las de entrenamiento que haya en data/raw")
p.add_argument("--alfa", type=float, default=0.0005, help="seguimiento del offset (0.0005 = ~1 s a 2000 Hz)")
p.add_argument("--n-ini", type=int, default=64, help="muestras para el offset inicial")
args = p.parse_args()
if args.sesiones and any(s in cfg.SESIONES_TEST for s in args.sesiones):
    raise SystemExit(f"Las sesiones {cfg.SESIONES_TEST} son de prueba. No se usan aqui.")

info = json.load(open("data/features_info.json"))
guardado = joblib.load("modelo/modelo.joblib")
if guardado["features"] != ["rms"]:
    raise SystemExit("Este script usa el modelo de solo RMS: py entrenar.py --features A --modelo arbol")
modelo = guardado["modelo"]

notch_coef = cfg.notch_coef


def senal_de_la_placa(raw, fs, alfa, n_ini):
    """Offset movil + notch, muestra por muestra (como placa_emg.ino)."""
    b0, b1, b2, a1, a2 = notch_coef(fs)
    dc = sum(raw[:n_ini]) / n_ini
    xn1 = xn2 = yn1 = yn2 = 0.0
    y = np.empty(len(raw))
    for i, v in enumerate(raw):
        dc += alfa * (v - dc)
        x = v - dc
        out = b0 * x + b1 * xn1 + b2 * xn2 - a1 * yn1 - a2 * yn2
        xn2, xn1 = xn1, x
        yn2, yn1 = yn1, out
        y[i] = out
    return y


def ventanas_etiquetadas(fase, trial, rech, W, H, saltar, recorte):
    """Misma regla que features.py: devuelve [(inicio, etiqueta)]."""
    res, i, n = [], 0, len(fase)
    while i < n:
        j = i
        while j < n and trial[j] == trial[i] and fase[j] == fase[i]:
            j += 1
        if fase[i] in ("rest", "move") and not any(rech[i:j]):
            et = 1 if fase[i] == "move" else 0
            ini = max(i, saltar) + (recorte if et == 1 else 0)
            while ini + W <= j:
                res.append((ini, et))
                ini += H
        i = j
    return res


patron = re.compile(r"s(\d+)_r(\d+)\.csv$", re.IGNORECASE)
tot = {"n": 0, "ok_off": 0, "ok_placa": 0, "igual": 0}
por_sesion = {}
cociente = []
for ruta in sorted(glob.glob(os.path.join(cfg.RAW, "*.csv"))):
    nombre = os.path.basename(ruta)
    m = patron.search(nombre)
    if not m:
        continue
    s_ = int(m.group(1))
    if s_ == cfg.SESION_PRUEBAS or s_ in cfg.SESIONES_TEST or (args.sesiones and s_ not in args.sesiones):
        continue
    ses = int(m.group(1))
    raw, t, fase, trial = [], [], [], []
    with open(ruta, newline="") as f:
        for fila in csv.DictReader(f):
            raw.append(int(fila[cfg.COLUMNA]))
            t.append(float(fila["t_s"]))
            fase.append(fila["phase"])
            trial.append(int(fila["trial"]))
    rech, limpio = [], []
    ruta_proc = os.path.join(cfg.PROCESADAS, nombre)
    if not os.path.exists(ruta_proc):
        print(f"AVISO: falta {ruta_proc} (corre procesar.py); se omite {nombre}.")
        continue
    with open(ruta_proc, newline="") as f:
        for fila in csv.DictReader(f):
            rech.append(int(fila["rejected"]))
            limpio.append(float(fila["ch2_clean"]))
    limpio = np.array(limpio)
    fs = cfg.fs_de(t)
    W = int(round(info["ventana_ms"] * fs / 1000))
    H = int(round(info["paso_ms"] * fs / 1000))
    saltar = int(round(info["saltar_s"] * fs))
    recorte = int(round(info["recorte_move_ms"] * fs / 1000))

    y_placa = senal_de_la_placa(raw, fs, args.alfa, args.n_ini)
    cs = np.concatenate([[0.0], np.cumsum(y_placa ** 2)])
    for ini, et in ventanas_etiquetadas(fase, trial, rech, W, H, saltar, recorte):
        rms_off = float(np.sqrt(np.mean(limpio[ini:ini + W] ** 2)))
        rms_placa = float(np.sqrt((cs[ini + W] - cs[ini]) / W))
        pred_off = int(modelo.predict([[rms_off]])[0])
        pred_placa = int(modelo.predict([[rms_placa]])[0])
        d = por_sesion.setdefault(ses, {"n": 0, "ok_off": 0, "ok_placa": 0, "igual": 0})
        for dic in (d, tot):
            dic["n"] += 1
            dic["ok_off"] += pred_off == et
            dic["ok_placa"] += pred_placa == et
            dic["igual"] += pred_off == pred_placa
        if rms_off > 0:
            cociente.append(rms_placa / rms_off)

if not tot["n"]:
    raise SystemExit("No encontre grabaciones de esas sesiones en data/raw con su copia en data/processed.")
print(f"Offset movil con alfa = {args.alfa} (constante de tiempo ~{1 / (args.alfa * cfg.FS):.1f} s)\n")
print(f"{'sesion':<8}{'ventanas':>9}{'offline':>10}{'placa':>9}{'coinciden':>11}")
for ses in sorted(por_sesion):
    d = por_sesion[ses]
    print(f"{ses:<8}{d['n']:>9}{d['ok_off'] / d['n']:>10.3f}{d['ok_placa'] / d['n']:>9.3f}{d['igual'] / d['n']:>11.3f}")
print(f"{'todas':<8}{tot['n']:>9}{tot['ok_off'] / tot['n']:>10.3f}{tot['ok_placa'] / tot['n']:>9.3f}{tot['igual'] / tot['n']:>11.3f}")
c = np.array(cociente)
print(f"\nRMS placa / RMS offline: mediana {np.median(c):.3f}, percentil 5 = {np.percentile(c, 5):.3f}, "
      f"percentil 95 = {np.percentile(c, 95):.3f}")
print("offline = como se entreno; placa = como lo hara la placa. 'coinciden' = decisiones iguales.")