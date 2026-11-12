# Bioinstrumentación - EMG Pesca Equipo 2

Videojuego controlado por señales EMG (electromiografía) usando un ESP32.

# ¿Cómo funciona?
1. EXPLIQUEN LA PARTE ANALOGA DE TODO.
2. El ESP32 captura la señal muscular (sEMG)
3. Procesa y filtra la señal en tiempo real
4. Envía los datos por USB (Serial) a la computadora
5. El videojuego en Python recibe los datos y responde a las contracciones musculares

# Requisitos
- ESP32 con sensor EMG conectado al pin 34
- Python 3.x
- Cable USB

# Archivos
- `scripts/ESP32.ino` — Firmware del ESP32 (captura y procesamiento de señal)
- `scripts/EMG_PESCA.PY` — Videojuego en Python

## Equipo
Tec de Monterrey — Bioinstrumentación
