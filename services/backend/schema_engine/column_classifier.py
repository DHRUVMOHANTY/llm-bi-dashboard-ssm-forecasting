from typing import Any


def classify_columns(columns_metadata: list[dict[str, Any]]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {"numeric": [], "categorical": [], "temporal": []}
    for col in columns_metadata:
        bucket = col.get("dtype", "categorical")
        result.setdefault(bucket, []).append(col["name"])
    return result


def find_time_series_candidates(columns_metadata: list[dict[str, Any]]) -> list[str]:
    return [c["name"] for c in columns_metadata if c.get("dtype") == "numeric"]


def find_date_column(columns_metadata: list[dict[str, Any]]) -> str | None:
    for col in columns_metadata:
        if col.get("dtype") == "temporal":
            return col["name"]
    return None
