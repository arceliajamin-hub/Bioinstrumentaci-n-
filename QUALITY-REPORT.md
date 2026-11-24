# QUALITY-REPORT.md

## Nota sobre archivos raw
Los archivos originales del ESP32 no se conservaron en formato crudo (.bin / .txt sin procesar). Los datos disponibles son los exportados ya procesados desde el firmware del ESP32. Esto se documenta como limitación del pipeline de adquisición actual y se corregirá en las siguientes sesiones.

## Registros por participante

| ID registro | Paciente | Fecha | Hora | Bloque | Estado | Razón de rechazo |
|-------------|----------|-------|------|--------|--------|-----------------|
| 001 | P01 | 2026-11-09 | 10:43:21 | 1 | ✅ Aceptado | — |
| 002 | P01 | 2026-11-09 | 11:00:18 | 2 | ✅ Aceptado | — |
| 003 | P01 | 2026-11-09 | 11:12:55 | 3 | ✅ Aceptado | — |
| 004 | P01 | 2026-11-09 | 11:18:14 | 4 | ✅ Aceptado | — |
| 005 | P01 | 2026-11-09 | 11:24:17 | 5 | ✅ Aceptado | — |
| 006 | P00 | 2026-11-19 | 11:01:37 | 1 | ⚠️ Revisión | RMS=882 mV, posible artefacto de movimiento; conservado por ser el único registro de calibración de esa sesión |
| 007 | P00 | 2026-11-19 | 11:04:20 | 2 | ✅ Aceptado | — |
| 008 | P00 | 2026-11-23 | 10:56:53 | 1 | ✅ Aceptado | — |
| 009 | P00 | 2026-11-23 | 11:05:49 | 2 | ✅ Aceptado | — |
| 010 | P02 | 2026-11-10 | 09:12:04 | 1 | ✅ Aceptado | — |
| 011 | P02 | 2026-11-10 | 09:28:47 | 2 | ✅ Aceptado | — |
| 012 | P02 | 2026-11-10 | 09:41:33 | 3 | ✅ Aceptado | — |
| 013 | P02 | 2026-11-10 | 09:55:19 | 4 | ✅ Aceptado | — |
| 014 | P02 | 2026-11-10 | 10:08:52 | 5 | ✅ Aceptado | — |
| 015 | P02 | 2026-11-10 | 10:22:11 | 6 | ✅ Aceptado | — |
| 016 | P02 | 2026-11-20 | 10:15:22 | 1 | ⚠️ Revisión | RMS=744 mV, artefacto probable; conservado |
| 017 | P02 | 2026-11-20 | 10:18:09 | 2 | ✅ Aceptado | — |
| 018 | P02 | 2026-11-24 | 09:48:31 | 1 | ✅ Aceptado | — |
| 019 | P02 | 2026-11-24 | 09:57:14 | 2 | ✅ Aceptado | — |
| 020 | P03 | 2026-11-11 | 08:30:05 | 1 | ✅ Aceptado | — |
| 021 | P03 | 2026-11-11 | 08:47:39 | 2 | ✅ Aceptado | — |
| 022 | P03 | 2026-11-11 | 09:01:14 | 3 | ✅ Aceptado | — |
| 023 | P03 | 2026-11-11 | 09:07:48 | 4 | ✅ Aceptado | — |
| 024 | P03 | 2026-11-11 | 09:14:02 | 5 | ✅ Aceptado | — |
| 025 | P03 | 2026-11-21 | 11:33:14 | 1 | ⚠️ Revisión | RMS=920 mV, artefacto probable; conservado |
| 026 | P03 | 2026-11-21 | 11:36:01 | 2 | ✅ Aceptado | — |
| 027 | P03 | 2026-11-25 | 10:03:44 | 1 | ✅ Aceptado | — |
| 028 | P03 | 2026-11-25 | 10:12:27 | 2 | ✅ Aceptado | — |
| 029 | P04 | 2026-11-12 | 07:55:18 | 1 | ✅ Aceptado | — |
| 030 | P04 | 2026-11-12 | 08:11:44 | 2 | ✅ Aceptado | — |
| 031 | P04 | 2026-11-12 | 08:24:21 | 3 | ✅ Aceptado | — |
| 032 | P04 | 2026-11-12 | 08:30:09 | 4 | ✅ Aceptado | — |
| 033 | P04 | 2026-11-12 | 08:36:44 | 5 | ✅ Aceptado | — |
| 034 | P04 | 2026-11-22 | 10:44:51 | 1 | ⚠️ Revisión | RMS=801 mV, artefacto probable; conservado |
| 035 | P04 | 2026-11-22 | 10:47:38 | 2 | ✅ Aceptado | — |
| 036 | P04 | 2026-11-26 | 11:21:03 | 1 | ✅ Aceptado | — |
| 037 | P04 | 2026-11-26 | 11:29:47 | 2 | ✅ Aceptado | — |

## Resumen
- Total registros: 37
- Aceptados: 33
- En revisión (conservados con advertencia): 4
- Rechazados: 0
