"""Puerto común de las fuentes de video (RF-4)."""

from abc import ABC, abstractmethod
from collections.abc import Callable

import numpy as np


class VideoSourcePort(ABC):
    """Puerto común que deben implementar los adaptadores de fuente de video.

    El timestamp corresponde al tiempo de video o al reloj monotónico.
    """

    @abstractmethod
    def start(self) -> None:
        """Abre el recurso de la fuente (archivo, buffer de cámara, etc.)."""

    @abstractmethod
    def stop(self) -> None:
        """Libera el recurso de la fuente. Debe poder llamarse más de una vez."""

    @abstractmethod
    def on_frame(self, callback: Callable[[np.ndarray, float], None]) -> None:
        """Registra el callback que recibirá cada frame entregado por la fuente."""

    @abstractmethod
    def on_end(self, callback: Callable[[], None]) -> None:
        """Registra el callback de finalización natural."""

    @abstractmethod
    def on_error(self, callback: Callable[[str], None]) -> None:
        """Registra el callback de fallo."""

