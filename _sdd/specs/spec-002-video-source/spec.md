# Spec 002 — video source

## Contexto y objetivo

La aplicación de visión artificial para seguridad necesita analizar video de **archivo MP4**, **cámara USB conectada al equipo del backend** o **cámara IP por RTSP**, con una sola fuente activa. Se elimina la captura de cámara desde el navegador.

El objetivo es **desacoplar el origen del video del motor de inferencia YOLO** y controlar por separado captura, transporte, visualización e inferencia. Se conserva el modelo actual y se prioriza la sensibilidad ajustando el umbral de armas y la inferencia multiescala.

**Estado:** la ampliación está implementada; quedan pendientes las verificaciones con cámaras reales, OpenAI y el recorrido completo de aceptación. El plan y las tareas describen la implementación vigente y distinguen las comprobaciones realizadas de las pendientes.

**Relación con otras specs:** la spec-003 describe el mismo flujo de confirmación y registro, y la spec-005 conserva el contrato de análisis y descarte mediante OpenAI. Las reglas temporales de esta spec sustituyen las versiones anteriores de las specs 003 y 005. No se modifica ni se realiza una evaluación formal del modelo.

## Usuarios

- **Operador de seguridad**: selecciona la fuente de video y visualiza las detecciones en tiempo real o sobre el video cargado.
- **Administrador del sistema**: da soporte/configura el acceso a las cámaras usadas por los operadores.
- **Desarrollador/integrador**: consume la abstracción de fuente de video para conectar nuevas fuentes a futuro sin tocar el motor de detección.

## Requisitos funcionales

**RF-1.** El sistema debe permitir seleccionar una fuente entre archivo local (.mp4), cámara USB del equipo del backend y cámara IP por RTSP. Solo una fuente puede estar activa a la vez.

**RF-2. Fuente archivo (.mp4)**
- RF-2.1 El usuario debe poder cargar un archivo .mp4 desde su dispositivo.
- RF-2.2 El sistema debe validar la extensión .mp4 y rechazar archivos que superen **256 MiB** (256 × 1024 × 1024 bytes).
- RF-2.3 El sistema debe mostrar un indicador de progreso durante la subida del archivo.
- RF-2.4 El sistema debe permitir reproducir el archivo con controles básicos (play/pause/seek) mientras se ejecuta el análisis.
- RF-2.5 El archivo se descarta tras finalizar el análisis; no se conserva el binario, solo el registro de que la sesión usó una fuente tipo "upload" (ver Datos persistidos).

**RF-3. Fuentes en vivo**
- RF-3.1 La cámara USB se abre directamente en el equipo del backend; el usuario elige su índice antes de iniciar.
- RF-3.2 La fuente RTSP se configura mediante su dirección y se abre desde el backend.
- RF-3.3 El análisis en vivo no soporta pausa.
- RF-3.4 Si la fuente se pierde, se muestra un error y no se reconecta automáticamente.

**RF-4.** El sistema debe exponer una interfaz común (puerto) `VideoSource` que entregue frames/stream de forma homogénea al pipeline de análisis YOLO del backend, sin importar la fuente concreta seleccionada.

**RF-5.** El sistema debe permitir cambiar de fuente sin reiniciar la app, deteniendo y liberando correctamente los recursos de la fuente anterior antes de iniciar la nueva.

**RF-6.** El sistema debe mostrar errores claros cuando una fuente no pueda inicializarse (archivo corrupto o mayor a 256 MB; cámara no disponible/permiso denegado).

**RF-7.** El sistema debe registrar (log) inicio/fin/error de cada sesión de fuente de video para trazabilidad.

**RF-8.** El sistema debe registrar el **tipo de fuente** utilizada en cada sesión de análisis (`upload` | `live`), incluso cuando el archivo subido se descarta al finalizar.

### Ampliación — FPS y fuentes adicionales

