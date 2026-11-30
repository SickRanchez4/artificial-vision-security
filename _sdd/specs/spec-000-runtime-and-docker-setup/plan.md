# Plan técnico — Spec 000: runtime y despliegue con Docker

Este plan define el trabajo de implementación acordado tras aprobar
`spec.md`. Los entregables incluyen Dockerfiles y cambios de runtime; su
estado de ejecución se registra en `tasks.md`.

## 1. Componentes

| Componente | Responsabilidad |
|---|---|
| `Dockerfile` | Build multi-stage: compilar Vue con Node y crear una imagen final Python con Flask, el frontend compilado y el modelo YOLO. |
| `compose.yaml` | Ejecutar un único servicio `app`, publicar el puerto, definir variables obligatorias y montar el volumen SQLite. |
| `.dockerignore` | Excluir `.env`, bases locales, entornos virtuales, cachés y `node_modules`; permitir únicamente el modelo autorizado requerido para el build. |
| `.env.example` | Mostrar las cuatro variables requeridas con valores de ejemplo no utilizables como secretos. |
| `backend/app.py` | Servir el frontend Vue desde Flask, preservar `/api/` y exponer `/healthz`. |
| `backend/config.py` | Usar rutas internas de contenedor para el modelo, SQLite y archivos temporales. |
| `backend/db.py` | Sincronizar la cuenta de acceso configurada sin borrar datos de la aplicación. |
| `backend/detection/pipeline.py` | Propagar el fallo al cargar YOLO para que un contenedor sin modelo funcional no arranque como saludable. |
| `backend/requirements.txt` | Añadir Gunicorn con versión fijada; conservar solo dependencias necesarias y reproducibles. |
| `README.md` | Documentar los modos local y Docker, configuración, comandos de operación y respaldos. |

## 2. Arquitectura y rutas

La imagen será `linux/amd64`, con dos etapas de build y un único contenedor
en ejecución:

```text
Navegador
  └─ APP_PORT del host → Gunicorn :5000
       └─ Flask: frontend estático, /api/* y /healthz
            ├─ /data/avs.db → volumen persistente de Compose
            ├─ /tmp/avs-uploads → archivos temporales
            └─ /app/backend/yolov8s-security.pt → modelo incluido en imagen
```

- **Etapa frontend:** imagen Node compatible con Node.js 20.19+, `npm ci` y
  `npm run build`; copiar `frontend/dist` a la imagen final.
- **Etapa backend:** imagen Python 3.12 CPU; instalar `backend/requirements.txt`
  y únicamente las bibliotecas nativas que OpenCV/PyTorch requieran. Ejecutar
  como usuario no root.
- **Modelo:** antes del build, el archivo autorizado debe estar en
  `backend/yolov8s-security.pt`. El Dockerfile lo copia a una ruta fija. El
  archivo permanece excluido de Git; no se descarga automáticamente ni se
  monta en tiempo de ejecución.
- **Compose:** un servicio `app`, un volumen nombrado para `/data` y el mapeo
  `${APP_PORT:-5000}:5000`. El operador no configura las rutas internas.
- **Base de datos:** `/data/avs.db`. El volumen se conserva al recrear o
  actualizar el servicio; solo `docker compose down -v` lo elimina.
- **Temporales:** `VIDEO_UPLOAD_TMP_DIR=/tmp/avs-uploads`; no se monta en el
  volumen SQLite.

## 3. Arranque y contratos de la aplicación

### Servidor y estáticos

- Incorporar Gunicorn como servidor WSGI de la imagen Linux, con un worker,
  cuatro threads y bind `0.0.0.0:5000`. No activar `--preload`: importar la
  aplicación inicia el worker de detección y no debe ocurrir antes de crear
  el proceso worker.
- Flask sirve `/` y las rutas de navegación del frontend desde el `index.html`
  compilado; los assets estáticos conservan sus rutas. Las rutas `/api/` no
  deben caer en el fallback de Vue.
- `GET /healthz` no requiere sesión ni llama a OpenAI. Responde saludable
  cuando la app inició y puede ejecutar una consulta SQLite simple. El modelo
  se carga antes de aceptar tráfico; un fallo de carga aborta el arranque.
- Gunicorn y Flask no exponen el modo debug ni el reloader.

### Configuración y cuenta

- Compose exige `OPENAI_API_KEY`, `APP_SECRET_KEY`, `APP_USERNAME` y
  `APP_PASSWORD` mediante interpolación sin valores por defecto. Añadir
  además una comprobación de arranque para rechazar variables vacías si la
  imagen se ejecuta fuera de Compose.
- `APP_PORT` solo define el puerto del host; el servicio escucha internamente
  en 5000.
- En `init_database`, crear la cuenta configurada si `users` está vacía. Si
  existe la cuenta administrada, actualizar usuario y hash de contraseña en
  la misma transacción; no modificar reportes, mensajes ni sesiones.
