#!/usr/bin/env python3
"""
Myonex - sube a ThingSpeak lo que decide el modelo, con sus metadatos.

Campos del canal (como los creaste):  field1 = RMS | field2 = Clase | field3 = Ventanas
  field1: RMS promedio del intervalo (cuentas del ADC)
  field2: clase que predominó en el intervalo (0 = reposo, 1 = movimiento)
  field3: cuantas ventanas del intervalo se clasificaron como movimiento
  status: texto con el contexto de esa medicion (sesion, ventanas, origen)
Los metadatos fijos del experimento van en el campo "Metadata" del canal (ver --metadata).

PRIMERA VEZ (guarda tu canal y tu clave SIN ponerlas en el codigo):
    py subir_thingspeak.py --configurar
  Crea thingspeak_config.json y lo agrega a .gitignore para que NO se suba a GitHub.
  Tambien se puede usar las variables de entorno THINGSPEAK_CHANNEL_ID y THINGSPEAK_WRITE_KEY.

USOS:
  py subir_thingspeak.py --metadata                         # imprime el JSON para pegar en Metadata
  py subir_thingspeak.py --simular data/raw/s01_r02.csv --solo-mostrar   # ver que se enviaria
  py subir_thingspeak.py --simular data/raw/s01_r02.csv     # sube una grabacion (bulk-update)
  py subir_thingspeak.py --puerto COM8 --sesion vivo1       # en vivo, con placa_emg.ino cargado

Limites de ThingSpeak (cuenta gratuita): minimo 15 s entre mensajes por canal (modo en vivo,
por defecto 20 s) y hasta 960 mensajes por llamada en bulk-update (modo --simular).
Solo usa la biblioteca estandar de Python (y pyserial en modo en vivo; --simular necesita
scikit-learn y joblib, que ya instalaste).
"""
import argparse
import csv
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import config as cfg

BASE_OFICIAL = "https://api.thingspeak.com"
BASE = os.environ.get("THINGSPEAK_BASE", BASE_OFICIAL)
CONFIG = "thingspeak_config.json"

p = argparse.ArgumentParser()
g = p.add_mutually_exclusive_group(required=True)
g.add_argument("--configurar", action="store_true", help="guarda el canal y la clave (una vez)")
g.add_argument("--metadata", action="store_true", help="imprime el JSON de metadatos del canal")
g.add_argument("--simular", metavar="CSV", help="procesa una grabacion de data/raw como la placa y la sube")
g.add_argument("--puerto", metavar="COM", help="lee la placa en vivo (placa_emg.ino) y sube resumenes")
p.add_argument("--solo-mostrar", action="store_true", help="con --simular: muestra el JSON sin enviar")
p.add_argument("--intervalo", type=float, default=20.0, help="segundos por mensaje en vivo (minimo 15)")
p.add_argument("--duracion", type=float, default=0.0, help="segundos totales en vivo (0 = hasta Ctrl+C)")
p.add_argument("--segundos-por-registro", type=int, default=1, help="con --simular: segundos por mensaje")
p.add_argument("--sesion", default="sin_nombre", help="etiqueta de la sesion para el status")
p.add_argument("--baud", type=int, default=115200)
args = p.parse_args()


# ----------------------------------------------------------------- configuracion
def asegurar_gitignore():
    ruta = ".gitignore"
    lineas = open(ruta, encoding="utf-8").read().splitlines() if os.path.exists(ruta) else []
    if CONFIG not in lineas:
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(("\n" if lineas and lineas[-1] != "" else "") + CONFIG + "\n")
        return True
    return False


def cargar_config():
    canal = os.environ.get("THINGSPEAK_CHANNEL_ID")
    clave = os.environ.get("THINGSPEAK_WRITE_KEY")
    if (not canal or not clave) and os.path.exists(CONFIG):
        datos = json.load(open(CONFIG, encoding="utf-8"))
        canal, clave = datos.get("channel_id"), datos.get("write_api_key")
    if not canal or not clave:
        sys.exit("Falta el canal o la clave. Corre primero: py subir_thingspeak.py --configurar")
    if os.path.exists(CONFIG):
        gi = open(".gitignore", encoding="utf-8").read().splitlines() if os.path.exists(".gitignore") else []
        if CONFIG not in gi:
            print(f"AVISO: {CONFIG} no esta en .gitignore: podrias subir tu clave a GitHub. "
                  "Corre --configurar otra vez para arreglarlo.")
    return str(canal).strip(), str(clave).strip()


