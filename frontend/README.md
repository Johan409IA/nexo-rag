# Nexo — frontend

Interfaz de consulta de Nexo (Vite + React + TypeScript) sobre la API de la Fase 5.

## Arranque local

En una terminal, la API (desde la raíz del proyecto):

```bash
uv run --env-file .env nexo-api
```

En otra:

```bash
cd frontend
npm install
npm run dev
```

Abre `http://localhost:5173`. El CORS de la API admite ese origen por defecto.

## Configuración

Una sola variable, `VITE_API_URL` (`frontend/.env.example`): la URL base de la API.
En desarrollo, `http://127.0.0.1:8000`; en producción (Fase 7) será la URL pública.

## Comandos

- `npm run dev` · `npm run build` · `npm run lint` · `npm run preview`

## Estructura

- `src/App.tsx`: estado de la conversación (turnos en memoria), envío y reintento.
- `src/components/`: `Compositor`, `SelectorCurso`, `TurnoConversacion`, `ListaFuentes`.
- `src/lib/api.ts`: cliente tipado de `POST /ask` y `GET /cursos` con errores traducidos.
- `src/styles.css`: tokens, layout y estilos del markdown.

Las respuestas se renderizan con `react-markdown` (sin HTML crudo) y los iconos
proceden de `lucide-react`.
