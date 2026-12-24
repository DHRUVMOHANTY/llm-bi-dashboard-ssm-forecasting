"""
File-backed connector (CSV / Excel / JSON). Presents a flat file as a *single
logical table* through the same :class:`Connector` contract, so the rest of the
platform treats an uploaded spreadsheet and a Snowflake table identically.

Reuses the existing ``dataset_parser`` so file parsing behaviour stays in one
place. The "table name" is the file stem; relationships are absent (a single
table has no joins) but the seam exists for multi-sheet Excel later.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from dataset_parser.parser import parse_file

from .base import Connector
from .errors import ConnectionFailedError, IntrospectionError
from .models import (
    ColumnDescriptor,
    ConnectionConfig,
    SourceKind,
    TableDescriptor,
)
from .type_normalizer import normalize_pandas_dtype


class FileConnector(Connector):
    """CSV/Excel/JSON → one normalized table."""

    def __init__(self, config: ConnectionConfig):
        super().__init__(config)
        if not config.file_path:
            raise ConnectionFailedError("FileConnector requires config.file_path")
        self._df: pd.DataFrame | None = None

    @property
    def _path(self) -> Path:
        return Path(self.config.file_path)  # type: ignore[arg-type]

    def _load(self) -> pd.DataFrame:
        if self._df is None:
            if not self._path.exists():
                raise ConnectionFailedError(f"File not found: {self._path}")
            try:
                self._df = parse_file(self._path.read_bytes(), self._path.name)
            except Exception as exc:  # parser raises ValueError on bad files
                raise IntrospectionError(f"Could not parse {self._path.name}: {exc}") from exc
        return self._df

    def test_connection(self) -> bool:
        return self._path.exists()

    def load_table(self, name: str | None = None) -> pd.DataFrame:
        """Return the full table as a DataFrame — used by the runtime engine to
        execute plans in-process (file sources have no SQL backend)."""
        return self._load()

    def list_tables(self) -> list[str]:
        return [self._table_name()]

    def describe_table(self, name: str, sample_size: int | None = None) -> TableDescriptor:
        sample_size = sample_size or self.default_sample_size
        df = self._load()
        head = df.head(sample_size)
        columns = [self._column(df, col, head) for col in df.columns]
        return TableDescriptor(
            name=self._table_name(),
            schema_name=None,
            kind="table",
            row_count=int(len(df)),
            columns=columns,
            primary_keys=[],
            foreign_keys=[],
            sample_rows=head.where(pd.notna(head), None).to_dict(orient="records"),
        )

    def _column(self, df: pd.DataFrame, col: str, head: pd.DataFrame) -> ColumnDescriptor:
        series = df[col]
        sample_non_null = head[col].dropna()
        null_fraction = float(head[col].isna().mean()) if len(head) else None
        return ColumnDescriptor(
            name=str(col),
            raw_type=str(series.dtype),
            normalized_type=normalize_pandas_dtype(series),
            nullable=bool(series.isna().any()),
            primary_key=False,
            sample_values=[_json_safe(v) for v in sample_non_null.head(10).tolist()],
            null_fraction=round(null_fraction, 4) if null_fraction is not None else None,
            distinct_in_sample=int(sample_non_null.nunique()),
        )

    def _table_name(self) -> str:
        return self._path.stem or "data"


def _json_safe(v):
    """Convert numpy scalars to plain Python for JSON serialization."""
    if hasattr(v, "item"):
        try:
            return v.item()
        except Exception:
            return v
    return v
