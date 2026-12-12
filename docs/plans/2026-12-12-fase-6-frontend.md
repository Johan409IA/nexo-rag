# Fase 6: Frontend — chat con fuentes (Vite + React)

Tipo según la skill `design-taste-frontend`: **software** (app de estudio, `site-kind: software`). La acción principal única es **Preguntar**. Es una pantalla de aplicación, no una landing: el «producto» que se muestra es la propia interfaz funcionando contra la API, sin hero decorativo ni secciones de marketing.

## Objetivo

Construir la experiencia visual de consulta de Nexo: un chat mínimo con campo de pregunta, selector opcional de curso, respuesta renderizada y sección de fuentes, consumiendo la API de la Fase 5 (`POST /ask`, `GET /cursos`) desde un proyecto Vite + React en `frontend/`. Referencias: `roadmap.md` Fase 6 (tareas 1–5), `informe.md` §1 y §4.1 («Frontend React + Vite», fuentes con curso/documento/página), plan de la Fase 5 (`docs/plans/2026-12-11-fase-5-api.md`).

Resultado esperado al cierre («hecho cuando» del roadmap): se puede preguntar y ver las fuentes contra la API local, en escritorio y en móvil, sin ninguna clave ni cadena de conexión en el bundle.

## Contexto

- `frontend/` contiene solo `.gitkeep`. No hay `package.json` ni código previo: el proyecto se crea desde cero en esta fase.
- La API ya está cerrada y verificada (`api/main.py`): `POST /ask` con `{pregunta, curso?}` → `{respuesta, fuentes: [{documento, curso, pagina}]}`; `GET /cursos` → `{"cursos": [...]}`; `GET /health` → `{"estado": "ok"}`. CORS por defecto admite `http://localhost:5173` (`CORS_ORIGINS`), así que el puerto estándar de Vite funciona sin tocar el backend.
- Contrato de errores ya implementado y que la UI debe traducir: pregunta vacía/solo espacios o >1000 caracteres → 422; límite de tasa 10 peticiones/min por IP → 429 con `Retry-After`; configuración faltante → 503; error inesperado → 500 genérico. El detalle técnico nunca llega al cuerpo de la respuesta.
- El caso de retrieval vacío devuelve 200 con el mensaje fijo `MENSAJE_SIN_EVIDENCIA` («No encontré información suficiente en los apuntes disponibles para responder esta pregunta.», `core/use_cases/preguntar.py`) y `fuentes: []`, sin llamar al LLM. La UI no trata este caso de forma especial: muestra el texto y no pinta sección de fuentes.
- `core/use_cases/preguntar.py` construye las fuentes deduplicadas en orden estable con la tupla `{documento, curso, pagina}`; la lista ya llega limpia desde el backend y la UI la pinta tal cual, sin reordenar.
- `.gitignore` raíz ya ignora `node_modules/` y `dist/` a cualquier nivel, y `.env.local`; `pyproject.toml` ya excluye `frontend` de Ruff. No hace falta tocar ninguno de los dos.
- Node no está declarado en ningún archivo del repo: todo el tooling JS vive dentro de `frontend/` (`package.json`), sin contaminar la raíz Python.

## Alcance

**Sí:**

- Proyecto Vite + React + TypeScript en `frontend/`, con `VITE_API_URL` como única configuración (`.env.example` versionable con el valor local por defecto).
- Pantalla única de consulta: selector de curso, historial de turnos en memoria, compositor de pregunta y sección de fuentes por respuesta.
- Cliente API tipado (`src/lib/api.ts`) que traduce el contrato HTTP a tipos y errores accionables para la UI (red, 422, 429 con espera, 503/500).
- Respuesta renderizada con `react-markdown` (sin HTML crudo) e iconos de `lucide-react`: no se dibuja ningún SVG a mano.
- Estados de carga, error (con reintento del turno fallido) y vacío, y comportamiento correcto sin respuesta (fuentes vacías).
- Diseño adaptable a móvil (320–430 px) y escritorio, con accesibilidad básica (etiquetas, foco visible, `prefers-reduced-motion`, objetivos táctiles ≥44 px).
- Verificación de que el bundle no contiene secretos y de que la API real responde con fuentes.

**No:**

