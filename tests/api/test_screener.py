from fastapi.testclient import TestClient

from src.api.main import app

client = TestClient(app)


def test_screener_returns_200():
    response = client.get("/api/v1/screener")

    assert response.status_code == 200


def test_screener_min_roe_returns_only_roe_at_least_15():
    response = client.get(
        "/api/v1/screener",
        params={"min_roe": 15},
    )

    assert response.status_code == 200

    data = response.json()

    assert isinstance(data, list)

    for company in data:
        assert company["roe_pct"] >= 15


def test_screener_min_roe_filter_actually_filters():
    response = client.get(
        "/api/v1/screener",
        params={"min_roe": 15},
    )

    assert response.status_code == 200

    data = response.json()

    for company in data:
        assert company["roe_pct"] is not None
        assert company["roe_pct"] >= 15


def test_screener_invalid_parameter_returns_400():
    response = client.get(
        "/api/v1/screener",
        params={"min_roe": -10},
    )

    assert response.status_code == 400


def test_screener_invalid_max_pe_returns_400():
    response = client.get(
        "/api/v1/screener",
        params={"max_pe": 0},
    )

    assert response.status_code == 400
