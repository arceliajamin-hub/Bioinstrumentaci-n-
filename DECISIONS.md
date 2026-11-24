# DECISIONS.md

## 7. Features

**Elegimos:** RMS, Máximo, Mínimo, Promedio, MNF (Mean Normal Frequency) y MDF (Median Frequency) por ventana de señal.

**Razón:** En nuestras gráficas exploratorias, el RMS y las frecuencias medias separan claramente los bloques de movimiento activo (extensión de rodilla) de los de reposo. El MNF y MDF agregan información espectral que el RMS solo no captura, especialmente para detectar fatiga muscular progresiva.

**Lo que aún no entendemos:** Si agregar features de tiempo entre contracciones (Reps) o el número de peces capturados como proxy de intensidad mejoraría o introduciría fuga de información al modelo.

---

## 8. Modelo

**Aún no decidido.** Comparamos tres opciones:
1. Regresión lineal (más simple, baseline)
2. Random Forest (intermedio, robusto a outliers)
3. Gradient Boosting (más flexible)

Nuestra herramienta de IA sugirió Random Forest como punto de partida por su tolerancia a features en distintas escalas y su interpretabilidad via feature importance.

**Lo que aún no entendemos:** Cómo el modelo define la frontera entre movimiento y reposo cuando el RMS varía entre sesiones por diferencias en colocación de electrodos.

---

## 9. Ruta de despliegue

**Elegimos:** El modelo corre en software (Python) en computadora. Cada medición se guarda con sus metadatos en un servicio en la nube (Google Sheets vía API ESP32 → WiFi → Sheets).

**Razón:** El ESP32 ya tiene conectividad WiFi y nuestro pipeline actual exporta directo a Google Sheets. Esto funciona sin infraestructura adicional para la entrega del reporte 1.

**Lo que aún no entendemos:** Cómo convertir el modelo entrenado en scikit-learn a formato TinyML (emlearn) para correrlo directamente en el ESP32 sin depender de computadora.
