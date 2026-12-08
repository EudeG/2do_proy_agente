import json

import pytest

from app.agent import registro
from app.agent.aprobacion import ErrorDecision, crear_pendiente, decidir, leer_pendiente

ID = "0a1b2c3d"


@pytest.fixture
def pendiente():
    return crear_pendiente(ID, "Llegó roto", 1, 0.9, "Lo sentimos.")


def _eventos():
    archivo = registro.CARPETA / "registro.jsonl"
    if not archivo.exists():
        return []
    return [json.loads(l)["evento"] for l in archivo.read_text(encoding="utf-8").splitlines()]


def test_queda_pendiente_y_sin_enviar(pendiente):
    assert leer_pendiente(ID).estado == "pendiente"
    assert "envio_simulado" not in _eventos()


def test_aprobar_envia_el_borrador(pendiente):
    r = decidir(ID, "aprobar", "ana")

    assert (r.estado, r.respuesta_final) == ("aprobado", "Lo sentimos.")
    assert _eventos() == ["decision", "envio_simulado"]


def test_corregir_envia_el_texto_nuevo(pendiente):
    r = decidir(ID, "corregir", "ana", texto_corregido="Disculpe la molestia.")

    assert (r.estado, r.respuesta_final) == ("corregido", "Disculpe la molestia.")


def test_rechazar_no_envia(pendiente):
    r = decidir(ID, "rechazar", "ana", motivo="tono incorrecto")

    assert (r.estado, r.respuesta_final) == ("rechazado", None)
    assert _eventos() == ["decision"]


def test_no_se_decide_dos_veces(pendiente):
    decidir(ID, "aprobar", "ana")

    with pytest.raises(ErrorDecision, match="ya fue aprobado"):
        decidir(ID, "rechazar", "ana")


@pytest.mark.parametrize("decision, revisor", [("corregir", "ana"), ("borrar", "ana"), ("aprobar", " ")])
def test_decision_invalida_no_cambia_nada(pendiente, decision, revisor):
    with pytest.raises(ErrorDecision):
        decidir(ID, decision, revisor)

    assert leer_pendiente(ID).estado == "pendiente"


@pytest.mark.parametrize("malo", ["../../.env", "ffffffff"])
def test_identificador_inexistente_o_peligroso(malo):
    with pytest.raises(ErrorDecision):
        decidir(malo, "aprobar", "ana")
