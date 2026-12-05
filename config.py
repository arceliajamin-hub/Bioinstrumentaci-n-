"""
Myonex - datos del experimento en UN solo lugar.

Todos los scripts leen de aqui. Antes de grabar o de publicar metadatos, revisen
cada linea marcada con  # VERIFICAR  y cuando todo este bien pongan
CONFIG_REVISADA = True (mientras sea False, los scripts que escriben metadatos avisan).
"""
import statistics

CONFIG_REVISADA = False

# ----------------------------------------------------------------------
# Proyecto
# ----------------------------------------------------------------------
PROYECTO = "Myonex"
DESCRIPCION = "Myonex - clasificador reposo/movimiento con sEMG"
REPOSITORIO = "Myonex_Dataset"                     # VERIFICAR: nombre del repo en GitHub

# ----------------------------------------------------------------------
# Sujeto, tarea y electrodos
# ----------------------------------------------------------------------
SUJETO = "1 persona"                               # VERIFICAR
TAREA = "extension de rodilla sentado, pierna derecha, sostenida 3 s"   # VERIFICAR
MUSCULO = "recto femoral derecho"                  # VERIFICAR
REFERENCIA = "rotula derecha"                      # VERIFICAR
ELECTRODE_TYPE = "desechable de gel (Meditrace)"   # VERIFICAR
ELECTRODE_DISTANCE_CM = 2                          # VERIFICAR
SKIN_PREPARATION = "alcohol"                       # VERIFICAR

# ----------------------------------------------------------------------
# Hardware y adquisicion
# ----------------------------------------------------------------------
SENSOR_MODEL = "Myonex (placa propia)"             # VERIFICAR: amplificador de instrumentacion, etc.
CANAL_DESCRIPCION = "canal 2"                      # VERIFICAR: que entrada/pin de la placa se guarda
GAIN = 540                                         # VERIFICAR: ganancia total hasta el ADC
FILTRO_HARDWARE = "pasa-banda 30-500 Hz"           # VERIFICAR
FS = 2000                    # Hz; debe coincidir con el sketch de la placa
ADC_BITS = 12
SAT_LO, SAT_HI = 10, 4085    # limites de saturacion (cuentas del ADC)
FS_TOLERANCIA = 0.01         # se rechaza el ensayo si la fs real se aleja mas de 1 %
COLUMNA = "ch2_raw"          # columna del CSV crudo que tiene la senal

# ----------------------------------------------------------------------
# Protocolo de grabacion (valores por defecto de grabar.py)
# ----------------------------------------------------------------------
ENSAYOS_POR_GRABACION = 2
REST_S, WARNING_S, MOVE_S, BETWEEN_S = 3.0, 1.0, 3.0, 2.0

# ----------------------------------------------------------------------
# Procesamiento y modelo
# ----------------------------------------------------------------------
NOTCH_F0, NOTCH_R = 60.0, 0.99   # el mismo notch del firmware
SESION_PRUEBAS = 0               # la sesion 0 (pruebas) se ignora siempre
SESIONES_TEST = [5, 6]           # VERIFICAR: sesiones que se guardan para la prueba final
VENTANA_MS, PASO_MS = 200, 100
RECORTE_MOVE_MS = 400
ZC_UMBRAL = 20
META_EXACTITUD = 0.75

# ----------------------------------------------------------------------
# Rutas
# ----------------------------------------------------------------------
RAW = "data/raw"
PROCESADAS = "data/processed"


def fs_de(tiempos):
    """fs a partir de la mediana de los saltos de tiempo (no se engana si se perdio
    una muestra justo al principio, como pasaba con 1 / (t[1] - t[0]))."""
    if len(tiempos) < 2:
        return FS
    pasos = [b - a for a, b in zip(tiempos[:2001], tiempos[1:2002]) if b > a]
    return round(1.0 / statistics.median(pasos)) if pasos else FS


def notch_coef(fs):
    """Coeficientes del notch IIR de 2.o orden (ganancia 1 en DC)."""
    import math
    w0 = 2.0 * math.pi * NOTCH_F0 / fs
    c = math.cos(w0)
    b0, b1, b2 = 1.0, -2.0 * c, 1.0
    a1, a2 = -2.0 * NOTCH_R * c, NOTCH_R * NOTCH_R
    g = (1.0 + a1 + a2) / (b0 + b1 + b2)
    return b0 * g, b1 * g, b2 * g, a1, a2


def notch(x, fs):
    b0, b1, b2, a1, a2 = notch_coef(fs)
    xn1 = xn2 = yn1 = yn2 = 0.0
    salida = []
    for v in x:
        y = b0 * v + b1 * xn1 + b2 * xn2 - a1 * yn1 - a2 * yn2
        xn2, xn1 = xn1, v
        yn2, yn1 = yn1, y
        salida.append(y)
    return salida


def avisar_si_falta_revisar():
    if not CONFIG_REVISADA:
        print("AVISO: config.py todavia tiene CONFIG_REVISADA = False. Revisen las lineas "
              "marcadas con VERIFICAR (sensor, ganancia, musculo...) antes de entregar.")
