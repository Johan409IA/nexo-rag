"""Interfaz de línea de comandos de Nexo.

Uso:
    nexo ingest <ruta.pdf> --curso "Nombre del curso"
    nexo ask "pregunta" [--curso "Nombre del curso"]

Códigos de salida: 0 correcto, 1 documento duplicado, 2 configuración o uso.
"""

import typer

from container import (
    construir_ingestar_desde_configuracion,
    construir_preguntar_desde_configuracion,
)
from core.models import RespuestaRAG
from core.use_cases.ingestar_documento import DocumentoDuplicadoError, IngestarDocumento
from core.use_cases.preguntar import Preguntar

app = typer.Typer(help="Asistente de estudio sobre PDFs de clase.")


def _crear_ingestar() -> IngestarDocumento:
    return construir_ingestar_desde_configuracion()


def _crear_preguntar() -> Preguntar:
    return construir_preguntar_desde_configuracion()


def _detalle_seguro(error: Exception) -> str:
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


def _salida_de_error(error: Exception) -> typer.Exit:
    """Convierte una excepción en un error de CLI sin exponer credenciales."""
    if isinstance(error, DocumentoDuplicadoError):
        typer.echo("El documento ya existe en la base de conocimiento.", err=True)
        return typer.Exit(code=1)
    if isinstance(error, ValueError | FileNotFoundError | OSError):
        typer.echo(f"Error: {error}", err=True)
        return typer.Exit(code=2)
    typer.echo(
        f"Error inesperado ({type(error).__name__}){_detalle_seguro(error)}. "
        "Se omiten los datos de conexión; revisa la configuración y la conectividad "
        "de Supabase y Gemini.",
        err=True,
    )
    return typer.Exit(code=2)


def _mostrar_respuesta(resultado: RespuestaRAG) -> None:
    typer.echo(resultado.respuesta)
    if not resultado.fuentes:
        return
    typer.echo("")
    typer.echo("Fuentes:")
    for fuente in resultado.fuentes:
        typer.echo(f"- {fuente.curso} · {fuente.documento} · página {fuente.pagina}")


@app.command()
def ingest(
    ruta: str,
    curso: str = typer.Option(..., "--curso", help="Curso al que pertenece el PDF."),
) -> None:
    """Ingesta un PDF en la base de conocimiento."""
    try:
        resultado = _crear_ingestar().ejecutar(ruta, curso)
    except Exception as error:
        raise _salida_de_error(error) from error

    typer.echo(f"Documento ingestado: {resultado.documento.nombre}")
    if resultado.paginas_omitidas:
        paginas = ", ".join(str(pagina) for pagina in resultado.paginas_omitidas)
        typer.echo(
            f"Advertencia: {len(resultado.paginas_omitidas)} páginas fueron omitidas "
            f"porque contenían muy poco texto (páginas: {paginas})."
        )


@app.command()
def ask(
    pregunta: str,
    curso: str | None = typer.Option(None, "--curso", help="Filtra la búsqueda por curso."),
) -> None:
    """Consulta el RAG y muestra la respuesta con sus fuentes."""
    try:
        resultado = _crear_preguntar().ejecutar(pregunta, curso=curso)
    except Exception as error:
        raise _salida_de_error(error) from error

    _mostrar_respuesta(resultado)


if __name__ == "__main__":
    app()
