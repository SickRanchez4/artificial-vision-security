# Spec 000 — runtime y despliegue con Docker

## Contexto y objetivo

La aplicación actualmente se ejecuta en modo de desarrollo con Flask y Vite
en procesos separados. Para desplegarla es necesario instalar manualmente
Python, dependencias de visión artificial, Node.js y dependencias del
frontend, configurar el modelo YOLO y mantener la base SQLite fuera del
contenedor.

Esta spec define los requisitos para ejecutar la aplicación localmente y
desplegarla de forma reproducible. El resultado debe permitir construir una
imagen Docker y levantar la aplicación con Docker Compose, sin instalar
Python o Node.js en el equipo de despliegue. En tiempo de ejecución, el
operador configura las variables requeridas; SQLite conserva sus datos en
un volumen administrado por Compose.

La solución Docker será de una sola imagen/contenedor: el frontend Vue se
compila durante el build y Flask sirve sus archivos estáticos y la API bajo
el mismo origen. El contenedor debe incluir el modelo YOLO. El archivo del
modelo no se agrega al repositorio: debe proporcionarse como artefacto de
build con autorización para distribuirlo.

La implementación de Docker comenzará una vez acordados y revisados los
documentos de esta spec.

## Usuarios

- **Responsable del despliegue:** configura las credenciales y la clave de
  OpenAI, inicia la aplicación y conserva los datos entre reinicios.
- **Desarrollador:** ejecuta la aplicación localmente y construye una imagen
  Docker reproducible sin cambiar la lógica del producto.

## Requisitos funcionales

### RF-1 — Modos de ejecución y prerrequisitos

- **RF-1.1:** La documentación debe distinguir el modo local de desarrollo
  del modo de despliegue Docker y enumerar los prerrequisitos y comandos para
  cada uno.
- **RF-1.2:** El modo local debe documentar Python 3.12 o superior, Node.js
  20.19 o superior, Git y la instalación de dependencias del backend y del
  frontend.
- **RF-1.3:** El despliegue Docker debe requerir Docker Engine con el plugin
  Compose o Docker Desktop con Compose. No debe requerir Python, Node.js,
  npm ni instalación manual de paquetes en el host.
- **RF-1.4:** El servicio debe poder construirse y arrancar mediante Docker
  Compose con un único comando documentado. La interfaz y la API deben estar
  disponibles desde un único puerto y origen.
- **RF-1.5:** El despliegue base debe usar inferencia por CPU. No se garantiza
  aceleración de GPU en esta spec.

### RF-2 — Imagen y proceso de aplicación

- **RF-2.1:** La imagen debe incluir el backend Flask, el frontend Vue ya
  compilado y el modelo YOLO requerido. El build debe usar versiones de
  runtime compatibles con los prerrequisitos locales documentados.
- **RF-2.2:** Flask debe servir los recursos estáticos compilados de Vue y
  las rutas `/api/` bajo el mismo origen. La interfaz no debe necesitar una
  URL de API distinta ni llamadas directas a YOLO u OpenAI.
- **RF-2.3:** El contenedor debe ejecutarse con Gunicorn como servidor WSGI,
  sin `debug` ni reloader y con un único worker para no duplicar el pipeline
  de detección. Los parámetros adicionales se detallan en el plan técnico.
- **RF-2.4:** El contenedor no debe incluir claves, contraseñas ni valores
  secretos durante el build, ni exponerlos en logs o respuestas del
  frontend. Debe ejecutarse como usuario no privilegiado, sin `privileged`,
  y tener escritura solo en las rutas necesarias.
- **RF-2.5:** La aplicación debe informar de forma explícita y terminar con
  error de arranque si faltan las variables obligatorias o el modelo YOLO
  incluido no puede leerse. No debe arrancar con las credenciales de demo.
- **RF-2.6:** `GET /healthz`, sin autenticación, debe responder saludable
  cuando la aplicación inició y puede ejecutar una consulta SQLite simple.
  No debe comprobar la disponibilidad de OpenAI.

### RF-3 — Configuración por entorno

- **RF-3.1:** En Docker son obligatorias las cuatro variables marcadas como
  requeridas en la tabla de entorno; no se aceptan credenciales de demo.
- **RF-3.2:** En cada arranque, `APP_USERNAME` y `APP_PASSWORD` deben
  sincronizar la cuenta de acceso administrada por la aplicación con la
  configuración actual. Esto también aplica cuando se conserva el volumen
  SQLite: cambiar las variables actualiza las credenciales, pero no elimina
  reportes ni conversaciones. La contraseña debe conservarse como hash,
  nunca en texto plano.
