from contextlib import ExitStack

from fastapi.testclient import TestClient
import pytest

from app.main import create_app
from app.sessions import new_passwords


@pytest.fixture
def database(tmp_path):
    return tmp_path / "requests.db"


@pytest.fixture
def passwords():
    return new_passwords()


@pytest.fixture
def application(database, passwords):
    return create_app(database, passwords)


def client_for(application):
    return TestClient(application, base_url="http://localhost", headers={"X-Grantdesk": "web"})


@pytest.fixture
def guest(application):
    with client_for(application) as client:
        yield client


@pytest.fixture
def sign_in(application, passwords):
    with ExitStack() as clients:
        def login(username):
            client = clients.enter_context(client_for(application))
            form = {"username": username, "password": passwords[username]}
            assert client.post("/api/login", json=form).status_code == 200
            client.headers["X-Viewer"] = username
            return client

        yield login


@pytest.fixture
def employee(sign_in):
    return sign_in("asha")


@pytest.fixture
def reviewer(sign_in):
    return sign_in("mira")


@pytest.fixture
def pending(employee):
    form = {"resource": "reports", "reason": "Prepare the quarterly metrics."}
    response = employee.post("/api/requests", json=form)
    assert response.status_code == 201
    return response.json()["id"]
