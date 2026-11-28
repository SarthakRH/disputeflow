import csv
import httpx
import pytest
from scripts.collect_stripe_outcomes import outcome_row, pages, write_outcomes
from scripts.import_real_outcomes import OUTCOME_MAP, _number, import_csv


def test_only_live_final_outcomes_are_accepted():
    assert outcome_row({"id": "du_example", "livemode": False, "status": "won"}) is None
    assert outcome_row({"id": "du_example", "livemode": True, "status": "under_review"}) is None
    row = outcome_row({"id": "du_example", "livemode": True, "status": "lost", "evidence": {"customer_email_address": "private@example.com"}})
    assert row["outcome_won"] == 0
    assert "customer_email_address" not in row
    assert "partially_won" not in OUTCOME_MAP


def test_pagination_uses_cursor_and_get_requests():
    calls = []
    def respond(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(200, json={"data": [{"id": "du_first"}], "has_more": True})
        assert request.url.params["starting_after"] == "du_first"
        return httpx.Response(200, json={"data": [{"id": "du_second"}], "has_more": False})
    with httpx.Client(base_url="https://api.stripe.com", transport=httpx.MockTransport(respond)) as client:
        assert len(list(pages(client))) == 2
    assert all(request.method == "GET" for request in calls)


def test_failed_collection_preserves_existing_output(tmp_path):
    path = tmp_path / "outcomes.csv"
    path.write_text("existing", encoding="utf-8")
    with pytest.raises(ValueError):
        write_outcomes([], path)
    assert path.read_text() == "existing"


def test_invalid_csv_does_not_destroy_existing_training_data(tmp_path):
    source = tmp_path / "invalid.csv"
    target = tmp_path / "training.csv"
    source.write_text("outcome\nwon\n")
    target.write_text("existing")
    with pytest.raises(ValueError):
        import_csv(source, target)
    assert target.read_text() == "existing"


def test_duplicate_provider_ids_are_not_counted_twice(tmp_path):
    record = {"id": "du_example", "livemode": True, "status": "won"}
    path = tmp_path / "outcomes.csv"
    counts = write_outcomes([record, record], path)
    assert counts["won"] == 1 and counts["duplicates"] == 1
    with path.open() as handle:
        assert len(list(csv.DictReader(handle))) == 1


@pytest.mark.parametrize("value,field", [("nan", "dispute_amount"), ("inf", "evidence_count"), ("0.5", "avs_match"), ("1.2", "avg_evidence_relevance")])
def test_invalid_training_features_are_rejected(value, field):
    with pytest.raises(ValueError):
        _number(value, field, 2)
