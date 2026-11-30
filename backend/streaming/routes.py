"""Selección y estado de las fuentes de video."""

import logging
import threading
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from flask import Blueprint, Response, current_app, jsonify, request

from backend.streaming.session_repository import (
    close_session,
    create_session,
    mark_session_error,
)
from backend.streaming.sources.factory import create_video_source

logger = logging.getLogger(__name__)
streaming_bp = Blueprint("streaming", __name__)
MAX_UPLOAD_SIZE_BYTES = 256 * 1024 * 1024
INVALID_FILE_ERROR = "Archivo no válido o mayor a 256 MB."


@streaming_bp.get("/api/stream")
def stream():
    pipeline = current_app.extensions["detection_pipeline"]

    def generate_frames():
        while True:
            frame, _ = pipeline.wait_for_frame()
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"

    return Response(
        generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store"},
    )


@streaming_bp.get("/api/streaming/source/status")
def source_status():
    status = current_app.extensions["video_source_status"].copy()
    status.update(current_app.extensions["detection_pipeline"].status())
    return jsonify(**status)


@streaming_bp.post("/api/streaming/source")
def create_source():
    uploaded = request.files.get("file")
    if uploaded is not None:
        return _create_file_source(uploaded)

    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify(error="Datos de la fuente no válidos."), 400
    source_type = payload.get("type")
    if source_type == "usb":
        device_index = payload.get("device_index")
        if type(device_index) is not int or device_index < 0:
            return jsonify(error="Indica un índice de cámara válido."), 400
        source = create_video_source("usb", device_index=device_index)
    elif source_type == "rtsp":
        url = payload.get("url")
        if not isinstance(url, str):
            return jsonify(error="Indica una dirección RTSP válida."), 400
        try:
            parsed = urlsplit(url.strip())
            valid = (
                parsed.scheme.lower() == "rtsp"
                and parsed.hostname
                and not parsed.username
                and not parsed.password
            )
        except ValueError:
            valid = False
        if not valid:
            return jsonify(
                error="Indica una dirección RTSP válida sin credenciales."
            ), 400
        source = create_video_source("rtsp", url=url.strip())
    else:
        return jsonify(error="Tipo de fuente no soportado."), 400
    return _start_source(source, "live")


@streaming_bp.delete("/api/streaming/source")
def delete_source():
    try:
        with current_app.extensions["video_source_lock"]:
            _stop_active_video(status="finished")
    except RuntimeError:
        logger.exception("No se pudo detener la fuente de video.")
        return jsonify(error="No se pudo detener la fuente de video."), 503
    return jsonify(ok=True)


def _create_file_source(uploaded):
    if not uploaded.filename or not uploaded.filename.lower().endswith(".mp4"):
        return jsonify(error=INVALID_FILE_ERROR), 400
    tmp_dir = Path(current_app.config["VIDEO_UPLOAD_TMP_DIR"])
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = tmp_dir / f"{uuid4()}.mp4"
    try:
        saved = _save_upload_within_limit(uploaded, tmp_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    if not saved:
        tmp_path.unlink(missing_ok=True)
        return jsonify(error=INVALID_FILE_ERROR), 400
    try:
        source = create_video_source("upload", file_path=str(tmp_path))
        return _start_source(source, "upload", uploaded.filename, tmp_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _start_source(
    source,
    source_type: str,
    source_ref: str | None = None,
    tmp_path: Path | None = None,
):
    with current_app.extensions["video_source_lock"]:
        return _start_source_locked(source, source_type, source_ref, tmp_path)


def _start_source_locked(
    source, source_type: str, source_ref: str | None, tmp_path: Path | None
):
    try:
        _stop_active_video(status="finished")
    except RuntimeError:
        if tmp_path:
            tmp_path.unlink(missing_ok=True)
        logger.exception("No se pudo detener la fuente anterior.")
        return jsonify(error="No se pudo detener la fuente de video anterior."), 503

    pipeline = current_app.extensions["detection_pipeline"]
    app = current_app._get_current_object()  # pyright: ignore[reportAttributeAccessIssue]
    session_id = uuid4()
    try:
        create_session(session_id, source_type, source_ref)
    except Exception:
        if tmp_path:
            tmp_path.unlink(missing_ok=True)
        raise
    app.extensions["active_video_session_id"] = str(session_id)
    app.extensions["upload_cleanup"] = (
        (lambda: tmp_path.unlink(missing_ok=True)) if tmp_path else None
    )
    app.extensions["video_source_status"] = {
        "status": "connected",
        "error_message": None,
    }

    def on_end():
        def finish():
            with app.app_context():
                pipeline.wait_for_pending(source)
                with app.extensions["video_source_lock"]:
                    _stop_active_video(
                        status="finished", expected_session_id=str(session_id)
                    )

        threading.Thread(target=finish, daemon=True, name="video-session-end").start()

    def on_error(message: str):
        def finish():
            with app.app_context(), app.extensions["video_source_lock"]:
                _stop_active_video(
                    status="error",
                    error_message=message,
                    expected_session_id=str(session_id),
                )

        threading.Thread(target=finish, daemon=True, name="video-session-error").start()

    source.on_end(on_end)
    source.on_error(on_error)
    try:
        pipeline.set_active_source(source, is_live=source_type == "live")
    except RuntimeError:
        logger.exception("No se pudo iniciar la fuente de video.")
        _stop_active_video(
            status="error", error_message="No se pudo iniciar la fuente de video."
        )
        return jsonify(error="No se pudo iniciar la fuente de video."), 400
    logger.info("Sesión de video %s (%s) iniciada.", session_id, source_type)
    return jsonify(session_id=str(session_id), status="connected"), 202


def _stop_active_video(
    status: str,
    error_message: str | None = None,
    expected_session_id: str | None = None,
):
    session_id = current_app.extensions.get("active_video_session_id")
    if expected_session_id is not None and session_id != expected_session_id:
        return
    try:
        current_app.extensions["detection_pipeline"].stop_active_source()
    except RuntimeError:
        current_app.extensions["video_source_status"] = {
            "status": "error",
            "error_message": "No se pudo detener la fuente de video.",
        }
        raise
    cleanup = current_app.extensions.pop("upload_cleanup", None)
    if cleanup:
        cleanup()
    current_app.extensions["active_video_session_id"] = None
    if session_id:
        if status == "error":
            mark_session_error(session_id, error_message or "Error desconocido.")
        else:
            close_session(session_id)
        logger.info("Sesión de video %s finalizada (%s).", session_id, status)
    current_app.extensions["video_source_status"] = {
        "status": "error" if status == "error" else "idle",
        "error_message": error_message,
    }


def _save_upload_within_limit(uploaded, destination: Path) -> bool:
    size = 0
    with destination.open("wb") as handle:
        while True:
            chunk = uploaded.stream.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_UPLOAD_SIZE_BYTES:
                return False
            handle.write(chunk)
    return True
