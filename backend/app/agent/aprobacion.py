"""Patrón Human in the loop: nada se envía sin la decisión de una persona.

Adaptado de kenjikv/patrones-agenticos, 09-human-in-the-loop
(puerta_humana.py y punto_de_control.py)
"""
import getpass
import re
import sys
import threading
from typing import Literal

from pydantic import BaseModel

from app.agent import registro

MAX_RESPUESTA = 1000
_candado = threading.Lock()  # evita decidir dos veces a la vez


class ErrorDecision(Exception):
    """La decisión no se puede aplicar."""


class Pendiente(BaseModel):
    id: str
    resena: str
    estrellas: int
    confianza: float
    borrador: str
    estado: Literal["pendiente", "aprobado", "corregido", "rechazado"] = "pendiente"
    respuesta_final: str | None = None
    revisor: str | None = None
    motivo: str = ""
    creado: str
    decidido: str | None = None


def _ruta(id_pendiente: str):
    # Solo ids generados por el agente: impide leer otros archivos.
    if not re.fullmatch(r"[0-9a-f]{8}", id_pendiente):
        raise ErrorDecision("Identificador no válido.")
    return registro.CARPETA / "pendientes" / f"{id_pendiente}.json"


def _guardar(pendiente: Pendiente) -> None:
    ruta = _ruta(pendiente.id)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(pendiente.model_dump_json(indent=2), encoding="utf-8")


def crear_pendiente(
    id_pendiente: str, resena: str, estrellas: int, confianza: float, borrador: str
) -> Pendiente:
    """La pausa: el borrador queda guardado hasta que alguien decida."""
    pendiente = Pendiente(
        id=id_pendiente, resena=resena, estrellas=estrellas,
        confianza=confianza, borrador=borrador, creado=registro.ahora(),
    )
    _guardar(pendiente)
    return pendiente


def leer_pendiente(id_pendiente: str) -> Pendiente:
    ruta = _ruta(id_pendiente)
    if not ruta.exists():
        raise ErrorDecision("No existe un borrador con ese identificador.")
    return Pendiente.model_validate_json(ruta.read_text(encoding="utf-8"))


def decidir(
    id_pendiente: str,
    decision: str,
    revisor: str,
    texto_corregido: str = "",
    motivo: str = "",
) -> Pendiente:
    """Aplica aprobar, corregir o rechazar a un borrador pendiente."""
    with _candado:
        pendiente = leer_pendiente(id_pendiente)
        if pendiente.estado != "pendiente":
            raise ErrorDecision(f"Este borrador ya fue {pendiente.estado}.")
        if not revisor.strip():
            raise ErrorDecision("Falta indicar quién revisa.")

        if decision == "aprobar":
            pendiente.estado = "aprobado"
            pendiente.respuesta_final = pendiente.borrador
        elif decision == "corregir":
            texto = texto_corregido.strip()
            if not texto or len(texto) > MAX_RESPUESTA:
                raise ErrorDecision("Escribe la respuesta corregida (máximo 1000 caracteres).")
            pendiente.estado = "corregido"
            pendiente.respuesta_final = texto
        elif decision == "rechazar":
            pendiente.estado = "rechazado"
        else:
            raise ErrorDecision("La decisión debe ser aprobar, corregir o rechazar.")

        pendiente.revisor = revisor.strip()
        pendiente.motivo = motivo.strip()
        pendiente.decidido = registro.ahora()
        _guardar(pendiente)

    registro.registrar("decision", {
        "id": pendiente.id, "estado": pendiente.estado,
        "revisor": pendiente.revisor, "motivo": pendiente.motivo,
    })
    if pendiente.respuesta_final:  # rechazado no envía nada
        registro.registrar("envio_simulado", {
            "id": pendiente.id, "respuesta": pendiente.respuesta_final,
        })
    return pendiente


if __name__ == "__main__":  # uso: ID aprobar | ID corregir "texto" | ID rechazar "motivo"
    if len(sys.argv) < 3:
        sys.exit('Uso: python -m app.agent.aprobacion ID aprobar|corregir|rechazar ["texto"]')
    id_pendiente, decision = sys.argv[1], sys.argv[2]
    extra = " ".join(sys.argv[3:])
    try:
        resultado = decidir(
            id_pendiente, decision, getpass.getuser(),
            texto_corregido=extra if decision == "corregir" else "",
            motivo=extra if decision == "rechazar" else "",
        )
        print(resultado.model_dump_json(indent=2))
    except ErrorDecision as error:
        print(f"Error: {error}")
