import io
import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

# Hard cap: random-sample files beyond this row count before any further processing.
# The semantic preprocessor applies a tighter 500K temporal-aware sample later.
_HARD_ROW_CAP = 1_000_000


def parse_file(file_content: bytes, filename: str) -> pd.DataFrame:
    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(io.BytesIO(file_content))
    elif suffix in (".xlsx", ".xls"):
        df = pd.read_excel(io.BytesIO(file_content))
    elif suffix == ".json":
        df = pd.read_json(io.BytesIO(file_content))
    else:
        raise ValueError(f"Unsupported file type: {suffix!r}. Use CSV, Excel, or JSON.")

    if len(df) > _HARD_ROW_CAP:
        logger.warning(
            "File %r has %d rows — hard-capping to %d via random sample",
            filename, len(df), _HARD_ROW_CAP,
        )
        df = df.sample(_HARD_ROW_CAP, random_state=42).reset_index(drop=True)

    return df


def get_file_type(filename: str) -> str:
    mapping = {".csv": "csv", ".xlsx": "excel", ".xls": "excel", ".json": "json"}
    return mapping.get(Path(filename).suffix.lower(), "unknown")