- Subida ni ingesta de PDFs: no existe endpoint de escritura y el frontend no lo inventa (`roadmap.md` Fase 5.6).
- Autenticación, multiusuario, selector de modelo ni de `k` (baseline `k=4` fijo).
- Historial persistente (nada en `localStorage`), conversación con contexto entre turnos, streaming, edición/borrado de turnos ni feedback sobre respuestas: la API es sin estado y cada envío manda solo la pregunta actual.
- Cambios en `core/`, `api/`, el prompt, el chunking o Supabase.
- Despliegue (Fase 7): ningún ajuste de dominio de producción más allá de dejar `VITE_API_URL` preparada.
- Framework de tests de frontend ni librerías de UI/rutas/estado: solo `react`, `react-dom`, `react-markdown`, `lucide-react` y CSS propio. Sin `rehype-raw` ni plugins de markdown adicionales.

## Decisiones

### Diseño (skill `design-taste-frontend`, adaptada a app)

La skill está pensada para webs; aquí se aplican sus reglas transferibles a una aplicación y se descarta la estructura de landing por secciones (sin dealers de hero, fotos ni momentos: el sujeto es la propia UI viva). Bar: una herramienta sobria de estudio, no un clon de chat de IA.

1. **Concepto: cuaderno de estudio, no chatbot genérico.** Documento sobre papel, tipografía editorial y una sola tinta de acento. Prohibido expresamente: degradados (sobre todo violeta/lavanda, en cualquier elemento), cristal/glassmorphism, brillos, avatares de robot o «sparkles», burbujas de chat con cola, tarjetas de sugerencias con plantillas, textos tipo «¿En qué puedo ayudarte hoy?», fotos de stock o cualquier elemento decorativo que no sea la interfaz funcionando.
2. **Paleta cerrada en tokens CSS** (`src/styles.css`, bloque `:root`), sin colores sueltos en componentes:
   - `--paper: #F7F5F0` (fondo cálido de papel), `--surface: #FFFFFF` (compositor y filas), `--ink: #1C1E21` (texto y botón principal), `--muted: #6E6A61` (secundario, contraste AA sobre papel), `--line: #E4DFD2` (bordes de 1px; el diseño se sostiene con líneas, no con sombras).
   - `--accent: #14614E` (verde tinta, usado solo en: anillo de foco, enlaces de la respuesta, marcador de fuentes y estado activo). Nunca en degradados ni fondos grandes.
   - Radio único suave: `--radius: 12px` (compositor), `--radius-sm: 8px` (botón y selector). Botón principal sólido de tinta; al pasar el ratón oscurece un tono y al pulsar baja 1px (micro-animación de la skill, 120–180 ms, sin tilt ni parallax).
3. **Tipografía con dos familias y fallback de sistema:** Inter (UI, preguntas, controles) para estructura; Source Serif 4 (respuestas y título del estado vacío) para que la respuesta se lea como documento, no como mensaje. Cargadas desde Google Fonts en `index.html` con `font-display: swap`; si no hay red, caen a la pila de sistema sin romper el layout. Escala cerrada: título vacío 28/34, pregunta 16/24, respuesta 17/27, fuentes 14/20, metadatos 12/16.
4. **Layout de una sola columna centrada** (ancho máximo 760px, bordes iguales a izquierda y derecha en todos los anchos): cabecera fina de 56px con el nombre «Nexo» a la izquierda y, a la derecha, el selector de curso; zona de conversación con scroll propio; compositor fijo abajo dentro de la columna (no barra flotante sobre el contenido). Nada de sidebars, paneles ni dashboards: la API solo da dos respuestas que mostrar.
5. **Turnos como documento, no como burbujas:** la pregunta se pinta en Inter seminegrada con una etiqueta pequeña «Tú»; la respuesta debajo, en serif, precedida de la etiqueta «Nexo». Sin avatares ni colores por rol. Al enviar, la pregunta queda visible de inmediato como turno pendiente y el compositor se bloquea hasta que llega la respuesta o el error.
6. **Fuentes como lista de procedencia, no como tarjetas:** separador de 1px, título «Fuentes» en mayúsculas pequeñas, y una fila por fuente con el icono `FileText` de `lucide-react`: nombre del documento en tinta (con corte por palabra si es largo), «página N» a la derecha en tabular y el curso debajo en muted — el mismo orden `curso · documento · página` del CLI y del informe. Las filas no son enlaces (la API no da destino navegable): nada que parezca clicable y no lo sea. Si `fuentes` viene vacío, no se pinta ni el título: el mensaje fijo habla solo.
7. **Estado vacío funcional, no hero:** título «Pregunta a tus apuntes» y una línea sobria: «Nexo responde solo con el contenido de tus PDFs y cita el curso, el documento y la página de cada fuente.» El compositor está visible desde el primer momento; sin chips de preguntas de ejemplo inventadas.
8. **Carga sin teatro:** mientras `POST /ask` está en curso se muestra, bajo la pregunta pendiente, el texto «Buscando en tus apuntes…» con un punto de acento con pulso suave; sin spinner circular genérico, sin esqueletos con brillo y sin puntos de «escribiendo». Con `prefers-reduced-motion` el pulso se detiene y todo el movimiento de la interfaz descansa.
9. **Iconos con `lucide-react`, nunca dibujados a mano:** se importa cada icono por nombre desde `lucide-react` (enviar, archivo para las fuentes, chevron del selector, alerta para errores y reintentar para el botón de reintento) con un tamaño y `strokeWidth` uniformes en toda la interfaz (p. ej. 18px y 1.75), heredando el color del texto vía `currentColor`. Nada de SVG escritos en el proyecto, ninguna otra librería de iconos y ningún emoji como iconografía. Al instalar, se verifican los nombres exportados por la versión fijada en el lockfile antes de importarlos.

