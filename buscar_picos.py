#!/usr/bin/env python3
"""
Myonex - busca actividad rara FUERA del movimiento en todas las grabaciones de data/raw/
(mismos criterios para todas).

Uso:  py buscar_picos.py

En 'rest' y 'warning' (antes del cue de movimiento) la senal deberia estar quieta. Se marca
una muestra a mas de 8 veces la desviacion robusta del reposo de esa grabacion (minimo 100 cuentas).
Puede ser un golpe al cable, un electrodo que se movio, una descarga, o la persona que se movio
antes del cue.

LIMITES (importante):
  - NO detecta picos DENTRO de la contraccion ni en 'between': una contraccion real ya tiene
    amplitudes muy variables y un criterio automatico simple da falsos positivos o se le escapan.
    Para eso, revisen las graficas con  py ver.py data/raw/NOMBRE.csv
  - NO detecta problemas lentos (un electrodo que se despega poco a poco, una caida de amplitud).
Es una ayuda, no un veredicto: confirmen cada caso con  py ver.py data/raw/NOMBRE.csv
La sesion 0 (pruebas) se ignora. Escribe data/picos_sospechosos.csv.
"""
import csv
import glob
import os
import re
import statistics

import config as cfg

SALIDA = "data/picos_sospechosos.csv"
K, MINIMO = 8.0, 100.0
patron = re.compile(r"s(\d+)_r(\d+)\.csv$", re.IGNORECASE)

archivos = []
for r in sorted(glob.glob(os.path.join(cfg.RAW, "*.csv"))):
    m = patron.search(os.path.basename(r))
    if m and int(m.group(1)) != cfg.SESION_PRUEBAS:
        archivos.append(r)
if not archivos:
    raise SystemExit(f"No hay grabaciones sXX_rYY.csv (sesion 1 o mayor) en {cfg.RAW}")

hallazgos = []
for ruta in archivos:
    nombre = os.path.basename(ruta)
    filas = []
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        for fila in csv.DictReader(f):
            filas.append((float(fila["t_s"]), int(fila[cfg.COLUMNA]), int(fila["trial"]), fila["phase"]))
    reposo = [v for _, v, _, ph in filas if ph == "rest"]
    if len(reposo) < 10:
        print(f"AVISO: {nombre} casi no tiene reposo; se omite.")
        continue
    mediana = statistics.median(reposo)
    mad = statistics.median(abs(v - mediana) for v in reposo)
    umbral = max(K * 1.4826 * mad, MINIMO)
    cuenta, maximo, t_max = {}, {}, {}
    for t, v, trial, ph in filas:
        if ph not in ("rest", "warning"):
            continue
        d = abs(v - mediana)
        if d > umbral:
            clave = (trial, ph)
            cuenta[clave] = cuenta.get(clave, 0) + 1
            if d > maximo.get(clave, 0):
                maximo[clave], t_max[clave] = d, t
    for (trial, ph), n in sorted(cuenta.items()):
        hallazgos.append([nombre, trial, ph, round(t_max[(trial, ph)], 2),
                          round(maximo[(trial, ph)]), n, round(umbral)])

if hallazgos:
    print(f"{'archivo':<14}{'ensayo':>7}  {'fase':<8}{'t(s)':>7}{'max (cuentas)':>15}{'muestras':>10}{'umbral':>8}")
    for h in hallazgos:
        print(f"{h[0]:<14}{h[1]:>7}  {h[2]:<8}{h[3]:>7}{h[4]:>15}{h[5]:>10}{h[6]:>8}")
else:
    print("No se encontro actividad rara en 'rest' ni 'warning'.")

os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
with open(SALIDA, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "trial", "phase", "t_s_of_max", "max_counts_from_rest_median", "samples_over", "threshold"])
    w.writerows(hallazgos)
print(f"\n{len(archivos)} grabaciones revisadas; {len(hallazgos)} ensayo/fase sospechosos. Guardado en {SALIDA}.")
print("Esto NO revisa la contraccion: para eso miren las graficas con  py ver.py data/raw/NOMBRE.csv")