- **RF-3.3:** Las credenciales y la clave deben poder pasarse mediante el
  entorno o un archivo `.env` local no versionado. La documentación debe
  incluir una plantilla sin secretos reales y advertir que no se debe
  publicar ni commitear el archivo con valores reales.
- **RF-3.4:** La tabla de entorno debe indicar las variables opcionales, sus
  valores por defecto y cuáles afectan solo al puerto del host.
- **RF-3.5:** La ruta del modelo dentro del contenedor debe quedar definida
  por la imagen. `YOLO_MODEL_PATH` puede documentarse como una opción
  avanzada, pero no debe ser necesario configurarla en el despliegue
  estándar.
- **RF-3.6:** La configuración de Docker debe asignar valores internos
  apropiados para `SQLITE_DB_PATH` y `VIDEO_UPLOAD_TMP_DIR`, sin exigir que
  el operador los configure para el caso estándar.

### RF-4 — Modelo YOLO y dependencias de build

- **RF-4.1:** La imagen de despliegue debe contener el archivo de pesos
  `yolov8s-security.pt` en la ruta esperada por la aplicación.
- **RF-4.2:** El archivo de pesos debe proporcionarse como entrada del build
  desde una fuente autorizada. No debe incorporarse al repositorio Git ni
  descargarse automáticamente durante el build. La documentación debe
  explicar cómo prepararlo y advertir que se debe verificar su licencia y
  autorización de redistribución.
- **RF-4.3:** El build debe instalar todas las dependencias necesarias para
  Flask, OpenCV, Ultralytics/PyTorch y Vue, sin instalaciones manuales
  posteriores dentro del contenedor.

### RF-5 — Persistencia y ciclo de vida

- **RF-5.1:** SQLite debe residir en un volumen Docker persistente, independiente
  del ciclo de vida de la imagen y del contenedor. Recrear o actualizar el
  contenedor no debe borrar reportes ni conversaciones.
- **RF-5.2:** Los archivos temporales de video deben guardarse en una ruta
  temporal del contenedor, no en el volumen persistente, y conservar la
  limpieza definida en la spec 002.
- **RF-5.3:** La documentación debe explicar cómo detener, iniciar, actualizar
  y respaldar el volumen de datos, y advertir que eliminar el volumen elimina
  permanentemente la base SQLite.
- **RF-5.4:** La inicialización de la base de datos debe ocurrir al iniciar la
  aplicación y ser segura al repetirse con un volumen ya existente.

### RF-6 — Plataformas y fuentes de video

- **RF-6.1:** La imagen inicial debe ser `linux/amd64` y el despliegue debe
  documentar Docker Desktop en Windows x86-64 y macOS Intel como entornos de
  CPU objetivo. Si se requiere cámara USB, Docker Engine sobre Linux x86-64
  es el entorno aceptado. ARM64 no forma parte de esta versión.
- **RF-6.2:** En Docker Desktop, la aceptación de fuentes cubre MP4 y RTSP
  accesible desde el contenedor. La cámara USB local no es un criterio de
  aceptación por las limitaciones de passthrough de dispositivos del host.
- **RF-6.3:** La cámara USB debe documentarse como disponible únicamente
  cuando el host/runtime permita exponer el dispositivo al contenedor; la
  aceptación de esta fuente se realiza en Linux con el dispositivo
  correctamente asignado.
- **RF-6.4:** El contenedor debe poder establecer conexiones salientes HTTPS
  hacia OpenAI y conexiones de red hacia las cámaras RTSP configuradas por
  el usuario.

### RF-7 — Seguridad y exposición

- **RF-7.1:** La documentación debe indicar que la aplicación se expone
  únicamente a una red de confianza en su configuración básica. El acceso
  desde redes no confiables requiere HTTPS y terminación TLS mediante una
  infraestructura externa al contenedor.
- **RF-7.2:** Cuando se use HTTPS, debe poder activarse `SESSION_COOKIE_SECURE`.
- **RF-7.3:** El despliegue no debe añadir servicios externos obligatorios
  aparte de OpenAI, ya requerido por el producto. Docker, Compose y el
  servidor WSGI se consideran herramientas de ejecución.

## Variables de entorno

