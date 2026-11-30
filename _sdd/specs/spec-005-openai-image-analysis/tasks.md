# Tareas — Spec 005: análisis de imágenes con OpenAI

Derivadas de la spec y el plan vigentes. Ordenadas por dependencia: cada
tarea presupone las anteriores. No se añaden pruebas
automatizadas ni dependencias fuera del plan: la comprobación es manual.

## Tareas

- [x] **T-01 · Eliminar el flujo de n8n para analizar imágenes.**
  Retirar la integración anterior del análisis de capturas.
  **RF:** RF-4.
  **Hecho cuando:** no queda ninguna referencia ejecutable a n8n para este flujo.

- [x] **T-02 · Implementar el análisis de capturas con OpenAI.**
  Enviar la imagen, validar la respuesta y manejar errores y timeout.
  **RF:** RF-1, RF-2, RF-3.
  **Hecho cuando:** la respuesta válida produce el resultado esperado y los
  errores se registran como análisis fallidos.

- [x] **T-03 · Verificar manualmente el flujo completo.**
  Comprobar respuestas válidas, vacías, errores, timeout y persistencia;
  revisar que no queden restos de n8n ni dependencias innecesarias.
  **RF:** RF-1, RF-2, RF-3, RF-4.
  **Hecho cuando:** los criterios aplicables se verifican manualmente y la
  búsqueda de `openai` y `yolo` en el frontend no devuelve coincidencias.
