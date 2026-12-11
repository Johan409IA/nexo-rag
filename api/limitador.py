"""Límite de tasa simple en memoria para la API del MVP.

Ventana fija por clave (la IP del cliente). El contador vive en el proceso: se
pierde al reiniciar y no se comparte entre réplicas; es suficiente para una
sola instancia del MVP.
"""

import time
from collections.abc import Callable

VENTANA_SEGUNDOS = 60
MAXIMO_PETICIONES = 10


class LimitadorVentanaFija:
    """Cuenta peticiones por clave dentro de ventanas fijas de ``ventana`` segundos."""

    def __init__(
        self,
        maximo: int = MAXIMO_PETICIONES,
        ventana: int = VENTANA_SEGUNDOS,
        reloj: Callable[[], float] = time.monotonic,
    ) -> None:
        self._maximo = maximo
        self._ventana = ventana
        self._reloj = reloj
        self._inicio_ventana: dict[str, float] = {}
        self._cuenta: dict[str, int] = {}

    def permitir(self, clave: str) -> tuple[bool, int]:
        """Registra una petición de ``clave``.

        Devuelve ``(permitida, segundos_para_reintentar)``; el segundo valor es
        ``0`` cuando la petición se permite.
        """
        ahora = self._reloj()
        inicio = self._inicio_ventana.get(clave)

        if inicio is None or ahora - inicio >= self._ventana:
            self._inicio_ventana[clave] = ahora
            self._cuenta[clave] = 0
            inicio = ahora

        self._cuenta[clave] += 1
        if self._cuenta[clave] > self._maximo:
            restante = max(1, int(self._ventana - (ahora - inicio)) + 1)
            return False, restante

        return True, 0
