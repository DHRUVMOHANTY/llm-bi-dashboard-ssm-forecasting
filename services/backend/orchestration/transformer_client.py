from typing import Any

import httpx
from config import get_settings

_settings = get_settings()
_TIMEOUT = httpx.Timeout(60.0)
_GENERATE_TIMEOUT = httpx.Timeout(120.0)


async def analyze(
    dataset_sample: list[dict],
    prompt: str,
    analysis_type: str = "general",
) -> dict[str, Any]:
    payload = {
        "dataset_sample": dataset_sample,
        "prompt": prompt,
        "analysis_type": analysis_type,
    }
    async with httpx.AsyncClient(base_url=_settings.transformer_url, timeout=_TIMEOUT) as client:
        response = await client.post("/analyze", json=payload)
        response.raise_for_status()
        return response.json()


async def generate_text(
    task_id: str,
    prompt: str,
    max_new_tokens: int = 80,
    task_type: str = "general",
) -> dict[str, Any]:
    """
    Call the transformer's focused text generation endpoint.
    Used by the schema assembler to fill in natural-language fields.
    """
    payload = {
        "task_id": task_id,
        "prompt": prompt,
        "max_new_tokens": max_new_tokens,
        "task_type": task_type,
    }
    async with httpx.AsyncClient(
        base_url=_settings.transformer_url, timeout=_GENERATE_TIMEOUT
    ) as client:
        response = await client.post("/generate/text", json=payload)
        response.raise_for_status()
        return response.json()


async def health_check() -> dict[str, Any]:
    async with httpx.AsyncClient(
        base_url=_settings.transformer_url, timeout=httpx.Timeout(5.0)
    ) as client:
        response = await client.get("/health")
        response.raise_for_status()
        return response.json()
