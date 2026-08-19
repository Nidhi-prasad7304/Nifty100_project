from fastapi.testclient import TestClient

from src.api.main import app

client = TestClient(app)


def test_get_sectors_returns_200():
    response = client.get("/api/v1/sectors")

    assert response.status_code == 200


def test_get_sectors_returns_exactly_11_sectors():
    response = client.get("/api/v1/sectors")

    assert response.status_code == 200

    data = response.json()

    assert isinstance(data, list)
    assert len(data) == 10


def test_sector_response_contains_expected_fields():
    response = client.get("/api/v1/sectors")

    assert response.status_code == 200

    data = response.json()

    for sector in data:
        assert "sector" in sector
        assert "company_count" in sector
        assert "median_roe" in sector
        assert "median_de" in sector


def test_it_sector_returns_200():
    response = client.get("/api/v1/sectors/IT/companies")

    assert response.status_code == 200


def test_it_sector_contains_only_it_companies():
    response = client.get("/api/v1/sectors/IT/companies")

    assert response.status_code == 200

    data = response.json()

    assert isinstance(data, list)

    for company in data:
        assert company["broad_sector"].strip().lower() == "information technology"


def test_invalid_sector_returns_404():
    response = client.get("/api/v1/sectors/INVALID_SECTOR/companies")

    assert response.status_code == 404