def enviar(url, cuerpo, como_json):
    if como_json:
        datos = json.dumps(cuerpo).encode("utf-8")
        cabeceras = {"Content-Type": "application/json"}
    else:
        datos = urllib.parse.urlencode(cuerpo).encode("utf-8")
        cabeceras = {"Content-Type": "application/x-www-form-urlencoded"}
    req = urllib.request.Request(url, data=datos, headers=cabeceras, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as e:
        return 0, str(e.reason)


# ----------------------------------------------------------------- metadatos
def metadatos():
    meta = {
        "proyecto": cfg.DESCRIPCION,
        "sujeto": cfg.SUJETO,
        "tarea": cfg.TAREA,
        "musculo": cfg.MUSCULO,
        "electrodos": cfg.ELECTRODE_TYPE,
        "distancia_entre_electrodos_cm": cfg.ELECTRODE_DISTANCE_CM,
        "referencia": cfg.REFERENCIA,
        "preparacion_piel": cfg.SKIN_PREPARATION,
        "sensor": f"{cfg.SENSOR_MODEL}, {cfg.CANAL_DESCRIPCION}",
        "ganancia_total_al_ADC": cfg.GAIN,
        "adc_bits": cfg.ADC_BITS,
        "frecuencia_de_muestreo_hz": cfg.FS,
        "filtro_hardware": cfg.FILTRO_HARDWARE,
        "procesamiento_en_la_placa": f"offset por promedio movil, notch {cfg.NOTCH_F0:.0f} Hz (IIR 2.o orden)",
        "ventana_ms": cfg.VENTANA_MS,
        "paso_ms": cfg.PASO_MS,
        "feature": "RMS",
        "modelo": "arbol de decision (ver modelo/modelo_info.json)",
        "campos": {"field1": "RMS promedio del intervalo (cuentas ADC)",
                   "field2": "clase predominante (0 reposo, 1 movimiento)",
                   "field3": "ventanas clasificadas como movimiento en el intervalo"},
        "repositorio": cfg.REPOSITORIO,
    }
    try:  # modelo y umbral aprendido, si se pueden leer
        info = json.load(open("modelo/modelo_info.json", encoding="utf-8"))
        meta["modelo"] = (f"{info['tipo']}, features {info['features_en_orden']}, "
                          f"entrenado con sesiones {info['entrenado_con_sesiones']}")
    except Exception:
        pass
    try:
        import joblib
        modelo = joblib.load("modelo/modelo.joblib")["modelo"]
        meta["umbral_rms_aprox"] = round(float(modelo.tree_.threshold[0]), 2)
    except Exception:
        pass
    return meta


# ----------------------------------------------------------------- algoritmo de la placa
FS = cfg.FS
W = int(round(cfg.VENTANA_MS * FS / 1000))      # muestras por ventana
PASO = int(round(cfg.PASO_MS * FS / 1000))      # muestras entre decisiones
CALENT, ALFA, N_INI = FS, 0.0005, 64            # 1 s de calentamiento


def decisiones_de_la_placa(raw, modelo):
    """Como placa_emg.ino: offset movil + notch + RMS de 400 muestras cada 200. Devuelve [(rms, clase)]."""
    b0, b1, b2, a1, a2 = cfg.notch_coef(FS)
    dc = sum(raw[:N_INI]) / N_INI
    xn1 = xn2 = yn1 = yn2 = 0.0
    cuad = [0.0] * W
    salida = []
    for n, v in enumerate(raw, start=1):
        dc += ALFA * (v - dc)
        x = v - dc
        y = b0 * x + b1 * xn1 + b2 * xn2 - a1 * yn1 - a2 * yn2
        xn2, xn1, yn2, yn1 = xn1, x, yn1, y
        cuad[(n - 1) % W] = y * y
        if n >= CALENT and (n - CALENT) % PASO == 0:
            rms = math.sqrt(sum(cuad) / W)
            salida.append((rms, int(modelo.predict([[rms]])[0])))
    return salida


def resumen(decs):
    rms_medio = sum(d[0] for d in decs) / len(decs)
    n_mov = sum(d[1] for d in decs)
    clase = 1 if n_mov * 2 > len(decs) else 0
    return round(rms_medio, 2), clase, n_mov


# ----------------------------------------------------------------- modos
if args.configurar:
    canal = input("Numero (ID) del canal de ThingSpeak: ").strip()
    clave = input("Write API Key del canal: ").strip()
    if not canal or not clave:
        sys.exit("Faltan datos. No se guardo nada.")
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump({"channel_id": canal, "write_api_key": clave}, f, indent=2)
    nuevo = asegurar_gitignore()
    print(f"Guardado en {CONFIG}." + (" Agregado a .gitignore (no se sube a GitHub)." if nuevo
                                       else " Ya estaba en .gitignore."))
    print("Importante: antes de hacer commit, revisa en GitHub Desktop que thingspeak_config.json NO aparezca.")

elif args.metadata:
    cfg.avisar_si_falta_revisar()
    print(json.dumps(metadatos(), indent=2, ensure_ascii=False))
    print("\nPega este JSON en ThingSpeak: tu canal > Channel Settings > Metadata.", file=sys.stderr)

elif args.simular:
    import joblib
    modelo = joblib.load("modelo/modelo.joblib")["modelo"]
    nombre = os.path.basename(args.simular)
    raw = [int(f[cfg.COLUMNA]) for f in csv.DictReader(open(args.simular, newline=""))]
    decs = decisiones_de_la_placa(raw, modelo)
    por = max(1, args.segundos_por_registro) * (FS // PASO)   # decisiones por segundo
    trozos = [decs[i:i + por] for i in range(0, len(decs), por) if len(decs[i:i + por]) == por]
    if not trozos:
        sys.exit("La grabacion es demasiado corta para armar registros.")
    actualizaciones = []
    for k, t in enumerate(trozos):
        rms, clase, n_mov = resumen(t)
        actualizaciones.append({
            "delta_t": 0 if k == 0 else args.segundos_por_registro,
            "field1": rms, "field2": clase, "field3": n_mov,
            "status": f"simulacion de {nombre}; sesion={args.sesion}; ventanas={len(t)}"})
    if len(actualizaciones) > 960:
        sys.exit("Son mas de 960 registros: sube --segundos-por-registro.")
    if args.solo_mostrar:
        print(json.dumps({"write_api_key": "(oculta)", "updates": actualizaciones}, indent=1, ensure_ascii=False))
        print(f"\n{len(actualizaciones)} registros (no se envio nada).")
    else:
        canal, clave = cargar_config()
        codigo, texto = enviar(f"{BASE}/channels/{canal}/bulk_update.json",
                               {"write_api_key": clave, "updates": actualizaciones}, como_json=True)
        if codigo == 200:
            print(f"Enviados {len(actualizaciones)} registros al canal {canal}. Respuesta: {texto.strip()}")
            print("El ultimo registro queda con la hora de ahora; los demas, hacia atras cada "
                  f"{args.segundos_por_registro} s. Revisa tu canal en ThingSpeak.")
        else:
            sys.exit(f"ThingSpeak respondio {codigo}: {texto[:200]}")

elif args.puerto:
    if BASE == BASE_OFICIAL and args.intervalo < 15:
        sys.exit("ThingSpeak (cuenta gratuita) acepta un mensaje cada 15 s como minimo: usa --intervalo 15 o mas.")
    import serial
    canal, clave = cargar_config()
    try:
        ser = serial.Serial(args.puerto, args.baud, timeout=1)
    except serial.SerialException as e:
        sys.exit(f"No se pudo abrir {args.puerto}: {e}")
    print(f"Leyendo {args.puerto}. Un mensaje cada {args.intervalo:.0f} s. Ctrl+C para terminar.")
    acum, t_ini, t_ult, enviados = [], time.time(), time.time(), 0
    try:
        while args.duracion <= 0 or time.time() - t_ini < args.duracion:
            try:
                linea = ser.readline().decode("utf-8", errors="ignore").strip()
            except serial.SerialException as e:
                sys.exit(f"Se perdio la conexion con la placa: {e}")
            partes = linea.split(",")
            if len(partes) == 2:
                try:
                    acum.append((float(partes[0]), int(partes[1])))
                except ValueError:
                    pass
            if time.time() - t_ult >= args.intervalo:
                t_ult = time.time()
                if not acum:
                    print("No llegaron decisiones de la placa en este intervalo. Revisa que placa_emg.ino este cargado.")
                    continue
                rms, clase, n_mov = resumen(acum)
                codigo, texto = enviar(f"{BASE}/update.json", {
                    "api_key": clave, "field1": rms, "field2": clase, "field3": n_mov,
                    "status": f"en vivo; sesion={args.sesion}; ventanas={len(acum)}"}, como_json=False)
                id_entrada = 0
                if codigo == 200:
                    try:
                        dato = json.loads(texto)
                        id_entrada = int(dato.get("entry_id", 0)) if isinstance(dato, dict) else int(dato)
                    except (ValueError, TypeError):
                        pass
                if id_entrada:
                    enviados += 1
                    print(f"[{time.strftime('%H:%M:%S')}] enviado #{id_entrada}: rms={rms}, clase={clase}, "
                          f"ventanas de movimiento={n_mov} de {len(acum)}")
                else:
                    print(f"No se guardo el registro (codigo {codigo}): {texto[:120]}. "
                          "Si es por frecuencia, sube --intervalo.")
                acum = []
    except KeyboardInterrupt:
        pass
    print(f"\nTerminado. Registros enviados: {enviados}.")