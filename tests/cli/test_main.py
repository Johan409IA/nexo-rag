"""Tests de la interfaz de línea de comandos."""

import pytest
from typer.testing import CliRunner

from cli.main import app
from core.models import Documento, ResultadoBusqueda
from core.use_cases.ingestar_documento import (
    DocumentoDuplicadoError,
    IngestarDocumento,
    ResultadoIngesta,
)
from core.use_cases.preguntar import MENSAJE_SIN_EVIDENCIA, Preguntar
from tests.fakes import FakeLLM


@pytest.mark.parametrize("opcion", ["--help", "-h"])
def test_ayuda_principal_muestra_comandos(opcion: str) -> None:
    resultado = CliRunner().invoke(app, [opcion])

    assert resultado.exit_code == 0
    for comando in (
        "courses",
        "documents",
        "inspect",
        "delete",
        "ingest-dir",
        "doctor",
        "ingest",
        "ask",
    ):
        assert comando in resultado.output


@pytest.mark.parametrize("opcion", ["--help", "-h"])
@pytest.mark.parametrize(
    "comando",
    ["courses", "documents", "inspect", "delete", "ingest-dir", "doctor", "ingest", "ask"],
)
def test_ayuda_de_cada_comando(opcion: str, comando: str) -> None:
    resultado = CliRunner().invoke(app, [comando, opcion])

    assert resultado.exit_code == 0
    assert comando in resultado.output


def test_courses_lista_cursos_sin_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    class Store:
        def listar_cursos(self) -> list[str]:
            return ["Curso A", "Curso B"]

    monkeypatch.setattr("cli.main.construir_vector_store_desde_configuracion", Store)
    resultado = CliRunner().invoke(app, ["courses"])
    assert resultado.exit_code == 0
    assert resultado.output.splitlines() == ["Curso A", "Curso B"]


def test_courses_sin_resultados(monkeypatch: pytest.MonkeyPatch) -> None:
    class Store:
        def listar_cursos(self) -> list[str]:
            return []

    monkeypatch.setattr("cli.main.construir_vector_store_desde_configuracion", Store)
    resultado = CliRunner().invoke(app, ["courses"])
    assert resultado.exit_code == 0
    assert "No hay cursos" in resultado.output


class DobleIngestar:
    """``IngestarDocumento`` con resultado fijo o error programado."""

    def __init__(
        self,
        resultado: ResultadoIngesta | None = None,
        error: Exception | None = None,
    ) -> None:
        self.resultado = resultado
        self.error = error
        self.llamadas: list[tuple[str, str]] = []

    def ejecutar(self, ruta: str, curso: str) -> ResultadoIngesta:
        self.llamadas.append((ruta, curso))
        if self.error is not None:
            raise self.error
        if self.resultado is None:  # pragma: no cover - defensa del doble
            raise AssertionError("falta resultado en el doble")
        return self.resultado


class DobleBuscar:
    """``BuscarFragmentos`` con resultados fijos, registrando sus llamadas."""

    def __init__(self, resultados: list[ResultadoBusqueda]) -> None:
        self.resultados = resultados
        self.llamadas: list[tuple[str, int, str | None]] = []

    def ejecutar(
        self, consulta: str, k: int = 4, curso: str | None = None
    ) -> list[ResultadoBusqueda]:
        self.llamadas.append((consulta, k, curso))
        return self.resultados


def _resultado_ingesta(paginas_omitidas: list[int]) -> ResultadoIngesta:
    return ResultadoIngesta(
        documento=Documento(id=None, nombre="apuntes.pdf", curso="Curso X", hash_sha256="0" * 64),
        paginas_omitidas=paginas_omitidas,
    )


def _preguntar_con(
    resultados: list[ResultadoBusqueda],
) -> tuple[Preguntar, FakeLLM, DobleBuscar]:
    buscar = DobleBuscar(resultados)
    llm = FakeLLM(respuesta="La respuesta.")
    return Preguntar(buscar=buscar, llm=llm), llm, buscar  # type: ignore[arg-type]


def _busqueda(documento: str, pagina: int) -> ResultadoBusqueda:
    return ResultadoBusqueda(
        texto="texto", documento=documento, curso="Curso A", pagina=pagina, score=0.9
    )


def test_ingest_muestra_advertencia_de_paginas_omitidas(monkeypatch: pytest.MonkeyPatch) -> None:
    doble = DobleIngestar(resultado=_resultado_ingesta([3, 7]))
    monkeypatch.setattr("cli.main._crear_ingestar", lambda: doble)

    resultado = CliRunner().invoke(app, ["ingest", "ruta.pdf", "--curso", "Curso X"])

    assert resultado.exit_code == 0
    assert "Documento ingestado: apuntes.pdf" in resultado.output
    assert "Advertencia: 2 páginas fueron omitidas" in resultado.output
    assert "3, 7" in resultado.output
    assert doble.llamadas == [("ruta.pdf", "Curso X")]


def test_ingest_sin_paginas_omitidas_no_advierte(monkeypatch: pytest.MonkeyPatch) -> None:
    doble = DobleIngestar(resultado=_resultado_ingesta([]))
    monkeypatch.setattr("cli.main._crear_ingestar", lambda: doble)

    resultado = CliRunner().invoke(app, ["ingest", "ruta.pdf", "--curso", "Curso X"])

    assert resultado.exit_code == 0
    assert "Documento ingestado: apuntes.pdf" in resultado.output
    assert "Advertencia" not in resultado.output


