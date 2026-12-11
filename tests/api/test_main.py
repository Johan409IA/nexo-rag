"""Tests de la API FastAPI con dobles inyectados (sin red ni credenciales)."""

import pytest
from fastapi.testclient import TestClient

from api.limitador import LimitadorVentanaFija
from api.main import app
from core.models import Fuente, RespuestaRAG
from tests.fakes import InMemoryVectorStore

SECRETO = "postgresql://usuario:clave@host/base"


class DoblePreguntar:
    def __init__(self, resultado: RespuestaRAG | None = None, error: Exception | None = None):
        self.resultado = resultado or RespuestaRAG(respuesta="respuesta", fuentes=[])
        self.error = error
        self.llamadas: list[tuple[str, str | None]] = []

    def ejecutar(self, pregunta: str, k: int = 4, curso: str | None = None) -> RespuestaRAG:
        self.llamadas.append((pregunta, curso))
        if self.error is not None:
            raise self.error
        return self.resultado


class DobleVectorStore:
    def __init__(self, cursos: list[str] | None = None, error: Exception | None = None):
        self.cursos = cursos or []
        self.error = error
        self.llamadas = 0

    def listar_cursos(self) -> list[str]:
        self.llamadas += 1
        if self.error is not None:
            raise self.error
        return self.cursos


@pytest.fixture()
def cliente(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr("api.main._crear_preguntar", lambda: DoblePreguntar())
    monkeypatch.setattr("api.main._crear_vector_store", lambda: DobleVectorStore())
    monkeypatch.setattr("api.main.limitador", LimitadorVentanaFija())
    return TestClient(app)


def _usar(monkeypatch: pytest.MonkeyPatch, preguntar=None, store=None) -> None:
    if preguntar is not None:
        monkeypatch.setattr("api.main._crear_preguntar", lambda: preguntar)
    if store is not None:
        monkeypatch.setattr("api.main._crear_vector_store", lambda: store)
    monkeypatch.setattr("api.main.limitador", LimitadorVentanaFija())


def test_health_responde_sin_dependencias(cliente: TestClient) -> None:
    respuesta = cliente.get("/health")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok"}


def test_ask_devuelve_respuesta_y_fuentes(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    doble = DoblePreguntar(
        RespuestaRAG(
            respuesta="La cohesión mide…",
            fuentes=[Fuente(documento="clase-04.pdf", curso="Diseño", pagina=17)],
        )
    )
    _usar(monkeypatch, preguntar=doble)

    respuesta = cliente.post("/ask", json={"pregunta": "¿Qué es cohesión?"})

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "respuesta": "La cohesión mide…",
        "fuentes": [{"documento": "clase-04.pdf", "curso": "Diseño", "pagina": 17}],
    }
    assert doble.llamadas == [("¿Qué es cohesión?", None)]


def test_ask_pasa_curso(cliente: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    doble = DoblePreguntar()
    _usar(monkeypatch, preguntar=doble)

    respuesta = cliente.post(
        "/ask", json={"pregunta": "  ¿Qué es cohesión?  ", "curso": "Diseño de Software"}
    )

    assert respuesta.status_code == 200
    assert doble.llamadas == [("¿Qué es cohesión?", "Diseño de Software")]


def test_ask_curso_vacio_es_sin_filtro(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    doble = DoblePreguntar()
    _usar(monkeypatch, preguntar=doble)

    respuesta = cliente.post("/ask", json={"pregunta": "¿Qué es cohesión?", "curso": "   "})

    assert respuesta.status_code == 200
    assert doble.llamadas == [("¿Qué es cohesión?", None)]


def test_ask_sin_resultados_devuelve_mensaje_fijo(cliente: TestClient) -> None:
    respuesta = cliente.post("/ask", json={"pregunta": "¿Algo inexistente?"})

    assert respuesta.status_code == 200
    assert respuesta.json()["fuentes"] == []


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"pregunta": ""},
        {"pregunta": "   "},
        {"pregunta": "x" * 1001},
        {},
    ],
)
def test_ask_valida_pregunta(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch, cuerpo: dict
) -> None:
    doble = DoblePreguntar()
    _usar(monkeypatch, preguntar=doble)

    respuesta = cliente.post("/ask", json=cuerpo)

    assert respuesta.status_code == 422
    assert doble.llamadas == []


