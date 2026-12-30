# AGENTS.md — Nexo (asistente RAG de estudio sobre PDFs)

## Stack y estructura — Python ≥3.13, FastAPI y `uv`; un solo `pyproject.toml` raíz.

- `core/` alberga modelos, puertos y casos de uso; `adapters/`, sus integraciones. El núcleo de la Fase 0 está implementado y testeado; adaptadores e interfaces se añaden en sus fases. Supabase está en East US (Ohio).

## Comandos

- `uv sync` · `uv run pytest` · `uv run ruff check .` · `uv run ruff format --check .`
- CLI (requiere `.env` con `DATABASE_URL` y `GEMINI_API_KEY`; consume cuota de Gemini): `uv run --env-file .env nexo ingest <ruta.pdf> --curso "..."` · `uv run --env-file .env nexo ask "..." [--curso "..."]` (`uv run nexo --help`).
- Integración (solo con configuración y autorización): `uv run pytest -m integration`
- Evaluación de retrieval y generación (consume cuota de Gemini; solo con configuración y autorización): `uv run --env-file .env python eval/evaluate.py`
- Aún no hay API ni frontend ejecutables.

## MCP remoto (apuntes RAG)

- Servidor HTTP (Streamable HTTP, sin sesiones) en `https://nexo-api-wqtm.onrender.com/mcp`; exige `Authorization: Bearer <NEXO_MCP_TOKEN>` (sin token configurado → 503; ausente/incorrecto → 401). El resto de la API no exige token. Arranque en frío del plan gratuito de Render: la primera petición puede tardar ~1 min.
- Configurar en un agente de terminal (Command Code): `cmd mcp add --transport http nexo-remoto https://nexo-api-wqtm.onrender.com/mcp --header "Authorization: Bearer <NEXO_MCP_TOKEN>"` (verificar con `cmdc mcp list` o `/mcp`; la herramienta aparece como `mcp__nexo-remoto__buscar_conocimiento`). El token es secreto: se introduce en la configuración del cliente, nunca se versiona.
- Herramienta `buscar_conocimiento(consulta, k, curso)` — sin LLM, solo retrieval:
  - `consulta` (string, requerido): pregunta o tema a buscar.
  - `k` (int, 1–10, defecto 4): número máximo de fragmentos.
  - `curso` (string o null): filtro por curso; omítelo para buscar en todos.
  - Devuelve `consulta`, `curso`, `total` y `fragmentos` (cada uno: `texto`, `documento`, `curso`, `pagina`, `score`). Si `total` es 0, no hay evidencia: no inventar respuesta.
- También disponible en local por stdio: `uv --directory <ruta> run --env-file <ruta>/.env nexo-mcp` (entry point `nexo-mcp`).

## Convenciones — Arquitectura hexagonal: el core depende de puertos, no de SDKs/adaptadores.

- Usa `uv` para Python; documentación y mensajes de usuario en español.
- `core/` solo importa la biblioteca estándar y `core.*` (lo verifica `tests/architecture`).
- `container.py` es el único composition root: configuración e inyección, sin clientes ni efectos al importar.

## Reglas de dominio / trampas conocidas

- `informe.md` es la fuente de verdad; propaga decisiones aprobadas a `roadmap.md` y al plan pertinente.
- `Fragmento` no contiene el embedding. `IngestarDocumento` filtra páginas con menos de 50 caracteres tras `strip()`; `PageChunker` no filtra.
- Baseline `k=4`, sin threshold: retrieval vacío → mensaje fijo, fuentes vacías y sin LLM; con resultados sí se llama al LLM.
- No cambiar `k`, el prompt ni el chunking sin comparar contra el baseline de la Fase 2.
- RLS habilitado, sin políticas para `anon`/`authenticated`, privilegios de tabla revocados a esos roles; backend/CLI usan PostgreSQL directo. No usar `FORCE RLS` ni exponer credenciales al frontend.

## Forma de trabajar

- Antes de cambios no triviales, revisa informe, roadmap y plan actual; mantén cambios acotados. No hagas commits ni cambios en Supabase sin autorización explícita.
- Elimina archivos (scripts, tests, etc) temporales o de prueba que realices para no ensuciar el proyecto.
- Usa gh para usar github como para crear PRs entre otras cosas que puedes hacer.

## Memoria

- Al empezar, lee `MEMORY.md` para conocer el estado del proyecto y las decisiones tomadas.
- Al terminar una tarea, actualízalo: estado actual, decisiones importantes (con su porqué) y errores a evitar.
- Mantenlo breve (máximo ~50 líneas): resume o elimina lo que ya no aporte.
- Si algo se convierte en una regla permanente, propón moverlo a `AGENTS.md` en lugar de dejarlo en la memoria.
- No guardes nunca datos sensibles (claves, tokens, datos personales).

## Límites

- ✅ Siempre: actualizar `MEMORY.md` al terminar cada tarea.
- ⚠️ Pregunta antes de añadir dependencias, cambiar contratos/esquema o realizar acciones externas con efectos.
- 🚫 Nunca incluyas secretos en archivos, logs, commits o respuestas.

## Verificación

- Ejecuta `uv run pytest` y Ruff tras cambios Python; integración con `uv run pytest -m integration` solo con configuración y autorización. No afirmes que los tests pasan si no se ejecutaron.