| Variable | Requerida en Docker | Valor por defecto / descripción |
|---|---:|---|
| `OPENAI_API_KEY` | Sí | Clave de OpenAI; sin ella no funciona el análisis ni el chat. |
| `APP_SECRET_KEY` | Sí | Secreto único y no predecible para sesiones Flask. |
| `APP_USERNAME` | Sí | Usuario de acceso; se sincroniza al iniciar. |
| `APP_PASSWORD` | Sí | Contraseña de acceso; se sincroniza al iniciar. |
| `APP_PORT` | No | `5000`; puerto publicado en el host. |
| `OPENAI_CHAT_MODEL` | No | `gpt-6-luna`. |
| `OPENAI_IMAGE_MODEL` | No | `gpt-6-luna`. |
| `OPENAI_TIMEOUT_SECONDS` | No | `30`. |
| `DETECTION_FPS` | No | `8`. |
| `PREVIEW_FPS` | No | `15`. |
| `SESSION_COOKIE_SECURE` | No | `false` por defecto; activar al usar HTTPS. |
| `YOLO_MODEL_PATH` | No | Ruta interna fijada por la imagen; solo para configuración avanzada. |
| `SQLITE_DB_PATH` | No | Ruta en el volumen de datos definida por Compose. |
| `VIDEO_UPLOAD_TMP_DIR` | No | Directorio temporal interno definido por Compose. |

Las variables `SQLITE_DB_PATH`, `VIDEO_UPLOAD_TMP_DIR` y `YOLO_MODEL_PATH`
se muestran para explicar la configuración interna/avanzada; no deben ser
necesarias para levantar el despliegue estándar. El archivo YOLO sí es una
entrada necesaria al construir la imagen, pero no una variable de entorno ni
un archivo que el operador tenga que montar al arrancar el contenedor.

## Casos límite

- Falta una variable obligatoria o contiene solo espacios → error de
  configuración claro y el contenedor no queda saludable.
- El modelo no está disponible en el build o no puede abrirse en el arranque
  → build/arranque falla con un mensaje identificable, sin aparentar que la
  detección funciona.
- La clave OpenAI existe pero es inválida o no tiene acceso al modelo → la
  aplicación puede iniciar; las operaciones OpenAI muestran los errores
  definidos en las specs correspondientes.
- El volumen de SQLite no tiene permisos de escritura → el arranque falla con
  un mensaje de permisos claro, sin cambiar a una base efímera.

## Fuera de alcance

- Workflows de CI/CD y publicación de imágenes en registros externos.
- Proveedor de nube, orquestador de contenedores, alta disponibilidad,
  escalado horizontal o múltiples réplicas.
- Imágenes nativas `linux/arm64` y soporte de Docker Desktop en hosts ARM64.
- Terminación TLS, proxy inverso, DNS, certificados y firewall; se documenta
  su necesidad para acceso fuera de redes de confianza, pero no se despliegan
  aquí.
- Gestión centralizada de secretos, rotación automática de claves y respaldo
  automático externo.
- Modificar las reglas de fuentes, muestreo, detección, análisis o persistencia
  ya definidas en las specs 002 y 003.

## Criterios de finalización

1. La documentación permite preparar el entorno local y ejecutar backend y
   frontend siguiendo solo los prerrequisitos y comandos descritos.
2. Con el artefacto YOLO autorizado disponible en el build context y las
   cuatro variables obligatorias configuradas, Docker Compose construye y
   arranca un único contenedor sin instalar dependencias en el host.
3. La interfaz Vue y la API Flask funcionan desde el mismo origen y puerto;
   el usuario puede iniciar sesión, consultar reportes/chat y seleccionar
   MP4 o RTSP dentro de los límites de las specs 002–005.
4. Con una base vacía, la cuenta se crea con las variables configuradas.
   Tras cambiar `APP_USERNAME` o `APP_PASSWORD` y reiniciar con el mismo
   volumen, las credenciales anteriores dejan de funcionar, las nuevas
   permiten iniciar sesión, la contraseña se conserva como hash y los
   reportes y conversaciones siguen disponibles.
5. El contenedor no usa Flask debug/reloader, corre sin root ni `privileged`,
   no expone secretos, ejecuta una sola instancia del pipeline y solo queda
   saludable cuando la aplicación responde.
6. El modo Docker Desktop permite verificar MP4 y RTSP accesible; la
   verificación USB se realiza en Linux con passthrough disponible.
7. La base SQLite persiste tras recrear el contenedor; la documentación
   explica cómo respaldarla y advierte que eliminar el volumen borra sus
   datos.
8. Se verifica manualmente el flujo en un entorno limpio de Docker Desktop,
   con variables de entorno de prueba, sin datos sensibles reales.

## Medición de referencia

En la aceptación local con Docker Desktop 4.97.0 sobre Windows x86-64,
Docker Engine 29.9.2 y Compose 5.6.1, la imagen `linux/amd64` ocupó 2,10 GB.
El contenedor consumió 256,7 MiB en reposo tras el arranque inicial y 546,4 MiB
después de procesar una carga MP4 sintética. Son observaciones de una máquina,
no requisitos mínimos ni memoria máxima bajo carga.

## Dudas abiertas

- Medir memoria máxima durante análisis sostenido y espacio requerido para
  los datos persistentes en el hardware destino antes de publicar requisitos
  mínimos de operación.