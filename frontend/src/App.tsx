import { useEffect, useRef, useState } from 'react'
import { Compositor } from './components/Compositor'
import { SelectorCurso } from './components/SelectorCurso'
import { TurnoConversacion } from './components/TurnoConversacion'
import { ErrorApi, listarCursos, preguntar } from './lib/api'
import type { Turno } from './lib/tipos'

function turnoPendiente(id: number, pregunta: string, curso: string | null): Turno {
  return { id, pregunta, curso, estado: 'pendiente', respuesta: null, fuentes: [], error: null }
}

export default function App() {
  const [cursos, setCursos] = useState<string[]>([])
  const [cursosCargando, setCursosCargando] = useState(true)
  const [cursosError, setCursosError] = useState<string | null>(null)
  const [curso, setCurso] = useState('')
  const [pregunta, setPregunta] = useState('')
  const [turnos, setTurnos] = useState<Turno[]>([])
  const [esperaHasta, setEsperaHasta] = useState<number | null>(null)
  const [ahora, setAhora] = useState(() => Date.now())
  const [enfocar, setEnfocar] = useState(0)
  const siguienteId = useRef(1)
  const finLista = useRef<HTMLDivElement>(null)

  const enCurso = turnos.some((turno) => turno.estado === 'pendiente')
  const segundosEspera =
    esperaHasta === null ? null : Math.max(0, Math.ceil((esperaHasta - ahora) / 1000))
  const bloqueado = enCurso || (segundosEspera !== null && segundosEspera > 0)

  useEffect(() => {
    const control = new AbortController()
    listarCursos(control.signal)
      .then((lista) => setCursos(lista))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') return
        setCursosError('No se pudieron cargar los cursos; puedes preguntar sin filtrar.')
      })
      .finally(() => setCursosCargando(false))
    return () => control.abort()
  }, [])

  useEffect(() => {
    if (esperaHasta === null) return
    const temporizador = window.setInterval(() => {
      if (Date.now() >= esperaHasta) {
        window.clearInterval(temporizador)
        setEsperaHasta(null)
      }
      setAhora(Date.now())
    }, 500)
    return () => window.clearInterval(temporizador)
  }, [esperaHasta])

  useEffect(() => {
    finLista.current?.scrollIntoView({
      behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
      block: 'end',
    })
  }, [turnos])

  async function ejecutar(turno: Turno) {
    try {
      const resultado = await preguntar(turno.pregunta, turno.curso)
      setTurnos((previos) =>
        previos.map((actual) =>
          actual.id === turno.id
            ? {
                ...actual,
                estado: 'correcta',
                respuesta: resultado.respuesta,
                fuentes: resultado.fuentes,
                error: null,
              }
            : actual,
        ),
      )
    } catch (error) {
      const mensaje =
        error instanceof ErrorApi
          ? error.message
          : 'Ocurrió un error inesperado. Inténtalo de nuevo.'
      if (error instanceof ErrorApi && error.retryAfterSegundos !== null) {
        setEsperaHasta(Date.now() + error.retryAfterSegundos * 1000)
        setAhora(Date.now())
      }
      setTurnos((previos) =>
        previos.map((actual) =>
          actual.id === turno.id ? { ...actual, estado: 'error', error: mensaje } : actual,
        ),
      )
    } finally {
      setEnfocar((valor) => valor + 1)
    }
  }

  function enviar() {
    const texto = pregunta.trim()
    if (!texto || bloqueado) return
    const nuevo = turnoPendiente(siguienteId.current++, texto, curso || null)
    setTurnos((previos) => [...previos, nuevo])
    setPregunta('')
    void ejecutar(nuevo)
  }

  function reintentar(turno: Turno) {
    if (bloqueado) return
    const repetido: Turno = { ...turno, estado: 'pendiente', error: null, respuesta: null, fuentes: [] }
    setTurnos((previos) => previos.map((actual) => (actual.id === turno.id ? repetido : actual)))
    void ejecutar(repetido)
  }

  return (
    <div className="app">
      <header className="cabecera">
        <span className="cabecera__marca">Nexo</span>
        <SelectorCurso
          cursos={cursos}
          valor={curso}
          onChange={setCurso}
          cargando={cursosCargando}
          error={cursosError}
        />
      </header>

      <main className="conversacion" aria-label="Conversación">
        {turnos.length === 0 ? (
          <section className="vacio">
            <h1 className="vacio__titulo">Pregunta a tus apuntes</h1>
            <p className="vacio__texto">
              Nexo responde solo con el contenido de tus PDFs y cita el curso, el documento y la
              página de cada fuente.
            </p>
          </section>
        ) : (
          turnos.map((turno) => (
            <TurnoConversacion key={turno.id} turno={turno} onReintentar={reintentar} />
          ))
        )}
        <div ref={finLista} />
      </main>

      <footer className="pie">
        <Compositor
          valor={pregunta}
          onChange={setPregunta}
          onEnviar={enviar}
          bloqueado={bloqueado}
          segundosEspera={segundosEspera !== null && segundosEspera > 0 ? segundosEspera : null}
          enfocar={enfocar}
        />
      </footer>
    </div>
  )
}
