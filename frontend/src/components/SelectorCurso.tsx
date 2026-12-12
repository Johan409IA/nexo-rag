import { ChevronDown } from 'lucide-react'

interface Props {
  cursos: string[]
  valor: string
  onChange: (valor: string) => void
  cargando: boolean
  error: string | null
}

export function SelectorCurso({ cursos, valor, onChange, cargando, error }: Props) {
  const deshabilitado = cargando || error !== null

  return (
    <div className="selector-curso">
      <label className="selector-curso__label" htmlFor="curso">
        Curso
      </label>
      <div className="selector-curso__campo">
        <select
          id="curso"
          value={valor}
          onChange={(evento) => onChange(evento.target.value)}
          disabled={deshabilitado}
          aria-describedby={error ? 'curso-aviso' : undefined}
        >
          <option value="">Todos los cursos</option>
          {cursos.map((curso) => (
            <option key={curso} value={curso}>
              {curso}
            </option>
          ))}
        </select>
        <ChevronDown size={16} strokeWidth={1.75} aria-hidden="true" />
      </div>
      {error && (
        <p id="curso-aviso" className="selector-curso__aviso">
          {error}
        </p>
      )}
    </div>
  )
}
