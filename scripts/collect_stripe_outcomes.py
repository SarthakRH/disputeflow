"""Collect live final outcomes through GET requests or an authorized Stripe export.

These are outcome records, not model features. Join them to evidence snapshots
captured before resolution; do not invent relevance/risk scores from the label.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import tempfile
from pathlib import Path

import httpx
from dotenv import load_dotenv

FIELDS = ["dispute_id", "created", "amount_minor", "currency", "reason", "outcome_won", "evidence_submitted"]


def outcome_row(dispute):
    if dispute.get("livemode") is not True or dispute.get("status") not in {"won", "lost"}:
        return None
    if not dispute.get("id"):
        raise ValueError("Final dispute has no identifier")
    return {
        "dispute_id": dispute["id"],
        "created": dispute.get("created"),
        "amount_minor": dispute.get("amount"),
        "currency": dispute.get("currency"),
        "reason": dispute.get("reason"),
        "outcome_won": int(dispute["status"] == "won"),
        "evidence_submitted": int(bool(dispute.get("evidence_details", {}).get("submission_count", 0))),
    }


def pages(client):
    cursor = None
    while True:
        params = {"limit": 100}
        if cursor:
            params["starting_after"] = cursor
        response = client.get("/v1/disputes", params=params)
        if response.status_code != 200:
            raise RuntimeError(f"Stripe retrieval failed (HTTP {response.status_code}); no output was published")
        page = response.json()
        records = page.get("data", [])
        yield from records
        if not page.get("has_more"):
            break
        next_cursor = records[-1]["id"] if records else None
        if not next_cursor or next_cursor == cursor:
            raise ValueError("Stripe pagination did not advance")
        cursor = next_cursor


def write_outcomes(records, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    counts = {"examined": 0, "won": 0, "lost": 0, "excluded": 0, "duplicates": 0}
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", newline="", encoding="utf-8", dir=output.parent, delete=False) as handle:
            temporary = Path(handle.name)
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            for dispute in records:
                counts["examined"] += 1
                row = outcome_row(dispute)
                if row is None:
                    counts["excluded"] += 1
                    continue
                if row["dispute_id"] in seen:
                    counts["duplicates"] += 1
                    continue
                seen.add(row["dispute_id"])
                counts["won" if row["outcome_won"] else "lost"] += 1
                writer.writerow(row)
        if not seen:
            raise ValueError("No live final won/lost outcomes found; existing output preserved")
        temporary.replace(output)
        return counts
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-json", type=Path, help="Authorized Stripe dispute JSON export")
    parser.add_argument("--output", type=Path, default=Path("backend/data/real/stripe_outcomes.csv"))
    args = parser.parse_args()
    load_dotenv()
    try:
        if args.input_json:
            data = json.loads(args.input_json.read_text(encoding="utf-8-sig"))
            records = data if isinstance(data, list) else data["data"]
            counts = write_outcomes(records, args.output)
        else:
            key = os.getenv("STRIPE_SECRET_KEY", "").strip()
            if not key.startswith(("sk_live_", "rk_live_")):
                parser.exit(2, "Configure STRIPE_SECRET_KEY with an authorized live read-only key, or supply --input-json. Test-mode outcomes are excluded.\n")
            with httpx.Client(base_url="https://api.stripe.com", auth=(key, ""), timeout=60, transport=httpx.HTTPTransport(retries=2)) as client:
                counts = write_outcomes(pages(client), args.output)
        print(json.dumps({**counts, "requires_pre_resolution_feature_join": True}))
    except (ValueError, RuntimeError, KeyError, httpx.HTTPError):
        parser.exit(1, "Collection failed or no qualifying outcomes were found. Verify credentials/export; existing output was preserved.\n")


if __name__ == "__main__":
    main()
