---
name: nexo-cli
description: Usa la CLI de Nexo para consultar apuntes universitarios, explorar el catálogo de PDFs, ingerir documentos o administrar el corpus de Supabase.
---

# CLI de Nexo

Usa `nexo` para operar el corpus de apuntes. Ejecuta `nexo --help` o `nexo -h` para descubrir los comandos y `nexo <comando> --help` para sus argumentos actuales. Si `nexo` no está en el PATH y trabajas desde el repositorio con su entorno preparado, usa `uv run --no-sync nexo` en su lugar. Si tampoco está disponible, informa del bloqueo; no instales herramientas ni modifiques la configuración sin autorización.

## Comandos y efectos

| Comando | Función y requisitos |
| --- | --- |
| `nexo courses` | Lista cursos con fragmentos recuperables. Solo Supabase. |
| `nexo documents [--curso "Curso"]` | Lista ID, nombre, curso y cantidad de fragmentos, incluidos documentos sin fragmentos. Solo Supabase. |
| `nexo inspect <id>` | Muestra metadatos y números de páginas recuperables. Solo Supabase. |
| `nexo ask "pregunta" [--curso "Curso"]` | Busca y redacta una respuesta con fuentes. Usa Supabase y cuota de Gemini: embedding y, si hay resultados, generación. |
| `nexo ingest "ruta.pdf" --curso "Curso"` | Ingesta un PDF: escribe en Supabase y consume cuota de embeddings de Gemini. |
| `nexo ingest-dir "carpeta" --curso "Curso"` | Ingesta los PDF de esa carpeta, sin recorrer subcarpetas; cada archivo se procesa por separado y continúa ante duplicados o errores. Escribe en Supabase y consume cuota de embeddings. |
| `nexo delete <id>` | Elimina el documento y sus fragmentos de Supabase tras confirmación interactiva. |
| `nexo doctor` | Comprueba configuración y conexión a Supabase sin consumir cuota de Gemini; no verifica la validez ni conectividad de la clave de Gemini. |

Los comandos de catálogo y diagnóstico no requieren `GEMINI_API_KEY`, salvo que `doctor` indica su ausencia y termina con error de configuración. Los comandos que consultan Supabase requieren `DATABASE_URL`; ingesta y `ask` requieren también `GEMINI_API_KEY`. La configuración se carga del entorno y, si faltan variables, del archivo personal de Nexo: `%APPDATA%\nexo\.env` en Windows o `~/.config/nexo/.env` en otros sistemas. Para desarrollo desde el repositorio también se puede usar `uv run --no-sync --env-file .env nexo`. No leas ni imprimas archivos de configuración ni valores secretos.

## Uso práctico

- Para encontrar apuntes, lista cursos o documentos y usa el nombre de curso exactamente como aparece: el filtro compara por igualdad exacta. Obtén el ID real del listado antes de inspeccionar o eliminar; no inventes identificadores.
- Al responder con `ask`, conserva las fuentes `curso · documento · página` y comunica si Nexo indica que no hay información suficiente. El CLI no muestra los fragmentos: las referencias por sí solas no verifican cada afirmación. Si necesitas comprobar el respaldo, consulta el texto mediante una fuente accesible, como el MCP de Nexo o el PDF original; de lo contrario indica ese límite.
- Para ingerir, usa el PDF o carpeta y el curso indicados por el usuario; si falta alguno, solicítalo. Advierte de las páginas omitidas que reporte el comando. Las páginas omitidas no se almacenan y `inspect` solo muestra las recuperables, no el total original del PDF.
- Para eliminar, identifica el documento por ID y comprueba que el usuario haya autorizado explícitamente su eliminación y la de sus fragmentos; si falta esa autorización, solicítala. Respeta la confirmación interactiva del CLI y no la eludas sin autorización explícita para ese documento.
- Sigue las instrucciones y permisos vigentes antes de cualquier acción con efectos externos. La existencia de esta skill no autoriza por sí sola ingestas, eliminaciones ni llamadas que consuman cuota.

`ingest` devuelve código 1 para duplicados; `ingest-dir` devuelve 2 si hay errores, 1 si solo hay duplicados y 0 si no hay ninguno. `inspect` y `delete` devuelven 1 si no encuentran el documento. En general, el código 2 indica configuración, uso o error de servicio. Lee el resumen del lote: un código distinto de cero no implica que todos los archivos hayan fallado. Ante un error, informa sin mostrar credenciales ni repetir acciones que pudieran crear cambios o consumir cuota innecesariamente.
