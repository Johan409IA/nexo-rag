"""API REST de Nexo: expone las consultas RAG al frontend.

Endpoints del MVP: ``POST /ask``, ``GET /cursos`` y ``GET /health``. No existe
endpoint de ingesta ni de escritura. La API no contiene lógica RAG: construye
los casos de uso con ``container.py`` y traduce HTTP ↔ modelos.
"""

import logging
import os

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from api.limitador import LimitadorVentanaFija
from container import (
    construir_preguntar_desde_configuracion,
    construir_vector_store_desde_configuracion,
)
from core.models import RespuestaRAG
from core.ports.vector_store import VectorStore
from core.use_cases.preguntar import Preguntar
from errores import detalle_seguro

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


app = FastAPI(
    title="Nexo API",
    description="Consultas RAG sobre los apuntes de clase.",
    version="0.1.0",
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


def main() -> None:
    uvicorn.run(
        "api.main:app",
        host=os.environ.get("API_HOST", "127.0.0.1"),
        port=int(os.environ.get("API_PORT", "8000")),
    )


if __name__ == "__main__":
    main()
