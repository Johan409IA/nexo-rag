import { Send } from 'lucide-react'
import { useEffect, useRef } from 'react'

export const LONGITUD_MAXIMA = 1000

interface Props {
  valor: string
  onChange: (valor: string) => void
  onEnviar: () => void
  bloqueado: boolean
  segundosEspera: number | null
  enfocar: number
}

export function Compositor({ valor, onChange, onEnviar, bloqueado, segundosEspera, enfocar }: Props) {
  const ref = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    if (enfocar > 0) ref.current?.focus()
  }, [enfocar])

  const puedeEnviar = !bloqueado && valor.trim().length > 0

  return (
    <form
      className="compositor"
      onSubmit={(evento) => {
        evento.preventDefault()
        if (puedeEnviar) onEnviar()
      }}
    >
      <div className="compositor__marco">
        <label className="compositor__label" htmlFor="pregunta">
          Tu pregunta
        </label>
        <textarea
          id="pregunta"
          ref={ref}
          value={valor}
          maxLength={LONGITUD_MAXIMA}
          rows={2}
          placeholder="¿Qué diferencia hay entre cohesión y acoplamiento según mis apuntes?"
          onChange={(evento) => onChange(evento.target.value)}
          onKeyDown={(evento) => {
            if (evento.key === 'Enter' && !evento.shiftKey) {
              evento.preventDefault()
              if (puedeEnviar) onEnviar()
            }
          }}
          disabled={bloqueado}
        />
        <div className="compositor__pie">
          <span className="compositor__contador" aria-live="off">
            {valor.length}/{LONGITUD_MAXIMA}
          </span>
          <button type="submit" className="boton boton--principal" disabled={!puedeEnviar}>
            {segundosEspera !== null ? `Espera ${segundosEspera} s` : 'Preguntar'}
            <Send size={16} strokeWidth={1.75} aria-hidden="true" />
          </button>
        </div>
      </div>
      <p className="compositor__ayuda">Enter envía · Shift + Enter añade una línea</p>
    </form>
  )
}
