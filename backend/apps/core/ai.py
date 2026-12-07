"""Chamada ao Claude (Anthropic) que devolve JSON validado por um esquema.

Qualquer falha (sem chave, erro de rede, recusa, resposta inválida) devolve None,
para quem chama poder usar as regras locais como alternativa.
"""

import json
import logging

import anthropic
from django.conf import settings

logger = logging.getLogger("featurehub")


def enabled() -> bool:
    return bool(settings.ANTHROPIC_API_KEY)


def model_name() -> str:
    return settings.ANTHROPIC_MODEL


def ask_json(system: str, prompt: str, schema: dict) -> dict | None:
    if not enabled():
        return None
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY, timeout=30, max_retries=1)
    try:
        response = client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=4000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        )
    except anthropic.APIError as error:
        logger.warning("IA indisponível: %s", error)
        return None
    if response.stop_reason != "end_turn":
        logger.warning("IA sem resposta completa: %s", response.stop_reason)
        return None
    text = next((b.text for b in response.content if b.type == "text"), "")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        logger.warning("IA devolveu JSON inválido")
        return None