### Estructura y comportamiento

10. **Sin estado de conversación en el backend:** cada turno guarda en memoria `{id, pregunta, curso, estado, respuesta, fuentes, error}` y cada envío manda únicamente su pregunta (nunca el historial), porque `POST /ask` no acepta contexto previo. Al recargar, la sesión se pierde: es la decisión aprobada para esta fase a cambio de no inventar contrato ni persistencia.
11. **Respuesta en markdown seguro con `react-markdown`:** se instala `react-markdown` y se renderiza la respuesta del LLM a través de él, sin `rehype-raw` (el HTML crudo que pudiera emitir el modelo nunca se interpreta como HTML) y sin `dangerouslySetInnerHTML`. Estilos propios en `.respuesta-markdown` para los elementos que el modelo puede emitir (párrafos, listas ordenadas y sin ordenar, negrita, cursiva, código en línea y bloques de código, citas, tablas sencillas con scroll horizontal contenido y enlaces con `target="_blank"` y `rel="noopener noreferrer"`): si responde en texto plano se lee igual de bien, y si emite formato se respeta sin romper el diseño. Sin librería de resaltado de código.
12. **Cliente API único y tipado** (`src/lib/api.ts`): `listarCursos(signal)` y `preguntar(pregunta, curso, signal)` sobre `fetch` nativo; los tipos `Fuente`/`RespuestaAsk` espejan `FuenteSalida`/`RespuestaSalida` de `api/main.py`. Lanza un `ErrorApi` propio con `{estadoHttp, mensaje, retryAfterSegundos}`: red caída (con el aviso de que el servidor puede tardar en la primera respuesta), 422, 429 (lee `Retry-After` y bloquea el envío hasta que vence, mostrando los segundos que quedan), 503 y 500 con el `detail` de la API si es texto, o mensaje genérico en español si no. Nunca se pinta el cuerpo crudo ni un objeto de error.
13. **`VITE_API_URL` es la única variable:** se lee con `import.meta.env.VITE_API_URL`, sin barra final, y con fallback local `http://127.0.0.1:8000` para desarrollo. En `frontend/.env.example` se documenta con ese valor y la nota de que en producción (Fase 7) será la URL pública de la API. Ninguna otra clave entra en el frontend.
14. **Selector de curso con `<select>` nativo estilizado**, no un desplegable a medida: primera opción «Todos los cursos» (valor vacío → sin filtro, coherente con el validador de la API que normaliza `""` a `None`). Si `GET /cursos` falla, el selector queda deshabilitado con esa única opción y un aviso discreto; preguntar sin curso sigue funcionando (error no bloqueante). Etiqueta visible «Curso», nunca solo placeholder.
15. **Compositor mínimo y accesible:** `<textarea>` con etiqueta visible «Tu pregunta», contador `n/1000` en muted (visible siempre, pequeño, para que el límite no sorprenda), botón sólido «Preguntar» con el icono de enviar de Lucide, envío con Enter y nueva línea con Shift+Enter (ayuda de una línea bajo el compositor, oculta en móvil), botón deshabilitado con pregunta vacía o turno en curso. El foco vuelve al campo al terminar cada turno; la lista hace scroll suave hasta el turno nuevo (instantáneo con movimiento reducido) y la respuesta se anuncia con `aria-live="polite"`; los errores usan `role="alert"`.
16. **Reintentar sin duplicar:** un turno fallido muestra su mensaje y un botón «Reintentar» (con el icono de reintentar de Lucide) que reenvía esa misma pregunta/curso sustituyendo el turno, no añadiendo otro; la pregunta original permanece visible durante el reintento.
17. **`GET /health` no se consume en la UI:** el roadmap de la fase no lo pide y un indicador de estado permanente sería decoración sin acción posible; queda para el aviso de arranque en frío de la Fase 7 si hiciera falta.
18. **CSS plano, sin Tailwind ni kit de componentes:** tokens, layout y renderer de markdown en `src/styles.css`; los iconos son los componentes de `lucide-react`, sin wrapper propio que re-dibuje nada. Por qué: una sola pantalla no justifica un framework CSS; el CSS propio hace verificables la paleta cerrada y la ausencia de degradados.

