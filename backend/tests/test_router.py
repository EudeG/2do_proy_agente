import json

import httpx
import pytest

from app.agent.llm import ClienteGemini, ErrorLLM
from app.agent.router import enrutar


class LLMFalso:
    """Responde lo que la prueba indique, sin llamar a Gemini."""

    def __init__(self, ruta="resena", texto="", confianza=0.9, crudo=None):
        self.llamadas = 0
        self.respuesta = crudo or json.dumps(
            {"ruta": ruta, "texto_resena": texto, "confianza": confianza, "motivo": "prueba"}
        )

    def generar_json(self, sistema, mensaje):
        self.llamadas += 1
        return self.respuesta


def test_resena_con_texto():
    llm = LLMFalso(texto="Llegó roto")

    ruta = enrutar("Responde esta reseña: Llegó roto", llm)

    assert (ruta.ruta, ruta.texto_resena) == ("resena", "Llegó roto")


@pytest.mark.parametrize("nombre", ["metricas", "falta_texto", "fuera_de_alcance"])
def test_otras_rutas(nombre):
    assert enrutar("mensaje", LLMFalso(ruta=nombre)).ruta == nombre


def test_confianza_baja_pide_aclaracion():
    llm = LLMFalso(ruta="metricas", confianza=0.3)

    assert enrutar("mmm", llm).ruta == "falta_texto"


def test_no_acepta_una_resena_cambiada_por_el_llm():
    llm = LLMFalso(texto="Llegó perfecto")

    assert enrutar("Responde: Llegó roto", llm).ruta == "falta_texto"


def test_mensaje_vacio_no_llama_al_llm():
    llm = LLMFalso()

    assert enrutar("   ", llm).ruta == "falta_texto"
    assert llm.llamadas == 0


@pytest.mark.parametrize("crudo", ["no es json", '{"ruta": "borrar_todo"}'])
def test_respuesta_invalida_del_llm(crudo):
    with pytest.raises(ErrorLLM):
        enrutar("hola", LLMFalso(crudo=crudo))


def _gemini(monkeypatch, codigo, cuerpo):
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    transporte = httpx.MockTransport(lambda peticion: httpx.Response(codigo, json=cuerpo))
    return ClienteGemini(transporte)


def test_cliente_devuelve_el_texto(monkeypatch):
    cuerpo = {"candidates": [{"content": {"parts": [{"text": '{"a": 1}'}]}}]}

    assert _gemini(monkeypatch, 200, cuerpo).generar_json("s", "m") == '{"a": 1}'


def test_cliente_informa_el_limite_de_uso(monkeypatch):
    cuerpo = {"error": {"message": "Quota exceeded"}}

    with pytest.raises(ErrorLLM, match="429"):
        _gemini(monkeypatch, 429, cuerpo).generar_json("s", "m")


def test_cliente_sin_clave(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")

    with pytest.raises(ErrorLLM, match="GEMINI_API_KEY"):
        ClienteGemini().generar_json("s", "m")


@pytest.mark.parametrize("codigos, llamadas", [([503, 200], 2), ([503, 503], 2), ([429], 1)])
def test_cliente_reintenta_con_limite(monkeypatch, codigos, llamadas):
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    monkeypatch.setattr("app.agent.llm.ESPERA_SEGUNDOS", 0)
    pendientes, hechas = list(codigos), []

    def responder(peticion):
        hechas.append(peticion)
        cuerpo = {"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}
        return httpx.Response(pendientes.pop(0), json=cuerpo)

    cliente = ClienteGemini(httpx.MockTransport(responder))
    if codigos[-1] == 200:
        assert cliente.generar_json("s", "m") == "{}"
    else:
        with pytest.raises(ErrorLLM):
            cliente.generar_json("s", "m")

    assert len(hechas) == llamadas
