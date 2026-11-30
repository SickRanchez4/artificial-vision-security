"""Crea el adaptador de video correspondiente al tipo de fuente solicitado."""

from backend.streaming.sources.camera_source import CameraVideoSource
from backend.streaming.sources.file_source import FileVideoSource
from backend.streaming.video_source import VideoSourcePort


def create_video_source(source_type: str, **params) -> VideoSourcePort:
    if source_type == "upload":
        return FileVideoSource(params["file_path"])
    if source_type == "usb":
        return CameraVideoSource(params["device_index"])
    if source_type == "rtsp":
        return CameraVideoSource(params["url"])
    raise ValueError(f"Tipo de fuente de video no soportado: {source_type!r}")
