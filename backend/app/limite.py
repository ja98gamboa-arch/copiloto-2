import threading
import time


class LimiteIntentos:
    """Cuenta los fallos de inicio de sesión dentro de una ventana de tiempo.

    Vive en memoria: al reiniciar el backend, los contadores se reinician.
    """

    def __init__(self) -> None:
        self._fallos: dict[str, list[float]] = {}
        self._candado = threading.Lock()

    def _recientes(self, clave: str, ventana_s: float) -> list[float]:
        limite = time.monotonic() - ventana_s
        recientes = [t for t in self._fallos.get(clave, []) if t > limite]
        if recientes:
            self._fallos[clave] = recientes
        else:
            self._fallos.pop(clave, None)
        return recientes

    def bloqueado(self, clave: str, maximo: int, ventana_s: float) -> bool:
        with self._candado:
            return len(self._recientes(clave, ventana_s)) >= maximo

    def registrar_fallo(self, clave: str, ventana_s: float) -> None:
        with self._candado:
            recientes = self._recientes(clave, ventana_s)
            recientes.append(time.monotonic())
            self._fallos[clave] = recientes

    def limpiar(self, clave: str) -> None:
        with self._candado:
            self._fallos.pop(clave, None)

    def limpiar_todo(self) -> None:
        with self._candado:
            self._fallos.clear()


intentos_login = LimiteIntentos()
intentos_registro = LimiteIntentos()
intentos_recuperacion = LimiteIntentos()
intentos_invitacion = LimiteIntentos()
