"""
Phase 27 S1 — Analysis Planner contracts.

These models are the platform's *investigation plan* — the deterministic reasoning step
that sits between prompt understanding (intent_engine / dashboard_intelligence) and
artifact generation (dashboard / presentation / memo). They answer "what is the analysis
question, what evidence proves it, and which findings deserve attention" BEFORE any chart
is drawn.

Nothing here recomputes analytics. The planner reads an existing AnalyticsBundle (findings,
insights, forecasts) and a SemanticModel (what is answerable) and emits a structured plan.
Every field is deterministically derived and records its provenance for explainability.

Vocabulary shared across the phase:
  evidence_kind ∈ {trend, contribution, concentration, forecast, comparison, variance,
                   composition} — the analytical shape of the evidence, which Slice 6 maps
                   to a concrete chart type (trend→line, concentration→pareto, …).
  mode ∈ {diagnose, explain, forecast, compare, monitor, explore} — the analytical posture
                   the prompt (or, with no prompt, the data) calls for.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

# The analytical shape of a piece of evidence. Slice 6 maps each to a chart type.
EVIDENCE_KINDS = (
    "trend",          # change over time            → line
    "contribution",   # parts of a whole / by dim   → bar
    "concentration",  # how concentrated / skewed   → pareto
    "forecast",       # projection forward          → forecast chart
    "comparison",     # ranked across a dimension   → ranked bar
    "variance",       # deviation / anomaly / risk  → variance chart
    "composition",    # mix / share                 → stacked bar
)

# The analytical posture an objective takes.
ANALYSIS_MODES = ("diagnose", "explain", "forecast", "compare", "monitor", "explore")


class AnalysisObjective(BaseModel):
    """The single sentence the whole investigation serves, plus its structured reading.

    `statement` is executive-readable ("Diagnose why Revenue growth is slowing and isolate
    the drivers."). `mode` and `primary_theme` are the machine-readable drivers the planner
    and downstream surfaces key off.
    """
    statement: str
    mode: str = "monitor"                     # diagnose | explain | forecast | compare | monitor | explore
    primary_theme: str = "revenue"            # dominant DashboardTheme value
    secondary_themes: list[str] = Field(default_factory=list)
    archetype_hint: str | None = None         # narrative archetype the prompt/data implies
    prompt_driven: bool = False               # True when a real prompt set the objective
    matched: dict[str, str] = Field(default_factory=dict)  # field → trigger token (explainability)


class PlanControls(BaseModel):
    """Explicit AI Studio semantic-control selections that materially reweight the plan.

    These are *deliberate user choices*, not lexicon inference from free text — so they carry
    more authority than the prompt. Selecting "Risk" guarantees downside questions lead;
    selecting "Forecast + Growth" guarantees those investigations come first. Every field is
    optional; an empty PlanControls is a no-op (the plan reads purely from prompt + data).
    """
    mode: str | None = None                   # objective mode override (diagnose|forecast|…)
    emphasis_themes: list[str] = Field(default_factory=list)   # explicitly selected DashboardTheme values
    risk_growth: str | None = None            # "risk" | "growth" lean
    archetype: str | None = None              # selected narrative archetype
    focus_measures: list[str] = Field(default_factory=list)    # pin evidence to these measures
    focus_dimensions: list[str] = Field(default_factory=list)  # pin evidence to these dimensions


class BusinessQuestion(BaseModel):
    """One question the analysis must answer — the unit of investigation.

    A question is *answerable* only when the SemanticModel can supply the evidence it needs;
    unanswerable questions are retained (so the plan can show what the prompt asked but the
    data can't address) but never spawn evidence or charts.
    """
    id: str
    text: str                                 # "Is customer growth slowing?"
    theme: str                                # originating DashboardTheme value
    evidence_kind: str                        # the shape of evidence that answers it
    priority: float = 0.0                     # 0–100 composite (executive weight × intent × evidence)
    rationale: str = ""                       # why this question matters now (data-grounded)
    answerable: bool = False                  # model can supply the required evidence
    intent_requested: bool = False            # the prompt explicitly asked for this theme
    emphasized: bool = False                  # a Studio control explicitly emphasized this theme
    impact: float = 0.0                       # data-driven urgency (strongest theme finding) — sort tie-break (S4)
    finding_columns: list[str] = Field(default_factory=list)  # findings bearing on the answer


class Hypothesis(BaseModel):
    """A testable claim attached to a question, scored against the bundle's findings.

    status ∈ {supported, refuted, untested}: `supported` when a finding moves in the claimed
    direction, `refuted` when one moves against it, `untested` when no finding bears on it.
    """
    id: str
    question_id: str
    statement: str
    direction: str = "neutral"                # positive | negative | neutral
    status: str = "untested"                  # supported | refuted | untested
    supported_by: list[str] = Field(default_factory=list)   # finding columns that bear on it


class ChartSelection(BaseModel):
    """The chart that proves a piece of evidence (Slice 6).

    `chart_type` is the *analytical intent* (line / bar / pareto / ranked_bar / forecast /
    variance / stacked_bar) — chosen to support the conclusion, never because a dimension
    exists. `render_type` is the safe, actually-renderable type the builder draws, with
    `orientation` / `sort` / `limit` styling so a pareto or ranked bar renders correctly even
    though the renderer has no dedicated type for them.
    """
    chart_type: str                          # semantic intent
    render_type: str                         # safe renderer enum (line|bar|area|stacked_bar|donut|forecast)
    orientation: str = "vertical"            # vertical | horizontal
    sort: str | None = None                  # asc | desc
    limit: int | None = None                 # top-N cap (concentration / ranked / variance)
    time_based: bool = False
    rationale: str = ""                       # why this chart supports the conclusion


class EvidenceRequirement(BaseModel):
    """What must be shown to answer a question (Slice 3: a question yields a *set* of these).

    Each requirement binds an evidence shape to a concrete measure / dimension from the model.
    `role` distinguishes the question's headline evidence (`primary`) from the complementary
    pieces that complete the analysis (`supporting`). `chart_type` + `chart` are filled by
    Slice 6. A requirement is only ever emitted when the model can actually supply it — no
    chart is requested that the data cannot answer.
    """
    id: str
    question_id: str
    description: str                          # "Customer count trend over time"
    evidence_kind: str
    role: str = "primary"                    # primary | supporting (S3)
    measure: str | None = None
    dimension: str | None = None
    time_based: bool = False
    chart_type: str | None = None            # semantic chart intent — filled by Slice 6
    chart: ChartSelection | None = None      # full chart selection (render hints) — filled by Slice 6
    priority: float = 0.0                    # inherits its question's priority

    def signature(self) -> tuple:
        """Identity for chart de-duplication: same shape+binding ⇒ same chart."""
        return (self.evidence_kind, self.measure, self.dimension, self.time_based)


class InvestigationPath(BaseModel):
    """An ordered line of inquiry — the questions for one theme, sequenced into analytical
    steps a senior analyst would follow (establish → decompose → test → project)."""
    id: str
    theme: str
    title: str
    question_ids: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)   # human-readable ordered steps


class ExecutiveBriefing(BaseModel):
    """The senior-analyst narrative that opens the analysis (Slice 7).

    A SCQA-shaped synthesis of the prioritized insights and recommendations — what a partner
    writes at the top of a findings page. In autonomous mode (no prompt) this is the spine that
    makes the output read as an intentional review rather than an autogenerated dump.
    """
    headline: str                            # the single most important message
    situation: str                           # the overall state of the business
    complication: str                        # the principal tension / risk / watch-item
    outlook: str                             # the forward view (forecast-informed)
    priorities: list[str] = Field(default_factory=list)   # the top recommended actions
    autonomous: bool = False                 # produced from data alone (no prompt)
    business_context: dict | None = None     # Phase 65B — additive, read-only authored context


class AnalysisPlan(BaseModel):
    """The complete investigation plan — the output of Slice 1.

    Consumed by the evidence engine (S3), insight prioritization (S4), recommendation
    engine (S5), visual matching (S6), and autonomous mode (S7). It is the deterministic
    'what to investigate and why' that makes the platform reason like an analyst rather
    than dump KPIs.
    """
    objective: AnalysisObjective
    business_questions: list[BusinessQuestion] = Field(default_factory=list)
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    investigation_paths: list[InvestigationPath] = Field(default_factory=list)
    required_evidence: list[EvidenceRequirement] = Field(default_factory=list)
    prioritized_insights: list = Field(default_factory=list)   # list[PrioritizedInsight], ranked (S4)
    recommendations: list = Field(default_factory=list)        # list[Recommendation], rank-ordered (S5)
    briefing: ExecutiveBriefing | None = None                  # executive narrative (S7)
    priority_score: float = 0.0              # 0–100: the value of this investigation overall

    # explainability / provenance
    source_name: str = ""
    prompt: str = ""
    prompt_driven: bool = False
    autonomous: bool = False                  # True when produced from data alone (no prompt) (S7)

    # ── convenience accessors ────────────────────────────────────────────────────
    def answerable_questions(self) -> list[BusinessQuestion]:
        """Questions the model can actually answer, highest priority first."""
        return [q for q in self.business_questions if q.answerable]

    def top_question(self) -> BusinessQuestion | None:
        ans = self.answerable_questions()
        return ans[0] if ans else (self.business_questions[0] if self.business_questions else None)

    def lead_insight(self):
        """The single most important insight (rank 1), or None — what leadership sees first (S4)."""
        return self.prioritized_insights[0] if self.prioritized_insights else None

    def evidence_for(self, question_id: str) -> list[EvidenceRequirement]:
        return [e for e in self.required_evidence if e.question_id == question_id]

    def distinct_evidence(self) -> list[EvidenceRequirement]:
        """The de-duplicated evidence set — the actual charts to draw. Multiple questions can
        require the same evidence (e.g. a Revenue trend answers both the revenue and growth
        lines); this collapses them to one chart per signature, highest-priority owner first,
        so every rendered chart justifies its existence (Slice 3)."""
        seen: set = set()
        out: list[EvidenceRequirement] = []
        for e in sorted(self.required_evidence,
                        key=lambda e: (e.role != "primary", -e.priority, e.id)):
            sig = e.signature()
            if sig not in seen:
                seen.add(sig)
                out.append(e)
        return out
