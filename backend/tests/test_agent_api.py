import json

import pytest

from app.agent.prediction_tool import ResultadoPrediccion
from app.main import app
from app.routers.agent import crear_llm

MENSAJES = "/api/v1/agent/messages"


class LLMFalso:
    def __init__(self, *respuestas):
        self.respuestas = list(respuestas)

    def generar_json(self, sistema, mensaje):
        return json.dumps(self.respuestas.pop(0))


@pytest.fixture
def agente_simulado(monkeypatch):
    """Simula Gemini y el modelo para probar solo la API."""
    llm = LLMFalso(
        {"ruta": "resena", "texto_resena": "Llegó roto", "confianza": 0.9, "motivo": "m"},
        {"borrador": "Lo sentimos."},
    )
    app.dependency_overrides[crear_llm] = lambda: llm
    monkeypatch.setattr(
        "app.agent.agente.predecir_puntuacion",
        lambda texto, transporte=None: ResultadoPrediccion(True, 1, 0.9),
    )
    yield
    app.dependency_overrides.clear()


def test_mensaje_y_decision(client, agente_simulado):
    respuesta = client.post(MENSAJES, json={"mensaje": "Responde: Llegó roto"}).json()

    assert respuesta["estado"] == "pendiente_aprobacion"
    url = f"/api/v1/agent/drafts/{respuesta['id']}/decision"
    decision = {"decision": "aprobar", "revisor": "ana"}

    assert client.post(url, json=decision).json()["estado"] == "aprobado"
    assert client.post(url, json=decision).status_code == 400  # no dos veces


def test_decision_no_permitida(client):
    url = "/api/v1/agent/drafts/0a1b2c3d/decision"

    assert client.post(url, json={"decision": "borrar", "revisor": "a"}).status_code == 422


def test_mensaje_demasiado_largo(client):
    assert client.post(MENSAJES, json={"mensaje": "a" * 6001}).status_code == 422
