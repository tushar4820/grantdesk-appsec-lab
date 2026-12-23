import pytest


@pytest.mark.parametrize("resource,reason", [
    ("unknown", "Read quarterly metrics."),
    ("reports", " " * 15),
    ("reports", "word"),
    ("reports", "x" * 301),
])
def test_invalid_request_saves_nothing(employee, resource, reason):
    form = {"resource": resource, "reason": reason}
    assert employee.post("/api/requests", json=form).status_code == 422
    assert employee.get("/api/requests").json()["items"] == []


def test_trimmed_reason_is_retained(employee):
    form = {"resource": "reports", "reason": "  Read monthly metrics.  "}
    assert employee.post("/api/requests", json=form).status_code == 201
    assert employee.get("/api/requests").json()["items"][0]["reason"] == "Read monthly metrics."


def test_decision_requires_a_note(reviewer, pending):
    form = {"status": "declined", "note": " "}
    assert reviewer.post(f"/api/requests/{pending}/outcome", json=form).status_code == 422
    assert reviewer.get("/api/requests").json()["items"][0]["status"] == "pending"


def test_stale_tab_prompts_for_refresh(employee):
    form = {"resource": "staging", "reason": "Check the release notes."}
    response = employee.post("/api/requests", json=form, headers={"X-Viewer": "mira"})
    assert response.status_code == 409
    assert employee.get("/api/requests").json()["items"] == []
