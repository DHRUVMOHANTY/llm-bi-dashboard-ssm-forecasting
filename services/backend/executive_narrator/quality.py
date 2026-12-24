"""
Phase 45C — narration quality gates.

A deterministic linter that scores how "human" a piece of narration reads and flags the tells of
generated BI text. It is the SAME gate for both narrators: the deterministic voice self-checks
against it (and repairs), and the future Claude voice must pass it before its output is accepted.

It judges PROSE, never reasoning. It never reads the data, never re-computes a number, never
questions a governed fact — it only asks: does this sentence sound like an analyst, or like a
report generator?
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# The tells of generated BI copy. Each is a phrase a real analyst would never write.
BI_CLICHES: tuple[str, ...] = (
    "the dataset shows", "the data shows", "the data indicates", "the analysis indicates",
    "the analysis shows", "across the analysed period", "over the analysed period",
    "across the analyzed period", "during the analysed period", "the metric moved",
    "the metric increased", "the metric decreased", "it can be observed",
    "it can be seen", "it is observed", "it is evident that", "it should be noted",
    "as can be seen", "the following", "in conclusion", "to summarize", "to summarise",
    "this report", "this analysis", "based on the data", "the figures show",
    "as shown above", "as mentioned", "in summary,", "overall,", "moving forward,",
)

# Hedge/empty filler that pads without adding meaning.
FILLER: tuple[str, ...] = (
    "it is important to note", "needless to say", "as a matter of fact",
    "at the end of the day", "when all is said and done",
)

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")
_WORD = re.compile(r"[A-Za-z][A-Za-z'%-]*")
_NUM = re.compile(r"-?\d[\d,]*\.?\d*%?")


@dataclass
class Violation:
    code: str
    detail: str


@dataclass
class QualityReport:
    violations: list[Violation] = field(default_factory=list)
    sentence_count: int = 0

    @property
    def ok(self) -> bool:
        return not self.violations

    @property
    def score(self) -> float:
        """0..100 — 100 is clean. Each violation costs; floor at 0."""
        return max(0.0, 100.0 - 18.0 * len(self.violations))

    def codes(self) -> list[str]:
        return [v.code for v in self.violations]


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT_SPLIT.split((text or "").strip()) if s.strip()]


def lint(text: str, *, headline: str | None = None, kpi_names: tuple[str, ...] = ()) -> QualityReport:
    """Score one block of narration. `headline` and `kpi_names` let the gate catch the most common
    generated-text tells: parroting the headline back, and naming the same KPI in every sentence."""
    rep = QualityReport()
    low = (text or "").lower()
    sents = _sentences(text)
    rep.sentence_count = len(sents)
    if not sents:
        return rep

    # 1 — BI clichés / filler.
    for phrase in BI_CLICHES + FILLER:
        if phrase in low:
            rep.violations.append(Violation("cliche", f"uses BI cliché: '{phrase}'"))

    # 2 — Repeats the headline almost verbatim (parroting).
    if headline:
        h = re.sub(r"\s+", " ", headline.strip().lower()).rstrip(".")
        if h and len(h) > 12:
            for s in sents:
                sl = re.sub(r"\s+", " ", s.lower()).rstrip(".")
                if h in sl or _overlap(h, sl) >= 0.85:
                    rep.violations.append(Violation("repeats_headline", "restates the headline"))
                    break

    # 3 — Every sentence opens with a metric/number (the classic generated cadence).
    metric_starts = sum(1 for s in sents if _starts_with_metric(s, kpi_names))
    if len(sents) >= 2 and metric_starts == len(sents):
        rep.violations.append(Violation("metric_openers", "every sentence opens with a metric"))

    # 4 — The same KPI name named in (nearly) every sentence.
    for kpi in kpi_names:
        k = kpi.lower()
        if not k:
            continue
        named = sum(1 for s in sents if k in s.lower())
        if len(sents) >= 3 and named >= len(sents):
            rep.violations.append(Violation("kpi_repetition", f"names '{kpi}' in every sentence"))

    # 5 — The same number repeated (a human states a figure once, then reasons about it).
    nums = _NUM.findall(text)
    norm = [n.rstrip("%").replace(",", "") for n in nums if n.rstrip("%").replace(",", "")]
    for n in set(norm):
        if norm.count(n) >= 3:
            rep.violations.append(Violation("number_repetition", f"repeats the figure '{n}'"))

    # 6 — Adjacent sentences that say the same thing (no new thought).
    for a, b in zip(sents, sents[1:]):
        if _overlap(a.lower(), b.lower()) >= 0.7:
            rep.violations.append(Violation("no_new_thought", "consecutive sentences repeat an idea"))
            break

    return rep


def _starts_with_metric(sentence: str, kpi_names: tuple[str, ...]) -> bool:
    s = sentence.strip()
    if _NUM.match(s):
        return True
    head = " ".join(s.split()[:3]).lower()
    return any(k.lower() and k.lower() in head for k in kpi_names)


def _overlap(a: str, b: str) -> float:
    """Jaccard over content words — cheap 'are these saying the same thing' check."""
    wa = {w.lower() for w in _WORD.findall(a) if len(w) > 3}
    wb = {w.lower() for w in _WORD.findall(b) if len(w) > 3}
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa | wb)


def passes(text: str, *, headline: str | None = None, kpi_names: tuple[str, ...] = (),
           min_score: float = 82.0) -> bool:
    return lint(text, headline=headline, kpi_names=kpi_names).score >= min_score
