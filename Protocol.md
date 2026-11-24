# Protocolo de adquisición — EMG Extensión de Rodilla

## Movimiento
Extensión de rodilla desde posición sentada, pierna dominante. El participante permanece sentado en una silla sin ruedas, con la rodilla a 90° en reposo y extiende hasta aproximadamente 170° durante la contracción.

## Electrodos
- Tipo: electrodos de gel desechables (Ag/AgCl)
- Colocación: vasto lateral del cuádriceps
- Distancia inter-electrodo: 2 cm
- Preparación de piel: limpieza con alcohol isopropílico 70%, sin rasurado
- Electrodo de referencia: cresta ilíaca o maléolo lateral

## Sensor
- Hardware: ESP32 con módulo de amplificación EMG
- Ganancia: configurada en hardware (valor registrado por sesión)
- ADC: 12 bits
- Frecuencia de muestreo: registrada por sesión (ver metadata.csv)

## Filtros
| Filtro | Tipo | Frecuencia | Fuente |
|--------|------|-----------|--------|
| Pasa-banda | Butterworth 4° orden | 20–450 Hz | Merletti, ISEK 1999 |
| Notch | IIR | 60 Hz | Merletti, ISEK 1999 |

Los filtros se aplicaron en software tras la adquisición. El ESP32 entrega la señal cruda; el filtrado se realizó en Python con `scipy.signal`.

## Criterios de rechazo
- Muestra que satura el ADC (valor = 0 o = 4095 en 12 bits)
- Bloque con más del 5% de muestras faltantes
- RMS > 1000 mV (artefacto de movimiento o desconexión de electrodo)

## Firma de conformidad
- A01569361 — Leí el método y estoy de acuerdo.
- A01564131 — Leí el método y estoy de acuerdo.
- A00840999 — Leí el método y estoy de acuerdo.
- A01564150 — Leí el método y estoy de acuerdo.

## Referencias
Merletti R. Standards for Reporting EMG Data. ISEK, 1999.  
Riascos Salas J, Molinas M, Lotte F. Machine learning methods for BCI. ESANN 2024.
