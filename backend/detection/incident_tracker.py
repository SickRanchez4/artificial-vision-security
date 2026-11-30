"""Confirmación de detecciones consecutivas dentro de una ventana temporal."""

import math
import time
from dataclasses import dataclass


@dataclass
class ConfirmedIncident:
    frame: object
    detection: dict


class IncidentConfirmationTracker:
    def __init__(
        self, confirmation_frames: int, window_seconds: float, cooldown_seconds: float
    ):
        self.confirmation_frames = confirmation_frames
        self.window_seconds = window_seconds
        self.cooldown_seconds = cooldown_seconds
        self._first_seen: float | None = None
        self._count = 0
        self._verifying = False
        self._cooldown_until = 0.0

    def observe(
        self, frame, detections: list[dict], timestamp: float
    ) -> ConfirmedIncident | None:
        if self._verifying or time.monotonic() < self._cooldown_until:
            return None
        weapons = [d for d in detections if d.get("weapon_class") == "weapon"]
        if not weapons:
            self.reset()
            return None
        if (
            self._first_seen is None
            or timestamp < self._first_seen
            or timestamp
            > math.nextafter(self._first_seen + self.window_seconds, math.inf)
        ):
            self._first_seen = timestamp
            self._count = 0
        self._count += 1
        if self._count < self.confirmation_frames:
            return None
        detection = max(weapons, key=lambda item: item["confidence"])
        self.reset()
        self._verifying = True
        return ConfirmedIncident(frame=frame, detection=detection)

    def finish_verification(self) -> None:
        self._verifying = False
        self._cooldown_until = time.monotonic() + self.cooldown_seconds

    def reset(self) -> None:
        self._first_seen = None
        self._count = 0
