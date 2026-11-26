[README (1).md](https://github.com/user-attachments/files/35315036/README.1.md)
# EMG Pesca — Extensión de Rodilla

Proyecto de adquisición y clasificación de señales EMG para detectar extensión de rodilla usando un ESP32 y un videojuego de pesca como tarea motora.

## Equipo

| Código | Usuario GitHub | Rol | Herramienta IA |
|--------|---------------|-----|----------------|
| A01564131  | Jaqueline | Adquisición y hardware ESP32 | Claude |
| A00840999 | Arcelia | Procesamiento de señal | Claude |
| A01569361 | Leslie | Machine learning | Claude |
| A01564150 | Joel | Nube e integración | Claude |

---

## 1. Adquisición de datos

37 registros en total, distribuidos en 5 participantes (P00–P04), múltiples sesiones por participante. Electrodos de gel colocados sobre el músculo cuádriceps (vasto lateral), separados 2 cm. La señal fue capturada con un ESP32 con módulo EMG, almacenada localmente y exportada como CSV.

## 2. Tarea

Extensión de rodilla desde posición sentada. El participante extiende la pierna dominante siguiendo una señal visual del videojuego de pesca: cada pez capturado corresponde a una contracción muscular activa. Dos estados: **movimiento** (extensión activa) y **reposo** (pierna relajada).

## 3. Timing de trials y cues

- Reposo inicial: 3 s  
- Advertencia visual: 1 s  
- Movimiento (extensión): duración variable según sesión (60 s o 150 s por bloque)  
- Reposo entre bloques: 2 s  
- El participante sigue las instrucciones del videojuego de pesca como cue visual.

## 4. Sesiones

Sesiones registradas en múltiples días (9–26 de noviembre de 2026). Nuevos electrodos en cada sesión. Cada participante tiene entre 2 y 6 bloques de registro por sesión.

## 5. Limpieza

Se aplicó filtro pasa-banda y filtro notch a 60 Hz para eliminar interferencia de la red eléctrica. Se rechazaron registros donde el RMS superó valores fisiológicamente imposibles (artefactos de movimiento) o donde las muestras estuvieron incompletas. Los archivos raw no estuvieron disponibles en su forma original; se trabajó con los datos procesados exportados del ESP32.

## 6. Split justo

- **Entrenamiento:** sesiones de P01, P02, P03, P04 (datos con movimiento activo, Puntos > 100)  
- **Prueba:** sesiones de P00 y bloques finales de cada participante  
- Ninguna sesión aparece en ambos conjuntos.