## Tareas

1. Archivar este plan en el repositorio como `docs/plans/2026-12-12-fase-6-frontend.md` y propagar las decisiones nuevas al `informe.md` (sección de interfaces/frontend: turnos en memoria sin persistencia ni contexto entre envíos, `react-markdown` sin HTML crudo, iconos `lucide-react`, `VITE_API_URL` como única configuración) antes de escribir código, para que el código no se adelante a la fuente de verdad.
2. Crear el proyecto dentro de `frontend/` (fuera el `.gitkeep`): `npm create vite@latest . -- --template react-ts` y `npm install`. Añadir las dos dependencias de UI con `npm install react-markdown lucide-react`. Las versiones quedan fijadas por el `package-lock.json` que se versiona; no añadir ninguna otra dependencia. Antes de importar iconos, comprobar en la documentación o en los tipos instalados los nombres exportados por esa versión de `lucide-react` (enviar, archivo, chevron, alerta, reintentar).
3. Crear `frontend/.env.example` con `VITE_API_URL=http://127.0.0.1:8000` y `.env.local` (ignorado) con el mismo valor para desarrollo. Comprobar que el `.gitignore` raíz ya cubre `node_modules/`, `dist/` y `.env.local`; no duplicar reglas salvo que falte alguna.
4. En `index.html`: `lang="es"`, título «Nexo — Pregunta a tus apuntes», meta description («Responde preguntas sobre tus apuntes en PDF con fuentes»), `theme-color` con el papel (`#F7F5F0`), favicon por defecto de Vite sustituido por uno mínimo propio (un cuadrado con la «N» en tinta sobre papel, SVG en `public/`; es el favicon, no un icono de interfaz: la prohibición de SVG a mano aplica a los iconos de la UI, cubiertos por Lucide) y las fuentes Inter + Source Serif 4 con `preconnect`.
5. Crear `src/lib/tipos.ts` con `Fuente`, `RespuestaAsk` y el tipo `Turno` (con su estado: pendiente, correcta, error), espejo exacto de `api/main.py`.
6. Crear `src/lib/api.ts` según la decisión 12: base desde `import.meta.env.VITE_API_URL` (fallback local, sin barra final), `listarCursos` y `preguntar` con `AbortController`, y la clase `ErrorApi` que mapea red/422/429/503/500 a mensajes en español seguros (solo se reutiliza `detail` cuando es cadena).
7. Crear los componentes en `src/components/`, importando los iconos directamente desde `lucide-react` con tamaño y `strokeWidth` uniformes (decisión 9), sin crear ningún componente de iconos propio ni ningún SVG:
   - `SelectorCurso.tsx`: `<select>` nativo con etiqueta «Curso», opción «Todos los cursos», chevron de Lucide como indicador y estado deshabilitado si la API no responde.
   - `Compositor.tsx`: formulario con `textarea` (etiqueta visible, contador `n/1000`, Enter envía / Shift+Enter nueva línea), botón «Preguntar» con el icono de enviar, bloqueo durante el envío y durante la espera de un 429, y ayuda de teclado solo visible en pantallas anchas.
   - `ListaFuentes.tsx`: título «Fuentes» e icono de archivo de Lucide por fila; nombre del documento, «página N» a la derecha en tabular y curso debajo (decisión 6); si la lista está vacía no renderiza nada.
   - `TurnoConversacion.tsx`: pregunta como texto, estados pendiente («Buscando en tus apuntes…»), error (mensaje con icono de alerta de Lucide + botón «Reintentar» con su icono: reenvía el mismo turno, decisión 16) y respuesta con `ReactMarkdown` dentro de `.respuesta-markdown` (enlaces seguros, sin raw HTML) seguida de `ListaFuentes`.
