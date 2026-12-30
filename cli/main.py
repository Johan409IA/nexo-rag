"""Interfaz de línea de comandos de Nexo.

Uso:
    nexo ingest <ruta.pdf> --curso "Nombre del curso"
    nexo ask "pregunta" [--curso "Nombre del curso"]

Códigos de salida: 0 correcto, 1 documento duplicado, 2 configuración o uso.
"""

from pathlib import Path

import typer

from container import (
    cargar_configuracion,
    construir_ingestar_desde_configuracion,
    construir_preguntar_desde_configuracion,
    construir_vector_store_desde_configuracion,
)
from core.models import RespuestaRAG
from core.use_cases.ingestar_documento import DocumentoDuplicadoError, IngestarDocumento
from core.use_cases.preguntar import Preguntar
from errores import detalle_seguro

app = typer.Typer(
    help="Asistente de estudio sobre PDFs de clase.",
    context_settings={"help_option_names": ["-h", "--help"]},
)


def _crear_ingestar() -> IngestarDocumento:
    return construir_ingestar_desde_configuracion()


def _crear_preguntar() -> Preguntar:
    return construir_preguntar_desde_configuracion()


def _salida_de_error(error: Exception) -> typer.Exit:
    """Convierte una excepción en un error de CLI sin exponer credenciales."""
    if isinstance(error, DocumentoDuplicadoError):
        typer.echo("El documento ya existe en la base de conocimiento.", err=True)
        return typer.Exit(code=1)
    if isinstance(error, ValueError | FileNotFoundError | OSError):
        typer.echo(f"Error: {error}", err=True)
        return typer.Exit(code=2)
    typer.echo(
        f"Error inesperado ({type(error).__name__}){detalle_seguro(error)}. "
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
def courses() -> None:
    """Lista los cursos que tienen apuntes recuperables."""
    try:
        cursos = construir_vector_store_desde_configuracion().listar_cursos()
    except Exception as error:
        raise _salida_de_error(error) from error

    if not cursos:
        typer.echo("No hay cursos con apuntes recuperables.")
        return
    for curso in cursos:
        typer.echo(curso)


@app.command()
def documents(
    curso: str | None = typer.Option(None, "--curso", help="Filtra por nombre exacto de curso."),
) -> None:
    """Lista documentos y su cantidad de fragmentos."""
    try:
        documentos = construir_vector_store_desde_configuracion().listar_documentos(curso)
    except Exception as error:
        raise _salida_de_error(error) from error
    if not documentos:
        typer.echo("No se encontraron documentos.")
        return
    for documento in documentos:
        typer.echo(
            f"{documento.id} | {documento.nombre} | {documento.curso} | "
            f"{documento.fragmentos} fragmentos"
        )


@app.command()
def inspect(documento_id: int = typer.Argument(..., min=1)) -> None:
    """Muestra metadatos y páginas recuperables de un documento."""
    try:
        documento = construir_vector_store_desde_configuracion().obtener_documento(documento_id)
    except Exception as error:
        raise _salida_de_error(error) from error
    if documento is None:
        typer.echo("Documento no encontrado.", err=True)
        raise typer.Exit(code=1)
    paginas = ", ".join(map(str, documento.paginas)) or "ninguna"
    typer.echo(f"ID: {documento.id}\nDocumento: {documento.nombre}\nCurso: {documento.curso}")
    typer.echo(f"Fragmentos: {documento.fragmentos}\nPáginas recuperables: {paginas}")
    typer.echo("Las páginas omitidas durante la ingesta no se registran.")


@app.command()
def delete(documento_id: int = typer.Argument(..., min=1)) -> None:
    """Elimina un documento y sus fragmentos después de confirmar."""
    try:
        store = construir_vector_store_desde_configuracion()
        documento = store.obtener_documento(documento_id)
        if documento is None:
            typer.echo("Documento no encontrado.", err=True)
            raise typer.Exit(code=1)
        typer.echo(f"Documento: {documento.nombre} | {documento.curso} | ID {documento.id}")
        if not typer.confirm("¿Eliminar este documento y todos sus fragmentos?", default=False):
            typer.echo("Operación cancelada.")
            return
        eliminado = store.eliminar_documento(documento_id)
    except typer.Exit:
        raise
    except Exception as error:
        raise _salida_de_error(error) from error
    if not eliminado:
        typer.echo("El documento ya no existe.", err=True)
        raise typer.Exit(code=1)
    typer.echo("Documento eliminado.")


@app.command("ingest-dir")
def ingest_dir(
    carpeta: Path,
    curso: str = typer.Option(..., "--curso", help="Curso para todos los PDF."),
) -> None:
    """Ingesta los PDF de una carpeta, sin recorrer subcarpetas."""
    if not carpeta.is_dir():
        typer.echo("La ruta no es una carpeta accesible.", err=True)
        raise typer.Exit(code=2)
    archivos = sorted(
        (p for p in carpeta.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"),
        key=lambda p: p.name.casefold(),
    )
    if not archivos:
        typer.echo("La carpeta no contiene archivos PDF.")
        return
    try:
        ingestar = _crear_ingestar()
    except Exception as error:
        raise _salida_de_error(error) from error
    exitos = duplicados = fallos = 0
    for archivo in archivos:
        try:
            resultado = ingestar.ejecutar(str(archivo), curso)
            exitos += 1
            typer.echo(f"Ingestado: {archivo.name}")
            if resultado.paginas_omitidas:
                typer.echo("  Páginas omitidas: " + ", ".join(map(str, resultado.paginas_omitidas)))
        except DocumentoDuplicadoError:
            duplicados += 1
            typer.echo(f"Duplicado: {archivo.name}")
        except Exception as error:
            fallos += 1
            typer.echo(f"No se pudo ingestar: {archivo.name}", err=True)
            _salida_de_error(error)
    typer.echo(f"Resumen: {exitos} ingestados, {duplicados} duplicados, {fallos} errores.")
    if fallos:
        raise typer.Exit(code=2)
    if duplicados:
        raise typer.Exit(code=1)


@app.command()
def doctor() -> None:
    """Comprueba configuración y conexión a Supabase sin consumir cuota de Gemini."""
    configuracion = cargar_configuracion()
    typer.echo(f"DATABASE_URL: {'configurada' if configuracion.database_url else 'ausente'}")
    typer.echo(f"GEMINI_API_KEY: {'configurada' if configuracion.gemini_api_key else 'ausente'}")
    typer.echo("Gemini: conectividad y validez de la clave no comprobadas (sin consumo de cuota).")
    if not configuracion.database_url:
        raise typer.Exit(code=2)
    try:
        construir_vector_store_desde_configuracion().listar_cursos()
    except Exception as error:
        raise _salida_de_error(error) from error
    typer.echo("Supabase: conexión y consulta correctas.")
    if not configuracion.gemini_api_key:
        raise typer.Exit(code=2)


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
