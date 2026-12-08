export type Paso = { nombre: string; ok: boolean; detalle: string }

export type RespuestaAgente = {
    id: string
    ruta: string
    estado: 'respondido' | 'pendiente_aprobacion' | 'error'
    mensaje: string
    estrellas: number | null
    confianza: number | null
    borrador: string | null
    revisar_con_atencion: boolean
    pasos: Paso[]
}

export type Decision = 'aprobar' | 'corregir' | 'rechazar'

export type ResultadoDecision = {
    estado: 'aprobado' | 'corregido' | 'rechazado'
    respuesta_final: string | null
    revisor: string
}

async function enviar<T>(ruta: string, cuerpo: object): Promise<T> {
    let respuesta: Response

    try {
        respuesta = await fetch(`/api/v1/agent/${ruta}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(cuerpo),
        })
    } catch {
        throw new Error('No se pudo conectar con el agente.')
    }

    if (!respuesta.ok) {
        const datos: { detail?: unknown } = await respuesta.json().catch(() => ({}))
        throw new Error(
            typeof datos.detail === 'string'
                ? datos.detail
                : `El agente no pudo responder. Código: ${respuesta.status}.`,
        )
    }

    return respuesta.json()
}

export function enviarMensaje(mensaje: string) {
    return enviar<RespuestaAgente>('messages', { mensaje })
}

export function decidirBorrador(
    id: string,
    decision: Decision,
    revisor: string,
    texto: string,
) {
    return enviar<ResultadoDecision>(`drafts/${id}/decision`, {
        decision,
        revisor,
        texto_corregido: decision === 'corregir' ? texto : '',
    })
}
