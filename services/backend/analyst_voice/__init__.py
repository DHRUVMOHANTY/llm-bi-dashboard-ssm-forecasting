"""Analyst voice — grounded, human prose for computed changes (model-agnostic VoiceWriter)."""
from .voice import (
    Change,
    DeterministicVoiceWriter,
    VoiceWriter,
    default_voice,
    headline,
    sentence,
)

__all__ = [
    "Change", "VoiceWriter", "DeterministicVoiceWriter", "default_voice",
    "headline", "sentence",
]
