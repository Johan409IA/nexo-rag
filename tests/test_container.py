import importlib

import pytest

import container
from container import (
    cargar_configuracion,
    construir_buscar_fragmentos,
    construir_buscar_fragmentos_desde_configuracion,
    construir_chunker,
    construir_embedder_gemini,
    construir_ingestar,
    construir_ingestar_desde_configuracion,
    construir_llm_gemini,
    construir_loader_pdf,
    construir_preguntar,
    construir_preguntar_desde_configuracion,
    construir_vector_store,
)
from core.use_cases.buscar_fragmentos import BuscarFragmentos
from core.use_cases.ingestar_documento import IngestarDocumento
from core.use_cases.preguntar import Preguntar
from tests.fakes import FakeChunker, FakeDocumentLoader, FakeEmbedder, FakeLLM, InMemoryVectorStore


@pytest.fixture(autouse=True)
def entorno_limpio(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_LLM_MODEL", raising=False)


def test_configuracion_sin_variables_de_integracion() -> None:
    configuracion = cargar_configuracion()

    assert configuracion.database_url is None
    assert configuracion.gemini_api_key is None
    assert configuracion.gemini_llm_model == "gemini-3.5-flash-lite"


def test_parsea_variables_de_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://ejemplo")
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-ejemplo")
    monkeypatch.setenv("GEMINI_LLM_MODEL", "gemini-3.5-flash-lite")

    configuracion = cargar_configuracion()

    assert configuracion.database_url == "postgresql://ejemplo"
    assert configuracion.gemini_api_key == "clave-de-ejemplo"
    assert configuracion.gemini_llm_model == "gemini-3.5-flash-lite"


def test_repr_no_muestra_secretos(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://secreto-db")
    monkeypatch.setenv("GEMINI_API_KEY", "secreto-clave")

    texto = repr(cargar_configuracion())

    assert "secreto-db" not in texto
    assert "secreto-clave" not in texto
    assert "gemini-3.5-flash-lite" in texto


def test_fabricas_conectan_puertos_fakes_a_casos_de_uso() -> None:
    embedder = FakeEmbedder()
    store = InMemoryVectorStore()
    buscar = construir_buscar_fragmentos(embedder=embedder, store=store)
    preguntar = construir_preguntar(buscar=buscar, llm=FakeLLM())
    ingestar = construir_ingestar(
        loader=FakeDocumentLoader(), chunker=FakeChunker(), embedder=embedder, store=store
    )

    assert isinstance(buscar, BuscarFragmentos)
    assert isinstance(preguntar, Preguntar)
    assert isinstance(ingestar, IngestarDocumento)
    assert buscar.ejecutar("cohesión") == []


def test_importar_container_no_produce_efectos() -> None:
    importlib.reload(container)

    assert callable(container.cargar_configuracion)
    assert container.Configuracion().gemini_llm_model == "gemini-3.5-flash-lite"


def test_fabricas_de_adaptadores_construyen_los_adaptadores_reales() -> None:
    from adapters.ai.gemini_embedder import GeminiEmbedder
    from adapters.ai.gemini_llm import GeminiLLM
    from adapters.chunking.page_chunker import PageChunker
    from adapters.database.pgvector_store import PgVectorStore
    from adapters.pdf.pymupdf_loader import PyMuPDFLoader

    loader = construir_loader_pdf()
    chunker = construir_chunker()
    embedder = construir_embedder_gemini("clave-de-ejemplo")
    llm = construir_llm_gemini("clave-de-ejemplo")
    store = construir_vector_store("postgresql://ejemplo")

    assert isinstance(loader, PyMuPDFLoader)
    assert isinstance(chunker, PageChunker)
    assert isinstance(embedder, GeminiEmbedder)
    assert isinstance(llm, GeminiLLM)
    assert llm.modelo == container.GEMINI_LLM_MODEL_POR_DEFECTO
    assert isinstance(store, PgVectorStore)


def test_fabrica_llm_acepta_modelo_configurado() -> None:
    llm = construir_llm_gemini("clave-de-ejemplo", modelo="gemini-otro")

    assert llm.modelo == "gemini-otro"


def test_fabricas_desde_configuracion_rechazan_sin_variables_de_integracion() -> None:
    with pytest.raises(ValueError) as error_ingesta:
        construir_ingestar_desde_configuracion()

    with pytest.raises(ValueError) as error_preguntar:
        construir_preguntar_desde_configuracion()

    assert "DATABASE_URL" in str(error_ingesta.value)
    assert "GEMINI_API_KEY" in str(error_ingesta.value)
    assert "DATABASE_URL" in str(error_preguntar.value)
    assert "GEMINI_API_KEY" in str(error_preguntar.value)


def test_fabricas_desde_configuracion_construyen_con_adaptadores_reales(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://ejemplo")
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-ejemplo")

    ingestar = construir_ingestar_desde_configuracion()
    preguntar = construir_preguntar_desde_configuracion()

    assert isinstance(ingestar, IngestarDocumento)
    assert isinstance(preguntar, Preguntar)


def test_fabrica_buscar_fragmentos_rechaza_sin_variables_de_integracion() -> None:
    with pytest.raises(ValueError) as error:
        construir_buscar_fragmentos_desde_configuracion()

    assert "DATABASE_URL" in str(error.value)
    assert "GEMINI_API_KEY" in str(error.value)


def test_fabrica_buscar_fragmentos_construye_sin_llm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://ejemplo")
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-ejemplo")

    def _fallar(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("el MCP no debe construir el LLM")

    monkeypatch.setattr(container, "construir_llm_gemini", _fallar)

    buscar = construir_buscar_fragmentos_desde_configuracion()

    assert isinstance(buscar, BuscarFragmentos)
