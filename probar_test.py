#!/usr/bin/env python3
"""
Myonex - abre las sesiones de PRUEBA (SESIONES_TEST de config.py) y mide el modelo.
Solo se hace UNA vez.

Uso:  py probar_test.py

Lee data/features_test.csv y modelo/modelo.joblib. Escribe modelo/resultado_test.txt y
crea modelo/test_abierto.txt para que no se repita ni se reentrene despues.
Meta: acertar mas de META_EXACTITUD (config.py) en sesiones que el modelo nunca vio.
"""
import argparse
import csv
import datetime
import os
import sys

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix

import config as cfg

p = argparse.ArgumentParser()
p.add_argument("--repetir", action="store_true", help="repetir aunque ya se abrio (rompe la regla)")
args = p.parse_args()

MARCA = "modelo/test_abierto.txt"
if os.path.exists(MARCA) and not args.repetir:
    print("Las sesiones de prueba YA se abrieron:")
    print(open(MARCA, encoding="utf-8").read())
    print("Ver el resultado en modelo/resultado_test.txt. No se repite.")
    sys.exit(1)
for archivo in ("data/features_test.csv", "modelo/modelo.joblib"):
    if not os.path.exists(archivo):
        raise SystemExit(f"Falta {archivo}. Corre antes features.py y entrenar.py.")

print("Esto abre las sesiones de prueba. Solo debe hacerse UNA vez, con el modelo ya elegido.")
if input("Escribe SI para continuar: ").strip().upper() != "SI":
    raise SystemExit("Cancelado. No se abrio nada.")

guardado = joblib.load("modelo/modelo.joblib")
modelo, cols = guardado["modelo"], guardado["features"]
with open("data/features_test.csv", newline="") as f:
    filas = list(csv.DictReader(f))
if not filas:
    raise SystemExit("data/features_test.csv esta vacio: no hay ventanas de las sesiones de prueba.")
X = np.array([[float(r[c]) for c in cols] for r in filas])
y = np.array([int(r["label"]) for r in filas])
sesiones = np.array([int(r["session"]) for r in filas])
pred = modelo.predict(X)

acc = accuracy_score(y, pred)
lineas = [
    f"{cfg.PROYECTO} - prueba abierta: {datetime.datetime.now():%Y-%m-%d %H:%M}",
    f"Modelo: {guardado['tipo']} | features: {cols}",
    f"Sesiones de prueba: {sorted(set(sesiones.tolist()))} | ventanas: {len(y)}",
    f"Exactitud: {acc:.3f} | exactitud balanceada: {balanced_accuracy_score(y, pred):.3f}",
    "Matriz de confusion (filas = real, columnas = predicho; 0 reposo, 1 movimiento):",
    str(confusion_matrix(y, pred, labels=[0, 1])),
]
for s in sorted(set(sesiones.tolist())):
    m = sesiones == s
    lineas.append(f"  sesion {s}: exactitud {accuracy_score(y[m], pred[m]):.3f}")
lineas.append(f"META (> {cfg.META_EXACTITUD}): " + ("CUMPLIDA" if acc > cfg.META_EXACTITUD else "NO cumplida"))
texto = "\n".join(lineas)
print("\n" + texto)

os.makedirs("modelo", exist_ok=True)
with open("modelo/resultado_test.txt", "w", encoding="utf-8") as f:
    f.write(texto + "\n")
with open(MARCA, "w", encoding="utf-8") as f:
    f.write(f"Abierta el {datetime.datetime.now():%Y-%m-%d %H:%M}\n")
print("\nGuardado: modelo/resultado_test.txt. Desde aqui no se reentrena ni se cambian decisiones.")
