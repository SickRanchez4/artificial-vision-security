# Tareas — Spec 003: confirmación y reporte de incidencias

Las casillas de implementación no equivalen a aceptación manual ni a
evaluación del modelo. El diseño anterior de n8n y tres frames fue sustituido.

## Implementación

- [x] Configurar cinco muestras positivas, ventana de 800 ms y pausa de 2 s.
- [x] Implementar conteo consecutivo, reinicio por muestra negativa o ventana
  vencida y descarte del conteo al detener o cambiar la fuente.
- [x] Usar la imagen y detección de la quinta muestra, sin seguimiento de
  objetos, e iniciar la verificación en un hilo separado.
- [x] Usar OpenAI directamente; conservar `done` para incidente real,
  descartar `false` y guardar `failed` ante fallo de análisis.
- [x] Bloquear nuevos conteos durante verificación y registro, y aplicar
  después una pausa global de 2 s reales, incluso al cambiar de fuente.
- [x] Mostrar errores de inferencia y de inicio o registro de incidencias.
- [x] Respetar `DEBUG_DISABLE_EVENTS` sin detener inferencia o vista previa.

## Comprobaciones y aceptación

- [x] Simular las cinco detecciones, el límite de 800 ms, negativa, ventana vencida, bloqueo
  durante verificación y pausa posterior.
- [x] Simular resultados real, falso y fallido en una base temporal y comprobar
  la continuidad de inferencia al cambiar de fuente durante una verificación.
- [ ] Verificar manualmente el flujo completo de `spec.md`, incluidos OpenAI
  real, fallo de persistencia o codificación y casos positivos, negativos y
  falsos positivos sin datos sensibles reales.
- [ ] Registrar los criterios verificados antes del commit. La evaluación del
  modelo no está validada por estas tareas. La purga de 30 días se valida
  por separado según T-19 de la spec 001.