8. Crear `src/App.tsx`: cabecera (nombre + selector), columna de turnos con scroll al último, estado vacío de la decisión 7, estado de cursos (carga en un `useEffect` con abort al desmontar; fallo no bloqueante), y el envío que crea el turno pendiente, llama a `api.ts` y resuelve el mismo turno con respuesta o error. Sin router ni estado global.
9. Crear `src/styles.css` con los tokens de la decisión 2, el layout de la decisión 4 (columna 760px, compositor fijo abajo con `padding-bottom: env(safe-area-inset-bottom)`, altura con `dvh`), la tipografía de la decisión 3, los estilos de `.respuesta-markdown` de la decisión 11 (párrafos, listas, negrita/cursiva, código en línea y en bloque, citas, tablas con scroll contenido, enlaces de acento), foco visible con anillo de acento, objetivos táctiles ≥44px, alineación de los iconos de Lucide con el texto (clase utilitaria por componente, sin tocar los SVG que genera la librería), y los media queries: ≤640px (columna a todo ancho con padding 16px, selector encima del compositor a ancho completo), y `prefers-reduced-motion` (sin pulso, sin desplazamiento suave, sin transiciones).
10. Ejecutar la verificación automatizada (bloque siguiente) y corregir hasta dejarla en verde: build de producción, lint del template si queda, y búsqueda de secretos en `dist/`.
11. Verificación manual contra la API real siguiendo la guía del bloque siguiente (consumo mínimo de cuota de Gemini: dos o tres preguntas).
12. Cierre documental de la fase (solo tras la verificación): sección de frontend en `README.md` (arranque local de API + frontend, variables, dependencias `react-markdown` y `lucide-react`), marcar «Frontend con fuentes» en el checklist de `roadmap.md`, entrada en `CHANGELOG.md` si se acostumbra, y actualizar `MEMORY.md` (estado, decisiones y porqués). Flujo git habitual solo con autorización explícita; el deploy es la Fase 7.

## Verificación

Automatizada (sin red; consume cuota cero de Gemini):

```bash
cd frontend
npm install
npm run build
npm run lint
```

- El build (`tsc` + `vite build`) debe pasar sin errores de tipos; el lint del template, si se mantiene, sin avisos.
- Búsqueda de secretos en el artefacto construido: `dist/` no debe contener `GEMINI`, `DATABASE_URL`, `postgresql://` ni patrones de clave (`sk-`); solo debe aparecer la URL de `VITE_API_URL`.
- `grep` en `frontend/src`: ningún `dangerouslySetInnerHTML`, ninguna librería de HTML crudo (`rehype-raw`), ningún SVG escrito a mano (los únicos iconos proceden de imports de `lucide-react`), ningún color fuera de los tokens ni la palabra `gradient`.
- Python intacto: `uv run pytest` y Ruff desde la raíz (la verificación de que `frontend/` queda excluido y nada del backend se ha tocado).

Manual (dos terminales; consume como máximo dos o tres `/ask`):

```bash
uv run --env-file .env nexo-api
```

```bash
cd frontend
npm run dev
```

1. Abrir `http://localhost:5173` (origen autorizado por el CORS por defecto): estado vacío correcto, compositor usable.
2. Preguntar sin curso una duda conocida de los apuntes: la respuesta se renderiza en serif con su formato markdown si el modelo lo emite (listas/negritas) y con sus fuentes `documento · página` y el curso; la red muestra solo peticiones a `VITE_API_URL`.
3. Repetir acotando a un curso real del selector: las fuentes pertenecen a ese curso; el selector ofrece los cursos de `GET /cursos` y «Todos los cursos».
4. Preguntar algo ausente de los apuntes: mensaje fijo sin sección «Fuentes» y sin error.
5. Error de red: apagar la API y preguntar → mensaje claro con «Reintentar» sobre el mismo turno; encenderla y reintentar → respuesta en el mismo turno.
6. Bordes de entrada sin gastar cuota: pregunta vacía (botón deshabilitado), solo espacios, y contador llegando a 1000 (el exceso no se puede enviar).
7. Revisión visual a 1440, 1024, 768, 390 y 320px de ancho: sin scroll horizontal, compositor siempre alcanzable con el teclado móvil abierto, selector y botón ≥44px, nombres de documento largos que cortan sin desbordar, iconos de Lucide alineados con el texto, foco visible al tabular. Comprobar con movimiento reducido activado que nada se anima ni queda oculto.

