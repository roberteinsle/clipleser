import pytest
from starlette.testclient import TestClient

from clipleser.app import app

client = TestClient(app)


def test_health_answers_ok():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_mcp_is_not_exposed_without_oauth(method):
    assert client.request(method, "/mcp").status_code == 404
