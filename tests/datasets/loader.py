from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DATASETS_DIR = Path(__file__).resolve().parent


def load_dataset(filename: str) -> dict[str, Any]:
    """Load structured test dataset JSON from tests/datasets/."""
    path = DATASETS_DIR / filename
    return json.loads(path.read_text(encoding="utf-8"))
