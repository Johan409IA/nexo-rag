# Extensión del MCP: catálogo y lectura de documentos

## Alcance aprobado

- `listar_cursos()`: devolver los cursos con fragmentos recuperables, igual que el catálogo actual.
- `listar_documentos(curso=None)`: devolver identificador, nombre, curso, número de fragmentos y páginas almacenadas, incluidos documentos sin fragmentos.
- `obtener_cobertura_documento(documento_id)`: devolver los metadatos y las páginas almacenadas; no representa necesariamente todas las páginas del PDF original. Un ID inexistente produce un error claro.
- `obtener_fragmentos_documento(documento_id, paginas, desplazamiento=0)`: recibir entre 1 y 10 números de página positivos y devolver los fragmentos en orden de página y `chunk_index`, con procedencia. Limitar el texto de respuesta a 20 000 caracteres, indicar si se truncó y proporcionar un desplazamiento para continuar incluso dentro de una página extensa; informar de las páginas solicitadas sin texto almacenado. Un ID inexistente produce un error claro.
- `buscar_conocimiento(..., documento_id=None)`: añadir un filtro opcional por ID antes de ordenar y limitar los resultados. Combinarlo con `curso` cuando se proporcionen ambos; conservar `k=4`, el formato actual de los fragmentos y la conducta sin filtro. Incluir el ID solicitado en el resultado.

## Implementación prevista

Ampliar el puerto `VectorStore` y `BuscarFragmentos`, el adaptador PostgreSQL y su doble en memoria. Usar SQL parametrizado y el esquema existente, sin migraciones. Las cuatro herramientas de catálogo y lectura solo requieren `DATABASE_URL`; la búsqueda semántica sigue requiriendo Gemini para el embedding y ninguna herramienta usa el LLM generativo. Mantener errores seguros, anotaciones de lectura y protección de instrucciones provenientes de los documentos.

Actualizar `informe.md`, `roadmap.md` y documentación de uso tras la aprobación. Verificar con pruebas offline de contratos, consultas y MCP, además de `uv run pytest`, `uv run ruff check .` y `uv run ruff format --check .`. No consultar ni modificar la base real sin autorización de integración; el despliegue queda fuera del alcance local.

## Prueba manual pendiente

Conectar un cliente al servidor local (`uv --directory D:/Codigo/Proyectos/nexo run --env-file D:/Codigo/Proyectos/nexo/.env nexo-mcp`) y comprobar que descubre las cinco herramientas. Listar cursos y documentos; usar un ID existente para comprobar cobertura y leer páginas presentes y ausentes; buscar un concepto con ese ID y verificar las fuentes. Probar también un ID inexistente y, si hay texto suficiente, la continuación. La búsqueda consume un embedding de Gemini. El endpoint remoto seguirá con la versión desplegada hasta que se autorice un despliegue.
