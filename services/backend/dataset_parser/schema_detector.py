from typing import Any

import pandas as pd


def detect_schema(df: pd.DataFrame) -> list[dict[str, Any]]:
    columns = []
    for col in df.columns:
        series = df[col].dropna()
        dtype = _infer_dtype(series)
        entry: dict[str, Any] = {
            "name": col,
            "dtype": dtype,
            "null_count": int(df[col].isna().sum()),
            "unique_count": int(series.nunique()),
            "sample_values": [
                v.isoformat() if hasattr(v, "isoformat") else v
                for v in series.head(5).tolist()
            ],
        }
        if dtype == "numeric" and len(series):
            entry["min"] = float(series.min())
            entry["max"] = float(series.max())
            entry["mean"] = round(float(series.mean()), 4)
        columns.append(entry)
    return columns


def _infer_dtype(series: pd.Series) -> str:
    if pd.api.types.is_datetime64_any_dtype(series):
        return "temporal"
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    if series.dtype == object and len(series):
        # Lenient check: accept the column as temporal if ≥50% of the sample parses.
        # Using errors="raise" was too strict — a single malformed value (e.g. "N/A")
        # caused entire date columns to be mis-classified as categorical.
        sample = series.dropna().head(20)
        if len(sample) > 0:
            parsed = pd.to_datetime(sample, errors="coerce")
            if parsed.notna().mean() >= 0.5:
                return "temporal"
    return "categorical"
