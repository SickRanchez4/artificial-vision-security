# Spec 003 — confirmación y reporte de incidencias

## Contexto y objetivo

El backend analiza las muestras de video de la spec 002 con el modelo YOLO
actual. Para reducir el ruido de detecciones aisladas, confirma una candidata
temporalmente antes de enviar su captura a OpenAI. OpenAI decide si hay una
incidencia real y, si la hay, genera un reporte en español.

Esta versión sustituye el diseño anterior de tres frames, n8n y enfriamiento
de 15 segundos. La spec 002 define las fuentes y el muestreo; la spec 005
define la integración directa con OpenAI. La implementación está hecha, pero
la aceptación manual completa, incluida la prueba con OpenAI real, está
pendiente. No se evalúa, entrena ni reemplaza el modelo.

## Usuarios

- **Personal de seguridad:** consulta incidencias confirmadas y análisis
  fallidos en el panel de reportes.

## Requisitos funcionales

### RF-1 — Confirmación temporal

- **RF-1.1:** una muestra analizada que contenga al menos una detección
  `weapon` inicia un conteo, sin crear un evento todavía.
- **RF-1.2:** se requieren cinco muestras analizadas positivas consecutivas
  dentro de un máximo de 800 ms desde la primera, incluido el límite.
  Una muestra negativa reinicia el conteo. Si vence la ventana, una nueva
  muestra positiva inicia otra.
- **RF-1.3:** no se rastrean ni asocian objetos; armas distintas pueden
  contribuir a la misma secuencia. Solo cuentan las muestras realmente
  analizadas, no todos los frames capturados.
- **RF-1.4:** al llegar a la quinta muestra se inicia inmediatamente la
  verificación con la imagen de esa muestra y su detección de arma de mayor
  confianza. La fecha y hora del evento es la hora UTC del servidor al iniciar
  la verificación, no el instante de captura ni la posición del archivo.
- **RF-1.5:** el tiempo de confirmación es monotónico en vivo y de contenido
  para MP4. Detener o cambiar la fuente descarta el conteo incompleto.

### RF-2 — Verificación y persistencia

- **RF-2.1:** el backend envía a OpenAI la imagen JPEG de la muestra
  confirmada y metadata de fecha/hora, clase y confianza. La llamada espera
  su respuesta en un hilo de verificación separado de la inferencia.
- **RF-2.2:** un resultado válido `is_real_incident: true` crea un evento
  `done`, con imagen, fecha/hora, clase, confianza, `report_text` y, cuando
  estén disponibles, `suspects_number` y `suspects_description`.
- **RF-2.3:** `is_real_incident: false` descarta la candidata sin guardar
  evento ni imagen.
- **RF-2.4:** si la verificación falla, vence el timeout, falta la clave o la
  respuesta es inválida, se registra un evento `failed` con imagen y metadata,
  sin reporte ni datos de sospechosos, siempre que sea posible persistirlo.
- **RF-2.5:** un fallo al codificar la captura, iniciar el hilo o registrar el
  evento se informa mediante el estado de incidencia y los logs; no garantiza
  la creación de un evento.

### RF-3 — Bloqueo y pausa global

- **RF-3.1:** mientras se realiza la verificación y su registro no se inicia
  otro conteo; captura e inferencia continúan.
- **RF-3.2:** al terminar el flujo, cualquiera sea el resultado, se esperan
  dos segundos reales medidos con reloj monotónico antes de iniciar otro
  conteo. No se programa una cola de candidatas.
- **RF-3.3:** cambiar o detener la fuente no cancela una verificación ya
  iniciada ni elimina su pausa. No hay deduplicación por objeto: un arma que
  siga visible puede generar otra incidencia tras la pausa y una nueva
  secuencia válida.
- **RF-3.4:** con `DEBUG_DISABLE_EVENTS` activado se omiten confirmación,
  verificación y registro, pero continúan inferencia y vista previa.

## Datos persistidos

`detection_events` conserva la imagen íntegra y la metadata para resultados
`done` y `failed`. El reporte y los datos de sospechosos son nulos ante fallo;
no se crea fila para conteos incompletos o resultados `false`. El esquema
admite también `pending` por compatibilidad, aunque este flujo crea eventos con
estado final. `DEBUG_DISABLE_EVENTS` no elimina eventos existentes.

Las rutas de acceso a incidencias requieren la sesión de la única cuenta de la
aplicación; no hay roles adicionales. La purga automática de eventos completos
al cumplir 30 días se define y valida en RF-7 de la spec 001, no en esta spec.

## Casos límite y limitaciones

- A 5 FPS regulares, las cinco muestras abarcan 800 ms sin margen para
  demoras; con una tasa menor o variable pueden no caber en la ventana;
  un arma visible entre muestras puede no detectarse.
- Una muestra sin arma o un cambio de fuente interrumpe el conteo pendiente.
- Una verificación en curso sobrevive al cambio de fuente; su resultado aún
  puede registrarse y bloquea un nuevo conteo durante la pausa.
- Si faltan `is_real_incident`, un booleano válido o los campos obligatorios
  de un resultado positivo, se considera fallo de análisis.
- El reinicio del backend pierde el conteo y el estado de verificación en
  memoria; no hay recuperación ni reintento automático.
- La estrategia no garantiza detección ni reduce duplicados por identidad del
  objeto. La capacidad del modelo para cada tipo de arma no está validada aquí.

## Fuera de alcance

- Seguimiento de objetos, deduplicación por identidad y múltiples fuentes
  simultáneas.
- Evaluación formal, reentrenamiento o reemplazo del modelo; el ajuste de
  inferencia y confianza se describe en la spec 002.
- Reintentos o colas de verificación, y notificaciones externas.
- Configuración de la ventana, cantidad de muestras o pausa desde la interfaz.

## Criterios de finalización

1. Verificar cinco muestras positivas consecutivas dentro de 800 ms, incluido
   el límite, confirmación inmediata y evidencia de la quinta; comprobar negativa, vencimiento,
   distintas armas y cambio de fuente.
2. Comprobar que la inferencia continúa durante la verificación, que no se
   inicia otro conteo durante ella ni durante los 2 s posteriores, y que una
   verificación ya iniciada sobrevive al cambio de fuente.
3. Verificar `true` → `done`, `false` → sin evento, y fallo o respuesta
   inválida → `failed`; comprobar que los errores de codificación o
   persistencia se informan.
4. Completar una verificación manual de extremo a extremo con OpenAI y casos
   positivos, negativos y falsos positivos, sin datos sensibles reales.

Las comprobaciones simuladas realizadas cubren parte del flujo; no sustituyen
estos criterios de aceptación ni constituyen una evaluación del modelo.
