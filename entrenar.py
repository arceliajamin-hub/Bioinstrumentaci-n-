#!/usr/bin/env python3
"""
Myonex - entrena el modelo elegido con TODAS las sesiones de entrenamiento y lo convierte con emlearn.

Uso (ejemplos):
    py entrenar.py --features B --modelo arbol
    py entrenar.py --features B --modelo bosque --profundidad 4 --arboles 10
    py entrenar.py --features C --modelo red

Lee unicamente data/features_train.csv. Escribe en la carpeta modelo/:
    modelo.joblib       modelo de scikit-learn (lo usa probar_test.py)
    emg_model.h         el mismo modelo en C, para la placa (emlearn)
    modelo_info.json    orden de las features, ventana, funcion y como usarlo en la placa

Regla: despues de abrir las sesiones de prueba (probar_test.py) ya no se reentrena;
este script se niega si existe modelo/test_abierto.txt (a menos que uses --forzar).
"""
import argparse
import copy
import csv
import json
import os

import emlearn
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

import config as cfg

CONJUNTOS = {"A": ["rms"], "B": ["rms", "mav", "wl", "zc"], "C": ["rms", "mav", "wl", "zc", "mdf"]}

p = argparse.ArgumentParser()
p.add_argument("--features", choices=list(CONJUNTOS), default="B")
p.add_argument("--modelo", choices=["arbol", "bosque", "red"], default="arbol")
p.add_argument("--profundidad", type=int, default=4)
p.add_argument("--arboles", type=int, default=10)
p.add_argument("--forzar", action="store_true", help="reentrenar aunque ya se abrio la prueba")
args = p.parse_args()

if os.path.exists("modelo/test_abierto.txt") and not args.forzar:
    raise SystemExit("Ya se abrieron las sesiones de prueba (modelo/test_abierto.txt).\n"
                     "Reentrenar despues de ver esos resultados rompe la regla del protocolo.")
if not os.path.exists("data/features_train.csv"):
    raise SystemExit("No existe data/features_train.csv. Corre primero: py features.py")

cols = CONJUNTOS[args.features]
with open("data/features_train.csv", newline="") as f:
    filas = list(csv.DictReader(f))
X = np.array([[float(r[c]) for c in cols] for r in filas])
y = np.array([int(r["label"]) for r in filas])
sesiones = sorted({int(r["session"]) for r in filas})
print(f"Entrenando con sesiones {sesiones}: {len(y)} ventanas, features {cols}")

if args.modelo == "arbol":
    clf = DecisionTreeClassifier(max_depth=args.profundidad, random_state=0).fit(X, y)
    exportable = clf
elif args.modelo == "bosque":
    clf = RandomForestClassifier(n_estimators=args.arboles, max_depth=args.profundidad,
                                 random_state=0).fit(X, y)
    exportable = clf
else:
    clf = make_pipeline(StandardScaler(),
                        MLPClassifier(hidden_layer_sizes=(8,), max_iter=2000, random_state=0)).fit(X, y)
    # Se integra la normalizacion en la primera capa para que la placa reciba las
    # features SIN normalizar: relu(((x - media) / escala) W + b) = relu(x (W/escala) + b')
    escala, red = clf[0], clf[-1]
    exportable = copy.deepcopy(red)
    W1, b1 = red.coefs_[0], red.intercepts_[0]
    exportable.coefs_[0] = W1 / escala.scale_[:, None]
    exportable.intercepts_[0] = b1 - (escala.mean_ / escala.scale_) @ W1
    assert np.allclose(exportable.predict_proba(X), clf.predict_proba(X), atol=1e-6), \
        "La normalizacion integrada no coincide con la original"

print(f"Exactitud sobre las mismas ventanas de entrenamiento: {accuracy_score(y, clf.predict(X)):.3f} "
      "(solo informativa, no sirve para decidir)")

os.makedirs("modelo", exist_ok=True)
info_fe = {}
if os.path.exists("data/features_info.json"):
    with open("data/features_info.json") as f:
        info_fe = json.load(f)

kwargs = {"dtype": "float"} if args.modelo != "red" else {}
convertido = emlearn.convert(exportable, method="inline", **kwargs)
convertido.save(file="modelo/emg_model.h", name="emg_model")
joblib.dump({"modelo": clf, "features": cols, "tipo": args.modelo}, "modelo/modelo.joblib")

info = {
    "proyecto": cfg.PROYECTO,
    "tipo": args.modelo,
    "features_en_orden": cols,
    "entrenado_con_sesiones": sesiones,
    "ventanas_de_entrenamiento": int(len(y)),
    "clases": {"0": "reposo", "1": "movimiento"},
    "ventana": info_fe,
    "funcion_en_c": "int emg_model_predict(const float *features, int features_length)",
    "como_usar_en_la_placa": (
        "Calcular las features de cada ventana en este orden y con las mismas definiciones "
        f"(ver features.py), sobre la senal sin offset y con notch de {cfg.NOTCH_F0:.0f} Hz. Pasar el arreglo de "
        "floats a emg_model_predict(). Devuelve 0 (reposo) o 1 (movimiento)."),
}
if args.modelo == "red":
    info["nota_red"] = ("El modelo C usa eml_net.h de emlearn: copiar esa cabecera "
                        f"({emlearn.includedir}) junto al proyecto. La normalizacion ya va integrada.")
with open("modelo/modelo_info.json", "w", encoding="utf-8") as f:
    json.dump(info, f, indent=2, ensure_ascii=False)

print("\nGuardado en modelo/: modelo.joblib, emg_model.h y modelo_info.json")
print(f"Orden de las features en la placa: {cols}")
print("Siguiente (UNA sola vez, al final): py probar_test.py")