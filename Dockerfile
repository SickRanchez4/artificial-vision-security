FROM node:20.19-bookworm-slim AS frontend-build

WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STRICT_MODEL_STARTUP=true \
    YOLO_MODEL_PATH=/app/backend/yolov8s-security.pt \
    YOLO_CONFIG_DIR=/tmp

RUN apt-get update \
    && apt-get install -y --no-install-recommends git libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt \
    && apt-get purge -y --auto-remove git \
    && rm -rf /var/lib/apt/lists/*

COPY backend/ ./backend/
COPY --from=frontend-build /build/frontend/dist ./frontend/dist
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

RUN test -s /app/backend/yolov8s-security.pt \
    || (printf 'Error: falta el modelo backend/yolov8s-security.pt en el contexto de build.\n' >&2; exit 1)

RUN groupadd --system app \
    && useradd --system --gid app --home-dir /home/app --create-home app \
    && mkdir -p /data /tmp/avs-uploads \
    && chown app:app /data /tmp/avs-uploads \
    && chmod 755 /usr/local/bin/docker-entrypoint.sh

USER app:app
EXPOSE 5000
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
