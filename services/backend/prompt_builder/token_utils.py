"""
Token counting and prompt compression utilities.
Uses character-based approximation (1 token ≈ 4 chars) to avoid a tokenizer
dependency in the backend. Accuracy is within ±15% for English prose — sufficient
for budget enforcement. Exact counts are computed by the transformer at inference time.
"""

from __future__ import annotations

_CHARS_PER_TOKEN = 4  # conservative estimate for English BI text


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // _CHARS_PER_TOKEN)


def truncate_to_budget(text: str, token_budget: int) -> str:
    """Hard-truncate a string to fit within a token budget."""
    char_limit = token_budget * _CHARS_PER_TOKEN
    if len(text) <= char_limit:
        return text
    return text[:char_limit - 3] + "..."


def compress_list(items: list[str], max_items: int = 5, sep: str = ", ") -> str:
    """Join a list, capping at max_items and appending a count if truncated."""
    if len(items) <= max_items:
        return sep.join(items)
    shown = sep.join(items[:max_items])
    return f"{shown} (+{len(items) - max_items} more)"


def format_number(value: float) -> str:
    """Human-readable number: 1234567 → '1.23M', 84325 → '84.3K'."""
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.2f}M"
    if abs(value) >= 1_000:
        return f"{value / 1_000:.1f}K"
    if isinstance(value, float) and value != int(value):
        return f"{value:.2f}"
    return str(int(value))
