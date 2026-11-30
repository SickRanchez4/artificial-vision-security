# Seguridad escolar con visión artificial

Aplicación web para monitorear una cámara o un video MP4 y consultar incidencias con evidencia visual. Usa **Vue 3** para la interfaz, **Flask** para la API y el procesamiento, **YOLO** local para detectar armas, **OpenAI** para analizar capturas y responder consultas, y **SQLite** para guardar reportes e historial del chat.

## Flujo

1. YOLO analiza el video localmente y señala posibles armas.
2. Tras confirmar la detección en frames consecutivos, Flask envía la captura a OpenAI para decidir si corresponde a una incidencia real y generar un reporte en español.
3. Las incidencias confirmadas se guardan con su imagen en SQLite y aparecen en la pestaña de reportes; las descartadas no se guardan. Si falla el análisis, se conserva la captura como análisis fallido.
4. El chatbot permite consultar los datos de los reportes guardados. No hay notificaciones externas implementadas.

**¿Por qué dos modelos?** YOLO filtra el video en el equipo sin enviar cada frame a un servicio externo; OpenAI analiza solo las capturas candidatas para dar contexto y reducir falsos positivos. Así se limita el tráfico de imágenes, aunque el análisis generativo no sustituye la revisión humana.

El modelo YOLO de detección de armas de fuego se entrenó en este [proyecto de Kaggle](https://www.kaggle.com/code/rastone/train-yolov8-weapon-detection-cctv/).

## Ejecutar en modo local (Windows PowerShell)

Requisitos: Python 3.12 o superior, Node.js 20.19 o superior y Git. Desde la raíz del repositorio, abrir **dos terminales**.

**Terminal 1 — backend:**

```powershell
cd backend
python -m venv _venv
.\_venv\Scripts\python.exe -m pip install -r requirements.txt
$env:OPENAI_API_KEY = "tu-clave-de-openai"
.\_venv\Scripts\python.exe app.py
```

El archivo del modelo debe estar en `backend/yolov8s-security.pt` (o indicar su ruta con `YOLO_MODEL_PATH`). Los modelos de imagen y chat se pueden elegir mediante `OPENAI_IMAGE_MODEL` y `OPENAI_CHAT_MODEL`; ambos tienen `gpt-6-luna` como valor predeterminado en la configuración actual. Usa nombres de modelo exactos y habilitados para tu cuenta.

**Terminal 2 — frontend:**

```powershell
cd frontend
npm ci
npm run dev
```

Abrir la dirección que muestre Vite (normalmente `http://localhost:5173`). El frontend redirige las peticiones a la API de Flask en `http://localhost:5000`. Inicia sesión y selecciona un MP4 o una cámara en la pestaña de transmisión.

En modo local, la cuenta inicial es `user@demo.com` con contraseña `password`, salvo que se configuren `APP_USERNAME` y `APP_PASSWORD`. Cambiar esas variables sincroniza la única cuenta administrada al reiniciar; una base con más de una cuenta requiere resolverse manualmente.

## Despliegue con Docker Compose

El despliegue usa una imagen `linux/amd64` con inferencia por CPU y un único contenedor: Flask sirve el frontend y la API desde el mismo origen. Se admite Docker Desktop en Windows x86-64 y macOS Intel, o Docker Engine en Linux x86-64. El host no necesita Python, Node.js, npm ni instalar dependencias de la aplicación.

El contenedor se ejecuta como usuario no privilegiado, con el sistema de archivos raíz de solo lectura y escritura limitada al volumen de datos y a `/tmp`; no usa modo `privileged`. En la validación local, la imagen ocupó 2,10 GB; el contenedor consumió 256,7 MiB en reposo tras el arranque inicial y 546,4 MiB después de procesar un MP4 sintético. Son mediciones de referencia, no requisitos mínimos ni una medición de carga máxima.

### Preparar el modelo y la configuración

1. Obtén el archivo `yolov8s-security.pt` desde una fuente para la que tengas autorización y verifica su licencia y permiso de redistribución.
2. Colócalo en `backend/yolov8s-security.pt`. El archivo está excluido de Git, pero es una entrada obligatoria del build; no se descarga automáticamente ni se monta al ejecutar el contenedor.
3. Copia la plantilla y reemplaza todos los placeholders:

   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```

   `APP_SECRET_KEY` debe ser largo, único y aleatorio. No publiques ni commitees `.env`; `.dockerignore` lo excluye del build.
4. Construye y levanta la aplicación:

   ```powershell
   docker compose up --build -d
   ```

   Abre `http://localhost:5000` (o el puerto configurado en `APP_PORT`). Compose falla si falta una variable obligatoria; el contenedor también rechaza valores vacíos si se ejecuta fuera de Compose.

### Variables de entorno

| Variable | Requerida | Valor predeterminado / uso |
|---|---:|---|
| `OPENAI_API_KEY` | Sí | Clave de OpenAI para análisis y chat. |
| `APP_SECRET_KEY` | Sí | Secreto único y no predecible para las sesiones Flask. |
| `APP_USERNAME` | Sí | Usuario inicial y actualizado al reiniciar. |
| `APP_PASSWORD` | Sí | Contraseña inicial y actualizada al reiniciar; SQLite conserva solo su hash. |
| `APP_PORT` | No | `5000`; puerto publicado en el host, el contenedor siempre escucha en `5000`. |
| `OPENAI_CHAT_MODEL` | No | `gpt-6-luna`. |
| `OPENAI_IMAGE_MODEL` | No | `gpt-6-luna`. |
| `OPENAI_TIMEOUT_SECONDS` | No | `30`. |
| `DETECTION_FPS` | No | `8`. |
| `PREVIEW_FPS` | No | `15`. |
| `SESSION_COOKIE_SECURE` | No | `false`; usar `true` cuando HTTPS termine delante del contenedor. |
| `YOLO_MODEL_PATH` | No | `/app/backend/yolov8s-security.pt`; opción avanzada, no requerida para el despliegue estándar. |

Compose configura internamente SQLite en `/data/avs.db` y los temporales de video en `/tmp/avs-uploads`. Los temporales no se guardan en el volumen persistente. `GET /healthz` comprueba la aplicación y una consulta SQLite, no la conexión con OpenAI.

La clave de OpenAI se comprueba por presencia al arrancar; una clave inválida se detectará cuando se solicite una operación que use OpenAI. La aplicación administra una sola cuenta: si la base existente contiene varias cuentas, el arranque falla sin borrar ni modificar sus datos.

### Operación y datos

```powershell
docker compose logs -f app
docker compose stop
docker compose start
docker compose up --build -d
docker compose down
```

La base SQLite persiste en el volumen `avs_data` al detener, recrear o actualizar el contenedor. Para respaldarla en Windows PowerShell, detén la aplicación antes de copiar:

```powershell
New-Item -ItemType Directory -Force .\backups
docker compose stop app
docker compose cp app:/data/avs.db .\backups\avs.db
docker compose start app
```

Para restaurar un respaldo, detén el servicio, copia el archivo y vuelve a iniciarlo:

```powershell
docker compose stop app
docker compose cp --archive .\backups\avs.db app:/data/avs.db
docker compose start app
```

No reemplaces la base mientras la aplicación esté ejecutándose. `docker compose down` conserva el volumen; `docker compose down -v` elimina permanentemente la base y sus reportes/conversaciones.

### Red y fuentes de video

La configuración básica debe usarse solo en una red de confianza. Para acceso desde redes no confiables, configura HTTPS y termina TLS en infraestructura externa; activa `SESSION_COOKIE_SECURE=true`. El contenedor requiere salida HTTPS hacia OpenAI y conectividad hacia las cámaras RTSP.

MP4 y RTSP accesible desde el contenedor se admiten en Docker Desktop. La cámara USB no se expone automáticamente: su uso requiere Docker Engine en Linux x86-64 y asignar el dispositivo del host al servicio `app` en `compose.yaml`, además de los permisos adecuados. USB no es un criterio de aceptación en Docker Desktop. ARM64 y aceleración GPU quedan fuera de esta versión.

## Fuentes y procesamiento

- **MP4:** sube un archivo de hasta 256 MB. El reproductor local tiene controles independientes y no pausa ni sincroniza el análisis del servidor. El archivo temporal se elimina al terminar.
- **USB:** conecta la cámara al equipo que ejecuta Flask e indica su índice (normalmente 0).
- **RTSP:** indica una dirección accesible desde ese equipo, sin credenciales. La instalación de OpenCV debe admitir RTSP. No hay reconexión automática.

La vista previa tiene un objetivo de 15 FPS y la inferencia de 8 FPS, configurables mediante `PREVIEW_FPS` y `DETECTION_FPS`; las tasas reales dependen de la fuente y el equipo. En vivo se analiza el frame reciente y se descartan los anteriores si hay sobrecarga. En MP4 se muestrea por tiempo del video y el análisis puede tardar más que su duración.

Cada muestra se analiza a 640 y 960 píxeles con un umbral de confianza de 0,30 para armas y 0,50 para personas. La inferencia a dos tamaños aumenta el uso de recursos; el umbral más bajo puede aumentar los falsos positivos.

Se envía una captura a OpenAI al obtener cinco muestras positivas consecutivas dentro de 800 ms. Una negativa reinicia el conteo; no se rastrean objetos. Mientras se verifica y durante los dos segundos reales siguientes no comienza otro conteo. A 5 FPS regulares, las cinco muestras abarcan 800 ms sin margen para demoras; si la tasa baja o varía, podría no alcanzarse el umbral. Esta estrategia no garantiza detectar todas las armas.

Para integrar otra fuente, implementa `VideoSourcePort` en `backend/streaming/video_source.py`: entrega cada frame con tiempo monotónico (en vivo) o tiempo de contenido (archivo), notifica fin o error y libera sus recursos en `stop()`. Después agrégala a la fábrica y las rutas correspondientes.
