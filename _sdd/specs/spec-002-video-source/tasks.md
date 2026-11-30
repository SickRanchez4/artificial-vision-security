# Tareas — Spec 002: fuentes y procesamiento de video

Las casillas marcan implementación, no aceptación de hardware ni del modelo.
La verificación final permanece abierta; no se incorpora una suite de tests.

## Implementación

- [x] Definir `VideoSourcePort` con callbacks de frame y tiempo, fin y error.
- [x] Implementar subida MP4, límite de 256 MiB, lectura por OpenCV,
  eliminación del temporal y registro de sesión `upload`.
- [x] Implementar USB por índice del equipo del backend y RTSP sin credenciales;
  registrar ambas como sesiones `live`.
- [x] Sustituir la captura y envío de cámara desde el navegador; permitir
  seleccionar las tres fuentes desde la interfaz.
- [x] Serializar cambios y paradas de fuente, informar errores y exponer
  estado de sesión e inferencia.
- [x] Separar muestreo de inferencia y publicación de vista previa; mostrar
  tasas medias, demora en vivo y posición de MP4.
- [x] Analizar cada muestra a 640 y 960 píxeles, combinar detecciones sin
  recuadros duplicados y ajustar el umbral de armas a 0,30.
- [x] Añadir reproductor local MP4 con controles independientes del análisis.
- [x] Ajustar la confirmación a cinco muestras en 800 ms, verificación
  en hilo separado y pausa global posterior, según la spec 003.
- [x] Documentar el puerto, configuración y limitaciones operativas.

## Comprobaciones y aceptación

- [x] Comprobar con videos sintéticos de 24, 30 y 60 FPS el muestreo de 5 FPS
  durante dos segundos y el descarte de archivos temporales.
- [x] Simular conteo con el nuevo umbral, límite de 800 ms, reinicio, ventana,
  bloqueo y pausa; anteriormente se verificaron resultados de OpenAI simulados
  y persistencia en una base temporal.
- [x] Simular USB/RTSP, cambio y liberación de fuentes; compilar el frontend.
- [x] Comprobar la inferencia combinada con tres videos locales y el pipeline
  con verificación simulada, sin enviar imágenes a OpenAI ni modificar la base
  de datos. No se midieron falsos positivos ni precisión con etiquetas.
- [ ] Completar los casos de aceptación manual de la sección 4 del plan y los
  criterios de `spec.md`: cámaras reales, sobrecarga, OpenAI real, recuadros,
  errores, casos positivos, negativos y falsos positivos.
- [ ] Registrar hardware, resolución, FPS, demora y criterios verificados.
  No usar datos sensibles reales ni dar por evaluado el modelo.
