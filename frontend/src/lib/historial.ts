import type { Fuente, Turno } from './tipos'

const CLAVE = 'nexo.historial.v1'

function esFuente(valor: unknown): valor is Fuente {
  if (!valor || typeof valor !== 'object') return false
  const fuente = valor as Record<string, unknown>
  return typeof fuente.documento === 'string' && typeof fuente.curso === 'string' &&
    typeof fuente.pagina === 'number' && Number.isInteger(fuente.pagina) && fuente.pagina > 0
}

function esTurno(valor: unknown): valor is Turno {
  if (!valor || typeof valor !== 'object') return false
  const turno = valor as Record<string, unknown>
  return typeof turno.id === 'number' && Number.isSafeInteger(turno.id) && turno.id > 0 &&
    typeof turno.pregunta === 'string' && (turno.curso === null || typeof turno.curso === 'string') &&
    (turno.estado === 'correcta' || turno.estado === 'error' || turno.estado === 'pendiente') &&
    (turno.respuesta === null || typeof turno.respuesta === 'string') &&
    Array.isArray(turno.fuentes) && turno.fuentes.every(esFuente) &&
    (turno.error === null || typeof turno.error === 'string') &&
    (turno.estado !== 'correcta' || typeof turno.respuesta === 'string')
}

export function leerHistorial(): { turnos: Turno[]; error: string | null } {
  try {
    const guardado = localStorage.getItem(CLAVE)
    if (guardado === null) return { turnos: [], error: null }
    const datos: unknown = JSON.parse(guardado)
    if (!Array.isArray(datos) || !datos.every(esTurno) ||
        new Set(datos.map((turno) => turno.id)).size !== datos.length) throw new Error()
    return {
      turnos: datos.map((turno) => turno.estado === 'pendiente'
        ? { ...turno, estado: 'error', error: 'La consulta se interrumpió. Puedes reintentarlo.' }
        : turno),
      error: null,
    }
  } catch {
    return { turnos: [], error: 'No se pudo leer el historial guardado en este navegador.' }
  }
}

export function guardarHistorial(turnos: Turno[]): void {
  if (turnos.length === 0) localStorage.removeItem(CLAVE)
  else localStorage.setItem(CLAVE, JSON.stringify(turnos))
}
