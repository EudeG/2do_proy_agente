"""Herramienta del agente: consulta el servicio de predicción del primer parcial."""
import os
import sys
from dataclasses import dataclass

import httpx

# Se puede cambiar por variable de entorno para simular una caída.
PREDICT_URL = os.getenv("PREDICT_URL", "http://127.0.0.1:8000/api/v1/predict")
TIMEOUT_SEGUNDOS = 5.0

ERROR_ENTRADA = "La reseña debe tener entre 3 y 5000 caracteres."
ERROR_SERVICIO = "El servicio de predicción no está disponible. Intenta más tarde."


@dataclass
class ResultadoPrediccion:
    ok: bool
    estrellas: int | None = None
    confianza: float | None = None
    codigo: str | None = None  # entrada_invalida | servicio_no_disponible
    mensaje: str | None = None  # texto para el usuario
    detalle: str | None = None  # causa técnica, para el log


def _fallo_servicio(detalle: str) -> ResultadoPrediccion:
    return ResultadoPrediccion(
        ok=False, codigo="servicio_no_disponible",
        mensaje=ERROR_SERVICIO, detalle=detalle,
    )


def predecir_puntuacion(
    texto: str, transporte: httpx.BaseTransport | None = None
) -> ResultadoPrediccion:
    """Devuelve las estrellas del modelo. Nunca las inventa si algo falla."""
    try:
        # trust_env=False: la llamada es local, no debe pasar por un proxy.
        with httpx.Client(
            timeout=TIMEOUT_SEGUNDOS, transport=transporte, trust_env=False
        ) as cliente:
            respuesta = cliente.post(PREDICT_URL, json={"text": texto})
    except httpx.RequestError as error:  # sin conexión o tiempo agotado
        return _fallo_servicio(type(error).__name__)

    if respuesta.status_code == 422:
        return ResultadoPrediccion(
            ok=False, codigo="entrada_invalida",
            mensaje=ERROR_ENTRADA, detalle="HTTP 422",
        )
    if respuesta.status_code != 200:
        return _fallo_servicio(f"HTTP {respuesta.status_code}")

    try:
        prediccion = respuesta.json()["prediction"]
        return ResultadoPrediccion(
            ok=True,
            estrellas=prediccion["stars"],
            confianza=prediccion["confidence"],
        )
    except (ValueError, KeyError, TypeError):
        return _fallo_servicio("respuesta con formato inesperado")


if __name__ == "__main__":  # prueba manual desde la terminal
    print(predecir_puntuacion(" ".join(sys.argv[1:])))