def test_ask_error_inesperado_no_expone_secretos(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _usar(monkeypatch, preguntar=DoblePreguntar(error=RuntimeError(f"fallo en {SECRETO}")))

    respuesta = cliente.post("/ask", json={"pregunta": "¿Qué es cohesión?"})

    assert respuesta.status_code == 500
    assert SECRETO not in respuesta.text
    assert "postgresql://" not in respuesta.text
    assert SECRETO not in caplog.text
    assert "RuntimeError" in caplog.text


def test_ask_configuracion_faltante_da_503(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    error = ValueError("Faltan variables de entorno: DATABASE_URL, GEMINI_API_KEY.")
    _usar(monkeypatch, preguntar=DoblePreguntar(error=error))

    respuesta = cliente.post("/ask", json={"pregunta": "¿Qué es cohesión?"})

    assert respuesta.status_code == 503
    assert "DATABASE_URL" in respuesta.json()["detail"]


def test_cursos_devuelve_lista(cliente: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    _usar(monkeypatch, store=DobleVectorStore(cursos=["Diseño de Software", "Base de datos"]))

    respuesta = cliente.get("/cursos")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"cursos": ["Diseño de Software", "Base de datos"]}


def test_cursos_usa_el_puerto_del_fake(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _usar(monkeypatch, store=InMemoryVectorStore())

    respuesta = cliente.get("/cursos")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"cursos": []}


def test_cursos_error_inesperado_no_expone_secretos(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _usar(monkeypatch, store=DobleVectorStore(error=RuntimeError(f"fallo en {SECRETO}")))

    respuesta = cliente.get("/cursos")

    assert respuesta.status_code == 500
    assert SECRETO not in respuesta.text


def test_no_existe_endpoint_de_ingesta(cliente: TestClient) -> None:
    respuesta = cliente.post("/ingest", json={"ruta": "x.pdf", "curso": "Diseño"})

    assert respuesta.status_code == 404


def test_cors_preflight_origen_permitido() -> None:
    cliente = TestClient(app)
    respuesta = cliente.options(
        "/ask",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert respuesta.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_origen_no_permitido() -> None:
    cliente = TestClient(app)
    respuesta = cliente.options(
        "/ask",
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert "access-control-allow-origin" not in respuesta.headers


def test_limite_de_tasa_en_ask(cliente: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("api.main.limitador", LimitadorVentanaFija(maximo=2, ventana=60))

    assert cliente.post("/ask", json={"pregunta": "a"}).status_code == 200
    assert cliente.post("/ask", json={"pregunta": "b"}).status_code == 200
    respuesta = cliente.post("/ask", json={"pregunta": "c"})

    assert respuesta.status_code == 429
    assert "retry-after" in respuesta.headers
    assert cliente.get("/health").status_code == 200


def test_limitador_reinicia_ventana() -> None:
    ahora = [0.0]
    limitador = LimitadorVentanaFija(maximo=2, ventana=60, reloj=lambda: ahora[0])

    assert limitador.permitir("ip") == (True, 0)
    assert limitador.permitir("ip") == (True, 0)
    permitida, restante = limitador.permitir("ip")
    assert permitida is False
    assert restante > 0

    ahora[0] = 61.0
    assert limitador.permitir("ip") == (True, 0)


def test_limitador_por_clave() -> None:
    limitador = LimitadorVentanaFija(maximo=1, ventana=60, reloj=lambda: 0.0)

    assert limitador.permitir("a") == (True, 0)
    assert limitador.permitir("b") == (True, 0)
    assert limitador.permitir("a")[0] is False
