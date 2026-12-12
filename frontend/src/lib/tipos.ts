export interface Fuente {
  documento: string
  curso: string
  pagina: number
}

export interface RespuestaAsk {
  respuesta: string
  fuentes: Fuente[]
}

export interface CursosRespuesta {
  cursos: string[]
}

export type EstadoTurno = 'pendiente' | 'correcta' | 'error'

export interface Turno {
  id: number
  pregunta: string
  curso: string | null
  estado: EstadoTurno
  respuesta: string | null
  fuentes: Fuente[]
  error: string | null
}
