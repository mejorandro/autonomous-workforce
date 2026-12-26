def test_health_reports_only_liveness(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_rejects_other_methods(client):
    assert client.post("/health").status_code == 405


def test_openapi_describes_the_api(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "Autonomous Workforce API"
    assert set(schema["paths"]) == {
        "/health",
        "/ready",
        "/api/v1/repositories",
        "/api/v1/repositories/{repository_id}",
    }


def test_docs_page_is_available(client):
    assert client.get("/docs").status_code == 200
