"""Intent engine — deterministic free-text generation prompt → CommunicationIntent."""
from .models import CommunicationIntent
from .parser import parse_communication_intent

__all__ = ["CommunicationIntent", "parse_communication_intent"]