## Criterios de aceptación

- `roadmap.md` Fase 6.1–6.5 cumplidos: proyecto Vite + React con `VITE_API_URL`; chat con campo de pregunta, selector opcional de curso, respuesta y sección de fuentes; estados de carga y error; diseño adaptable a móvil; ninguna clave de Gemini ni cadena de conexión en el bundle.
- Una pregunta contra la API local devuelve respuesta renderizada con `react-markdown` (sin interpretar HTML crudo) y con fuentes visibles en formato `curso · documento · página`; con el curso acotado, las fuentes son de ese curso.
- El caso sin evidencia (mensaje fijo, `fuentes: []`) se muestra sin sección de fuentes y sin tratarlo como error.
- Los errores de red, 422, 429 (con espera según `Retry-After`), 503 y 500 se traducen a mensajes en español accionables; ningún secreto ni cuerpo crudo llega a la pantalla.
- El diseño cumple las decisiones 1–9: paleta cerrada sin degradados ni violeta, turnos como documento sin burbujas, fuentes como filas no clicables, carga sobria, iconos exclusivamente de `lucide-react` (ningún SVG dibujado en el proyecto).
- `npm run build` y el lint pasan; `uv run pytest` y Ruff siguen en verde; `README.md`, `MEMORY.md`, `roadmap.md`, `informe.md` y el plan en `docs/plans/` quedan actualizados al cierre.

## Riesgos

- **Markdown inconsistente del LLM:** el modelo fijado puede responder en texto plano en unas preguntas y con listas en otras. Mitigación: el renderer degrada bien en ambos casos (decisión 11) y no se añade resaltado ni raw HTML.
- **429 real durante el uso:** el límite de 10/min por IP puede saltar en una sesión de estudio intensiva; llamadas repetidas agotan además la cuota diaria de Gemini. Mitigación: el frontend respeta `Retry-After`, bloquea el envío mientras tanto y desaconseja reintentos en bucle; el texto es el del backend, no uno inventado.
- **Arranque en frío en producción (Fase 7):** la primera petición tras dormir Render puede tardar; en local no ocurre. Mitigación en esta fase: el mensaje de error de red ya avisa de que el servidor puede tardar en la primera respuesta; el aviso definitivo es criterio de la Fase 7 en el roadmap.
- **Fuga por renderizado:** si algún día la respuesta incluyera HTML, interpretarla sería XSS. Mitigación: `react-markdown` sin `rehype-raw` y búsqueda explícita en la verificación.
- **Renombres en `lucide-react`:** los nombres exportados por los iconos pueden cambiar entre versiones. Mitigación: se fijan por `package-lock.json`, se comprueban los nombres en la versión instalada antes de importar (tarea 2) y se importan siempre por nombre, nunca rutas internas a archivos SVG.
- **Fuentes que parecen enlaces:** la tentación de hacer la fila clicable sin destino. Mitigación: decisión 6, filas inertes con cursor por defecto.
- **CORS en el despliegue:** si en la Fase 7 `VITE_API_URL` apunta a otro origen sin ajustar `CORS_ORIGINS`, fallará por CORS y no por el frontend. Mitigación: la variable queda documentada en `.env.example` y el preflight ya está verificado desde la Fase 5.

## Notas

- El alcance de «chat» es deliberadamente el mínimo honesto con la API existente: turnos visibles en memoria, cada uno independiente. Cualquier cosa más (contexto entre turnos, persistencia) exigiría contrato nuevo en la API y se decidiría en su fase, no aquí.
- La adaptación de la skill no incluye sus gates de página de marketing (`gate.mjs`, dealers de paleta/hero/momentos): una pantalla de aplicación no tiene secciones que repartir; en su lugar, la verificación visual cubre los mismos anchos (1440/1024/768/390/320) y las reglas duras transferibles (sin violeta, sin degradados, bordes iguales, hover que responde, movimiento reducido).
- `GET /health` ya existe y queda sin consumir a propósito (decisión 17); si la Fase 7 necesita un indicador de arranque, se añade entonces con su criterio de aceptación.
