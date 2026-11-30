"""Captura, vista previa e inferencia de la fuente de video activa."""

import logging
import threading
import time
from datetime import datetime, timezone
from uuid import uuid4

import cv2

from backend.detection.detector import WeaponDetector
from backend.detection.incident_tracker import IncidentConfirmationTracker
from backend.detection.overlay import create_idle_frame, draw_detections
from backend.events.repository import create_event
from backend.integrations.openai_client import verify_incident
from backend.streaming.video_source import VideoSourcePort

logger = logging.getLogger(__name__)


class DetectionPipeline:
    def __init__(self, app):
        self.app = app
        self.detector = None
        self.latest_frame = self._encode(create_idle_frame())
        self.source_online = False
        self._condition = threading.Condition()
        self._work = threading.Condition()
        self._active_source: VideoSourcePort | None = None
        self._generation = 0
        self._pending = None
        self._busy = False
        self._next_file_sample = 0.0
        self._last_preview = 0.0
        self._last_published_timestamp = None
        self._last_inference = 0.0
        self._inference_error = None
        self._incident_error = None
        self._inference_count = 0
        self._capture_count = 0
        self._preview_count = 0
        self._inference_started = time.monotonic()
        self._frame_delay = None
        self._video_position = None
        self._incident_tracker = IncidentConfirmationTracker(
            app.config["CONFIRMATION_FRAMES"],
            app.config["CONFIRMATION_WINDOW_SECONDS"],
            app.config["INCIDENT_COOLDOWN_SECONDS"],
        )
        if app.config["DETECTION_FPS"] <= 0 or app.config["PREVIEW_FPS"] <= 0:
            raise ValueError("Las tasas de video deben ser mayores que cero.")

    def start(self) -> None:
        with self.app.app_context():
            try:
                self.detector = WeaponDetector(
                    self.app.config["YOLO_MODEL_PATH"],
                    self.app.config["DETECTION_CONFIDENCE_WEAPON"],
                    self.app.config["DETECTION_CONFIDENCE_PERSON"],
                    self.app.config["DETECTION_IMAGE_SIZES"],
                )
            except Exception:
                self._inference_error = "No se pudo cargar el modelo de detección."
                logger.exception("No se pudo precargar el modelo de detección.")
                if self.app.config["STRICT_MODEL_STARTUP"]:
                    raise
        threading.Thread(target=self._run, daemon=True, name="detection-worker").start()

    def wait_for_frame(self, timeout: float = 2.0) -> tuple[bytes, bool]:
        with self._condition:
            self._condition.wait(timeout=timeout)
            return self.latest_frame, self.source_online

    def status(self) -> dict:
        with self._work:
            elapsed = time.monotonic() - self._inference_started
            return {
                "inference_error": self._inference_error,
                "incident_error": self._incident_error,
                "inference_ready": self._inference_count > 0,
                "capture_fps": round(self._capture_count / elapsed, 2)
                if elapsed
                else 0,
                "preview_fps": round(self._preview_count / elapsed, 2)
                if elapsed
                else 0,
                "inference_fps": round(self._inference_count / elapsed, 2)
                if elapsed
                else 0,
                "frame_delay_seconds": self._frame_delay,
                "video_position_seconds": self._video_position,
            }

    def set_active_source(self, source: VideoSourcePort, is_live: bool) -> None:
        with self._work:
            self._generation += 1
            generation = self._generation
            self._active_source = source
            self._next_file_sample = 0.0
            self._last_inference = 0.0
            self._last_published_timestamp = None
            self._inference_count = 0
            self._capture_count = 0
            self._preview_count = 0
            self._inference_started = time.monotonic()
            self._frame_delay = None
            self._video_position = None
            self._work.notify_all()
        source.on_frame(
            lambda frame, timestamp: self._handle_frame(
                frame, timestamp, generation, is_live
            )
        )
        try:
            source.start()
        except Exception:
            with self._work:
                self._active_source = None
                self._generation += 1
                self._work.notify_all()
            raise

    def stop_active_source(self) -> None:
        with self._work:
            active = self._active_source
            self._generation += 1
            self._pending = None
            self._incident_tracker.reset()
            self._work.notify_all()
        if active is not None:
            active.stop()
        with self._work:
            if self._active_source is active:
                self._active_source = None
            self._work.notify_all()
        self._publish(create_idle_frame(), False)

    def wait_for_pending(self, source: VideoSourcePort) -> None:
        with self._work:
            while self._active_source is source and (
                self._pending is not None or self._busy
            ):
                self._work.wait()

    def _handle_frame(
        self, frame, timestamp: float, generation: int, is_live: bool
    ) -> None:
        now = time.monotonic()
        with self._work:
            if generation != self._generation:
                return
            self._capture_count += 1
            if now - self._last_preview >= 1 / self.app.config["PREVIEW_FPS"]:
                self._last_preview = now
                self._publish(frame, True)
                self._preview_count += 1
                self._last_published_timestamp = timestamp
            if not is_live:
                self._video_position = round(timestamp, 3)
                if timestamp + 1e-6 < self._next_file_sample:
                    return
                while self._pending is not None or self._busy:
                    self._work.wait()
                    if generation != self._generation:
                        return
                interval = 1 / self.app.config["DETECTION_FPS"]
                while self._next_file_sample <= timestamp + 1e-6:
                    self._next_file_sample += interval
            self._pending = (frame, timestamp, generation, is_live)
            self._work.notify_all()

    def _run(self) -> None:
        while True:
            with self._work:
                while self._pending is None:
                    self._work.wait()
                if self._pending[3]:
                    delay = 1 / self.app.config["DETECTION_FPS"] - (
                        time.monotonic() - self._last_inference
                    )
                    if delay > 0:
                        self._work.wait(timeout=delay)
                        continue
                frame, timestamp, generation, is_live = self._pending
                self._pending = None
                self._busy = True
                self._last_inference = time.monotonic()
                if is_live:
                    self._frame_delay = round(self._last_inference - timestamp, 3)
            try:
                with self.app.app_context():
                    if self.detector is None:
                        self.detector = WeaponDetector(
                            self.app.config["YOLO_MODEL_PATH"],
                            self.app.config["DETECTION_CONFIDENCE_WEAPON"],
                            self.app.config["DETECTION_CONFIDENCE_PERSON"],
                            self.app.config["DETECTION_IMAGE_SIZES"],
                        )
                    detections = self.detector.detect(frame)
                    with self._work:
                        if generation != self._generation:
                            continue
                        self._inference_error = None
                        self._inference_count += 1
                        confirmed = None
                        if not self.app.config.get("DEBUG_DISABLE_EVENTS"):
                            confirmed = self._incident_tracker.observe(
                                frame, detections, timestamp
                            )
                        if confirmed is not None:
                            self._start_verification(confirmed)
                        now = time.monotonic()
                        if (
                            self._last_published_timestamp is None
                            or timestamp >= self._last_published_timestamp
                        ) and now - self._last_preview >= 1 / self.app.config[
                            "PREVIEW_FPS"
                        ]:
                            self._publish(draw_detections(frame, detections), True)
                            self._preview_count += 1
                            self._last_preview = now
                            self._last_published_timestamp = timestamp
            except Exception:
                logger.exception("No se pudo ejecutar la detección.")
                with self._work:
                    if generation == self._generation:
                        self._inference_error = "No se pudo ejecutar la detección."
                        self._incident_tracker.reset()
            finally:
                with self._work:
                    self._busy = False
                    self._work.notify_all()

    def _start_verification(self, confirmed) -> None:
        try:
            success, encoded = cv2.imencode(".jpg", confirmed.frame)
            if not success:
                raise RuntimeError(
                    "No se pudo codificar el frame confirmado como JPEG."
                )
            threading.Thread(
                target=self._verify_and_register_incident,
                args=(
                    uuid4(),
                    datetime.now(timezone.utc),
                    confirmed.detection,
                    encoded.tobytes(),
                ),
                daemon=True,
            ).start()
        except Exception:
            logger.exception("No se pudo iniciar la verificación de la incidencia.")
            with self._work:
                self._incident_error = (
                    "No se pudo iniciar la verificación de la incidencia."
                )
                self._incident_tracker.finish_verification()

    def _verify_and_register_incident(
        self, event_id, detected_at: datetime, detection: dict, image: bytes
    ) -> None:
        try:
            with self.app.app_context():
                try:
                    result = verify_incident(detected_at, detection, image)
                except Exception:
                    logger.exception("Falló la verificación de la incidencia.")
                    result = None
                if result is None:
                    create_event(
                        event_id,
                        detected_at,
                        detection["weapon_class"],
                        detection["confidence"],
                        image,
                        analysis_status="failed",
                    )
                elif result["is_real_incident"]:
                    create_event(
                        event_id,
                        detected_at,
                        detection["weapon_class"],
                        detection["confidence"],
                        image,
                        analysis_status="done",
                        report_text=result.get("report_text"),
                        suspects_number=result.get("suspects_number"),
                        suspects_description=result.get("suspects_description"),
                    )
        except Exception:
            logger.exception("No se pudo registrar la incidencia.")
            with self._work:
                self._incident_error = "No se pudo registrar la incidencia."
        finally:
            with self._work:
                self._incident_tracker.finish_verification()

    def _publish(self, frame, source_online: bool) -> None:
        encoded = self._encode(frame)
        with self._condition:
            self.latest_frame = encoded
            self.source_online = source_online
            self._condition.notify_all()

    @staticmethod
    def _encode(frame) -> bytes:
        success, encoded = cv2.imencode(".jpg", frame)
        return encoded.tobytes() if success else b""