**RF-9. Captura y transporte**
- RF-9.1 El sistema debe distinguir los FPS de la fuente, los del transporte, los de la vista previa y los de inferencia. Son tasas independientes: ninguna garantiza que las demás alcancen el mismo valor.
- RF-9.2 La implementación actual no solicita un FPS ni una resolución específicos a la cámara: usa lo que entrega el dispositivo o el stream. No genera frames nuevos para alcanzar una tasa objetivo.
- RF-9.3 La captura de cámara en el navegador y el endpoint de envío de sus frames se eliminan.
- RF-9.4 La cámara USB directa debe abrirse en el equipo donde corre Flask, mediante OpenCV, con selección de dispositivo antes de iniciar. Una cámara conectada a otro equipo solo está disponible mediante una fuente de red compatible.
- RF-9.5 La cámara IP debe poder seleccionarse mediante una dirección RTSP, si la instalación de OpenCV admite ese protocolo. No se requieren RTMP, HLS ni endpoints HTTP genéricos. Al detener o cambiar la fuente se deben liberar sus recursos; si falla o se desconecta, se informa el error sin reconexión automática.
- RF-9.6 Las nuevas fuentes en vivo se registran como `live` en `video_sessions`. No se deben registrar credenciales ni la dirección RTSP en logs ni en `source_ref`; la configuración de autenticación de la cámara IP queda fuera de esta ampliación.

**RF-10. Muestreo e inferencia**
- RF-10.1 `DETECTION_FPS`, configurable y con **8 FPS por defecto**, limita la cadencia de inferencia en tiempo real para fuentes en vivo y define la frecuencia de muestreo en tiempo de contenido para MP4. La captura o la vista previa no deben ejecutar YOLO por cada frame recibido.
- RF-10.2 Para fuentes en vivo, la captura y la inferencia deben funcionar independientemente. Debe conservarse como máximo el frame más reciente pendiente de análisis; los frames antiguos se reemplazan en vez de acumularse. Si YOLO tarda más que el intervalo o la fuente entrega menos frames, la tasa efectiva baja sin procesar la misma imagen repetidamente.
- RF-10.3 En MP4 se debe muestrear usando el tiempo del video: con 5 FPS como objetivo, seleccionar aproximadamente un frame por cada 200 ms de contenido, independientemente de que el archivo sea de 24, 30 o 60 FPS. Si el equipo no puede sostener la reproducción en tiempo real, el análisis puede tardar más que la duración original, sin acumular frames en memoria ni omitir muestras programadas por sobrecarga. Si el archivo aporta menos frames que el objetivo, no se duplican muestras.
- RF-10.4 Como punto de partida se recomienda probar 3 FPS en equipos limitados y hasta 8 FPS en equipos con GPU, sujetos a mediciones; no son garantías de rendimiento ni ajustes automáticos. Resoluciones como 640×360 o 1280×720 son opciones de prueba, no garantías de precisión.
- RF-10.5 El estado expone tasas medias de captura, publicación e inferencia desde el inicio de la fuente, y la demora entre captura e inicio de inferencia para fuentes en vivo; para MP4 expone el avance en tiempo de video. No son mediciones instantáneas ni miden por separado el transporte. No incluyen imágenes ni datos sensibles.
- RF-10.6 Cada muestra se analiza con tamaños de inferencia 640 y 960; se combinan las detecciones y se suprimen recuadros superpuestos de la misma clase. El umbral de confianza de armas es 0,30 y el de personas sigue en 0,50. Este ajuste aumenta el costo de cómputo y puede aumentar los falsos positivos; no garantiza precisión.

**RF-11. Vista previa**
- RF-11.1 La publicación de la vista previa debe ser independiente de la inferencia, con objetivo configurable de **15 FPS** cuando la fuente y el equipo lo permitan. No se garantiza esa tasa: en particular, no puede superar la tasa de frames recibidos.
- RF-11.2 Las detecciones mostradas deben corresponder al frame analizado. Si se presenta un frame más reciente, no se deben dibujar recuadros antiguos como si fueran actuales; se puede mostrar el frame sin recuadros hasta el siguiente resultado.
- RF-11.3 En MP4 se conservan los controles de RF-2.4. No se exige sincronizar pausa o búsqueda del reproductor con el análisis del backend; la interfaz debe evitar presentar ambos como sincronizados.

