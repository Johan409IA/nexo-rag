import os
from dataclasses import dataclass, field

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


def cargar_configuracion() -> Configuracion:
    """Lee las variables de entorno del proceso con biblioteca estándar.

    No busca `.env` ni inicia integraciones: solo se ejecuta al invocarla.
    """
    return Configuracion(
        database_url=os.environ.get("DATABASE_URL") or None,
        gemini_api_key=os.environ.get("GEMINI_API_KEY") or None,
        gemini_llm_model=os.environ.get("GEMINI_LLM_MODEL") or GEMINI_LLM_MODEL_POR_DEFECTO,
    )


def _exigir_configuracion(configuracion: Configuracion) -> tuple[str, str]:
    """Devuelve ``(database_url, gemini_api_key)`` o lanza ``ValueError``.

    El error nombra las variables faltantes, pero nunca incluye sus valores.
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
        raise ValueError(
            f"Faltan variables de entorno: {', '.join(faltantes)}. "
            "Configúralas en el entorno o usa `uv run --env-file .env nexo ...`."
        )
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
    """Construye el ``VectorStore`` con la ``DATABASE_URL`` del entorno.

    Solo exige ``DATABASE_URL``: listar cursos no necesita Gemini.
    """
    database_url = os.environ.get("DATABASE_URL") or None
    if not database_url:
        raise ValueError(
            "Faltan variables de entorno: DATABASE_URL. "
            "Configúrala en el entorno o usa `uv run --env-file .env nexo-api`."
        )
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
