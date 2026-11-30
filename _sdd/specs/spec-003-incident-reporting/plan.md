# Plan técnico — Spec 003: confirmación y reporte de incidencias

Descripción de la implementación vigente de `spec.md`, coordinada con las
specs 002 y 005. El diseño anterior basado en n8n queda sustituido. No se
añaden dependencias ni una suite automatizada.

## 1. Componentes y configuración

- `backend/detection/incident_tracker.py`: `IncidentConfirmationTracker`
  mantiene el instante inicial, conteo, estado de verificación y pausa.
- `backend/detection/pipeline.py`: ejecuta inferencia, invoca el tracker y
  lanza en otro hilo la verificación y el registro.
- `backend/integrations/openai_client.py`: envía la imagen y metadata a
  OpenAI, interpreta y valida la respuesta.
- `backend/events/repository.py` y `backend/db.py`: persisten resultados
  finales en `detection_events`. Las rutas de eventos exponen los reportes.
- `backend/config.py`: `CONFIRMATION_FRAMES=5`,
  `CONFIRMATION_WINDOW_SECONDS=0.8`, `INCIDENT_COOLDOWN_SECONDS=2.0`;
  `DETECTION_FPS` y `PREVIEW_FPS` tienen valores predeterminados 8 y 15.
  `OPENAI_TIMEOUT_SECONDS` se configura por entorno y vale 30 por defecto.

Los valores de confirmación, ventana y pausa son constantes de configuración
en código, no controles de interfaz. La clave y el modelo OpenAI permanecen
en el backend. `DEBUG_DISABLE_EVENTS` evita nuevos incidentes sin detener la
inferencia.

## 2. Contrato y secuencia

1. `observe(frame, detections, timestamp)` se invoca por muestra analizada.
   Devuelve `None` si no hay confirmación, durante verificación o durante
   la pausa; una muestra sin `weapon` reinicia el conteo.
2. La quinta muestra positiva dentro de 800 ms devuelve `ConfirmedIncident`
   con su frame y la detección de arma más confiable. No se asocian objetos.
3. El pipeline codifica el frame como JPEG y arranca un hilo. La marca
   `detected_at` es la hora UTC del servidor al iniciar la verificación.
4. `verify_incident(detected_at, detection, image)` envía el JPEG como URL de
   datos base64 y los metadatos a OpenAI. Valida `is_real_incident` booleano;
   si es `true`, exige `report_text` no vacío y acepta datos de sospechosos
   nulos o válidos. Devuelve `None` si el análisis falla o es inválido.
5. El pipeline crea `done` si el resultado es real, no crea evento si es
   falso y crea `failed` si el resultado es `None` o la llamada lanza una
   excepción. Si falla la codificación, el arranque del hilo o la escritura,
   expone `incident_error` y registra el error: no asegura un evento.
6. Al terminar el flujo, `finish_verification()` inicia la pausa monotónica
   de 2 s. `reset()` descarta solo el conteo, no una verificación ni su pausa;
   por ello un cambio de fuente no cancela el trabajo ya iniciado.

La llamada a OpenAI espera su respuesta dentro del hilo de verificación, pero
no bloquea el hilo de inferencia. Solo hay una verificación activa y no hay
cola de candidatos.

## 3. Datos

`detection_events` contiene `id`, `detected_at`, `weapon_class`, `confidence`,
`image`, `analysis_status`, `report_text`, `suspects_number` y
`suspects_description`. El flujo inserta directamente `done` o `failed`;
`pending` permanece permitido por el esquema. Las respuestas falsas y los
conteos incompletos no se persisten.

El evento `failed` depende de que SQLite pueda escribir. La hora registrada
es la de inicio de verificación en el servidor; para MP4 no representa la hora
original de grabación. La imagen se guarda íntegra. Todas las rutas requieren
la sesión de la única cuenta de la aplicación; no hay roles adicionales. La
purga automática de filas completas al cumplir 30 días se implementa y valida
conforme a RF-7 de la spec 001.

## 4. Verificación manual

Se comprobaron con detecciones y resultados simulados la confirmación, la
negativa, el vencimiento, el bloqueo y la pausa, así como los estados `done`,
`failed` y el descarte en una base temporal. Se simuló además un cambio entre
USB y RTSP durante una verificación. Esto no sustituye la aceptación completa.

Pendiente: repetir los criterios de `spec.md` de extremo a extremo con
OpenAI real, cámaras disponibles y casos positivos, negativos y falsos
positivos; comprobar errores de codificación y persistencia, continuidad de
inferencia y visualización del estado. Usar material no sensible y registrar
los resultados. No se evalúa el modelo.
