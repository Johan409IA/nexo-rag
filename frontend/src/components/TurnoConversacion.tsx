import { RotateCcw, TriangleAlert } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import type { Turno } from '../lib/tipos'
import { ListaFuentes } from './ListaFuentes'

interface Props {
  turno: Turno
  onReintentar: (turno: Turno) => void
}

export function TurnoConversacion({ turno, onReintentar }: Props) {
  return (
    <article className="turno" aria-busy={turno.estado === 'pendiente'}>
      <div className="turno__pregunta">
        <span className="turno__etiqueta">Tú</span>
        <p className="turno__texto-pregunta">{turno.pregunta}</p>
      </div>

      <div className="turno__respuesta" aria-live="polite">
        <span className="turno__etiqueta">Nexo</span>

        {turno.estado === 'pendiente' && (
          <p className="turno__pendiente">
            <span className="turno__punto" aria-hidden="true" />
            Buscando en tus apuntes…
          </p>
        )}

        {turno.estado === 'error' && turno.error && (
          <div className="turno__error" role="alert">
            <div className="turno__error-mensaje">
              <TriangleAlert size={16} strokeWidth={1.75} aria-hidden="true" />
              <p>{turno.error}</p>
            </div>
            <button
              type="button"
              className="boton boton--secundario"
              onClick={() => onReintentar(turno)}
            >
              <RotateCcw size={16} strokeWidth={1.75} aria-hidden="true" />
              Reintentar
            </button>
          </div>
        )}

        {turno.estado === 'correcta' && turno.respuesta !== null && (
          <>
            <div className="respuesta-markdown">
              <ReactMarkdown
                components={{
                  a: ({ href, children }) => (
                    <a href={href} target="_blank" rel="noopener noreferrer">
                      {children}
                    </a>
                  ),
                }}
              >
                {turno.respuesta}
              </ReactMarkdown>
            </div>
            <ListaFuentes fuentes={turno.fuentes} />
          </>
        )}
      </div>
    </article>
  )
}
