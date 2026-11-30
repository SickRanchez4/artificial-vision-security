#!/bin/sh
set -eu

for name in OPENAI_API_KEY APP_SECRET_KEY APP_USERNAME APP_PASSWORD; do
    value=$(printenv "$name" || true)
    if [ -z "$(printf '%s' "$value" | tr -d '[:space:]')" ]; then
        printf 'Error: falta configurar la variable obligatoria %s.\n' "$name" >&2
        exit 1
    fi
done

if [ ! -r "$YOLO_MODEL_PATH" ]; then
    printf 'Error: no se puede leer el modelo YOLO en %s.\n' "$YOLO_MODEL_PATH" >&2
    exit 1
fi

exec gunicorn --bind 0.0.0.0:5000 --workers 1 --threads 4 backend.app:app