- El sistema actual no gestiona múltiples usuarios. Si la actualización
  colisiona con otro usuario o el estado de la tabla no permite identificar
  una única cuenta administrada, abortar con un error claro en vez de borrar
  filas o cambiar de cuenta silenciosamente.
- Los valores opcionales conservan los defaults de `backend/config.py`;
  `.env.example` los documenta sin incluir secretos reales.

### Persistencia y respaldos

- Crear `/data` con permisos para el usuario no root de la imagen; el volumen
  nombrado de Compose se monta allí.
- La inicialización de SQLite continúa siendo idempotente y se ejecuta con
  el volumen ya montado.
- Documentar respaldo/restauración deteniendo el servicio antes de copiar
  `avs.db`, y explicar que `down` conserva el volumen mientras que `down -v`
  lo elimina permanentemente.

## 4. Decisiones técnicas

- **Una imagen y un contenedor:** Vue se sirve desde Flask para evitar un
  proxy o servicio frontend adicional y mantener un único puerto/origen.
- **Gunicorn, un worker:** el pipeline inicia threads al importar la app;
  varios workers duplicarían el pipeline y podrían abrir fuentes de video
  competidoras. Cuatro threads permiten atender peticiones HTTP concurrentes
  sin crear procesos Flask adicionales.
- **`linux/amd64` y CPU:** cubre Docker Desktop en Windows x86-64 y macOS
  Intel; Linux x86-64 se usa cuando se necesita exponer una cámara USB.
  ARM64 y CUDA quedan fuera de esta versión.
- **Modelo incluido en la imagen:** simplifica el arranque del contenedor;
  el archivo autorizado es requisito de build, no un montaje ni una variable
  requerida al ejecutar una imagen ya construida.
- **Credenciales:** `.env` local es un mecanismo simple para despliegue de
  una sola instancia; no sustituye un gestor de secretos para producción
  multiusuario o en nube.
- **TLS:** no se instala proxy dentro del contenedor. El acceso fuera de una
  red de confianza requiere terminación HTTPS externa y
  `SESSION_COOKIE_SECURE=true`.
- **Sin límites de recursos prefijados:** medir tamaño de imagen, memoria y
  almacenamiento en la verificación; no afirmar mínimos antes de medir.

## 5. Dependencias y build reproducible

- Fijar imágenes base compatibles con Node.js 20.19+ y Python 3.12; usar
  `npm ci` con `frontend/package-lock.json`.
- Añadir Gunicorn con versión fijada a `backend/requirements.txt`. Mantener
  PyTorch en CPU; no instalar paquetes CUDA.
- Revisar las dependencias Python existentes. `CLIP` se declara con una URL
  Git mutable y no tiene importaciones directas en el código de la app:
  confirmar si es necesaria; si se conserva, fijarla a un commit inmutable.
  No eliminarla sin verificar que YOLO y el build sigan funcionando.
- Instalar en la imagen final solo las bibliotecas del sistema requeridas
  para importar OpenCV, cargar el modelo y abrir fuentes soportadas.
- Mantener fuera de la imagen: `.env`, `backend/avs.db`, `_uploads`,
  entornos virtuales, cachés y `frontend/node_modules`. Incluir el archivo
  `.pt` autorizado requerido por el Dockerfile, pero nunca commitearlo.
- No añadir Nginx, base de datos externa, n8n ni otros servicios.

## 6. Cobertura y verificación

1. **Build limpio:** verificar que el build falla con un mensaje claro si
   falta el modelo; con el artefacto autorizado presente, construir y arrancar
   con Docker Compose usando las cuatro variables requeridas.
2. **Arranque y seguridad:** comprobar `/healthz`, la interfaz y `/api/` en el
   mismo origen; verificar proceso no root, un solo worker, ausencia de debug,
   ausencia de secretos en la imagen/logs y fallo por variables vacías o
   modelo inválido.
3. **Cuenta y datos:** con una base vacía, comprobar el login configurado;
   cambiar usuario/contraseña y reiniciar con el mismo volumen. Las
   credenciales antiguas deben fallar, las nuevas funcionar y los reportes y
   mensajes previos conservarse.
4. **Persistencia:** crear datos de prueba, recrear el contenedor y comprobar
   que SQLite permanece. Probar el procedimiento documentado de respaldo y
   restauración. No ejecutar `down -v` sobre datos del usuario.
5. **Fuentes:** en Docker Desktop Windows x86-64 y macOS Intel, probar MP4 y
   RTSP accesible desde el contenedor. En Linux x86-64, probar además USB con
   el dispositivo expuesto. Mantener los límites de las specs 002 y 003.
6. **Modo local:** verificar que la documentación permite levantar Flask y
   Vite con los prerrequisitos locales descritos, sin depender de Docker.

La constitución requiere verificación manual; no se añadirá una suite de
tests automatizados en este plan. Registrar el sistema host, arquitectura,
tamaño de imagen, memoria observada y resultados de cada criterio. La
evaluación de precisión de YOLO y pruebas con imágenes sensibles quedan fuera
de esta verificación.