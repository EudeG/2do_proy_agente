import httpx
import pytest

from app.agent.prediction_tool import predecir_puntuacion


def _servicio(codigo, **contenido):
    """Simula el servicio de predicción sin levantar el servidor."""
    return httpx.MockTransport(lambda peticion: httpx.Response(codigo, **contenido))


def test_devuelve_las_estrellas_del_servicio():
    cuerpo = {"prediction": {"stars": 5, "confidence": 0.87}}

    resultado = predecir_puntuacion("Excelente", _servicio(200, json=cuerpo))

    assert resultado.ok
    assert (resultado.estrellas, resultado.confianza) == (5, 0.87)


def test_texto_invalido():
    resultado = predecir_puntuacion("ok", _servicio(422, json={}))

    assert resultado.codigo == "entrada_invalida"
    assert resultado.estrellas is None


@pytest.mark.parametrize("codigo", [500, 503])
def test_error_del_servicio(codigo):
    resultado = predecir_puntuacion("Excelente", _servicio(codigo))

    assert resultado.codigo == "servicio_no_disponible"
    assert resultado.estrellas is None


def test_servicio_apagado():
    def sin_conexion(peticion):
        raise httpx.ConnectError("rechazada", request=peticion)

    resultado = predecir_puntuacion("Excelente", httpx.MockTransport(sin_conexion))

    assert resultado.codigo == "servicio_no_disponible"
    assert resultado.detalle == "ConnectError"


def test_respuesta_inesperada():
    resultado = predecir_puntuacion("Excelente", _servicio(200, text="<html>"))

    assert resultado.codigo == "servicio_no_disponible"
