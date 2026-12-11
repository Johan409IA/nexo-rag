"""Utilidades de presentación segura de errores para las interfaces."""


def detalle_seguro(error: Exception) -> str:
    """Identifica el fallo sin exponer la conexión ni las credenciales.

    Recoge el código HTTP de los errores de Gemini y el ``sqlstate`` de
    PostgreSQL, con el mensaje del servidor cuando exista. Nunca incluye
    ``str(error)``, que puede contener la URL de la base de datos.
    """
    partes: list[str] = []

    codigo_http = getattr(error, "code", None)
    if isinstance(codigo_http, int):
        partes.append(f"HTTP {codigo_http}")

    sqlstate = getattr(error, "sqlstate", None)
    if isinstance(sqlstate, str) and sqlstate:
        partes.append(f"sqlstate {sqlstate}")

    mensaje_servidor = getattr(getattr(error, "diag", None), "message_primary", None)
    if mensaje_servidor:
        partes.append(str(mensaje_servidor))

    return f" ({'; '.join(partes)})" if partes else ""
