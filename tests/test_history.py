from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier

import pytest

from app import access


def test_no_duplicate_pending_request(employee, pending):
    form = {"resource": "reports", "reason": "Read weekly metrics."}
    assert employee.post("/api/requests", json=form).status_code == 409


@pytest.mark.parametrize("status,expected", [
    ("approved", 409),
    ("declined", 201),
    ("cancelled", 201),
])
def test_request_again_after_outcome(employee, pending, reviewer, status, expected):
    actor = employee if status == "cancelled" else reviewer
    outcome = {"status": status, "note": "Reviewed quarterly requirements."}
    assert actor.post(f"/api/requests/{pending}/outcome", json=outcome).is_success
    form = {"resource": "reports", "reason": "Read weekly metrics."}
    result = employee.post("/api/requests", json=form)
    assert result.status_code == expected
    items = employee.get("/api/requests").json()["items"]
    assert len(items) == (1 if status == "approved" else 2)


def test_colleagues_can_request_the_same_resource(sign_in, pending):
    colleague = sign_in("kabir")
    form = {"resource": "reports", "reason": "Review monthly sales figures."}
    assert colleague.post("/api/requests", json=form).status_code == 201


def test_a_retry_keeps_the_first_outcome(reviewer, pending):
    path = f"/api/requests/{pending}/outcome"
    form = {"status": "declined", "note": "Not required this quarter."}
    assert reviewer.post(path, json=form).is_success
    assert reviewer.post(path, json=form).status_code == 409
    assert reviewer.get("/api/requests").json()["items"][0]["note"] == form["note"]


def test_two_reviewers_leave_one_final_record(database, pending):
    ready = Barrier(2, timeout=10)

    def review(user, status):
        with closing(access.connect(database)) as db:
            ready.wait()
            try:
                access.finish(db, user, pending, status, "Checked assignment.")
            except access.AlreadyDecided:
                return None
            return user, status

    with ThreadPoolExecutor(max_workers=2) as pool:
        decisions = list(pool.map(review, ["dev", "mira"], ["declined", "approved"]))

    winners = [item for item in decisions if item is not None]
    assert len(winners) == 1
    with closing(access.connect(database)) as db:
        actual = db.execute("SELECT actor, status FROM outcomes").fetchall()
    assert [tuple(row) for row in actual] == winners


def test_restart_preserves_history_and_expires_sessions(database, employee, pending):
    access.initialize(database, examples=True)
    assert employee.get("/api/requests").status_code == 401
    with closing(access.connect(database)) as db:
        assert [r["id"] for r in access.visible_requests(db, "asha")] == [pending]
