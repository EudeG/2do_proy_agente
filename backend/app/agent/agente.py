"""Agente: enruta el mensaje y ejecuta el camino elegido.

Límite por mensaje: 1 decisión del router, 1 herramienta y 1 redacción.
"""
import sys
import uuid
from typing import Literal

import httpx
from pydantic import BaseModel

from app.agent.aprobacion import crear_pendiente
from app.agent.especialistas import explicar_metricas, redactar_borrador
from app.agent.llm import ClienteGemini, ErrorLLM
from app.agent.metrics_tool import consultar_metricas
from app.agent.prediction_tool import predecir_puntuacion
from app.agent.registro import registrar
from app.agent.router import enrutar

UMBRAL_REVISION = 0.5  # confianza baja del modelo: avisar a la persona

PEDIR_TEXTO = "Pega el texto de la reseña que quieres analizar y responder."
FUERA_DE_ALCANCE = (
    "Solo puedo analizar y responder reseñas de productos, "
    "o informar las métricas del modelo."
)
SIN_LLM = "El asistente de IA no está disponible. Intenta más tarde."
SIN_METRICAS = "No pude consultar las métricas. Intenta más tarde."
SIN_BORRADOR = "Obtuve la puntuación, pero no pude redactar el borrador. Intenta más tarde."


class Paso(BaseModel):
    """Una acción del agente, para el registro."""
    nombre: str
    ok: bool
    detalle: str


class RespuestaAgente(BaseModel):
    id: str  # une la solicitud, su borrador y la decisión
    ruta: str
    estado: Literal["respondido", "pendiente_aprobacion", "error"]
    mensaje: str
    resena: str | None = None
    estrellas: int | None = None
    confianza: float | None = None
    borrador: str | None = None
    revisar_con_atencion: bool = False
    pasos: list[Paso] = []


def atender(
    texto: str, llm: ClienteGemini, transporte: httpx.BaseTransport | None = None
) -> RespuestaAgente:
    pasos: list[Paso] = []
    id_solicitud = uuid.uuid4().hex[:8]

    def anotar(nombre: str, ok: bool, detalle: str) -> None:
        pasos.append(Paso(nombre=nombre, ok=ok, detalle=detalle))

    def responder(ruta: str, estado: str, mensaje: str, **datos) -> RespuestaAgente:
        respuesta = RespuestaAgente(
            id=id_solicitud, ruta=ruta, estado=estado,
            mensaje=mensaje, pasos=pasos, **datos,
        )
        # Única salida del agente: aquí se registra todo.
        registrar("solicitud", {"entrada": texto[:6000], **respuesta.model_dump()})
        return respuesta

    try:
        decision = enrutar(texto, llm)
    except ErrorLLM as error:
        anotar("router", False, str(error))
        return responder("sin_ruta", "error", SIN_LLM)
    anotar("router", True, f"{decision.ruta}: {decision.motivo}")

    if decision.ruta == "falta_texto":
        return responder(decision.ruta, "respondido", PEDIR_TEXTO)
    if decision.ruta == "fuera_de_alcance":
        return responder(decision.ruta, "respondido", FUERA_DE_ALCANCE)

    if decision.ruta == "metricas":
        metricas = consultar_metricas(transporte)
        anotar("consultar_metricas", metricas is not None, str(metricas))
        if metricas is None:
            return responder(decision.ruta, "error", SIN_METRICAS)
        return responder(decision.ruta, "respondido", explicar_metricas(metricas))

    # Ruta "resena": primero el modelo, después el borrador.
    prediccion = predecir_puntuacion(decision.texto_resena, transporte)
    if not prediccion.ok:
        anotar("predecir_puntuacion", False, prediccion.detalle)
        estado = "respondido" if prediccion.codigo == "entrada_invalida" else "error"
        return responder(decision.ruta, estado, prediccion.mensaje)
    anotar(
        "predecir_puntuacion", True,
        f"{prediccion.estrellas} estrellas, confianza {prediccion.confianza}",
    )
    datos = {
        "resena": decision.texto_resena,
        "estrellas": prediccion.estrellas,
        "confianza": prediccion.confianza,
        "revisar_con_atencion": prediccion.confianza < UMBRAL_REVISION,
    }

    try:
        borrador = redactar_borrador(decision.texto_resena, prediccion.estrellas, llm)
    except ErrorLLM as error:
        anotar("redactor", False, str(error))
        return responder(decision.ruta, "error", SIN_BORRADOR, **datos)
    anotar("redactor", True, "borrador creado")
    crear_pendiente(
        id_solicitud, decision.texto_resena,
        prediccion.estrellas, prediccion.confianza, borrador,
    )

    return responder(
        decision.ruta, "pendiente_aprobacion",
        "Borrador listo. Revísalo antes de enviarlo.",
        borrador=borrador, **datos,
    )


if __name__ == "__main__":  # prueba manual (necesita el backend encendido)
    print(atender(" ".join(sys.argv[1:]), ClienteGemini()).model_dump_json(indent=2))
