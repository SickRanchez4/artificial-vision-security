# Tareas — Spec 000: runtime y despliegue con Docker

Las tareas representan entregables revisables, no pasos de edición individuales.
La implementación Docker comienza después de aprobar `spec.md` y `plan.md`.
La aceptación final es manual según la constitución; no se añade una suite de
tests automatizados. La secuencia de entrega es backend, imagen/Compose,
documentación y aceptación; la aceptación depende de los tres entregables
anteriores.

## Entregables de implementación

- [x] **Preparar el runtime Flask y la persistencia de credenciales**
  (RF-2.2, RF-2.4–2.6, RF-3.1–3.2, RF-5.4)
  - Servir la aplicación Vue compilada y las rutas `/api/` desde el mismo
    origen; añadir `GET /healthz` sin autenticación ni llamadas a OpenAI.
  - Validar las variables obligatorias y fallar claramente si no se puede
    cargar el modelo YOLO.
  - Sincronizar la cuenta configurada en SQLite como hash, preservando
    reportes, conversaciones y sesiones; fallar sin borrar datos si el estado
    de usuarios es ambiguo.
  - **Entregable revisable:** backend desplegable con rutas, arranque y
    persistencia acordes a la spec.

- [x] **Construir la imagen Docker y el servicio Compose**
  (RF-1.3–1.5, RF-2.1, RF-2.3–2.4, RF-3.3–3.6, RF-4, RF-5.1–5.2, RF-6)
  - Crear un Dockerfile multi-stage para Node.js 20.19+ y Python 3.12,
    dirigido a `linux/amd64` y CPU; incluir Vue compilado, Flask y el modelo
    autorizado que se proporciona en `backend/yolov8s-security.pt`.
  - Crear un único servicio `app` en `compose.yaml`, con puerto configurable,
    variables obligatorias, volumen SQLite persistente y temporales fuera del
    volumen.
  - Añadir `.dockerignore` para excluir secretos, bases locales, entornos
    virtuales, cachés y `node_modules`, sin excluir el modelo requerido por el
    build.
  - Configurar Gunicorn con un worker, cuatro threads y sin `--preload`,
    debug ni reloader.
  - Ejecutar como usuario no root, sin `privileged`, con permisos de escritura
    limitados y health check en `/healthz`.
  - Fijar Gunicorn y las imágenes base. Revisar la dependencia CLIP: quitarla
    solo si se confirma que no es necesaria; si se conserva, fijarla a un
    commit inmutable.
  - **Entregable revisable:** una imagen construible y un Compose de un solo
    contenedor, sin secretos ni datos locales dentro de la imagen.

- [x] **Documentar configuración y operación del despliegue**
  (RF-1.1–1.2, RF-3, RF-4.2, RF-5.3, RF-6–7)
  - Añadir `.env.example` con placeholders y documentar las cuatro variables
    obligatorias y las opciones con sus valores por defecto.
  - Actualizar `README.md` con prerrequisitos y comandos para desarrollo local
    y Docker, preparación autorizada del modelo, inicio, logs, parada,
    actualización, respaldo y restauración.
  - Explicar persistencia del volumen, el efecto destructivo de `down -v`,
    límites de USB en Docker Desktop, requisitos de MP4/RTSP y la necesidad
    de HTTPS fuera de una red de confianza.
  - **Entregable revisable:** guía que permita desplegar sin instalar Python
    ni Node.js en el host y sin configuración adicional de rutas internas.

## Aceptación manual

- [ ] **Verificar despliegue y registrar resultados**
  (criterios de finalización 1–8)
  - Construir desde un entorno limpio con el modelo autorizado y comprobar que
    la falta del modelo o de variables obligatorias produce un error claro.
  - Comprobar `/healthz`, login, Vue y API en el mismo origen; verificar que
    no hay debug, secretos expuestos, usuario root ni workers duplicados.
  - En una base nueva y una existente, cambiar `APP_USERNAME`/`APP_PASSWORD`,
    reiniciar con el mismo volumen y comprobar el login, hash y conservación
    de los datos.
  - Probar persistencia después de recrear el contenedor y ejecutar el
    procedimiento documentado de respaldo/restauración.
  - Probar MP4 y RTSP en Docker Desktop Windows x86-64 y macOS Intel; probar
    además USB en Linux x86-64 con el dispositivo expuesto. Verificar también
    el flujo local documentado.
  - Desde `backend/`, ejecutar `ruff check .` y `ruff format .`; desde
    `frontend/`, ejecutar `npm run build` y comprobar que
    `rg -ni 'openai|yolo' frontend/` no encuentra coincidencias. Registrar
    host, arquitectura, tamaño de imagen y memoria observada.
  - **Entregable revisable:** resultados manuales contra los criterios de la
    spec, sin usar imágenes sensibles reales ni afirmar precisión del modelo.
  - **Verificado en este entorno:** Docker Desktop 4.97.0 en Windows x86-64,
    Engine 29.9.2, Compose 5.6.1; imagen `linux/amd64` construida y saludable.
    Se verificaron frontend, assets, rutas API, login, rotación de usuario y
    contraseña, hash en SQLite, conservación de reporte/chat/sesión, backup y
    restore, fallos por configuración/modelo, proceso no root y filesystem de
    solo lectura. Una carga MP4 sintética terminó correctamente sin usar
    OpenAI. Imagen: 2,10 GB; memoria observada en reposo tras cargar YOLO:
    256,7 MiB al inicio y 546,4 MiB después de procesar el MP4 sintético.
  - **Pendiente:** RTSP requiere una fuente accesible; USB requiere Linux con
    passthrough. No se dispone de esas fuentes ni de macOS Intel en este
    entorno. No se probó OpenAI con una clave real. La aceptación completa
    permanece abierta.
  - `ruff check .` encontró ocho diagnósticos ya presentes en el baseline
    (UP017, I001, SIM117 y BLE001 en otros módulos y una línea existente de
    `detection/pipeline.py`); no se modificaron esos problemas ajenos. Los
    archivos Python modificados se formatearon y se verificaron de forma
    dirigida; `npm run build`, `compileall` y el grep de `frontend/` pasaron.