**RF-12. Confirmación temporal**
- RF-12.1 Para confirmar una candidata se requieren **cinco observaciones consecutivas positivas dentro de una ventana máxima de 800 ms**, medidos desde la primera detección, incluido el límite. Al llegar a la quinta, se envía inmediatamente a OpenAI, sin esperar al final de la ventana.
- RF-12.2 «Consecutivas» significa muestras efectivamente analizadas. Una muestra negativa reinicia el conteo. No se hace seguimiento ni asociación de objetos: cualquier arma detectada puede contribuir al conteo. Si la ventana vence sin completar las cinco detecciones, se reinicia y una nueva detección puede empezar otra ventana.
- RF-12.3 La ventana se mide con reloj monotónico para fuentes en vivo y con tiempo del video para MP4. Detener o cambiar la fuente descarta el conteo pendiente; la imagen y la detección proceden de la quinta muestra. La fecha del evento es la hora UTC del servidor al iniciar la verificación, no el tiempo de captura del video.
- RF-12.4 La verificación con OpenAI y el registro ocurren en un hilo separado, sin bloquear captura ni inferencia. Mientras se verifica o registra no se inicia ningún conteo nuevo. Al terminar el flujo, independientemente del resultado, se esperan **2 segundos reales** antes de iniciar otro conteo global. Cambiar de fuente no cancela una verificación ya iniciada ni su pausa.
- RF-12.5 No se deduplican objetos: si un arma sigue visible tras la pausa, puede generar otro incidente. A 5 FPS regulares, las cinco muestras abarcan 800 ms sin margen para demoras; a tasas inferiores o con variaciones puede no alcanzarse el umbral.

**RF-13. Limitaciones operativas**
- RF-13.1 No se debe presentar la tasa objetivo, el muestreo ni la confirmación como garantía de detección: un arma visible entre muestras puede no detectarse y las condiciones reales deben evaluarse con el modelo, la cámara, la distancia y el equipo elegidos.
- RF-13.2 Para operación en vivo, si la fuente se interrumpe o falla la inferencia, el estado debe reflejar el problema de forma visible; una vista previa disponible no debe presentarse como prueba de que YOLO está funcionando.

### Arquitectura implementada

- Un puerto `VideoSourcePort` con `start()`, `stop()`, `on_frame(callback)`, `on_end(callback)` y `on_error(callback)`; el callback de frames recibe imagen y tiempo de la fuente.
- Adaptadores concretos, cada uno implementando el puerto:
  - `FileVideoSource` lee el archivo temporal y notifica su finalización. Las rutas reciben la subida y la interfaz muestra el progreso.
  - `CameraVideoSource` abre la cámara USB o RTSP con OpenCV y usa la misma interfaz.
- `create_video_source` instancia el adaptador según el tipo elegido.
- El pipeline de inferencia YOLO debe incorporar el muestreo y la confirmación temporal; la publicación visual y el análisis deben ser independientes, sin reutilizar detecciones sobre frames distintos.
- Para fuentes en vivo hay un hilo de lectura y un único frame reciente pendiente; para MP4 se conserva el tiempo de contenido y se espera a la inferencia sin acumular una cola.
- **Se evita deliberadamente**: protocolos remotos distintos de RTSP, reintentos/reconexión automática, capas de abstracción no requeridas, event bus genérico y microservicios separados por fuente.

## Datos persistidos

- **Metadata de sesión de análisis**: tipo de fuente (`upload` | `live`), referencia cuando aplique (el nombre original del archivo antes de descartarlo), fecha/hora de inicio y fin, estado (activa/finalizada/error).
- Para fuente `upload`: **no se persiste el archivo .mp4**; solo queda el registro del tipo de fuente (y opcionalmente el nombre original) asociado a la sesión.
- Para fuente `live`: no se persiste el contenido del stream, solo la metadata de la sesión.
- No se guardan URL RTSP, credenciales ni frames no seleccionados como evidencia.

## Casos límite

- Archivo .mp4 corrupto o con códec no soportado.
- Archivo que excede los 256 MB (se rechaza durante o después de la subida y se elimina cualquier archivo temporal parcial).
- Dispositivo sin cámara disponible o índice de cámara inválido.
- Cámara seleccionada desconectada u ocupada por otra aplicación durante el análisis → solo mensaje de error, sin reintento automático.
- Cámara desconectada en el momento de iniciar el análisis → error claro y análisis no iniciado.
- Cambio de fuente con un análisis en curso (liberación correcta de recursos, sin fugas ni handles colgados; solo una fuente activa a la vez).
- Resolución, FPS o condiciones de la fuente inadecuados para el modelo pueden afectar el rendimiento o la detección; no se garantiza compatibilidad ni precisión.
- Fuente más lenta que `DETECTION_FPS` o inferencia sobrecargada: la tasa efectiva baja; no se acumulan frames antiguos en vivo.
- Una ventana superior a 800 ms entre la primera y la última muestra positiva reinicia el conteo.
- RTSP no compatible con la instalación de OpenCV o cámara remota inaccesible: error visible, sin reintento.
- Un objeto aparece y desaparece entre muestras: puede no detectarse; se debe comunicar esta limitación.

