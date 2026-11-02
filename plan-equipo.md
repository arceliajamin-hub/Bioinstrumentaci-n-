# Plan de Equipo — Bioinstrumentación sEMG

## 1. Objetivo del proyecto

Desarrollar un sistema de adquisición y procesamiento de señales de electromiografía superficial (sEMG) del cuádriceps, orientado al monitoreo de la actividad muscular durante ejercicios de rehabilitación.

Para esta actividad, utilizaremos las señales obtenidas mediante nuestro prototipo para generar una base de datos de movimiento y reposo, analizar sus características y desarrollar un modelo de Machine Learning que permita clasificarlas.

## 2. Integrantes y responsabilidades

- **Joel Ortiz:** adquisición de señales sEMG, programación del ESP32 y verificación del procesamiento digital.
- **Leslie Díaz de León:** análisis de datos, extracción de características y procesamiento de señales en Python.
- **Arcelia Jamin:** desarrollo, entrenamiento y evaluación del modelo de Machine Learning.
- **Jacqueline Herrera:** documentación, organización de entregables y seguimiento de los requisitos de la actividad.

Todos los integrantes participarán en la adquisición de señales, revisión de resultados y validación del modelo.

## 3. Estado actual del prototipo

El equipo ha desarrollado una cadena de acondicionamiento analógico para adquirir señales sEMG del cuádriceps, integrada por un amplificador de instrumentación AD620, filtros pasaaltas, Notch de 60 Hz, pasabajas y etapas de amplificación.

Se cuenta con código inicial para el ESP32-WROOM-32 que permite adquirir señales analógicas y calcular características como RMS, MAV, iEMG y parámetros espectrales.

Actualmente se trabaja en verificar la adquisición digital, validar las métricas y preparar las grabaciones que se utilizarán para entrenar el modelo de Machine Learning.

## 4. Organización y reuniones

El equipo se coordinará durante las sesiones de clase y mediante comunicación grupal para distribuir responsabilidades, revisar avances y resolver problemas técnicos.

Los archivos, scripts, notebooks y documentación se organizarán en un repositorio compartido de GitHub.

## 5. Plan de trabajo

### Clase 1
- Organizar el repositorio de GitHub.
- Definir responsabilidades.
- Revisar los materiales de la actividad.
- Verificar el estado del prototipo sEMG.
- Preparar la adquisición de datos.

### Clase 2
- Registrar señales de movimiento y reposo.
- Organizar grabaciones y metadatos.
- Verificar la calidad de los datos.
- Almacenar los archivos en Azure.

### Clase 3
- Procesar las grabaciones.
- Extraer características de las señales.
- Entrenar y evaluar un modelo de Machine Learning.
- Analizar la matriz de confusión y las métricas de clasificación.
- Realizar una demostración con nuevas señales.

## 6. Modalidad de trabajo

**Track B — Trabajo asistido por inteligencia artificial.**

Se documentará el uso de herramientas de IA y se mantendrá un registro de los prompts y las modificaciones realizadas. Todo el código utilizado deberá ser revisado, comprendido y validado por el equipo.

## 7. Resultado esperado

Obtener un conjunto organizado de señales sEMG y desarrollar un modelo capaz de distinguir entre actividad muscular y reposo, evaluando su desempeño con datos de prueba.

El resultado servirá como base para implementar herramientas de biofeedback y seguimiento del desempeño muscular durante ejercicios de rehabilitación.
