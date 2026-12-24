"""
Main semantic parser orchestrator.
Entry point: run_semantic_parse(df, columns_metadata, dataset_id) → SemanticMetadata

Designed to be called:
  - Directly by the Phase 9c transformer input builder (no HTTP round-trip)
  - Via GET /api/datasets/{id}/semantic endpoint (wrapped by datasets.py)

Pure Python + pandas. No ML, no network calls. Target: <200ms on typical CSVs.
"""

from __future__ import annotations
from typing import Any

import pandas as pd

from semantic_parser.models import SemanticMetadata
from semantic_parser.preprocessor import preprocess_dataframe
from semantic_parser.measure_detector import detect_measures, detect_industry
from semantic_parser.dimension_detector import detect_dimensions
from semantic_parser.time_series_detector import detect_time_series, detect_forecast_candidates
from semantic_parser.viz_recommender import recommend_visualizations, _correlation_pairs
from semantic_parser.narrative_signals import extract_narrative_signals


def run_semantic_parse(
    df: pd.DataFrame,
    columns_metadata: list[dict[str, Any]],
    dataset_id: str | None = None,
) -> SemanticMetadata:
    """
    Full semantic parse pipeline.
    Returns a typed SemanticMetadata instance ready for the transformer context builder.
    """
    # 0. Normalize: strip timezones, reclassify hidden date columns, sample if large
    df, columns_metadata = preprocess_dataframe(df, columns_metadata)

    # 1. Measures + KPI ranking
    measures, kpi_columns = detect_measures(df, columns_metadata)

    # 2. Dimensions
    dimensions = detect_dimensions(df, columns_metadata)

    # 3. Time-series profile
    ts_profile = detect_time_series(df, columns_metadata)

    # 4. Forecast candidates
    forecast_candidates = detect_forecast_candidates(
        df, columns_metadata, ts_profile, kpi_columns
    )

    # 5. Pairwise correlations (needed by both viz recommender and narrative signals)
    correlations = _correlation_pairs(df, measures)

    # 6. Visualization recommendations
    viz_recs = recommend_visualizations(df, measures, dimensions, ts_profile, columns_metadata)

    # 7. Narrative signals
    narrative = extract_narrative_signals(df, measures, ts_profile, correlations)

    # 8. Industry hint
    industry_hint = detect_industry(columns_metadata)

    return SemanticMetadata(
        dataset_id=dataset_id,
        row_count=len(df),
        column_count=len(df.columns),
        measures=measures,
        dimensions=dimensions,
        time_series=ts_profile,
        kpi_candidates=kpi_columns,
        forecast_candidates=forecast_candidates,
        viz_recommendations=viz_recs,
        correlations=correlations,
        narrative_signals=narrative,
        industry_hint=industry_hint,
    )
