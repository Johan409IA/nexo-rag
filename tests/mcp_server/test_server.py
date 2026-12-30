"""Tests del servidor MCP de Nexo."""

from collections.abc import AsyncIterator

import pytest
from mcp import Client

from core.models import Documento, Fragmento, ResultadoBusqueda
from core.use_cases.buscar_fragmentos import BuscarFragmentos
from mcp_server.server import mcp
from tests.fakes import FakeEmbedder, InMemoryVectorStore


class DobleBuscar:
    """``BuscarFragmentos`` con resultados fijos o error programado."""

    def __init__(
        self,
        resultados: list[ResultadoBusqueda] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.resultados = resultados or []
        self.error = error
        self.llamadas: list[tuple[str, int, str | None]] = []

    def ejecutar(
        self, consulta: str, k: int = 4, curso: str | None = None
    ) -> list[ResultadoBusqueda]:
        self.llamadas.append((consulta, k, curso))
        if self.error is not None:
            raise self.error
        return self.resultados


class ErrorPostgres(Exception):
    """Fallo de PostgreSQL con ``sqlstate`` y mensaje del servidor."""

    sqlstate = "08006"

    class diag:  # noqa: N801 - imita ``psycopg.Error.diag``
        message_primary = "connection to server was lost"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def cliente() -> AsyncIterator[Client]:
    async with Client(mcp, raise_exceptions=True) as cliente:
        yield cliente


def _buscar_real() -> BuscarFragmentos:
    return BuscarFragmentos(embedder=FakeEmbedder(), store=InMemoryVectorStore())


def _busqueda(documento: str, pagina: int) -> ResultadoBusqueda:
    return ResultadoBusqueda(
        texto="texto", documento=documento, curso="Curso A", pagina=pagina, score=0.9
    )


@pytest.mark.anyio
async def test_expone_una_herramienta_con_limites_de_k(cliente: Client) -> None:
    resultado = await cliente.list_tools()

    assert {herramienta.name for herramienta in resultado.tools} == {
        "buscar_conocimiento",
        "listar_cursos",
        "listar_documentos",
        "obtener_cobertura_documento",
        "obtener_fragmentos_documento",
    }
    herramienta = next(h for h in resultado.tools if h.name == "buscar_conocimiento")
    esquema = herramienta.input_schema
    propiedades = esquema["properties"]
    assert esquema["required"] == ["consulta"]
    assert propiedades["consulta"]["minLength"] == 1
    assert propiedades["k"]["minimum"] == 1
    assert propiedades["k"]["maximum"] == 10
    assert propiedades["k"]["default"] == 4
    assert "curso" in propiedades
    assert herramienta.output_schema is not None
    assert set(herramienta.output_schema["properties"]) == {
        "consulta",
        "curso",
        "documento_id",
        "total",
        "fragmentos",
    }


@pytest.mark.anyio
async def test_devuelve_fragmentos_con_su_procedencia(
    cliente: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    doble = DobleBuscar([_busqueda("doc1.pdf", 2), _busqueda("doc2.pdf", 5)])
    monkeypatch.setattr("mcp_server.server._crear_buscar", lambda: doble)

    resultado = await cliente.call_tool(
        "buscar_conocimiento", {"consulta": "cohesión", "curso": "Curso A"}
    )

    assert resultado.is_error is False
    assert resultado.structured_content == {
        "consulta": "cohesión",
        "curso": "Curso A",
        "documento_id": None,
        "total": 2,
        "fragmentos": [
            {
                "texto": "texto",
                "documento": "doc1.pdf",
                "curso": "Curso A",
                "pagina": 2,
                "score": 0.9,
            },
            {
                "texto": "texto",
                "documento": "doc2.pdf",
                "curso": "Curso A",
                "pagina": 5,
                "score": 0.9,
            },
        ],
    }
    assert doble.llamadas == [("cohesión", 4, "Curso A")]


@pytest.mark.anyio
async def test_pasa_k_explicito_al_caso_de_uso(
    cliente: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    doble = DobleBuscar([])
    monkeypatch.setattr("mcp_server.server._crear_buscar", lambda: doble)

    resultado = await cliente.call_tool("buscar_conocimiento", {"consulta": "x", "k": 7})

    assert resultado.is_error is False
    assert doble.llamadas == [("x", 7, None)]


@pytest.mark.anyio
@pytest.mark.parametrize("k", [0, 11])
async def test_rechaza_k_fuera_de_rango_sin_ejecutar(
    cliente: Client, monkeypatch: pytest.MonkeyPatch, k: int
) -> None:
    doble = DobleBuscar([])
    monkeypatch.setattr("mcp_server.server._crear_buscar", lambda: doble)

    resultado = await cliente.call_tool("buscar_conocimiento", {"consulta": "x", "k": k})

    assert resultado.is_error is True
    assert doble.llamadas == []


@pytest.mark.anyio
async def test_rechaza_consulta_vacia_sin_ejecutar(
    cliente: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    doble = DobleBuscar([])
    monkeypatch.setattr("mcp_server.server._crear_buscar", lambda: doble)

    resultado = await cliente.call_tool("buscar_conocimiento", {"consulta": ""})

    assert resultado.is_error is True
    assert doble.llamadas == []


@pytest.mark.anyio
async def test_consulta_en_blanco_devuelve_error_legible(
    cliente: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("mcp_server.server._crear_buscar", _buscar_real)

    resultado = await cliente.call_tool("buscar_conocimiento", {"consulta": "   "})

    assert resultado.is_error is True
    assert "consulta no puede estar vacía" in _texto(resultado)


@pytest.mark.anyio
async def test_retrieval_vacio_devuelve_total_cero(
    cliente: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("mcp_server.server._crear_buscar", _buscar_real)

    resultado = await cliente.call_tool("buscar_conocimiento", {"consulta": "sin evidencia"})

    assert resultado.is_error is False
    assert resultado.structured_content == {
        "consulta": "sin evidencia",
        "curso": None,
        "documento_id": None,
        "total": 0,
        "fragmentos": [],
    }


@pytest.mark.anyio
async def test_configuracion_faltante_nombra_las_variables(
    cliente: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    doble = DobleBuscar(
        error=ValueError("Faltan variables de entorno: DATABASE_URL, GEMINI_API_KEY.")
    )
    monkeypatch.setattr("mcp_server.server._crear_buscar", lambda: doble)

    resultado = await cliente.call_tool("buscar_conocimiento", {"consulta": "x"})

    assert resultado.is_error is True
    texto = _texto(resultado)
    assert "DATABASE_URL" in texto
    assert "GEMINI_API_KEY" in texto


@pytest.mark.anyio
async def test_error_inesperado_no_expone_el_mensaje(
    cliente: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    doble = DobleBuscar(error=RuntimeError("postgresql://secreto:clave@host/db"))
    monkeypatch.setattr("mcp_server.server._crear_buscar", lambda: doble)

    resultado = await cliente.call_tool("buscar_conocimiento", {"consulta": "x"})

    assert resultado.is_error is True
    texto = _texto(resultado)
    assert "RuntimeError" in texto
    assert "secreto" not in texto


@pytest.mark.anyio
async def test_error_de_postgres_muestra_sqlstate_sin_conexion(
    cliente: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    doble = DobleBuscar(
        error=ErrorPostgres("connection failed: postgresql://secreto:clave@host/db")
    )
    monkeypatch.setattr("mcp_server.server._crear_buscar", lambda: doble)

    resultado = await cliente.call_tool("buscar_conocimiento", {"consulta": "x"})

    assert resultado.is_error is True
    texto = _texto(resultado)
    assert "sqlstate 08006" in texto
    assert "connection to server was lost" in texto
    assert "secreto" not in texto


def _texto(resultado) -> str:
    return "\n".join(bloque.text for bloque in resultado.content if hasattr(bloque, "text"))


@pytest.mark.anyio
async def test_catalogo_cobertura_y_lectura_con_continuacion(cliente, monkeypatch):
    store = InMemoryVectorStore()
    store.guardar_documento_con_fragmentos(
        Documento(None, "clase.pdf", "Curso", "a" * 64),
        [Fragmento(None, None, "x" * 21000, 2, 0)],
        [[1.0]],
    )
    store.guardar_documento_con_fragmentos(
        Documento(None, "vacio.pdf", "Curso", "b" * 64),
        [],
        [],
    )
    monkeypatch.setattr("mcp_server.server._crear_store", lambda: store)
    cursos = await cliente.call_tool("listar_cursos", {})
    catalogo = await cliente.call_tool("listar_documentos", {"curso": "Curso"})
    assert cursos.structured_content == {"cursos": ["Curso"], "total": 1}
    documentos = catalogo.structured_content["documentos"]
    assert len(documentos) == 2
    documento_id = documentos[0]["id"]
    cobertura = await cliente.call_tool(
        "obtener_cobertura_documento", {"documento_id": documento_id}
    )
    assert cobertura.structured_content["paginas"] == [2]
    argumentos = {"documento_id": documento_id, "paginas": [2, 3]}
    primera = (
        await cliente.call_tool("obtener_fragmentos_documento", argumentos)
    ).structured_content
    assert primera["paginas_sin_texto"] == [3]
    assert primera["truncado"] is True
    assert len(primera["fragmentos"][0]["texto"]) == 20000
    segunda = (
        await cliente.call_tool(
            "obtener_fragmentos_documento",
            {
                **argumentos,
                "desplazamiento": primera["siguiente_desplazamiento"],
            },
        )
    ).structured_content
    assert segunda["truncado"] is False
    assert len(segunda["fragmentos"][0]["texto"]) == 1000
    inexistente = await cliente.call_tool("obtener_cobertura_documento", {"documento_id": 999})
    assert inexistente.is_error is True


@pytest.mark.anyio
@pytest.mark.parametrize("paginas", [[], [0], list(range(1, 12))])
async def test_lectura_rechaza_paginas_invalidas(cliente, paginas):
    resultado = await cliente.call_tool(
        "obtener_fragmentos_documento", {"documento_id": 1, "paginas": paginas}
    )
    assert resultado.is_error is True


@pytest.mark.anyio
async def test_busqueda_filtra_documento(cliente, monkeypatch):
    store = InMemoryVectorStore()
    for nombre, hash_ in [("a.pdf", "a"), ("b.pdf", "b")]:
        store.guardar_documento_con_fragmentos(
            Documento(None, nombre, "Curso", hash_ * 64),
            [Fragmento(None, None, "tema", 1, 0)],
            [FakeEmbedder().embed_consulta("tema")],
        )
    monkeypatch.setattr(
        "mcp_server.server._crear_buscar", lambda: BuscarFragmentos(FakeEmbedder(), store)
    )
    resultado = await cliente.call_tool(
        "buscar_conocimiento",
        {
            "consulta": "tema",
            "documento_id": 2,
            "curso": "Curso",
        },
    )
    assert resultado.is_error is False
    assert resultado.structured_content["documento_id"] == 2
    assert [f["documento"] for f in resultado.structured_content["fragmentos"]] == ["b.pdf"]
