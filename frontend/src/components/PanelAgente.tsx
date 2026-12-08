import { useState } from 'react'

import { decidirBorrador, enviarMensaje } from '../services/agent'
import type { Decision, RespuestaAgente, ResultadoDecision } from '../services/agent'

const EJEMPLOS = {
    'Reseña': 'Responde esta reseña: La batería se agotó en dos días, pésimo producto',
    'Métricas': '¿Qué precisión tiene el modelo?',
    'Incompleto': 'Ayúdame a responder a un cliente',
    'Fuera de alcance': '¿Qué clima hace en Santa Cruz?',
}

const RUTAS: Record<string, string> = {
    resena: 'Reseña',
    metricas: 'Métricas',
    falta_texto: 'Falta información',
    fuera_de_alcance: 'Fuera de alcance',
    sin_ruta: 'Sin ruta',
}

function PanelAgente() {
    const [mensaje, setMensaje] = useState('')
    const [respuesta, setRespuesta] = useState<RespuestaAgente | null>(null)
    const [borrador, setBorrador] = useState('')
    const [revisor, setRevisor] = useState('')
    const [resultado, setResultado] = useState<ResultadoDecision | null>(null)
    const [error, setError] = useState('')
    const [cargando, setCargando] = useState(false)

    function limpiar() {
        setRespuesta(null)
        setResultado(null)
        setError('')
    }

    async function ejecutar(accion: () => Promise<void>) {
        setError('')
        setCargando(true)
        try {
            await accion()
        } catch (fallo) {
            setError(fallo instanceof Error ? fallo.message : 'Ocurrió un error inesperado.')
        } finally {
            setCargando(false)
        }
    }

    function consultar() {
        limpiar()
        void ejecutar(async () => {
            const nueva = await enviarMensaje(mensaje)
            setRespuesta(nueva)
            setBorrador(nueva.borrador ?? '')
        })
    }

    function decidir(decision: Decision) {
        if (!respuesta) return
        void ejecutar(async () => {
            setResultado(await decidirBorrador(respuesta.id, decision, revisor.trim(), borrador))
        })
    }

    const editado = borrador.trim() !== (respuesta?.borrador ?? '').trim()
    const sinRevisor = revisor.trim() === ''

    return (
        <section className="card border-primary shadow-sm mb-4" aria-labelledby="titulo-agente">
            <div className="card-body p-4">
                <h2 id="titulo-agente" className="h5">Asistente para responder reseñas</h2>
                <p className="text-secondary small">
                    Pide una respuesta para una reseña o pregunta por las métricas.
                    Nada se envía sin tu aprobación.
                </p>

                <div className="d-flex flex-wrap gap-2 mb-2">
                    {Object.entries(EJEMPLOS).map(([nombre, texto]) => (
                        <button
                            key={nombre}
                            type="button"
                            className="btn btn-outline-secondary btn-sm"
                            disabled={cargando}
                            onClick={() => { setMensaje(texto); limpiar() }}
                        >
                            {nombre}
                        </button>
                    ))}
                </div>

                <label htmlFor="mensaje-agente" className="form-label">Tu mensaje</label>
                <textarea
                    id="mensaje-agente"
                    className="form-control mb-3"
                    rows={3}
                    maxLength={6000}
                    value={mensaje}
                    disabled={cargando}
                    onChange={(event) => { setMensaje(event.target.value); limpiar() }}
                />
                <button
                    type="button"
                    className="btn btn-primary"
                    disabled={cargando || mensaje.trim() === ''}
                    onClick={consultar}
                >
                    {cargando ? 'Procesando...' : 'Enviar al agente'}
                </button>

                <div aria-live="polite">
                    {error && <div className="alert alert-danger mt-3" role="alert">{error}</div>}

                    {respuesta && (
                        <div className="mt-3">
                            <span className="badge text-bg-primary mb-2">
                                Ruta: {RUTAS[respuesta.ruta] ?? respuesta.ruta}
                            </span>
                            <div className={`alert ${respuesta.estado === 'error' ? 'alert-warning' : 'alert-light border'}`}>
                                {respuesta.mensaje}
                            </div>

                            {respuesta.estrellas !== null && (
                                <p className="mb-2">
                                    <span className="text-warning fs-5" aria-hidden="true">
                                        {'★'.repeat(respuesta.estrellas)}
                                        {'☆'.repeat(5 - respuesta.estrellas)}
                                    </span>
                                    {' '}{respuesta.estrellas} de 5 según el modelo
                                    {' '}({((respuesta.confianza ?? 0) * 100).toFixed(1)} %)
                                </p>
                            )}

                            {respuesta.revisar_con_atencion && (
                                <div className="alert alert-warning">
                                    El modelo tiene poca confianza: revisa con atención.
                                </div>
                            )}

                            {respuesta.estado === 'pendiente_aprobacion' && !resultado && (
                                <div className="border rounded p-3 mb-3">
                                    <label htmlFor="borrador" className="form-label fw-semibold">
                                        Borrador (puedes corregirlo)
                                    </label>
                                    <textarea
                                        id="borrador"
                                        className="form-control mb-2"
                                        rows={4}
                                        maxLength={1000}
                                        value={borrador}
                                        onChange={(event) => setBorrador(event.target.value)}
                                    />
                                    <label htmlFor="revisor" className="form-label">Tu nombre</label>
                                    <input
                                        id="revisor"
                                        className="form-control mb-3"
                                        maxLength={60}
                                        value={revisor}
                                        onChange={(event) => setRevisor(event.target.value)}
                                    />
                                    <div className="d-flex flex-wrap gap-2">
                                        <button type="button" className="btn btn-success"
                                            disabled={cargando || sinRevisor || editado}
                                            onClick={() => decidir('aprobar')}>
                                            Aprobar
                                        </button>
                                        <button type="button" className="btn btn-warning"
                                            disabled={cargando || sinRevisor || !editado || borrador.trim() === ''}
                                            onClick={() => decidir('corregir')}>
                                            Enviar corrección
                                        </button>
                                        <button type="button" className="btn btn-outline-danger"
                                            disabled={cargando || sinRevisor}
                                            onClick={() => decidir('rechazar')}>
                                            Rechazar
                                        </button>
                                    </div>
                                </div>
                            )}

                            {resultado && (
                                <div className={`alert ${resultado.respuesta_final ? 'alert-success' : 'alert-secondary'}`}>
                                    <strong>Borrador {resultado.estado} por {resultado.revisor}.</strong>{' '}
                                    {resultado.respuesta_final
                                        ? <>Envío simulado: {resultado.respuesta_final}</>
                                        : 'No se envió nada.'}
                                </div>
                            )}

                            <details>
                                <summary className="small">Ver pasos del agente (id {respuesta.id})</summary>
                                <ol className="small mt-2 mb-0">
                                    {respuesta.pasos.map((paso, indice) => (
                                        <li key={indice}>
                                            {paso.ok ? '✔' : '✖'} <strong>{paso.nombre}</strong>: {paso.detalle}
                                        </li>
                                    ))}
                                </ol>
                            </details>
                        </div>
                    )}
                </div>
            </div>
        </section>
    )
}

export default PanelAgente