def test_ingest_duplicado_sale_con_codigo_1(monkeypatch: pytest.MonkeyPatch) -> None:
    doble = DobleIngestar(error=DocumentoDuplicadoError("El PDF ya fue ingestado."))
    monkeypatch.setattr("cli.main._crear_ingestar", lambda: doble)

    resultado = CliRunner().invoke(app, ["ingest", "ruta.pdf", "--curso", "Curso X"])

    assert resultado.exit_code == 1
    assert "ya existe" in resultado.output


def test_ask_fuentes_deduplicadas_en_orden_estable(monkeypatch: pytest.MonkeyPatch) -> None:
    preguntar, _llm, _buscar = _preguntar_con(
        [_busqueda("doc1.pdf", 2), _busqueda("doc1.pdf", 2), _busqueda("doc2.pdf", 5)]
    )
    monkeypatch.setattr("cli.main._crear_preguntar", lambda: preguntar)

    resultado = CliRunner().invoke(app, ["ask", "¿Qué es X?"])

    assert resultado.exit_code == 0
    assert "La respuesta." in resultado.output
    lineas_fuentes = [linea for linea in resultado.output.splitlines() if linea.startswith("- ")]
    assert lineas_fuentes == [
        "- Curso A · doc1.pdf · página 2",
        "- Curso A · doc2.pdf · página 5",
    ]


def test_ask_sin_fuentes_muestra_mensaje_fijo_sin_seccion(monkeypatch: pytest.MonkeyPatch) -> None:
    preguntar, llm, _buscar = _preguntar_con([])
    monkeypatch.setattr("cli.main._crear_preguntar", lambda: preguntar)

    resultado = CliRunner().invoke(app, ["ask", "¿Qué es X?"])

    assert resultado.exit_code == 0
    assert MENSAJE_SIN_EVIDENCIA in resultado.output
    assert "Fuentes:" not in resultado.output
    assert llm.prompts == []


def test_ask_con_curso_pasa_el_filtro_al_caso_de_uso(monkeypatch: pytest.MonkeyPatch) -> None:
    _preguntar, _llm, buscar = _preguntar_con([])
    monkeypatch.setattr("cli.main._crear_preguntar", lambda: _preguntar)

    resultado = CliRunner().invoke(app, ["ask", "¿Qué es X?", "--curso", "Curso B"])

    assert resultado.exit_code == 0
    assert buscar.llamadas == [("¿Qué es X?", 4, "Curso B")]


def test_configuracion_faltante_sale_con_codigo_2(monkeypatch: pytest.MonkeyPatch) -> None:
    def _lanzar() -> IngestarDocumento:
        raise ValueError("Faltan variables de entorno: DATABASE_URL.")

    monkeypatch.setattr("cli.main._crear_ingestar", _lanzar)

    resultado = CliRunner().invoke(app, ["ingest", "ruta.pdf", "--curso", "Curso X"])

    assert resultado.exit_code == 2
    assert "Faltan variables de entorno: DATABASE_URL" in resultado.output


def test_error_inesperado_no_expone_el_mensaje(monkeypatch: pytest.MonkeyPatch) -> None:
    def _lanzar() -> IngestarDocumento:
        raise RuntimeError("postgresql://secreto:clave@host/db")

    monkeypatch.setattr("cli.main._crear_ingestar", _lanzar)

    resultado = CliRunner().invoke(app, ["ingest", "ruta.pdf", "--curso", "Curso X"])

    assert resultado.exit_code == 2
    assert "RuntimeError" in resultado.output
    assert "secreto" not in resultado.output


class _ErrorPostgres(Exception):
    """Fallo de PostgreSQL con ``sqlstate`` y mensaje del servidor."""

    sqlstate = "08006"

    class diag:  # noqa: N801 - imita ``psycopg.Error.diag``
        message_primary = "connection to server was lost"


class _ErrorGemini(Exception):
    """Fallo de Gemini con código HTTP."""

    code = 503


def test_error_de_postgres_muestra_sqlstate_sin_conexion(monkeypatch: pytest.MonkeyPatch) -> None:
    def _lanzar() -> IngestarDocumento:
        raise _ErrorPostgres("connection failed: postgresql://secreto:clave@host/db")

    monkeypatch.setattr("cli.main._crear_ingestar", _lanzar)

    resultado = CliRunner().invoke(app, ["ingest", "ruta.pdf", "--curso", "Curso X"])

    assert resultado.exit_code == 2
    assert "_ErrorPostgres" in resultado.output
    assert "sqlstate 08006" in resultado.output
    assert "connection to server was lost" in resultado.output
    assert "secreto" not in resultado.output


def test_error_de_gemini_muestra_codigo_http(monkeypatch: pytest.MonkeyPatch) -> None:
    def _lanzar() -> IngestarDocumento:
        raise _ErrorGemini("503 UNAVAILABLE. alta demanda")

    monkeypatch.setattr("cli.main._crear_ingestar", _lanzar)

    resultado = CliRunner().invoke(app, ["ingest", "ruta.pdf", "--curso", "Curso X"])

    assert resultado.exit_code == 2
    assert "HTTP 503" in resultado.output
