"""Conexión con Gemini por HTTP (sin SDK ni framework)."""
import os
import time

import httpx
from dotenv import load_dotenv

from app.core.config import PROJECT_ROOT

load_dotenv(PROJECT_ROOT / ".env")  # la clave no va en el código

URL_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
MODELO_POR_DEFECTO = "gemini-3.5-flash-lite"
TIMEOUT_SEGUNDOS = 30.0
MAX_INTENTOS = 2  # límite de llamadas por mensaje
ESPERA_SEGUNDOS = 2.0
ERRORES_PASAJEROS = {500, 503}  # vale la pena reintentar


class ErrorLLM(Exception):
    """El LLM no respondió o respondió algo inservible."""


class ClienteGemini:
    def __init__(self, transporte: httpx.BaseTransport | None = None):
        self.clave = os.getenv("GEMINI_API_KEY", "")
        self.modelo = os.getenv("GEMINI_MODEL", MODELO_POR_DEFECTO)
        self.transporte = transporte

    def generar_json(self, sistema: str, mensaje: str) -> str:
        """Envía instrucciones y mensaje; devuelve el JSON como texto."""
        if not self.clave:
            raise ErrorLLM("Falta GEMINI_API_KEY en el archivo .env")

        cuerpo = {
            "systemInstruction": {"parts": [{"text": sistema}]},
            "contents": [{"role": "user", "parts": [{"text": mensaje}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }
        respuesta = self._enviar(cuerpo)

        try:
            partes = respuesta.json()["candidates"][0]["content"]["parts"]
            texto = "".join(p.get("text", "") for p in partes if not p.get("thought"))
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise ErrorLLM("Respuesta de Gemini con formato inesperado") from error
        if not texto.strip():
            raise ErrorLLM("Gemini devolvió una respuesta vacía")
        return texto

    def _enviar(self, cuerpo: dict) -> httpx.Response:
        """Llama a Gemini y reintenta solo los fallos pasajeros."""
        for intento in range(1, MAX_INTENTOS + 1):
            try:
                with httpx.Client(timeout=TIMEOUT_SEGUNDOS, transport=self.transporte) as cliente:
                    respuesta = cliente.post(
                        f"{URL_BASE}/{self.modelo}:generateContent",
                        headers={"x-goog-api-key": self.clave},  # en cabecera, no en la URL
                        json=cuerpo,
                    )
            except httpx.RequestError as error:
                fallo = ErrorLLM(f"Sin conexión con Gemini ({type(error).__name__})")
            else:
                if respuesta.status_code == 200:
                    return respuesta
                fallo = ErrorLLM(
                    f"Gemini respondió HTTP {respuesta.status_code}: {_motivo(respuesta)}"
                )
                if respuesta.status_code not in ERRORES_PASAJEROS:
                    raise fallo
            if intento < MAX_INTENTOS:
                time.sleep(ESPERA_SEGUNDOS)
        raise fallo


def _motivo(respuesta: httpx.Response) -> str:
    try:
        return respuesta.json()["error"]["message"][:200]
    except (ValueError, KeyError, TypeError):
        return "sin detalle"
