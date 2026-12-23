import pytest


def test_employee_inbox_is_owner_scoped(employee, pending, sign_in):
    colleague = sign_in("kabir")
    assert colleague.get("/api/requests").json()["items"] == []
    own = employee.get("/api/requests").json()["items"]
    assert [item["id"] for item in own] == [pending]
    assert own[0]["can_cancel"] and not own[0]["can_review"]


def test_reviewer_sees_the_team_queue(reviewer, pending):
    item = reviewer.get("/api/requests").json()["items"][0]
    assert item["id"] == pending
    assert item["can_review"] and not item["can_cancel"]


@pytest.mark.parametrize("status", ["approved", "declined"])
def test_reviewer_needs_a_second_person_for_own_request(reviewer, status):
    request = {"resource": "staging", "reason": "Check the next release."}
    number = reviewer.post("/api/requests", json=request).json()["id"]
    entry = reviewer.get("/api/requests").json()["items"][0]
    assert not entry["can_review"]
    form = {"status": status, "note": "Release review."}
    assert reviewer.post(f"/api/requests/{number}/outcome", json=form).status_code == 403
    assert reviewer.get("/api/requests").json()["items"][0]["status"] == "pending"


def test_employee_cannot_review_a_colleague_request(sign_in, pending):
    colleague = sign_in("kabir")
    form = {"status": "approved", "note": "Team reporting."}
    assert colleague.post(f"/api/requests/{pending}/outcome", json=form).status_code == 403


def test_only_the_owner_can_cancel(employee, pending, reviewer):
    path = f"/api/requests/{pending}/outcome"
    form = {"status": "cancelled", "note": "Project postponed."}
    assert reviewer.post(path, json=form).status_code == 403
    assert employee.post(path, json=form).is_success
    row = employee.get("/api/requests").json()["items"][0]
    assert row["status"] == "cancelled"
    assert row["actor"] == "asha"


@pytest.mark.parametrize("status", ["approved", "declined"])
def test_owner_receives_the_reviewer_decision(employee, reviewer, pending, status):
    form = {"status": status, "note": "Checked with team lead."}
    assert reviewer.post(f"/api/requests/{pending}/outcome", json=form).is_success
    result = employee.get("/api/requests").json()["items"][0]
    assert result["status"] == status
    assert result["note"] == form["note"]
    assert result["actor"] == "mira"
    assert result["owner"] == "asha"
    assert result["created"] <= result["recorded"]
    assert not result["can_cancel"]
