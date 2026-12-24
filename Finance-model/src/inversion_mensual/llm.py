"""Abogado del diablo con LLM. Opina en el informe, pero nunca fija ni cambia la orden.

La decisión llega congelada y este módulo solo devuelve texto. El dosier se construye con
números del sistema, no con texto externo, para no dar vía a instrucciones incrustadas.
"""

from __future__ import annotations

import os
from collections.abc import Callable

import requests

from .config import LlmConfig
from .decision import Decision

Backend = Callable[[str], str]

PROMPT = """Eres el abogado del diablo de un inversor particular a largo plazo.
El sistema ya ha tomado una decisión y tú no puedes cambiarla ni proponer cifras.
Con el dosier de abajo, responde en español y en menos de 200 palabras:
1. La razón más sólida para no hacer esta compra.
2. Qué dato concreto, si cambiara, invalidaría la tesis.
3. Qué riesgo no recoge ninguna de las métricas del dosier.
No inventes datos. Si algo no está en el dosier, dilo.

DOSIER
{dossier}
"""


def build_dossier(decision: Decision) -> str:
    lines = [
        f"Fecha: {decision.date.date()}",
        f"Régimen macro: {decision.regime.label}",
        f"Ánimo de mercado: {decision.mood.label}",
    ]
    for order in decision.orders:
        lines.append(f"Compra: {order.shares} × {order.ticker} a {order.price:.2f} € "
                     f"({order.reason}; coste {order.cost_pct:.2%})")
        if not decision.ranking.empty and order.ticker in decision.ranking.index:
            row = decision.ranking.loc[order.ticker]
            lines.append(f"Sector: {row['sector']}; valor z={row['value_z']:.2f}; "
                         f"calidad z={row['quality_z']:.2f}; score={row['score']:.2f}")
    return "\n".join(lines)


def anthropic_backend(cfg: LlmConfig) -> Backend:
    def call(prompt: str) -> str:
        response = requests.post(
            "https://api.anthropic.com/v1/messages", timeout=120,
            headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"],
                     "anthropic-version": "2023-06-01"},
            json={"model": cfg.model, "max_tokens": cfg.max_tokens,
                  "messages": [{"role": "user", "content": prompt}]},
        )
        response.raise_for_status()
        return "".join(b.get("text", "") for b in response.json()["content"])
    return call


def ollama_backend(cfg: LlmConfig) -> Backend:
    def call(prompt: str) -> str:
        response = requests.post(
            "http://localhost:11434/api/generate", timeout=600,
            json={"model": cfg.model, "prompt": prompt, "stream": False},
        )
        response.raise_for_status()
        return response.json()["response"]
    return call


def get_backend(cfg: LlmConfig) -> Backend | None:
    if cfg.backend == "none":
        return None
    if not cfg.model:
        raise ValueError("Indica llm.model en la configuración")
    factories = {"anthropic": anthropic_backend, "ollama": ollama_backend}
    if cfg.backend not in factories:
        raise ValueError(f"Backend desconocido: {cfg.backend}")
    return factories[cfg.backend](cfg)


def devils_advocate(decision: Decision, backend: Backend | None) -> str | None:
    """Devuelve el contraargumento. Un fallo del LLM nunca bloquea la decisión."""
    if backend is None or not decision.orders:
        return None
    try:
        return backend(PROMPT.format(dossier=build_dossier(decision)))
    except (requests.RequestException, KeyError) as error:
        return f"No se pudo consultar el LLM: {error}"
