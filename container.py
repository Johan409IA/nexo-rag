import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

from adapters.ai.gemini_embedder import GeminiEmbedder
from adapters.ai.gemini_llm import GeminiLLM
from adapters.chunking.page_chunker import PageChunker
from adapters.database.pgvector_store import PgVectorStore
from adapters.pdf.pymupdf_loader import PyMuPDFLoader
from core.ports.chunker import Chunker
from core.ports.document_loader import DocumentLoader
from core.ports.embedder import Embedder
from core.ports.llm import LLM
from core.ports.vector_store import VectorStore
from core.use_cases.buscar_fragmentos import BuscarFragmentos
from core.use_cases.ingestar_documento import IngestarDocumento
from core.use_cases.preguntar import Preguntar

GEMINI_LLM_MODEL_POR_DEFECTO = "gemini-3.5-flash-lite"


@dataclass(frozen=True, slots=True)
class Configuracion:
    """Configuración de integración del backend y el CLI.

    Los valores de integración son opcionales en la Fase 0 y solo se validan al
    construir los adaptadores reales. Los campos secretos no aparecen en
    ``repr``.
    """

    gemini_llm_model: str | None = GEMINI_LLM_MODEL_POR_DEFECTO
    database_url: str | None = field(default=None, repr=False)
    gemini_api_key: str | None = field(default=None, repr=False)


