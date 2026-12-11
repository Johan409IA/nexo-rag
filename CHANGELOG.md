# Changelog

## Unreleased

### Added

- Núcleo de la Fase 0 (Arquitectura + puertos): modelos de dominio (`Documento`, `Fragmento`, `ResultadoBusqueda`, `Fuente`, `RespuestaRAG`), puertos como `Protocol` y casos de uso `BuscarFragmentos` y `Preguntar`.
- Fase 1 de ingesta + retrieval: SHA-256 por bloques, flujo de ingesta con descarte y reporte de páginas breves, `PyMuPDFLoader`, `PageChunker`, `GeminiEmbedder` por lotes con reintentos, `PgVectorStore` con persistencia transaccional y búsqueda coseno.
- Dependencias de adaptadores `pgvector`, `google-genai` y `pymupdf`; contrato reutilizable de `VectorStore`, tests unitarios de adaptadores y pruebas de integración Supabase.
- `container.py` como composition root sin efectos al importar, con fábricas explícitas para los adaptadores de Fase 1.
- `scripts/prueba_fase1.py` para revisar extracción, ingestar/reingestar, inspeccionar scores y validar el filtro por curso; no sustituye al CLI formal de Fase 3.
- Esquema pgvector de Supabase aplicado; ejecución de integración remota pendiente por conectividad del entorno.
- Fase 2 de evaluación: `eval/dataset.json` (18 preguntas directas, multi-página y sin respuesta) y `eval/evaluate.py` con Hit@k, posición, scores, cobertura multi-página, comparativa sin filtro, comprobación del fallback sin LLM y hoja de revisión de generación; baseline documentado en `eval/resultados/2026-10-13.md`.
- Adaptador `GeminiLLM` con reintentos ante 429/503 y fábrica `construir_llm_gemini` en `container.py`.
- Fase 3 de CLI: app Typer en `cli/main.py` con `nexo ingest <ruta> --curso "..."` y `nexo ask "..." [--curso "..."]`, entry point `nexo` en `[project.scripts]` y fábricas `construir_ingestar_desde_configuracion` / `construir_preguntar_desde_configuracion` en `container.py`. Advertencia de páginas omitidas, fuentes deduplicadas como `curso · documento · página`, códigos de salida 0/1/2 y detalle seguro de errores (HTTP de Gemini o `sqlstate` de PostgreSQL, sin exponer credenciales).
- Fase 4 de MCP: servidor stdio `rag-apuntes` con la herramienta `buscar_conocimiento(consulta, k=4, curso=None)` sobre `BuscarFragmentos`, sin LLM, con `1 <= k <= 10` y salida `{consulta, curso, total, fragmentos[]}`. Entry point `nexo-mcp`, fábrica `construir_buscar_fragmentos_desde_configuracion` en `container.py` y módulo `errores.py` compartido por CLI y MCP.
- Dependencia `mcp==2.3.0` (SDK oficial de Python, `MCPServer`) y configuración del cliente MCP (Command Code, Claude Code y OpenCode) documentada en el README.
- Dependencia `typer` y empaquetado `setuptools` necesario para registrar el entry point.
- Fase 5 de API: app FastAPI en `api/main.py` con `POST /ask` (pregunta validada, curso opcional, fuentes), `GET /cursos` y `GET /health`; CORS configurable (`CORS_ORIGINS`), límite de tasa en memoria de 10 peticiones/minuto por IP solo en `/ask` (429 con `Retry-After`), errores 4xx/5xx sin filtrar secretos (`detalle_seguro` solo en el log) y entry point `nexo-api`. Sin endpoint de ingesta.
- Operación `listar_cursos()` añadida al puerto `VectorStore`, implementada en `PgVectorStore` y en el fake, con cobertura del contrato; fábrica `construir_vector_store_desde_configuracion` en `container.py`.
- Dependencias `fastapi` y `uvicorn`, y `httpx` en el grupo de desarrollo para los tests de la API.

### Changed

- Modelo LLM fijo del MVP: `gemini-2.5-flash` → `gemini-3.5-flash-lite` (el primero ya no se ofrece a usuarios nuevos de la API y `gemini-3.8-flash` se descartó por su límite de 20 peticiones/día).
- `pyproject.toml` pasa de proyecto sin empaquetar (`package = false`) a empaquetado con setuptools, para que `uv run nexo` instale el comando.
