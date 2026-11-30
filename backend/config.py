"""Configuración del backend obtenida desde variables de entorno."""

import os
from pathlib import Path


def _get_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).lower() in {"1", "true", "yes"}


_BACKEND_DIR = Path(__file__).resolve().parent


class Config:
    SECRET_KEY = os.getenv("APP_SECRET_KEY", "clave-solo-para-demo-local")
    SQLITE_DB_PATH = os.getenv("SQLITE_DB_PATH", str(_BACKEND_DIR / "avs.db"))
    APP_USERNAME = os.getenv("APP_USERNAME", "user@demo.com")
    APP_PASSWORD = os.getenv("APP_PASSWORD", "password")
    VIDEO_UPLOAD_TMP_DIR = os.getenv(
        "VIDEO_UPLOAD_TMP_DIR", str(_BACKEND_DIR / "_uploads")
    )
    # Margen para el multipart; el archivo se valida por separado a 256 MB.
    MAX_CONTENT_LENGTH = 257 * 1024 * 1024
    YOLO_MODEL_PATH = os.getenv("YOLO_MODEL_PATH", "yolov8s-security.pt")
    # Umbral de confianza por clase:
    DETECTION_CONFIDENCE_WEAPON = 0.30
    DETECTION_CONFIDENCE_PERSON = 0.50
    DETECTION_IMAGE_SIZES = (640, 960)

    DETECTION_FPS = float(os.getenv("DETECTION_FPS", "8"))
    PREVIEW_FPS = float(os.getenv("PREVIEW_FPS", "15"))
    CONFIRMATION_FRAMES = 5
    CONFIRMATION_WINDOW_SECONDS = 0.8
    INCIDENT_COOLDOWN_SECONDS = 2.0
    EVENT_RETENTION_DAYS = 30
    EVENT_RETENTION_CHECK_INTERVAL_SECONDS = 60
    # Las llamadas al análisis de capturas y al chat usan la misma clave.
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-6-luna")
    OPENAI_IMAGE_MODEL = os.getenv("OPENAI_IMAGE_MODEL", "gpt-6-luna")
    OPENAI_TIMEOUT_SECONDS = int(os.getenv("OPENAI_TIMEOUT_SECONDS", "30"))
    STRICT_MODEL_STARTUP = _get_bool("STRICT_MODEL_STARTUP", False)

    # Modo debug: corta el registro de eventos para poder ajustar
    # la visualización de los recuadros sin generar datos. No borra nada
    # existente; solo evita nuevas inserciones mientras esté en True.
    DEBUG_DISABLE_EVENTS = _get_bool("DEBUG_DISABLE_EVENTS", False)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _get_bool("SESSION_COOKIE_SECURE")
