#!/usr/bin/env python3
"""
Myonex - compara conjuntos de features y modelos SOLO con las sesiones de entrenamiento.

Uso:  py validar.py

Validacion "dejar una sesion fuera": si hay sesiones 1 a 4, entrena con tres y prueba
con la cuarta, y repite con cada una. Asi cada prueba usa electrodos que el modelo no vio
(como en la prueba final) y no se mezclan ensayos de una misma sesion.

Conjuntos de features:  A = rms | B = rms, mav, wl, zc | C = B + mdf
Modelos: arbol (profundidad 4), bosque (10 arboles, profundidad 4), red (1 capa de 8),
         logistica (solo como referencia en la computadora).

Lee unicamente data/features_train.csv. Escribe modelo/validacion.csv.
"""
import csv
import os

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

import config as cfg

ENTRADA = "data/features_train.csv"
CONJUNTOS = {"A": ["rms"], "B": ["rms", "mav", "wl", "zc"], "C": ["rms", "mav", "wl", "zc", "mdf"]}
MODELOS = {
    "arbol": lambda: DecisionTreeClassifier(max_depth=4, random_state=0),
    "bosque": lambda: RandomForestClassifier(n_estimators=10, max_depth=4, random_state=0),
    "red": lambda: make_pipeline(StandardScaler(),
                                 MLPClassifier(hidden_layer_sizes=(8,), max_iter=2000, random_state=0)),
    "logistica": lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
}

if not os.path.exists(ENTRADA):
    raise SystemExit("No existe data/features_train.csv. Corre primero: py features.py")

with open(ENTRADA, newline="") as f:
    filas = list(csv.DictReader(f))
sesiones = np.array([int(r["session"]) for r in filas])
y = np.array([int(r["label"]) for r in filas])
lista = sorted(int(s) for s in set(sesiones))
if len(lista) < 2:
    raise SystemExit("Se necesitan al menos 2 sesiones de entrenamiento.")
print(f"Sesiones de entrenamiento: {lista} | ventanas: {len(y)} "
      f"(reposo {int((y == 0).sum())}, movimiento {int((y == 1).sum())})\n")

resultados = []
for cj, cols in CONJUNTOS.items():
    X = np.array([[float(r[c]) for c in cols] for r in filas])
    for nombre, fabrica in MODELOS.items():
        acc, bal = [], []
        for s in lista:
            ent, pru = sesiones != s, sesiones == s
            modelo = fabrica().fit(X[ent], y[ent])
            pred = modelo.predict(X[pru])
            acc.append(accuracy_score(y[pru], pred))
            bal.append(balanced_accuracy_score(y[pru], pred))
        resultados.append((cj, nombre, float(np.mean(acc)), float(np.min(acc)), float(np.mean(bal)), acc))

resultados.sort(key=lambda r: -r[2])
print(f"{'features':<9}{'modelo':<11}{'acc media':>10}{'acc peor':>10}{'acc bal.':>10}   por sesion fuera")
for cj, nombre, media, peor, bal, acc in resultados:
    por = " ".join(f"{a:.2f}" for a in acc)
    print(f"{cj:<9}{nombre:<11}{media:>10.3f}{peor:>10.3f}{bal:>10.3f}   {por}")

os.makedirs("modelo", exist_ok=True)
with open("modelo/validacion.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["features", "modelo", "acc_media", "acc_peor", "acc_balanceada"] +
               [f"acc_fuera_s{s}" for s in lista])
    for cj, nombre, media, peor, bal, acc in resultados:
        w.writerow([cj, nombre, round(media, 4), round(peor, 4), round(bal, 4)] +
                   [round(a, 4) for a in acc])
print("\nGuardado: modelo/validacion.csv")
print(f"Meta final: mas de {cfg.META_EXACTITUD} en sesiones nuevas. "
      "Si dos opciones empatan, escojan la mas simple.")
print("Recuerden: esta decision se toma SIN abrir las sesiones de prueba.")
