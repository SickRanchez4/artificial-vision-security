"""Fuentes de cámara USB y RTSP abiertas en el backend."""

import logging
import threading
import time
from collections.abc import Callable

import cv2
import numpy as np

from backend.streaming.video_source import VideoSourcePort

logger = logging.getLogger(__name__)


class CameraVideoSource(VideoSourcePort):
    def __init__(self, source: int | str):
        self._source = source
        self._capture = None
        self._thread: threading.Thread | None = None
        self._stopped = threading.Event()
        self._frame_callback: Callable[[np.ndarray, float], None] | None = None
        self._error_callback: Callable[[str], None] | None = None

    def on_frame(self, callback: Callable[[np.ndarray, float], None]) -> None:
        self._frame_callback = callback

    def on_end(self, callback: Callable[[], None]) -> None:
        pass

    def on_error(self, callback: Callable[[str], None]) -> None:
        self._error_callback = callback

    def start(self) -> None:
        self._stopped.clear()
        try:
            if isinstance(self._source, str):
                self._capture = cv2.VideoCapture(
                    self._source,
                    cv2.CAP_FFMPEG,
                    [
                        cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,
                        5000,
                        cv2.CAP_PROP_READ_TIMEOUT_MSEC,
                        3000,
                    ],
                )
            else:
                self._capture = cv2.VideoCapture(self._source)
        except cv2.error as error:
            raise RuntimeError("No se pudo abrir la fuente de video.") from error
        if not self._capture.isOpened():
            self._capture.release()
            self._capture = None
            raise RuntimeError("No se pudo abrir la fuente de video.")
        self._thread = threading.Thread(
            target=self._run, daemon=True, name="live-video-source"
        )
        self._thread.start()

    def stop(self) -> None:
        self._stopped.set()
        thread = self._thread
        if (
            thread is not None
            and thread.is_alive()
            and thread is not threading.current_thread()
        ):
            thread.join(timeout=5)
            if thread.is_alive():
                raise RuntimeError("La fuente de video no se detuvo a tiempo.")
        if self._capture is not None:
            self._capture.release()
            self._capture = None

    def _run(self) -> None:
        error = None
        try:
            capture = self._capture
            if capture is None:
                raise RuntimeError("La fuente de video no está abierta.")
            while not self._stopped.is_set():
                success, frame = capture.read()
                if not success:
                    if not self._stopped.is_set():
                        error = "Se perdió la conexión con la fuente de video."
                    break
                if self._frame_callback is not None:
                    self._frame_callback(frame, time.monotonic())
        except Exception:
            logger.exception("Error procesando la fuente de video en vivo.")
            error = "No se pudo procesar la fuente de video."
        finally:
            if error and self._error_callback:
                self._error_callback(error)
