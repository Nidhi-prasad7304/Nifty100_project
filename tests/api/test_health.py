from fastapi.testclient import TestClient

from src.api.main import app

client = TestClient(app)


EXPECTED_TABLES = {
    "companies",
    "stock_prices",
    "profitandloss",
    "balancesheet",
    "cashflow",
    "financial_ratios",
    "sectors",
    "peer_percentiles",
    "analysis",
    "documents",
}


def test_health_returns_200():
    response = client.get("/api/v1/health")

    assert response.status_code == 200


def test_health_status_is_ok():
    response = client.get("/api/v1/health")

    data = response.json()

    assert data["status"] == "ok"


def test_health_contains_db_row_counts():
    response = client.get("/api/v1/health")

    data = response.json()

    assert "db_row_counts" in data
    assert isinstance(data["db_row_counts"], dict)


def test_health_contains_all_ten_tables():
    response = client.get("/api/v1/health")

    data = response.json()

    actual_tables = set(data["db_row_counts"].keys())

    assert EXPECTED_TABLES.issubset(actual_tables)


def test_health_row_counts_are_non_negative():
    response = client.get("/api/v1/health")

    data = response.json()

    for count in data["db_row_counts"].values():
        assert isinstance(count, int)
        assert count >= 0
