#!/usr/bin/env python3
"""
Myonex - script de grabacion (Dataset Evidence).

Uso:
    pip install pyserial
    python grabar.py --port COM8 --session 1 --rec 1

Requiere el sketch grabacion_raw.ino de esta version: manda paquetes binarios
de 20 muestras con suma de verificacion (mucho menos trafico USB que el formato
de texto anterior). Se guarda un solo canal (ver CANAL_DESCRIPCION en config.py).

Que hace:
  1. Le pide a la placa que empiece ('S') y recibe las muestras crudas.
  2. Muestra el cue en la terminal (DESCANSA / PREPARATE / CONTRAE).
     El cue sale de la cuenta de MUESTRAS, no del reloj de la PC.
  3. Guarda data/raw/sXX_rYY.csv con la senal CRUDA (sin filtrar) y las
     etiquetas de ensayo y fase. Nunca sobrescribe un archivo existente.
  4. Imprime un resumen de calidad y lo agrega a data/auto_quality.csv.
"""
import argparse
import atexit
import csv
import os
import sys
import time

import serial

import config as cfg

p = argparse.ArgumentParser()
p.add_argument("--port", required=True, help="ej. COM8 o /dev/ttyACM0")
p.add_argument("--baud", type=int, default=115200)
p.add_argument("--session", type=int, required=True)
p.add_argument("--rec", type=int, required=True, help="numero de grabacion dentro de la sesion")
p.add_argument("--trials", type=int, default=cfg.ENSAYOS_POR_GRABACION)
p.add_argument("--fs", type=int, default=cfg.FS, help="debe coincidir con el sketch")
p.add_argument("--rest", type=float, default=cfg.REST_S)
p.add_argument("--warning", type=float, default=cfg.WARNING_S)
p.add_argument("--move", type=float, default=cfg.MOVE_S)
p.add_argument("--between", type=float, default=cfg.BETWEEN_S)
p.add_argument("--out", default=cfg.RAW)
args = p.parse_args()

FS = args.fs
TRIAL_LEN = args.rest + args.warning + args.move + args.between
TOTAL = int(round(args.trials * TRIAL_LEN * FS))
SAT_LO, SAT_HI = cfg.SAT_LO, cfg.SAT_HI
TIPO_INICIO, TIPO_DATOS, TIPO_FIN = 1, 2, 3

CUE = {
    "rest": "DESCANSA",
    "warning": "PREPARATE...",
    "move": ">>> CONTRAE <<<",
    "between": "DESCANSA",
}


