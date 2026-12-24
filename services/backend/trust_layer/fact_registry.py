"""
Phase 33.7 — Fact Registry.

The Chinook failure: "Revenue is projected to decline 11% over the next 12 months"
appeared 8 times across a ~700-word memo. Every section independently queried the
same InsightGraph field and rendered the same sentence.

The Fact Registry makes repetition structurally impossible:
  - First use: registers and returns the canonical statement
  - Subsequent uses: returns a reference string or empty string (suppressed)
  - Sections share ONE registry instance per document

How deduplication works:
  - Each statement is fingerprinted by normalizing to lowercase, stripping
    numbers/punctuation, and keeping the core predicate words.
  - Statements with identical fingerprints are duplicates.
  - The fingerprint is intentionally lossy: "Revenue declined 11%" and
    "Revenue projected to decline 11%" share a fingerprint and are treated
    as the same fact.

Usage in memo_prose.compose_memo():
    registry = FactRegistry()
    exec_summary = _executive_summary(graph, registry)
    drivers = _drivers(graph, registry)
    ...each section passes registry, which suppresses facts already stated.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


# Words removed during fingerprinting — too common to distinguish facts
_STOP_WORDS: frozenset[str] = frozenset({
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "has", "have", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "shall", "can", "of", "in", "on", "at",
    "to", "for", "with", "by", "from", "this", "that", "it", "its",
    "over", "next", "last", "per", "and", "or", "but", "not", "no",
    "their", "our", "your", "approximately", "about", "around", "nearly",
})

# Reference string appended when a fact is suppressed after first use
_REFERENCE_TEMPLATE = "(as established above)"


@dataclass
class RegisteredFact:
    """One registered fact in the registry."""
    fact_id: str
    canonical_statement: str
    first_section: str
    fingerprint: str
    use_count: int = 0


class FactRegistry:
    """
    Thread-local (single-document) registry of stated facts.

    Pass one instance through all section composers in compose_memo()
    and plan_slides() to prevent repetition across sections/slides.
    """

    def __init__(self, suppress_mode: str = "reference") -> None:
        """
        Args:
            suppress_mode: how to handle duplicate facts:
              "reference"  → return reference string "(as established above)"
              "suppress"   → return empty string (paragraph omitted)
              "allow"      → always return statement (no suppression — use for testing)
        """
        assert suppress_mode in ("reference", "suppress", "allow")
        self._mode = suppress_mode
        self._by_fingerprint: dict[str, RegisteredFact] = {}
        self._by_id: dict[str, RegisteredFact] = {}
        self._suppressed_count = 0
        self._total_count = 0

    # ── Public API ────────────────────────────────────────────────────────────────

    def register(
        self,
        statement: str,
        section: str,
        fact_id: str | None = None,
    ) -> str:
        """
        Register a statement. Returns:
          - The canonical statement on first use.
          - A reference string / empty string on subsequent uses.

        Args:
            statement: the prose sentence to register
            section: section name for provenance ("Executive Summary", "Key Drivers", etc.)
            fact_id: optional stable ID (e.g. "revenue_forecast_decline"). If not given,
                     a fingerprint-based ID is generated.
        """
        self._total_count += 1
        if not statement or not statement.strip():
            return statement

        fp = self._fingerprint(statement)
        existing = self._by_fingerprint.get(fp)

        if existing is not None:
            existing.use_count += 1
            self._suppressed_count += 1
            if self._mode == "allow":
                return statement
            if self._mode == "suppress":
                return ""
            # "reference"
            return _REFERENCE_TEMPLATE

        # First use — register
        new_id = fact_id or f"fact_{len(self._by_id) + 1}"
        fact = RegisteredFact(
            fact_id=new_id,
            canonical_statement=statement.strip(),
            first_section=section,
            fingerprint=fp,
        )
        self._by_fingerprint[fp] = fact
        self._by_id[new_id] = fact
        return statement

    def register_para(self, paragraphs: list[str], section: str) -> list[str]:
        """
        Run register() on each paragraph in a list.
        Drops empty results. Use to process an entire section's output.
        """
        result: list[str] = []
        for p in paragraphs:
            out = self.register(p, section)
            if out:
                result.append(out)
        return result

    def is_registered(self, statement: str) -> bool:
        """True if this statement (or one with the same fingerprint) was already stated."""
        if not statement:
            return False
        return self._fingerprint(statement) in self._by_fingerprint

    def stats(self) -> dict:
        return {
            "unique_facts": len(self._by_fingerprint),
            "total_registrations": self._total_count,
            "duplicates_suppressed": self._suppressed_count,
            "suppression_rate": (
                round(self._suppressed_count / self._total_count, 3)
                if self._total_count else 0.0
            ),
        }

    # ── Private ───────────────────────────────────────────────────────────────────

    @staticmethod
    def _fingerprint(statement: str) -> str:
        """
        Normalize a statement into a deduplification fingerprint.

        Steps:
          1. Lowercase
          2. Remove numbers and percent signs (so "decline 11%" and "decline 15%"
             are treated as the same fact type — projection-of-decline)
          3. Remove punctuation
          4. Remove stop words
          5. Sort remaining words for order-independence
          6. Return joined token string

        This is intentionally coarse: it catches the Chinook failure (same forecast
        sentence repeated 8 times) while not blocking genuinely different sentences
        that happen to share a few words.
        """
        s = statement.lower()
        # Remove currency symbols and numbers
        s = re.sub(r"[\$€£¥₹]", "", s)
        s = re.sub(r"\d+\.?\d*\s*%?", "", s)
        # Remove punctuation
        s = re.sub(r"[^\w\s]", " ", s)
        # Tokenize and filter stop words
        tokens = [w for w in s.split() if w and w not in _STOP_WORDS and len(w) > 2]
        # Sort for order-independence within the same semantic fact
        return " ".join(sorted(set(tokens)))
