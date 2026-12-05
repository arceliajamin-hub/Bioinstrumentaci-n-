#!/usr/bin/env python3
"""
Myonex - arma los borradores de data/metadata.csv y de la tabla de calidad
leyendo los CSV crudos de data/raw/ (no modifica ningun dato crudo).

Uso (desde la carpeta del repo):
    py armar_tablas.py
    py armar_tablas.py --test 5 6        # sesiones que van al conjunto de prueba
    py armar_tablas.py --forzar          # sobrescribe data/metadata.csv si ya existe

Genera:
  data/metadata.csv        una fila por grabacion (columnas del PDF + 'file')
  data/quality_trials.csv  una fila por ensayo, con rechazo SUGERIDO y razon
  data/quality_table.md    tabla lista para pegar en QUALITY-REPORT.md

Y imprime un resumen (grabaciones, ensayos, rechazados) para el README.

IMPORTANTE: los rechazos son una sugerencia automatica con los criterios de
PROTOCOL.md (saturacion, muestras perdidas, ensayo incompleto, frecuencia
fuera de rango). Revisenlos y agreguen a mano los motivos que el script no ve
(electrodo despegado, la persona se movio antes del cue, etc.).
La sesion 0 (pruebas) se ignora.
"""
import argparse
import csv
import datetime
import glob
import os
import re
import statistics
import sys

import config as cfg

# ----------------------------------------------------------------------
# Datos fijos del experimento
# ----------------------------------------------------------------------
# Datos fijos del experimento: se editan en config.py, no aqui.
ELECTRODE_TYPE = cfg.ELECTRODE_TYPE
ELECTRODE_DISTANCE_CM = cfg.ELECTRODE_DISTANCE_CM
SKIN_PREPARATION = cfg.SKIN_PREPARATION
SENSOR_MODEL = cfg.SENSOR_MODEL
GAIN = cfg.GAIN
ADC_BITS = cfg.ADC_BITS
SAT_LO, SAT_HI = cfg.SAT_LO, cfg.SAT_HI
FS_TOLERANCIA = cfg.FS_TOLERANCIA
FS_NOMINAL = cfg.FS

p = argparse.ArgumentParser()
p.add_argument("--raw", default=cfg.RAW, help="carpeta con los CSV crudos")
p.add_argument("--out", default="data", help="carpeta de salida")
p.add_argument("--test", type=int, nargs="+", default=cfg.SESIONES_TEST,
               help=f"sesiones del conjunto de prueba (default: {cfg.SESIONES_TEST})")
p.add_argument("--forzar", action="store_true",
               help="sobrescribir data/metadata.csv si ya existe")
args = p.parse_args()
cfg.avisar_si_falta_revisar()

patron = re.compile(r"s(\d+)_r(\d+)\.csv$", re.IGNORECASE)
archivos = []
for ruta in sorted(glob.glob(os.path.join(args.raw, "*.csv"))):
    m = patron.search(os.path.basename(ruta))
    if not m:
        continue
    sesion, rec = int(m.group(1)), int(m.group(2))
    if sesion == cfg.SESION_PRUEBAS:
        continue  # pruebas
    archivos.append((sesion, rec, ruta))
archivos.sort()

if not archivos:
    sys.exit(f"No hay grabaciones sXX_rYY.csv (con sesion 1 o mayor) en {args.raw}")

# ----------------------------------------------------------------------
# Datos de auto_quality.csv (lo escribe grabar.py): perdidas, lineas corruptas...
# ----------------------------------------------------------------------
auto = {}
ruta_auto = os.path.join(os.path.dirname(args.raw.rstrip("/\\")) or ".", "auto_quality.csv")
if os.path.exists(ruta_auto):
    with open(ruta_auto, newline="", encoding="utf-8-sig") as f:
        filas = [r for r in csv.reader(f) if any(c.strip() for c in r)]
    if filas:
        if filas[0][0].strip() == "file":
            cabecera, filas = [c.strip() for c in filas[0]], filas[1:]
        else:  # sin encabezado: se asume el orden estandar
            base = ["file", "samples", "expected", "lost", "bad_lines"]
            resto = len(filas[0]) - len(base) - 1
            cabecera = base + [f"sat_{i}" for i in range(resto)] + ["fs_real_hz"]
        for r in filas:
            d = dict(zip(cabecera, [c.strip() for c in r]))
            auto[os.path.basename(d.get("file", "").replace("\\", "/"))] = d


