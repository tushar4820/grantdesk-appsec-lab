from contextlib import closing

from app import access, sessions


def test_inbox_requires_sign_in(guest):
    assert guest.get("/api/requests").status_code == 401


def test_employee_session_is_private(employee):
    reply = employee.get("/api/requests")
    assert reply.json() == {"username": "asha", "items": []}
    assert reply.headers["cache-control"] == "no-store"


def test_sign_out_removes_the_server_session(employee, database):
    assert employee.post("/api/logout").is_success
    assert employee.get("/api/requests").status_code == 401
    with closing(access.connect(database)) as db:
        assert db.execute("SELECT count(*) FROM sessions").fetchone()[0] == 0


def test_expiry_is_enforced_by_the_server(employee, database):
    with closing(access.connect(database)) as db, db:
        db.execute("UPDATE sessions SET expires = 0")
    assert employee.get("/api/requests").status_code == 401


def test_session_cookie_properties(guest, passwords):
    result = guest.post("/api/login", json={"username": "asha", "password": passwords["asha"]})
    cookie = result.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert f"max-age={sessions.LIFETIME}" in cookie


def test_browser_write_requires_the_app_header(employee):
    del employee.headers["X-Grantdesk"]
    assert employee.post("/api/logout").status_code == 403


def test_browser_write_requires_the_right_origin(employee):
    result = employee.post("/api/logout", headers={"Origin": "https://example.invalid"})
    assert result.status_code == 403


def test_local_password_check(passwords):
    stored = sessions.hasher.hash(passwords["asha"])
    assert sessions.matches(stored, passwords["asha"])
    assert not sessions.matches(stored, "not the saved passphrase")
