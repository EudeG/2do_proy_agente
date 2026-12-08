import json

import httpx
import pytest

from app.agent import registro
from app.agent.agente import atender
from app.agent.aprobacion import leer_pendiente
from app.agent.llm import ErrorLLM

RESENA = "Llegó roto"
MENSAJE = f"Responde esta reseña: {RESENA}"
METRICAS = {"final_test": {"accuracy": 0.452, "mae": 0.748},
            "baseline": {"accuracy": 0.2}, "test_size": 3985}


class LLMFalso:
    """Devuelve en orden las respuestas indicadas; un ErrorLLM se lanza."""

    def __init__(self, *respuestas):
        self.respuestas = list(respuestas)

    def generar_json(self, sistema, mensaje):
        respuesta = self.respuestas.pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta
        return json.dumps(respuesta)


def _ruta(nombre, texto=""):
    return {"ruta": nombre, "texto_resena": texto, "confianza": 0.9, "motivo": "prueba"}


def _api(codigo=200, confianza=0.9):
    """Simula el servicio del primer parcial."""
    def responder(peticion):
        if peticion.url.path.endswith("/metrics"):
            return httpx.Response(codigo, json=METRICAS)
        prediccion = {"stars": 1, "confidence": confianza}
        return httpx.Response(codigo, json={"prediction": prediccion})

    return httpx.MockTransport(responder)


def _nombres(respuesta):
    return [paso.nombre for paso in respuesta.pasos]


def test_resena_usa_el_modelo_y_deja_el_borrador_pendiente():
    llm = LLMFalso(_ruta("resena", RESENA), {"borrador": "Lo sentimos."})

    r = atender(MENSAJE, llm, _api())

    assert r.estado == "pendiente_aprobacion"
    assert (r.estrellas, r.borrador) == (1, "Lo sentimos.")
    assert _nombres(r) == ["router", "predecir_puntuacion", "redactor"]
    assert not r.revisar_con_atencion


def test_confianza_baja_avisa():
    llm = LLMFalso(_ruta("resena", RESENA), {"borrador": "Lo sentimos."})

    assert atender(MENSAJE, llm, _api(confianza=0.3)).revisar_con_atencion


def test_metricas_con_cifras_reales():
    r = atender("¿Qué precisión tiene?", LLMFalso(_ruta("metricas")), _api())

    assert "45,2 %" in r.mensaje and "0,75" in r.mensaje


@pytest.mark.parametrize("ruta", ["falta_texto", "fuera_de_alcance"])
def test_rutas_sin_herramientas(ruta):
    r = atender("hola", LLMFalso(_ruta(ruta)), _api())

    assert r.estado == "respondido"
    assert _nombres(r) == ["router"]


def test_servicio_caido_no_inventa_estrellas():
    r = atender(MENSAJE, LLMFalso(_ruta("resena", RESENA)), _api(503))

    assert (r.estado, r.estrellas, r.borrador) == ("error", None, None)
    assert "no está disponible" in r.mensaje


def test_metricas_no_disponibles():
    r = atender("¿Precisión?", LLMFalso(_ruta("metricas")), _api(503))

    assert r.estado == "error"


def test_sin_llm():
    r = atender(MENSAJE, LLMFalso(ErrorLLM("503")), _api())

    assert (r.ruta, r.estado) == ("sin_ruta", "error")


def test_falla_el_redactor_pero_conserva_la_puntuacion():
    llm = LLMFalso(_ruta("resena", RESENA), ErrorLLM("503"))

    r = atender(MENSAJE, llm, _api())

    assert (r.estado, r.estrellas, r.borrador) == ("error", 1, None)


def test_la_solicitud_queda_registrada_y_pendiente():
    llm = LLMFalso(_ruta("resena", RESENA), {"borrador": "Lo sentimos."})

    r = atender(MENSAJE, llm, _api())

    assert leer_pendiente(r.id).estado == "pendiente"
    linea = (registro.CARPETA / "registro.jsonl").read_text(encoding="utf-8")
    evento = json.loads(linea)
    assert (evento["id"], evento["ruta"], len(evento["pasos"])) == (r.id, "resena", 3)
