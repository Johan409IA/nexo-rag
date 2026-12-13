"""API REST de Nexo: expone las consultas RAG al frontend.

Endpoints del MVP: ``POST /ask``, ``GET /cursos`` y ``GET /health``. No existe
endpoint de ingesta ni de escritura. La API no contiene lógica RAG: construye
los casos de uso con ``container.py`` y traduce HTTP ↔ modelos.
"""

import hmac
import json
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
from starlette.types import ASGIApp, Receive, Scope, Send

from api.limitador import LimitadorVentanaFija
from container import (
    construir_preguntar_desde_configuracion,
    construir_vector_store_desde_configuracion,
)
from core.models import RespuestaRAG
from core.ports.vector_store import VectorStore
from core.use_cases.preguntar import Preguntar
from errores import detalle_seguro
from mcp_server.server import RUTA_MCP, crear_app_http

logger = logging.getLogger(__name__)

LONGITUD_MAXIMA_PREGUNTA = 1000
ORIGENES_CORS_POR_DEFECTO = "http://localhost:5173"

limitador = LimitadorVentanaFija()


def _crear_preguntar() -> Preguntar:
    return construir_preguntar_desde_configuracion()


def _crear_vector_store() -> VectorStore:
    return construir_vector_store_desde_configuracion()


class PreguntaEntrada(BaseModel):
    """Cuerpo de ``POST /ask``."""

    pregunta: str = Field(min_length=1, max_length=LONGITUD_MAXIMA_PREGUNTA)
    curso: str | None = None

    @field_validator("pregunta")
    @classmethod
    def _normalizar_pregunta(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise ValueError("la pregunta no puede estar vacía")
        return valor

    @field_validator("curso")
    @classmethod
    def _normalizar_curso(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        valor = valor.strip()
        return valor or None


class FuenteSalida(BaseModel):
    """Procedencia de un fragmento usado en la respuesta."""

    documento: str
    curso: str
    pagina: int


class RespuestaSalida(BaseModel):
    """Respuesta de ``POST /ask``."""

    respuesta: str
    fuentes: list[FuenteSalida]


class CursosSalida(BaseModel):
    """Respuesta de ``GET /cursos``."""

    cursos: list[str]


class HealthSalida(BaseModel):
    """Respuesta de ``GET /health``."""

    estado: str


def _origenes_cors() -> list[str]:
    valor = os.environ.get("CORS_ORIGINS", ORIGENES_CORS_POR_DEFECTO)
    return [origen.strip() for origen in valor.split(",") if origen.strip()]


class _MontajeMCP:
    """Enruta las peticiones a la app MCP del arranque actual.

    La ``StreamableHTTPSessionManager`` del SDK solo puede arrancar una vez por
    instancia, así que el lifespan crea una app nueva en cada arranque (reinicios,
    tests) y este montaje siempre sirve la vigente.
    """

    def __init__(self) -> None:
        self.app: ASGIApp | None = None

    def preparar(self) -> ASGIApp:
        self.app = crear_app_http()
        return self.app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if self.app is None:
            await _respuesta_json(scope, send, 503, "El MCP remoto no está iniciado.")
            return
        await self.app(scope, receive, send)


_montaje_mcp = _MontajeMCP()


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Ejecuta el lifespan del MCP HTTP dentro del de FastAPI."""
    del app
    app_mcp = _montaje_mcp.preparar()
    try:
        async with app_mcp.router.lifespan_context(app_mcp):
            yield
    finally:
        _montaje_mcp.app = None


app = FastAPI(
    title="Nexo API",
    description="Consultas RAG sobre los apuntes de clase.",
    version="0.1.0",
    lifespan=_lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origenes_cors(),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def _limitar_ask(request: Request) -> None:
    """Aplica el límite de tasa en memoria a ``POST /ask``."""
    clave = request.client.host if request.client else "desconocido"
    permitida, restante = limitador.permitir(clave)
    if not permitida:
        raise HTTPException(
            status_code=429,
            detail="Demasiadas peticiones. Espera un momento y vuelve a intentarlo.",
            headers={"Retry-After": str(restante)},
        )


def _registrar_error(ruta: str, error: Exception) -> None:
    logger.error(
        "Error inesperado en %s (%s)%s",
        ruta,
        type(error).__name__,
        detalle_seguro(error),
    )


def _error_configuracion(error: ValueError) -> HTTPException:
    return HTTPException(
        status_code=503,
        detail=f"La API no está configurada correctamente: {error}",
    )


def _respuesta_salida(resultado: RespuestaRAG) -> RespuestaSalida:
    return RespuestaSalida(
        respuesta=resultado.respuesta,
        fuentes=[
            FuenteSalida(documento=fuente.documento, curso=fuente.curso, pagina=fuente.pagina)
            for fuente in resultado.fuentes
        ],
    )


@app.post("/ask", response_model=RespuestaSalida, dependencies=[Depends(_limitar_ask)])
def ask(entrada: PreguntaEntrada) -> RespuestaSalida:
    """Responde una pregunta con el RAG y devuelve sus fuentes."""
    try:
        resultado = _crear_preguntar().ejecutar(entrada.pregunta, curso=entrada.curso)
    except ValueError as error:
        raise _error_configuracion(error) from error
    except Exception as error:
        _registrar_error("POST /ask", error)
        raise HTTPException(status_code=500, detail="Error interno al procesar la pregunta.") from (
            error
        )

    return _respuesta_salida(resultado)


@app.get("/cursos", response_model=CursosSalida)
def cursos() -> CursosSalida:
    """Cursos disponibles para el selector del frontend."""
    try:
        return CursosSalida(cursos=_crear_vector_store().listar_cursos())
    except ValueError as error:
        raise _error_configuracion(error) from error
    except Exception as error:
        _registrar_error("GET /cursos", error)
        raise HTTPException(
            status_code=500, detail="Error interno al listar los cursos."
        ) from error


@app.get("/health", response_model=HealthSalida)
def health() -> HealthSalida:
    """Comprobación básica de disponibilidad, sin dependencias externas."""
    return HealthSalida(estado="ok")


class TokenMCPMiddleware:
    """Exige ``Authorization: Bearer <NEXO_MCP_TOKEN>`` solo en ``/mcp``."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") != "http" or scope.get("path") != RUTA_MCP:
            await self.app(scope, receive, send)
            return

        esperado = os.environ.get("NEXO_MCP_TOKEN") or ""
        if not esperado:
            await _respuesta_json(
                scope,
                send,
                503,
                "El MCP remoto no está configurado en el servidor.",
            )
            return

        cabecera = dict(scope.get("headers") or []).get(b"authorization", b"")
        recibido = cabecera.decode("latin-1")
        if not hmac.compare_digest(recibido, f"Bearer {esperado}"):
            await _respuesta_json(scope, send, 401, "Token MCP ausente o incorrecto.")
            return

        await self.app(scope, receive, send)


async def _respuesta_json(scope: Scope, send: Send, estado: int, mensaje: str) -> None:
    """Responde JSON sin reflejar ningún token recibido."""
    cuerpo = json.dumps({"detail": mensaje}, ensure_ascii=False).encode("utf-8")
    cabeceras = [
        (b"content-type", b"application/json; charset=utf-8"),
        (b"content-length", str(len(cuerpo)).encode("ascii")),
    ]
    if scope.get("method") == "HEAD":
        cuerpo = b""
    await send({"type": "http.response.start", "status": estado, "headers": cabeceras})
    await send({"type": "http.response.body", "body": cuerpo})


app.add_middleware(TokenMCPMiddleware)
app.mount(RUTA_MCP, _montaje_mcp)


def main() -> None:
    uvicorn.run(
        "api.main:app",
        host=os.environ.get("API_HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT") or os.environ.get("API_PORT") or "8000"),
    )


if __name__ == "__main__":
    main()
