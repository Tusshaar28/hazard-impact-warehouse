from fastapi.testclient import TestClient

from backend.api.main import app


def test_health_and_tables() -> None:
    with TestClient(app) as client:
        health_res = client.get("/api/health")
        assert health_res.status_code == 200
        assert health_res.json()["status"] == "ok"

        tables_res = client.get("/api/tables")
        assert tables_res.status_code == 200
        assert isinstance(tables_res.json(), list)


def test_analytics_endpoints() -> None:
    with TestClient(app) as client:
        kpis_res = client.get("/api/kpis")
        assert kpis_res.status_code == 200
        assert "total_events" in kpis_res.json()

        events_res = client.get("/api/events?limit=3")
        assert events_res.status_code == 200
        assert len(events_res.json()) <= 3

        anomalies_res = client.get("/api/anomalies?limit=5")
        assert anomalies_res.status_code == 200

        depth_res = client.get("/api/depth-impact")
        assert depth_res.status_code == 200