## Fuera de alcance

- Fuentes remotas distintas de RTSP, incluidos RTMP, HLS y endpoints HTTP genéricos.
- Cualquier tipo de autenticación en las fuentes de video (archivo o cámara).
- Cambiar de cámara sin detener la fuente anterior; seleccionar otra fuente inicia una nueva sesión.
- Reintento/reconexión automática ante cortes de conexión de cámara; solo se notifica el error.
- Análisis simultáneo de más de una fuente de video en la misma sesión.
- Persistencia del archivo .mp4 subido más allá de la sesión de análisis (se descarta siempre al finalizar).
- Grabación/exportación del video con las detecciones superpuestas.
- Integración con almacenamiento en la nube (S3, GCS, etc.).
- Cambio del archivo del modelo YOLO.
- Colas de verificación OpenAI y procesamiento simultáneo de varias cámaras.
- Evaluación, reentrenamiento o reemplazo del modelo.
- Consideraciones específicas de soporte para dispositivos móviles (la app es solo web/escritorio).

## Criterios de finalización

- Las tres fuentes (archivo .mp4 hasta 256 MB, USB del backend y RTSP) pueden seleccionarse, una a la vez, y entregan frames al pipeline del backend.
- La subida de archivo muestra un indicador de progreso y rechaza archivos mayores a 256 MB.
- El usuario puede seleccionar el índice de una cámara USB del equipo del backend.
- Ante un corte de conexión en vivo de la cámara, el sistema muestra solo un mensaje de error, sin reintento automático.
- Cambiar de fuente libera correctamente los recursos de la anterior (sin fugas de memoria, streams colgados o cámara bloqueada).
- El archivo .mp4 subido se descarta tras el análisis y la sesión queda registrada con su tipo de fuente (`upload` | `live`).
- Existe una única interfaz `VideoSource` que el módulo de detección consume, y los adaptadores la implementan sin mezclar lógica de detección.
- Verificación manual (sin suite automatizada, constitución principio 4) confirma: inicialización exitosa y fallida de cada fuente y cambio de fuente en caliente.
- Documentación técnica de la interfaz `VideoSource` disponible para agregar futuras fuentes sin modificar el core.
- Con videos de prueba de 24, 30 y 60 FPS, comprobar que el muestreo de 5 FPS sigue el tiempo de contenido, sin duplicar imágenes; ante sobrecarga, comprobar que el análisis puede tardar más sin omitir muestras programadas.
- En las fuentes en vivo, medir captura, vista previa e inferencia con una carga sostenible y otra superior a la capacidad del equipo. Confirmar que no se acumulan frames antiguos, que se usa el más reciente y que la tasa y demora efectivas son observables.
- Con detecciones simuladas, comprobar cinco observaciones consecutivas dentro de 800 ms, incluido el límite, confirmación inmediata, reinicio ante muestra negativa o vencimiento, descarte al cambiar de fuente y evidencia del último frame. Comprobar que no hay conteo mientras OpenAI procesa ni durante los 2 segundos posteriores y que después puede iniciarse otro.
- Verificar visualmente que los recuadros corresponden al frame analizado, que un fallo de fuente o de inferencia se muestra y que las llamadas a OpenAI no bloquean la captura ni la inferencia.
- Probar manualmente USB local y RTSP disponibles, liberación de recursos y errores; comprobar que no se guardan sus credenciales o URL.
- Registrar hardware, resolución, FPS reales y demora observados, y verificar manualmente casos positivos, negativos y falsos positivos del flujo. La evaluación del modelo queda fuera de alcance. No usar datos sensibles reales en estas pruebas.

## Dudas abiertas

Sin dudas abiertas pendientes.