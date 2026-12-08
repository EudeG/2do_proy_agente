"""Herramienta del agente: consulta las métricas del modelo."""
import os

import httpx

METRICS_URL = os.getenv("METRICS_URL", "http://127.0.0.1:8000/api/v1/models/metrics")
TIMEOUT_SEGUNDOS = 5.0


def consultar_metricas(transporte: httpx.BaseTransport | None = None) -> dict | None:
    """Devuelve las métricas reales, o None si no se pueden obtener."""
    try:
        with httpx.Client(
            timeout=TIMEOUT_SEGUNDOS, transport=transporte, trust_env=False
        ) as cliente:
            respuesta = cliente.get(METRICS_URL)
        respuesta.raise_for_status()
        datos = respuesta.json()
        return {
            "exactitud": datos["final_test"]["accuracy"],
            "error_medio": datos["final_test"]["mae"],
            "linea_base": datos["baseline"]["accuracy"],
            "resenas_prueba": datos["test_size"],
        }
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None
