"""Punto de entrada de la aplicación Flask."""

import logging
import sqlite3
import sys
import threading
from pathlib import Path

# Al ejecutar `python app.py`, Python no agrega la raíz del proyecto al path.
if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from flask import Flask, abort, jsonify, request, send_from_directory, session

from backend.auth.routes import auth_bp
from backend.chat.routes import chat_bp
from backend.config import Config
from backend.db import get_connection, init_database
from backend.detection.pipeline import DetectionPipeline
from backend.events.retention import start_retention_worker
from backend.events.routes import events_bp
from backend.streaming.routes import streaming_bp

logger = logging.getLogger(__name__)
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


def create_app() -> Flask:
    app = Flask(
        __name__,
        static_folder=str(FRONTEND_DIST / "assets"),
        static_url_path="/assets",
    )
    app.config.from_object(Config)

    app.register_blueprint(auth_bp)
    app.register_blueprint(streaming_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(chat_bp)

    @app.errorhandler(413)
    def request_too_large(_error):
        return jsonify(error="Archivo no válido o mayor a 256 MB."), 413

    @app.get("/healthz")
    def healthcheck():
        try:
            with get_connection() as connection:
                connection.execute("SELECT 1")
        except sqlite3.Error:
            logger.exception("La comprobación de salud no pudo consultar SQLite.")
            return jsonify(status="unhealthy"), 503
        return jsonify(status="healthy"), 200

    if FRONTEND_DIST.is_dir():

        @app.get("/")
        def frontend_index():
            return send_from_directory(FRONTEND_DIST, "index.html")

        @app.get("/<path:frontend_path>")
        def frontend_fallback(frontend_path):
            if frontend_path == "api" or frontend_path.startswith("api/"):
                abort(404)
            requested_file = FRONTEND_DIST / frontend_path
            if requested_file.is_file():
                return send_from_directory(FRONTEND_DIST, frontend_path)
            return send_from_directory(FRONTEND_DIST, "index.html")

    @app.before_request
    def require_api_session():
        if (
            request.path.startswith("/api/")
            and request.path != "/api/login"
            and "user_id" not in session
        ):
            return jsonify(error="Debes iniciar sesión."), 401

    with app.app_context():
        init_database()

    start_retention_worker(app)

    pipeline = DetectionPipeline(app)
    app.extensions["detection_pipeline"] = pipeline
    app.extensions["video_source_lock"] = threading.RLock()
    app.extensions["active_video_session_id"] = None
    app.extensions["upload_cleanup"] = None
    app.extensions["video_source_status"] = {"status": "idle", "error_message": None}
    pipeline.start()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False, threaded=True)
