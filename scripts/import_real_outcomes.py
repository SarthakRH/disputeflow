"""Validate and import an authorized, model-ready real-outcome CSV.

The input must contain the 20 numeric feature columns used by the model and
either ``outcome`` or ``outcome_won``. Unknown columns are intentionally
discarded so PII and raw narratives are not copied into the training file.
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.models.ml_predictor import FEATURE_COLUMNS


OUTCOME_MAP = {
    "won": "1",
    "win": "1",
    "1": "1",
    "lost": "0",
    "loss": "0",
    "0": "0",
}


def _number(value: str, field: str, row_number: int) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"row {row_number}: {field} must be numeric") from exc
    if not math.isfinite(number):
        raise ValueError(f"row {row_number}: {field} must be finite")
    if field not in {"dispute_amount", "evidence_count", "avg_evidence_relevance", "max_evidence_relevance", "risk_level_numeric"} and number not in {0, 1}:
        raise ValueError(f"row {row_number}: {field} must be binary")
    if field in {"avg_evidence_relevance", "max_evidence_relevance"} and not 0 <= number <= 1:
        raise ValueError(f"row {row_number}: {field} must be between 0 and 1")
    if field == "evidence_count" and (number < 0 or not number.is_integer()):
        raise ValueError(f"row {row_number}: evidence_count must be a nonnegative integer")
    if field == "risk_level_numeric" and number not in {0, 1, 2, 3}:
        raise ValueError(f"row {row_number}: risk_level_numeric must be 0, 1, 2 or 3")
    if field == "dispute_amount" and number < 0:
        raise ValueError(f"row {row_number}: dispute_amount cannot be negative")
    return str(number)


def _write_csv(input_path: Path, output_path: Path) -> int:
    with input_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("input CSV has no header")
        outcome_field = "outcome_won" if "outcome_won" in reader.fieldnames else "outcome"
        missing = [field for field in FEATURE_COLUMNS if field not in reader.fieldnames]
        if missing:
            raise ValueError(f"input CSV is missing model features: {', '.join(missing)}")
        if outcome_field not in reader.fieldnames:
            raise ValueError("input CSV must contain outcome or outcome_won")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", newline="", encoding="utf-8") as output:
            writer = csv.DictWriter(output, fieldnames=[*FEATURE_COLUMNS, "outcome_won"])
            writer.writeheader()
            count = 0
            for row_number, row in enumerate(reader, start=2):
                outcome = OUTCOME_MAP.get(str(row.get(outcome_field, "")).strip().lower())
                if outcome is None:
                    raise ValueError(f"row {row_number}: outcome must be won/lost or 1/0")
                clean = {
                    field: _number(row[field], field, row_number)
                    for field in FEATURE_COLUMNS
                }
                clean["outcome_won"] = outcome
                writer.writerow(clean)
                count += 1

    if count == 0:
        raise ValueError("input CSV contains no data rows")
    return count


def import_csv(input_path: Path, output_path: Path) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output_path.parent, delete=False) as handle:
        staged = Path(handle.name)
    try:
        count = _write_csv(input_path, staged)
        staged.replace(output_path)
        return count
    finally:
        if staged.exists():
            staged.unlink()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_csv", type=Path)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("backend/data/real/real_outcomes.csv"),
    )
    args = parser.parse_args()
    count = import_csv(args.input_csv, args.output)
    print(f"Imported {count} validated real outcomes to {args.output}")
    print("Next step: python scripts/retrain_model.py --real-only")


if __name__ == "__main__":
    main()
