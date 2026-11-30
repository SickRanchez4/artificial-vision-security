# Seguridad escolar con visión artificial

Aplicación web para monitorear una cámara o un video MP4 y consultar incidencias con evidencia visual. Usa **Vue 3** para la interfaz, **Flask** para la API y el procesamiento, **YOLO** local para detectar armas, **OpenAI** para analizar capturas y responder consultas, y **SQLite** para guardar reportes e historial del chat.

## Flujo

1. YOLO analiza el video localmente y señala posibles armas.
2. Tras confirmar la detección en frames consecutivos, Flask envía la captura a OpenAI para decidir si corresponde a una incidencia real y generar un reporte en español.
3. Las incidencias confirmadas se guardan con su imagen en SQLite y aparecen en la pestaña de reportes; las descartadas no se guardan. Si falla el análisis, se conserva la captura como análisis fallido.
4. El chatbot permite consultar los datos de los reportes guardados. No hay notificaciones externas implementadas.

**¿Por qué dos modelos?** YOLO filtra el video en el equipo sin enviar cada frame a un servicio externo; OpenAI analiza solo las capturas candidatas para dar contexto y reducir falsos positivos. Así se limita el tráfico de imágenes, aunque el análisis generativo no sustituye la revisión humana.

El modelo YOLO de detección de armas de fuego se entrenó en este [proyecto de Kaggle](https://www.kaggle.com/code/rastone/train-yolov8-weapon-detection-cctv/).

## Ejecutar en Windows (PowerShell)

Requisitos: Python 3.12+, Node.js 20.19+ y Git. Desde la raíz del repositorio, abrir **dos terminales**.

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
npm install
npm run dev
```

Abrir la dirección que muestre Vite (normalmente `http://localhost:5173`). El frontend redirige las peticiones a la API de Flask en `http://localhost:5000`. Inicia sesión y selecciona un MP4 o una cámara en la pestaña de transmisión.

## Fuentes y procesamiento

- **MP4:** sube un archivo de hasta 256 MB. El reproductor local tiene controles independientes y no pausa ni sincroniza el análisis del servidor. El archivo temporal se elimina al terminar.
- **USB:** conecta la cámara al equipo que ejecuta Flask e indica su índice (normalmente 0).
- **RTSP:** indica una dirección accesible desde ese equipo, sin credenciales. La instalación de OpenCV debe admitir RTSP. No hay reconexión automática.

La vista previa tiene un objetivo de 15 FPS y la inferencia de 8 FPS, configurables mediante `PREVIEW_FPS` y `DETECTION_FPS`; las tasas reales dependen de la fuente y el equipo. En vivo se analiza el frame reciente y se descartan los anteriores si hay sobrecarga. En MP4 se muestrea por tiempo del video y el análisis puede tardar más que su duración.

Cada muestra se analiza a 640 y 960 píxeles con un umbral de confianza de 0,30 para armas y 0,50 para personas. La inferencia a dos tamaños aumenta el uso de recursos; el umbral más bajo puede aumentar los falsos positivos.

Se envía una captura a OpenAI al obtener cinco muestras positivas consecutivas dentro de 800 ms. Una negativa reinicia el conteo; no se rastrean objetos. Mientras se verifica y durante los dos segundos reales siguientes no comienza otro conteo. A 5 FPS regulares, las cinco muestras abarcan 800 ms sin margen para demoras; si la tasa baja o varía, podría no alcanzarse el umbral. Esta estrategia no garantiza detectar todas las armas.

Para integrar otra fuente, implementa `VideoSourcePort` en `backend/streaming/video_source.py`: entrega cada frame con tiempo monotónico (en vivo) o tiempo de contenido (archivo), notifica fin o error y libera sus recursos en `stop()`. Después agrégala a la fábrica y las rutas correspondientes.
