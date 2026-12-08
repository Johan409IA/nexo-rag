# MEMORY.md — Nexo

Memoria vigente del proyecto. Mantenerla breve y actualizarla al terminar cada tarea.

## Estado actual

- Fases 0–3 completadas y cerradas; `informe.md` es la fuente de verdad.
- Fase 2: baseline medido (k=4, sin threshold, `gemini-3.5-flash-lite`): Hit@4 = 100 % (13/13), fallback correcto sin LLM, generación sin invenciones y abstención 5/5. `eval/resultados/2026-10-13.md`.
- Fase 3 (CLI) cerrada y verificada manualmente por Johan: ingesta con advertencia de páginas omitidas, duplicado con exit 1, `ask` con 4 fuentes en formato `curso · documento · página` y error de configuración con exit 2. `uv run pytest -q` = 118 passed, 2 skipped; Ruff limpio. Plan en `docs/plans/2026-11-21-fase-3-cli.md`.
- Corpus actual en Supabase (4 documentos): S07 ingestado bajo el curso `Escalabilidad y big data` (no `Sistemas de informacion empresarial`); S15 bajo `Sistemas de informacion empresarial`.
- Supabase: esquema aplicado; `ssl` confirmado `on`; ~14/60 conexiones en uso y conexión ~1,2 s en pruebas de estabilidad.

## Decisiones (y por qué)

- El proyecto y su distribución se llaman `nexo`; `scripts/prueba_fase1.py` queda como auxiliar para inspeccionar extracción de texto.
- Arquitectura hexagonal; Supabase PostgreSQL + pgvector en East US (Ohio). RLS habilitado sin políticas para `anon`/`authenticated` y con sus privilegios revocados. Backend/CLI usan `DATABASE_URL`.
- Generación fija con `gemini-3.5-flash-lite`; embeddings `gemini-embedding-2` de 768 dimensiones. `GEMINI_LLM_MODEL` en `.env` debe valer `gemini-3.5-flash-lite`.
- Baseline: `k=4`, sin threshold. Solo cero resultados activa el mensaje fijo sin LLM. No cambiar k/prompt/chunking sin comparar con el baseline.
- Fase 3: el proyecto se empaqueta con setuptools porque uv solo instala entry points con build system; `[project.scripts] nexo = "cli.main:app"`. `typer==0.29.2` (sin click; `typer.testing.Result.output` combina stdout+stderr).
- El CLI no tiene lógica RAG: solo traduce entrada/salida y llama a los casos de uso vía `_crear_ingestar`/`_crear_preguntar` (inyectables en tests). Códigos de salida: 0 correcto, 1 duplicado, 2 configuración/uso.
- Los errores inesperados del CLI muestran `type(error).__name__` más un detalle seguro (código HTTP de Gemini o `sqlstate` + mensaje del servidor de PostgreSQL), nunca `str(error)`.

## Aprendizajes y errores a evitar

- `.env` contiene secretos; nunca leerlo ni imprimir excepciones que expongan la URL de PostgreSQL o claves.
- `OperationalError` en una ingesta de un PDF ya conocido fue un fallo transitorio de conexión, no del archivo: reintentar antes de sospechar del PDF.
- `Permission denied` al ingestar significa que se pasó una carpeta, no un `.pdf`.
- `Documento` exige `hash_sha256` de 64 hexadecimales en minúsculas; los tests deben usar hashes válidos.
- En cmd.exe, `set X= ` deja un espacio en la variable; usar `set "X="` para vaciarla.

## Próximos pasos

- Fase 4: MCP (`buscar_conocimiento` sobre `BuscarFragmentos`, `1 <= k <= 10`, sin LLM) y documentar el cliente en el README.
- Nunca copiar URL ni credenciales a logs/documentación; `.env` es local y está ignorado por Git.
