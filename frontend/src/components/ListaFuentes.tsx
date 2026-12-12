import { FileText } from 'lucide-react'
import type { Fuente } from '../lib/tipos'

export function ListaFuentes({ fuentes }: { fuentes: Fuente[] }) {
  if (fuentes.length === 0) return null

  return (
    <section className="fuentes" aria-label="Fuentes">
      <h3 className="fuentes__titulo">Fuentes</h3>
      <ul className="fuentes__lista">
        {fuentes.map((fuente) => (
          <li key={`${fuente.curso}|${fuente.documento}|${fuente.pagina}`} className="fuentes__fila">
            <FileText className="fuentes__icono" size={16} strokeWidth={1.75} aria-hidden="true" />
            <div className="fuentes__detalle">
              <div className="fuentes__linea">
                <span className="fuentes__documento">{fuente.documento}</span>
                <span className="fuentes__pagina">página {fuente.pagina}</span>
              </div>
              <span className="fuentes__curso">{fuente.curso}</span>
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}