def ruta_env_usuario() -> Path:
    """Ruta del ``.env`` personal: ``%APPDATA%\\nexo\\.env`` en Windows."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        if base:
            return Path(base) / "nexo" / ".env"
        return Path.home() / "AppData" / "Roaming" / "nexo" / ".env"
    return Path.home() / ".config" / "nexo" / ".env"


def _cargar_env_usuario() -> None:
    """Carga el ``.env`` personal sin sobrescribir el entorno del proceso.

    Ignora líneas vacías y comentarios ``#``, recorta comillas simples o dobles
    del valor y aplica cada clave con ``os.environ.setdefault``: lo ya definido
    en el entorno manda siempre. Un archivo ausente o ilegible no es un error.
    """
    try:
        contenido = ruta_env_usuario().read_text(encoding="utf-8")
    except OSError:
        return
    for linea in contenido.splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        clave = clave.strip()
        if not clave:
            continue
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        os.environ.setdefault(clave, valor)


def cargar_configuracion() -> Configuracion:
    """Lee las variables de entorno tras cargar el ``.env`` personal.

    El archivo de usuario (``ruta_env_usuario()``) solo rellena variables que el
    entorno no haya definido ya. No inicia integraciones: solo se ejecuta al
    invocarla.
    """
    _cargar_env_usuario()
    return Configuracion(
        database_url=os.environ.get("DATABASE_URL") or None,
        gemini_api_key=os.environ.get("GEMINI_API_KEY") or None,
        gemini_llm_model=os.environ.get("GEMINI_LLM_MODEL") or GEMINI_LLM_MODEL_POR_DEFECTO,
    )


def _mensaje_faltantes(faltantes: list[str]) -> str:
    return (
        f"Faltan variables de entorno: {', '.join(faltantes)}. "
        f"Defínelas en el entorno o en {ruta_env_usuario()}."
    )


def _exigir_configuracion(configuracion: Configuracion) -> tuple[str, str]:
    """Devuelve ``(database_url, gemini_api_key)`` o lanza ``ValueError``.

    El error nombra las variables faltantes y la ruta del ``.env`` personal,
    pero nunca incluye sus valores.
    """
    faltantes = [
        nombre
        for nombre, valor in (
            ("DATABASE_URL", configuracion.database_url),
            ("GEMINI_API_KEY", configuracion.gemini_api_key),
        )
        if not valor
    ]
    if faltantes:
        raise ValueError(_mensaje_faltantes(faltantes))
    return str(configuracion.database_url), str(configuracion.gemini_api_key)


def construir_buscar_fragmentos(embedder: Embedder, store: VectorStore) -> BuscarFragmentos:
    """Construye ``BuscarFragmentos`` a partir de puertos ya instanciados."""
    return BuscarFragmentos(embedder=embedder, store=store)


def construir_preguntar(buscar: BuscarFragmentos, llm: LLM) -> Preguntar:
    """Construye ``Preguntar`` a partir de su caso de búsqueda y un puerto ``LLM``."""
    return Preguntar(buscar=buscar, llm=llm)


def construir_ingestar(
    loader: DocumentLoader,
    chunker: Chunker,
    embedder: Embedder,
    store: VectorStore,
) -> IngestarDocumento:
    """Construye ``IngestarDocumento`` a partir de puertos ya instanciados."""
    return IngestarDocumento(loader=loader, chunker=chunker, embedder=embedder, store=store)


def construir_loader_pdf() -> PyMuPDFLoader:
    """Construye el ``DocumentLoader`` de PDF (PyMuPDF)."""
    return PyMuPDFLoader()


def construir_chunker() -> PageChunker:
    """Construye el ``Chunker`` por página del MVP."""
    return PageChunker()


def construir_embedder_gemini(gemini_api_key: str) -> GeminiEmbedder:
    """Construye el ``Embedder`` de Gemini con la clave indicada."""
    return GeminiEmbedder(api_key=gemini_api_key)


def construir_llm_gemini(gemini_api_key: str, modelo: str | None = None) -> GeminiLLM:
    """Construye el ``LLM`` de Gemini con la clave indicada.

    ``modelo`` acepta ``Configuracion.gemini_llm_model``; si es ``None`` se usa
    ``GEMINI_LLM_MODEL_POR_DEFECTO``.
    """
    return GeminiLLM(api_key=gemini_api_key, modelo=modelo or GEMINI_LLM_MODEL_POR_DEFECTO)


def construir_vector_store(database_url: str) -> PgVectorStore:
    """Construye el ``VectorStore`` de pgvector sobre la base indicada."""
    return PgVectorStore(database_url)


def construir_vector_store_desde_configuracion() -> PgVectorStore:
    """Construye el ``VectorStore`` con la ``DATABASE_URL`` configurada.

    Solo exige ``DATABASE_URL``: listar cursos no necesita Gemini.
    """
    database_url = cargar_configuracion().database_url
    if not database_url:
        raise ValueError(_mensaje_faltantes(["DATABASE_URL"]))
    return construir_vector_store(database_url)


def construir_ingestar_desde_configuracion() -> IngestarDocumento:
    """Construye ``IngestarDocumento`` con los adaptadores reales del entorno."""
    configuracion = cargar_configuracion()
    database_url, gemini_api_key = _exigir_configuracion(configuracion)
    return construir_ingestar(
        loader=construir_loader_pdf(),
        chunker=construir_chunker(),
        embedder=construir_embedder_gemini(gemini_api_key),
        store=construir_vector_store(database_url),
    )


def construir_preguntar_desde_configuracion() -> Preguntar:
    """Construye ``Preguntar`` con los adaptadores reales del entorno."""
    configuracion = cargar_configuracion()
    database_url, gemini_api_key = _exigir_configuracion(configuracion)
    buscar = construir_buscar_fragmentos(
        embedder=construir_embedder_gemini(gemini_api_key),
        store=construir_vector_store(database_url),
    )
    return construir_preguntar(
        buscar=buscar,
        llm=construir_llm_gemini(gemini_api_key, modelo=configuracion.gemini_llm_model),
    )


def construir_buscar_fragmentos_desde_configuracion() -> BuscarFragmentos:
    """Construye ``BuscarFragmentos`` con los adaptadores reales del entorno.

    No construye el ``LLM``: el MCP devuelve retrieval puro.
    """
    configuracion = cargar_configuracion()
    database_url, gemini_api_key = _exigir_configuracion(configuracion)
    return construir_buscar_fragmentos(
        embedder=construir_embedder_gemini(gemini_api_key),
        store=construir_vector_store(database_url),
    )
