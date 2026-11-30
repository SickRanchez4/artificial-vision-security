# Plan técnico — Spec 002: fuentes y procesamiento de video

Este plan describe la implementación vigente de `spec.md`. Sustituye el diseño
anterior de captura de cámara en el navegador. La implementación está hecha;
la aceptación manual completa, incluidas cámaras reales, sigue pendiente.

## 1. Componentes

- `backend/streaming/video_source.py`: puerto `VideoSourcePort`.
- `backend/streaming/sources/file_source.py`: lectura del MP4 temporal con
  OpenCV, tiempo de contenido y notificación de fin o error.
- `backend/streaming/sources/camera_source.py`: lectura en un hilo de USB por
  índice o RTSP con OpenCV; no reconecta automáticamente.
- `backend/streaming/sources/factory.py`: crea adaptadores para `upload`,
  `usb` y `rtsp`.
- `backend/streaming/routes.py` y `session_repository.py`: subida, selección,
  parada, estado y sesiones persistidas en SQLite.
- `backend/detection/pipeline.py` e `incident_tracker.py`: muestreo, vista
  previa, inferencia, confirmación y verificación descritas en esta spec y
  la spec 003.
- `frontend/src/views/StreamView.vue` y `services/api.js`: selección, progreso,
  estado, métricas y reproductor local independiente. No se capturan ni
  envían frames de cámara desde el navegador.

## 2. Contratos y datos

Todas las rutas `/api/` requieren sesión, salvo el inicio de sesión.

| Ruta | Entrada y resultado |
|---|---|
| `POST /api/streaming/source` | `multipart/form-data` con `file`: MP4 de hasta 256 MiB; responde `202` con `session_id` y `status` al iniciar. Extensión inválida, archivo sobredimensionado o fallo de apertura: `400`; solicitud demasiado grande: `413`. Un error posterior de lectura se informa en el estado. La subida usa `XMLHttpRequest` para mostrar progreso. |
| `POST /api/streaming/source` | JSON `{"type":"usb","device_index":0}` o `{"type":"rtsp","url":"rtsp://host/ruta"}`; responde `202` si se inicia. USB requiere índice entero no negativo; RTSP requiere dirección sin usuario ni contraseña. |
| `DELETE /api/streaming/source` | Detiene la fuente y cierra su sesión; `503` si no puede detenerla. |
| `GET /api/streaming/source/status` | Estado `idle`, `connected` o `error`, `error_message`, `inference_error`, `incident_error`, `inference_ready`, tasas `capture_fps`, `preview_fps`, `inference_fps`, `frame_delay_seconds` y `video_position_seconds`. |
| `GET /api/stream` | Vista previa MJPEG; puede contener frames sin recuadros o el frame analizado con sus recuadros. |

El límite de archivo es 256 MiB; Flask admite una solicitud multipart de hasta
257 MiB para dejar margen a sus metadatos. El archivo temporal se elimina al
cerrar la sesión; `video_sessions` conserva `id`, `source_type` (`upload` o
`live`), `source_ref` (nombre original del archivo o `null` para fuente en
vivo), tiempos, estado y error. La dirección RTSP no se guarda en `source_ref`
ni se registra deliberadamente en los logs de sesión.

`VideoSourcePort` define `start`, `stop`, `on_frame`, `on_end` y `on_error`.
El callback de frames recibe `(frame, timestamp)`: reloj monotónico para vivo
y tiempo de contenido para MP4. Los adaptadores liberan su `VideoCapture` al
detenerse. La ruta serializa cambios de fuente; si la fuente anterior no se
detiene, se informa el error y no se inicia la nueva.

## 3. Muestreo, vista previa e incidentes

- `DETECTION_FPS` es configurable por entorno y vale 8 por defecto. En vivo,
  el trabajador limita la frecuencia de inferencia y mantiene solo el frame
  pendiente más reciente. En MP4 se seleccionan muestras según el tiempo del
  video y la lectura espera cuando la inferencia está ocupada.
- Cada muestra se analiza a 640 y 960 píxeles y se combinan las detecciones
  con supresión de recuadros superpuestos por clase. El umbral es 0,30 para
  armas y 0,50 para personas. Las dos inferencias consumen más recursos y
  pueden aumentar los falsos positivos.
- `PREVIEW_FPS` es configurable por entorno y vale 15 por defecto. La vista
  previa no reutiliza recuadros de un frame distinto.
- Las tasas mostradas son promedios desde el inicio de la fuente, no tasas
  instantáneas. La demora en vivo mide desde la entrega del frame al pipeline
  hasta el inicio de inferencia. El transporte no tiene una métrica separada.
- `inference_ready` indica que se ha completado al menos una inferencia desde
  el inicio de la fuente; no garantiza que siga habiendo progreso.
- El reproductor MP4 del navegador permite play, pause y seek, pero no controla
  ni está sincronizado con el análisis del backend.
- Cinco muestras positivas consecutivas en una ventana de 800 ms confirman una
  candidata. La verificación OpenAI corre en otro hilo; no se inicia otro
  conteo hasta terminar la verificación y el registro, más 2 s reales. La
  spec 003 detalla resultados y persistencia.
- `DEBUG_DISABLE_EVENTS` desactiva la confirmación y el registro, no la
  inferencia ni la vista previa.

No se cambia ni evalúa el modelo. Las tasas son objetivos y no garantizan
rendimiento ni detección. La captura USB y RTSP depende del dispositivo,
OpenCV y el equipo. No se admiten credenciales en la URL RTSP.

## 4. Verificación

La constitución exige aceptación manual sin suite automatizada. Se realizaron
comprobaciones focalizadas con detecciones y fuentes simuladas, videos
sintéticos de 24, 30 y 60 FPS, y base temporal: diez muestras por dos segundos
de contenido, descarte de archivo, cambio de fuente y resultados simulados
de verificación. También pasó la compilación del frontend. Estas comprobaciones
no sustituyen la aceptación manual de extremo a extremo.

Pendiente antes de aceptar la spec:

1. Probar MP4 válido, inválido y mayor a 256 MiB, progreso, controles
   independientes, finalización, descarte y registro de sesión.
2. Probar USB y RTSP reales: inicio, desconexión, errores, detención y cambio
   de fuente; comprobar que no se guardan URL ni credenciales.
3. Medir captura, vista previa, inferencia y demora con cargas sostenible y
   superior a la capacidad, anotando hardware y resolución; verificar el
   muestreo de MP4 también bajo sobrecarga.
4. Verificar los casos temporales y resultados de la spec 003, incluidos
   positivos, negativos y falsos positivos; comprobar visualmente los recuadros
   y que la inferencia continúa durante la verificación.
5. Completar la prueba con OpenAI real sin usar datos sensibles reales y
   registrar qué criterios se verificaron. No se considera evaluado el modelo.