def fase(i):
    """Devuelve (numero de ensayo desde 1, fase) para la muestra i."""
    t = i / FS
    trial = int(t // TRIAL_LEN)
    r = t - trial * TRIAL_LEN
    if r < args.rest:
        ph = "rest"
    elif r < args.rest + args.warning:
        ph = "warning"
    elif r < args.rest + args.warning + args.move:
        ph = "move"
    else:
        ph = "between"
    return trial + 1, ph


class Lector:
    """Reconstruye los paquetes binarios: A5 5A | tipo | largo(2) | carga | checksum."""

    def __init__(self, puerto):
        self.ser = puerto
        self.buf = bytearray()
        self.crudo = b""      # ultimos bytes recibidos (para detectar el sketch viejo)
        self.malos = 0        # paquetes corruptos o bytes basura

    def leer(self):
        """Lee lo disponible (espera hasta 1 s si no hay nada). Devuelve cuantos bytes llegaron."""
        n = self.ser.in_waiting
        datos = self.ser.read(n if n else 1)
        self.buf += datos
        self.crudo = (self.crudo + datos)[-32:]
        return len(datos)

    def siguiente(self):
        """Devuelve (tipo, carga) o None si todavia no hay un paquete completo."""
        while True:
            i = self.buf.find(b"\xA5\x5A")
            if i < 0:
                if len(self.buf) > 1:
                    del self.buf[:-1]      # conserva el ultimo byte por si es el inicio
                return None
            if i > 0:
                del self.buf[:i]
                self.malos += 1
            if len(self.buf) < 5:
                return None
            largo = self.buf[3] | (self.buf[4] << 8)
            if largo > 1024:
                del self.buf[:2]
                self.malos += 1
                continue
            total = 6 + largo
            if len(self.buf) < total:
                return None
            ck = 0
            for b in self.buf[2:5 + largo]:
                ck ^= b
            if ck != self.buf[5 + largo]:
                del self.buf[:2]
                self.malos += 1
                continue
            tipo = self.buf[2]
            carga = bytes(self.buf[5:5 + largo])
            del self.buf[:total]
            return tipo, carga


os.makedirs(args.out, exist_ok=True)
nombre = f"s{args.session:02d}_r{args.rec:02d}.csv"
ruta = os.path.join(args.out, nombre)
if os.path.exists(ruta):
    sys.exit(f"{ruta} ya existe. No se sobrescribe (son datos crudos).")

try:
    ser = serial.Serial(args.port, args.baud, timeout=1, write_timeout=2)
except serial.SerialException as e:
    sys.exit(f"No se pudo abrir {args.port}: {e}\n"
             "Revisa el puerto (py -m serial.tools.list_ports) y que el "
             "Serial Monitor y el Plotter del Arduino IDE esten cerrados.")
lector = Lector(ser)


def parar():
    """Manda 'X' para que la placa deje de grabar (no falla si ya esta cerrada)."""
    try:
        ser.write(b"X")
    except Exception:
        pass


atexit.register(parar)   # si algo falla o se interrumpe, la placa no se queda grabando


def esperar_inicio(segundos):
    """True si llega el paquete INICIO; 'viejo' si la placa manda el formato de texto anterior."""
    t0 = time.time()
    while time.time() - t0 < segundos:
        lector.leer()
        if b"START" in lector.crudo:
            return "viejo"
        while True:
            pkt = lector.siguiente()
            if pkt is None:
                break
            if pkt[0] == TIPO_INICIO:
                return True
    return False


time.sleep(2)   # la placa puede reiniciarse al abrir el puerto
parar()         # por si quedo grabando de un intento anterior
time.sleep(1)
ser.reset_input_buffer()
lector.buf.clear()

print(f"Grabacion {nombre}: {args.trials} ensayos de {TRIAL_LEN:.0f} s "
      f"= {args.trials * TRIAL_LEN:.0f} s en total. Canal guardado: {cfg.CANAL_DESCRIPCION}")
input("Enter para empezar...")
try:
    ser.write(b"S")
except serial.SerialException as e:
    sys.exit(f"No se pudo escribir en la placa: {e}")

resultado = esperar_inicio(5)
if resultado == "viejo":
    sys.exit("La placa tiene el sketch ANTERIOR (formato de texto).\n"
             "Sube el grabacion_raw.ino nuevo desde el Arduino IDE (Upload) y repite.")
if resultado is not True:
    sys.exit(
        "La placa NO respondio a la 'S' (no llego INICIO). Revisa, en orden:\n"
        "  1. Que el puerto sea el correcto (py -m serial.tools.list_ports).\n"
        "  2. Que la placa tenga grabacion_raw.ino (Upload en el Arduino IDE).\n"
        "  3. Que el Serial Monitor y el Plotter esten cerrados.\n"
        "  4. Desconecta el USB 5 segundos, vuelve a conectarlo y repite.")

filas = []
esperado = 0
perdidas = 0
vacios = 0
ultimo = None
x_enviado = False
end_info = None


def diagnostico():
    """Se llama cuando la placa deja de mandar datos: intenta averiguar por que."""
    ult = esperado - 1
    print(f"\nUltima muestra recibida: {ult} (~{ult / FS:.1f} s de grabacion).")
    try:
        ser.reset_input_buffer()
        lector.buf.clear()
        ser.write(b"S")
        vive = esperar_inicio(3) is True
    except serial.SerialException as e:
        print(f"El puerto USB desaparecio ({e}): el cable o la conexion USB se corto.")
        return
    if vive:
        print("La placa SI responde, pero dejo de transmitir sola: se reinicio "
              "(posible caida de voltaje o ruido) o se detuvo.")
    else:
        print("La placa NO responde: esta trabada o desconectada.")
    parar()


fin = False
while not fin:
    try:
        recibidos = lector.leer()
    except serial.SerialException as e:
        sys.exit(f"\nEl puerto USB desaparecio a los ~{esperado / FS:.1f} s ({e}). "
                 "Revisa el cable USB y el puerto. Grabacion descartada.")
    if recibidos == 0:
        vacios += 1
        if vacios >= 5:
            diagnostico()
            sys.exit("Se perdio la comunicacion con la placa a mitad de la grabacion. "
                     "Grabacion descartada.")
        continue
    vacios = 0

    while True:
        pkt = lector.siguiente()
        if pkt is None:
            break
        tipo, carga = pkt
        if tipo == TIPO_FIN:
            if len(carga) >= 8:
                end_info = (int.from_bytes(carga[0:4], "little"),
                            int.from_bytes(carga[4:8], "little"))
            fin = True
            break
        if tipo != TIPO_DATOS or len(carga) < 6 or len(carga) % 2:
            lector.malos += 1
            continue
        idx0 = int.from_bytes(carga[:4], "little")
        if idx0 < esperado:          # paquete repetido o fuera de orden
            lector.malos += 1
            continue
        if idx0 > esperado:
            perdidas += idx0 - esperado
        esperado = idx0
        for k in range((len(carga) - 4) // 2):
            i = esperado
            esperado += 1
            if i < TOTAL:
                valor = carga[4 + 2 * k] | (carga[5 + 2 * k] << 8)
                trial, ph = fase(i)
                filas.append([i, i / FS, valor, trial, ph])
                if (trial, ph) != ultimo:
                    ultimo = (trial, ph)
                    print(f"[ensayo {trial}/{args.trials}] {CUE[ph]}")
        if esperado >= TOTAL and not x_enviado:
            ser.write(b"X")
            x_enviado = True

ser.close()

# --- guardar crudo ---
with open(ruta, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["sample", "t_s", cfg.COLUMNA, "trial", "phase"])
    w.writerows(filas)

# --- resumen de calidad ---
n = len(filas)
sat = sum(1 for r in filas if r[2] <= SAT_LO or r[2] >= SAT_HI)
fs_real = ""
if end_info and end_info[1] > 0:
    fs_real = round(end_info[0] / (end_info[1] / 1e6), 1)

print("\n--- Resumen ---")
print(f"archivo: {ruta}")
print(f"muestras guardadas: {n} (esperadas: {TOTAL})")
print(f"muestras perdidas: {perdidas} | paquetes corruptos: {lector.malos}")
print(f"muestras saturadas: {sat}")
print(f"frecuencia real: {fs_real} Hz (configurada: {FS} Hz)")

log = os.path.join(os.path.dirname(args.out.rstrip("/\\")) or ".", "auto_quality.csv")
nuevo = not os.path.exists(log)
with open(log, "a", newline="") as f:
    w = csv.writer(f)
    if nuevo:
        w.writerow(["file", "samples", "expected", "lost", "bad_lines", "sat_ch2", "fs_real_hz"])
    w.writerow([nombre, n, TOTAL, perdidas, lector.malos, sat, fs_real])