from fastapi.testclient import TestClient

from src.api.main import app

client = TestClient(app)


def test_get_companies_returns_200():
    response = client.get("/api/v1/companies")

    assert response.status_code == 200


def test_get_companies_returns_92_records():
    response = client.get("/api/v1/companies")

    data = response.json()

    assert isinstance(data, list)
    assert len(data) == 92


def test_get_tcs_returns_correct_company():
    response = client.get("/api/v1/companies/TCS")

    assert response.status_code == 200

    data = response.json()

    assert "company" in data
    assert data["company"]["id"] == "TCS"


def test_get_tcs_contains_company_name():
    response = client.get("/api/v1/companies/TCS")

    assert response.status_code == 200

    data = response.json()

    assert data["company"]["company_name"]


def test_invalid_company_returns_404():
    response = client.get("/api/v1/companies/INVALID")

    assert response.status_code == 404
