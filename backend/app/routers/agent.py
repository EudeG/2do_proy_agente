"""Acceso web al agente."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.agent.agente import RespuestaAgente, atender
from app.agent.aprobacion import ErrorDecision, Pendiente, decidir
from app.agent.llm import ClienteGemini

router = APIRouter(prefix="/agent", tags=["Agent"])


class MensajeRequest(BaseModel):
    mensaje: str = Field(max_length=6000)


class DecisionRequest(BaseModel):
    decision: Literal["aprobar", "corregir", "rechazar"]
    revisor: str = Field(min_length=1, max_length=60)
    texto_corregido: str = Field(default="", max_length=1000)
    motivo: str = Field(default="", max_length=300)


def crear_llm() -> ClienteGemini:
    return ClienteGemini()


# "def" y no "async def": así el agente puede llamar a esta misma API sin bloquearla.
@router.post("/messages", response_model=RespuestaAgente)
def enviar_mensaje(peticion: MensajeRequest, llm: ClienteGemini = Depends(crear_llm)):
    return atender(peticion.mensaje, llm)


@router.post("/drafts/{id_borrador}/decision", response_model=Pendiente)
def decidir_borrador(id_borrador: str, peticion: DecisionRequest):
    try:
        return decidir(id_borrador, **peticion.model_dump())
    except ErrorDecision as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(error))
