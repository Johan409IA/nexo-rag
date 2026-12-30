# MEMORY.md — Nexo

Memoria vigente del proyecto. Mantenerla breve y actualizarla al terminar cada tarea.

## Estado actual

- Codex: MCP global `nexo-remoto` por HTTP con `http_headers_helper`; el script global lee `NEXO_MCP_TOKEN` de las variables de usuario de Windows, sin depender del entorno heredado. El token no se guarda en el repositorio.
- 2026-12-30: comprobación manual desde Codex de las 5 herramientas de `nexo-remoto`. `listar_cursos` devolvió 5 cursos; 3 búsquedas filtradas por curso devolvieron fragmentos con documento, página y score; `listar_documentos` devolvió 3 documentos del curso `Liderazgo y gestion de equipos`; `obtener_cobertura_documento` devolvió 27 páginas para el documento 29; `obtener_fragmentos_documento` devolvió el fragmento solicitado de la página 13. Todas respondieron sin error.

- Fases 0–7 completadas y desplegadas; `informe.md` es la fuente de verdad. Backend en Render (`https://nexo-api-wqtm.onrender.com`, `srv-dceujft6e07s73atseb0`) y frontend en Vercel (`https://nexo-black-seven.vercel.app`, proyecto `nexo`, root `frontend/`). Verificado en producción: `/health`, `/cursos`, `/ask` con fuentes, CORS del dominio Vercel, MCP remoto con token (Johan) y CLI sin `uv` con `%APPDATA%\nexo\.env` (`nexo ask` respondió con fuentes). En Command Code el MCP local stdio `nexo` se removió; solo queda el remoto `nexo-remoto` (http). `uv run pytest -q` = 167 passed, 2 skipped; Ruff limpio; build/lint del frontend limpios. Plan en `docs/plans/2026-12-12-fase-7-deploy.md` (PR #6, #7 y #8 fusionados).
- Fase 2: baseline medido (k=4, sin threshold, `gemini-3.5-flash-lite`): Hit@4 = 100 % (13/13), fallback correcto sin LLM, generación sin invenciones y abstención 5/5. `eval/resultados/2026-10-13.md`.
- Fase 3 (CLI) cerrada y verificada manualmente por Johan: ingesta con advertencia de páginas omitidas, duplicado con exit 1, `ask` con 4 fuentes en formato `curso · documento · página` y error de configuración con exit 2. `uv run pytest -q` = 118 passed, 2 skipped; Ruff limpio. Plan en `docs/plans/2026-11-21-fase-3-cli.md`.
- Fase 7 (Deploy) completada: frontend en Vercel `https://nexo-black-seven.vercel.app`, backend en Render `https://nexo-api-wqtm.onrender.com` (API + MCP remoto en `/mcp`). MCP remoto configurado en Command Code como `nexo-remoto`.
- Fase 5 (API) implementada y verificada manualmente por el agente: `uv run --env-file .env nexo-api`; `/health` ok, `/cursos` devuelve los 4 cursos reales, un `/ask` respondió con fuentes, validación 422, `/ingest` 404, preflight CORS correcto y `/docs` 200. `uv run pytest -q` = 152 passed, 2 skipped; Ruff limpio. Plan en `docs/plans/2026-12-11-fase-5-api.md`.
- Corpus en Supabase: S07 bajo `Escalabilidad y big data` (no `Sistemas de informacion empresarial`) y S15 bajo `Sistemas de informacion empresarial`. El 2026-12-30 se añadieron tres PDF del curso `Liderazgo y gestion de equipos` (IDs 27, 28, 29; 20, 34 y 27 fragmentos).
- Fase 6 (Frontend) cerrada y verificada con Playwright contra la API y Gemini reales (pregunta sin curso y acotada a un curso con sus fuentes): Vite + React + TS en `frontend/` (React 19, `react-markdown` 10 sin HTML crudo, `lucide-react` 1.90, oxlint). `npm run build` y `npm run lint` limpios; `uv run pytest -q` = 152 passed, 2 skipped; Ruff limpio. PR #5 fusionado a `main` (`ac63a95`). Plan en `docs/plans/2026-12-12-fase-6-frontend.md`.
- Supabase: esquema aplicado; `ssl` confirmado `on`; ~14/60 conexiones en uso y conexión ~1,2 s en pruebas de estabilidad.
- Auditoría de seguridad (2026-12-08): veredicto APTO CON CONDICIONES; 0 PELIGRO, 0 MODERADO, 3 LEVE (SEC-001 delimitación del contexto RAG, SEC-002 límites al parsear PDFs, SEC-003 texto de documentos impreso en `scripts/prueba_fase1.py`). SQL parametrizado, sin secretos versionados y sin ejecución de procesos: verificado. Pendiente: confirmar RLS en la base real y escaneo completo de dependencias.

## Decisiones (y por qué)

- El proyecto y su distribución se llaman `nexo`; `scripts/prueba_fase1.py` queda como auxiliar para inspeccionar extracción de texto.
- Arquitectura hexagonal; Supabase PostgreSQL + pgvector en East US (Ohio). RLS habilitado sin políticas para `anon`/`authenticated` y con sus privilegios revocados. Backend/CLI usan `DATABASE_URL`.
- Generación fija con `gemini-3.5-flash-lite`; embeddings `gemini-embedding-2` de 768 dimensiones. `GEMINI_LLM_MODEL` en `.env` debe valer `gemini-3.5-flash-lite`.
- Baseline: `k=4`, sin threshold. Solo cero resultados activa el mensaje fijo sin LLM. No cambiar k/prompt/chunking sin comparar con el baseline.
- Fase 3: el proyecto se empaqueta con setuptools porque uv solo instala entry points con build system; `[project.scripts] nexo = "cli.main:app"`. `typer==0.29.2` (sin click; `typer.testing.Result.output` combina stdout+stderr).
- El CLI no tiene lógica RAG: solo traduce entrada/salida y llama a los casos de uso vía `_crear_ingestar`/`_crear_preguntar` (inyectables en tests). Códigos de salida: 0 correcto, 1 duplicado, 2 configuración/uso.
- Los errores inesperados del CLI muestran `type(error).__name__` más un detalle seguro (código HTTP de Gemini o `sqlstate` + mensaje del servidor de PostgreSQL), nunca `str(error)`.
- Fase 4: `mcp==2.3.0` (SDK oficial, `MCPServer`; `mcp.server.fastmcp` ya no existe en 2.x). Servidor stdio `rag-apuntes` con `buscar_conocimiento` (objeto `consulta/curso/total/fragmentos`, k 1–10, sin LLM), entry point `nexo-mcp` y fábrica `construir_buscar_fragmentos_desde_configuracion()`.
- El cliente lanza el servidor con `uv --directory <ruta> run --env-file <ruta>/.env nexo-mcp`, usando `/` en las rutas de Windows: con `\` el subproceso recibió el path sin separadores y uv no encontró `.env`.
- `detalle_seguro` vive en `errores.py` y lo comparten CLI y MCP; el MCP envuelve los fallos en `ToolError` para que ni el modelo ni el log del servidor reciban la URL de PostgreSQL.
- Fase 5: endpoints síncronos (`def`) porque los casos de uso y psycopg son bloqueantes (FastAPI los ejecuta en threadpool). `GET /cursos` usa el nuevo `VectorStore.listar_cursos()` (cursos con fragmentos, ordenados) vía `construir_vector_store_desde_configuracion` (solo exige `DATABASE_URL`). Errores: 422 validación, 503 configuración, 500 genérico con el detalle solo en el log. El límite de tasa es un contador en proceso (`api/limitador.py`, ventana fija, reloj inyectable): no sobrevive reinicios ni réplicas.
- Fase 7 ampliada (2026-12-12): el MCP remoto se monta en la API con `streamable_http_app` en `/mcp` y exige `NEXO_MCP_TOKEN`; la CLI es personal, se instala con `uv tool install --editable .` y lee `%APPDATA%\nexo\.env` sin `--env-file`.

## Aprendizajes y errores a evitar

- `.env` contiene secretos; nunca leerlo ni imprimir excepciones que expongan la URL de PostgreSQL o claves.
- `OperationalError` en una ingesta de un PDF ya conocido fue un fallo transitorio de conexión, no del archivo: reintentar antes de sospechar del PDF.
- `Permission denied` al ingestar significa que se pasó una carpeta, no un `.pdf`.
- `Documento` exige `hash_sha256` de 64 hexadecimales en minúsculas; los tests deben usar hashes válidos.
- En cmd.exe, `set X= ` deja un espacio en la variable; usar `set "X="` para vaciarla.
- Si `nexo-mcp` está corriendo (cliente MCP abierto), `uv sync`/`uv run` fallan al reinstalar `nexo-mcp.exe` (os error 32): usar `uv add --no-sync`, instalar paquetes con `uv pip install` y ejecutar con `uv run --no-sync`; no matar el proceso del usuario.
- La consola por defecto en Windows no interpreta `;` como separador (PowerShell sí); no encadenar comandos con `;` en shell_command.

## Próximos pasos

- Extensión CLI y MCP desplegada en Render: PR #9, commit `2f9d0be`; `/health` correcto y las cinco herramientas anunciadas por el MCP remoto autenticado. Johan confirmó que aparecen. Plan en `docs/plans/mcp-catalogo.md`. La cobertura solo refleja páginas almacenadas y la continuación usa desplazamiento en caracteres.
- Vercel: el despliegue Git fallaba porque el directorio raíz era `.`; se corrigió a `frontend` y el redespliegue quedó Ready. Los recursos locales de `design-taste-frontend` se ignoran; el commit anterior está conservado en la etiqueta local `respaldo-main-antes-de-sincronizar`.
- Limpieza de ramas: solo queda `main` en local y GitHub; el workspace Orca `sailfish` se eliminó tras guardar su propuesta histórica en el commit local `f577fbf`, conservado por la etiqueta local `respaldo-propuesta-mcp-orca`, sin push.
- Fase 7 cerrada; sin despliegues ni migraciones pendientes.
- Pendiente menor de Fase 6: añadir la sección de desarrollo del frontend (`npm install`, `npm run dev`) al `README.md` raíz si se decide documentarla ahí además de la sección de despliegue.
- Nunca copiar URL ni credenciales a logs/documentación; `.env` es local y está ignorado por Git.

- Extensión local del CLI: `courses`, `documents`, `inspect`, `ingest-dir`, `delete` y `doctor`; catálogo incluye documentos sin fragmentos, borrado pide confirmación y diagnóstico no consume cuota de Gemini. `--help` y `-h` funcionan tanto en el comando principal como en sus subcomandos. MCP sin cambios. Plan: `docs/plans/cli-catalogo.md`. El 2026-12-30 se verificaron `doctor`, `courses`, `documents`, `ingest-dir`, `inspect 28` y `ask --curso` con fuentes; no se probó `delete` para conservar el corpus. La salida del lote no quedó capturada, así que no se verificó su aviso de páginas omitidas.
- Skill local `.agents/skills/nexo-cli/SKILL.md`: guía a agentes para consultar y administrar el CLI con fuentes, requisitos y efectos de cada comando.

- Frontend: rediseño oscuro aprobado por Johan, con grafito, acento verde discreto, tipografía de lectura y referencias destacadas; conserva la columna y los flujos existentes, con CSS propio y sin nuevas dependencias. Verificado en Edge con API simulada entre 320 y 1440 px y en horizontal de 568 × 320: el aviso de cursos aparece en móvil y las pantallas bajas desplazan la página completa. Sin consumo de Gemini. Rediseño desplegado en producción mediante Vercel y comprobado en el dominio público.

- Frontend: historial local con borrado confirmado y reintento de consultas interrumpidas; copia de respuestas Markdown con fuentes. Cada pregunta sigue siendo independiente y no se añadieron dependencias.
