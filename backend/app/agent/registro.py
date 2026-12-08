"""Registro de ejecución: una línea JSON por evento.

Idea tomada de kenjikv/patrones-agenticos, 09-human-in-the-loop/auditoria.py
"""
import json
from datetime import datetime

from app.core.config import PROJECT_ROOT

CARPETA = PROJECT_ROOT / "agent_data"  # no se sube a Git


def ahora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def registrar(evento: str, datos: dict) -> None:
    """Agrega un evento al final del archivo; nunca borra los anteriores."""
    CARPETA.mkdir(parents=True, exist_ok=True)
    linea = json.dumps({"fecha": ahora(), "evento": evento, **datos}, ensure_ascii=False)
    with open(CARPETA / "registro.jsonl", "a", encoding="utf-8") as archivo:
        archivo.write(linea + "\n")