def a_entero(valor, defecto=None):
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return defecto


def a_float(valor, defecto=None):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return defecto


# ----------------------------------------------------------------------
# Procesar cada grabacion
# ----------------------------------------------------------------------
metadata, ensayos_csv, tabla = [], [], []
tot_ensayos = tot_rechazados = 0
fechas_por_archivo = []

for sesion, rec, ruta in archivos:
    nombre = os.path.basename(ruta)
    lineas_malas = 0
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        lector = csv.DictReader(f)
        canales = [c for c in lector.fieldnames if c.startswith("ch") and c.endswith("_raw")]
        usados = [cfg.COLUMNA] if cfg.COLUMNA in canales else canales
        muestra, tiempo, ensayo, fase = [], [], [], []
        valores = {c: [] for c in usados}
        for fila in lector:
            try:  # una linea corrupta no debe tumbar todo el script
                vals = (int(fila["sample"]), float(fila["t_s"]), int(fila["trial"]),
                        fila["phase"].strip(), [int(fila[c]) for c in usados])
            except (TypeError, ValueError, KeyError, AttributeError):
                lineas_malas += 1
                continue
            muestra.append(vals[0]); tiempo.append(vals[1])
            ensayo.append(vals[2]); fase.append(vals[3])
            for c, v in zip(usados, vals[4]):
                valores[c].append(v)
    if lineas_malas:
        print(f"AVISO: {nombre}: {lineas_malas} lineas ilegibles se saltaron.")
    n = len(muestra)
    if n < 2:
        print(f"AVISO: {nombre} esta vacio o tiene una sola muestra; se omite.")
        continue

    # fs a partir de toda la grabacion (no solo de las 2 primeras muestras,
    # que falla si justo ahi se perdio una muestra)
    if tiempo[-1] <= tiempo[0]:
        print(f"AVISO: {nombre}: t_s no avanza; se omite.")
        continue
    fs = round((muestra[-1] - muestra[0]) / (tiempo[-1] - tiempo[0]))

    # indices de cada ensayo, calculados una sola vez
    por_ensayo = {}
    for i, e in enumerate(ensayo):
        por_ensayo.setdefault(e, []).append(i)

    # duracion de cada fase = mediana entre ensayos (robusta a un primer
    # o ultimo ensayo incompleto; antes se usaba solo el primero)
    dur = {}
    for ph in ("rest", "warning", "move", "between"):
        cuentas = [sum(1 for i in idx if fase[i] == ph) for idx in por_ensayo.values()]
        dur[ph] = round(statistics.median(cuentas) / fs, 2)
    largo_ensayo = statistics.median(len(idx) for idx in por_ensayo.values())

    # fecha: la de modificacion del archivo (puede no ser la de grabacion si lo clonaron)
    fecha = datetime.date.fromtimestamp(os.path.getmtime(ruta)).isoformat()
    fechas_por_archivo.append(fecha)

    a = auto.get(nombre, {})
    fs_real = a_float(a.get("fs_real_hz"))
    esperadas = a_entero(a.get("expected"), n)
    perdidas_auto = a_entero(a.get("lost"))
    corruptas = a_entero(a.get("bad_lines"), 0) + lineas_malas
    fs_mal = fs_real is not None and abs(fs_real - FS_NOMINAL) / FS_NOMINAL > FS_TOLERANCIA

    sat_total = perdidas_total = 0
    rechazados, razones = [], []
    for t in sorted(por_ensayo):
        idx = por_ensayo[t]
        perdidas = sum(max(0, muestra[idx[k]] - muestra[idx[k - 1]] - 1) for k in range(1, len(idx)))
        sat = sum(1 for c in usados for i in idx
                  if valores[c][i] <= SAT_LO or valores[c][i] >= SAT_HI)
        motivos = []
        if sat:
            motivos.append(f"saturacion ({sat} muestras)")
        if perdidas:
            motivos.append(f"muestras perdidas ({perdidas})")
        if len(idx) < 0.99 * largo_ensayo:
            motivos.append(f"ensayo incompleto ({len(idx)} de {int(largo_ensayo)} muestras)")
        if fs_mal:
            motivos.append(f"frecuencia real {fs_real} Hz fuera de rango")
        sat_total += sat
        perdidas_total += perdidas
        tot_ensayos += 1
        if motivos:
            tot_rechazados += 1
            rechazados.append(t)
            razones.append(f"ensayo {t}: " + ", ".join(motivos))
        ensayos_csv.append([nombre, t, len(idx), perdidas, sat,
                            "rechazar" if motivos else "ok", "; ".join(motivos)])

    metadata.append([
        nombre, sesion, fecha, dur["rest"], dur["warning"], dur["move"], dur["between"],
        ELECTRODE_TYPE, ELECTRODE_DISTANCE_CM, SKIN_PREPARATION, SENSOR_MODEL,
        GAIN, fs, ADC_BITS, "test" if sesion in args.test else "train",
    ])

    perdidas_mostrar = perdidas_auto if perdidas_auto is not None else perdidas_total
    tabla.append([
        nombre, sesion, f"{n} / {esperadas}", perdidas_mostrar, corruptas, sat_total,
        fs_real if fs_real is not None else "—",
        ", ".join(str(t) for t in rechazados) if rechazados else "ninguno",
        "; ".join(razones) if razones else "—", "",
    ])

