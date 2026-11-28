"""Load Egyptian Arabic & Franco-Arabic sentiment dataset splits (4 classes including sarcasm)."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

FILES = {
    "train": "train_400.csv",
    "validation": "val_400.csv",
    "test": "test_400.csv",
}

LABELS = ["negative", "neutral", "positive", "sarcasm"]
LABEL2ID = {name: i for i, name in enumerate(LABELS)}


@dataclass(frozen=True)
class Example:
    text: str
    label: str  # one of LABELS


def download(folder: str | Path = "dataset") -> Path:
    """Verify that the local dataset folder exists."""
    folder = Path(folder)
    if not folder.exists():
        raise FileNotFoundError(f"Dataset folder not found: {folder}")
    return folder


def read_csv_split(path: str | Path) -> list[Example]:
    examples = []
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for line_no, row in enumerate(reader, start=2):
            text = (row.get("Text") or "").strip()
            sarcasm = (row.get("Sarcasm") or "").strip().lower()
            raw_label = "sarcasm" if sarcasm == "yes" else (row.get("Sentiment") or "").strip().lower()
            if not text or raw_label not in LABEL2ID:
                raise ValueError(f"line {line_no}: invalid row in {path}: {row!r}")
            examples.append(Example(text=text, label=raw_label))
    return examples


def load_splits(folder: str | Path = "dataset") -> dict[str, list[Example]]:
    folder = Path(folder)
    return {
        split: read_csv_split(folder / filename)
        for split, filename in FILES.items()
    }