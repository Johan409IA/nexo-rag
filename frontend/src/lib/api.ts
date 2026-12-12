import type { CursosRespuesta, RespuestaAsk } from './tipos'

const API_URL = (import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000').replace(/\/+$/, '')

const MENSAJE_RED =
  'No se pudo conectar con la API de Nexo. Comprueba que el servidor esté encendido; la primera respuesta puede tardar si acaba de arrancar.'

export class ErrorApi extends Error {
  estadoHttp: number | null
  retryAfterSegundos: number | null

  constructor(
    mensaje: string,
    estadoHttp: number | null = null,
    retryAfterSegundos: number | null = null,
  ) {
    super(mensaje)
    this.name = 'ErrorApi'
    this.estadoHttp = estadoHttp
    this.retryAfterSegundos = retryAfterSegundos
  }
}

interface ErrorCuerpo {
  detail?: unknown
}

function detalleSeguro(cuerpo: unknown): string | null {
  if (!cuerpo || typeof cuerpo !== 'object') return null
  const detail = (cuerpo as ErrorCuerpo).detail
  if (typeof detail !== 'string') return null
  const texto = detail.trim()
  return texto || null
}

async function leerError(respuesta: Response): Promise<ErrorApi> {
  let cuerpo: unknown = null
  try {
    cuerpo = await respuesta.json()
  } catch {
    cuerpo = null
  }
  const detalle = detalleSeguro(cuerpo)

  if (respuesta.status === 429) {
    const cabecera = respuesta.headers.get('Retry-After')
    const segundos = cabecera !== null && /^\d+$/.test(cabecera) ? Number(cabecera) : null
    return new ErrorApi(
      detalle ?? 'Demasiadas peticiones. Espera un momento y vuelve a intentarlo.',
      429,
      segundos,
    )
  }
  if (respuesta.status === 422) {
    return new ErrorApi(
      detalle ?? 'La pregunta no es válida: escríbela con contenido y menos de 1000 caracteres.',
      422,
    )
  }
  if (respuesta.status === 503) {
    return new ErrorApi(
      detalle ?? 'La API no está configurada correctamente. Revisa la configuración del servidor.',
      503,
    )
  }
  return new ErrorApi(
    detalle ?? `La API respondió con un error (${respuesta.status}). Inténtalo de nuevo.`,
    respuesta.status,
  )
}

async function pedir<T>(ruta: string, opciones: RequestInit): Promise<T> {
  let respuesta: Response
  try {
    respuesta = await fetch(`${API_URL}${ruta}`, opciones)
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ErrorApi(MENSAJE_RED)
  }
  if (!respuesta.ok) throw await leerError(respuesta)
  return (await respuesta.json()) as T
}

export async function listarCursos(signal?: AbortSignal): Promise<string[]> {
  const datos = await pedir<CursosRespuesta>('/cursos', { signal })
  return datos.cursos
}

export async function preguntar(
  pregunta: string,
  curso: string | null,
  signal?: AbortSignal,
): Promise<RespuestaAsk> {
  return pedir<RespuestaAsk>('/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ pregunta, curso }),
    signal,
  })
}