# ----------------------------------------------------------------------
# Escribir salidas
# ----------------------------------------------------------------------
os.makedirs(args.out, exist_ok=True)
ruta_meta = os.path.join(args.out, "metadata.csv")
if os.path.exists(ruta_meta) and not args.forzar:
    ruta_meta = os.path.join(args.out, "metadata_nuevo.csv")
    print(f"AVISO: ya existia data/metadata.csv; escribo {ruta_meta}. "
          "Usa --forzar para sobrescribir el original.")

with open(ruta_meta, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "session", "date", "rest_s", "warning_s", "move_s", "between_s",
                "electrode_type", "electrode_distance_cm", "skin_preparation",
                "sensor_model", "gain", "fs_hz", "adc_bits", "set"])
    w.writerows(metadata)

with open(os.path.join(args.out, "quality_trials.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "trial", "samples", "lost", "saturated", "suggestion", "reason"])
    w.writerows(ensayos_csv)

with open(os.path.join(args.out, "quality_table.md"), "w", encoding="utf-8") as f:
    f.write("| Archivo | Sesión | Muestras guardadas / esperadas | Perdidas | Líneas corruptas "
            "| Saturadas (canal 2) | Frecuencia real (Hz) | Ensayos rechazados "
            "| Razón del rechazo | Notas |\n")
    f.write("|---|---|---|---|---|---|---|---|---|---|\n")
    for fila in tabla:
        f.write("| " + " | ".join(str(c) for c in fila) + " |\n")
    f.write("\n> Ensayos rechazados y razones: sugerencia automática según los criterios de "
            "PROTOCOL.md. Confírmenla revisando la señal y agreguen en Notas los motivos que "
            "el script no ve (electrodo despegado, movimiento antes del cue, etc.).\n")

# ----------------------------------------------------------------------
# Resumen para el README
# ----------------------------------------------------------------------
sesiones = sorted({s for s, _, _ in archivos})
train = sum(1 for m in metadata if m[-1] == "train")
test = sum(1 for m in metadata if m[-1] == "test")
print("\n--- Resumen para el README ---")
print(f"grabaciones: {len(metadata)} | ensayos: {tot_ensayos} | sesiones: {len(sesiones)} {sesiones}")
print(f"ensayos rechazados (sugerencia): {tot_rechazados} de {tot_ensayos}")
print(f"grabaciones en train: {train} | en test: {test} (sesiones de prueba: {args.test})")
print(f"fechas (de la fecha de modificacion de los archivos): {sorted(set(fechas_por_archivo))}")
print("\nArchivos escritos:")
print(f"  {ruta_meta}\n  {os.path.join(args.out, 'quality_trials.csv')}\n"
      f"  {os.path.join(args.out, 'quality_table.md')}")
print("\nRevisen: las fechas pueden no ser las de grabacion si clonaron el repo en otra "
      "computadora, y los rechazos son una sugerencia.")