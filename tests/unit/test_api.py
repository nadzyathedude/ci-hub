"""Tests for FastAPI endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from ci_hub.api.app import create_app
from ci_hub.api.routes.competitors import _competitors


@pytest.fixture
def client():
    app = create_app()
    _competitors.clear()
    with TestClient(app) as c:
        yield c


class TestHealthEndpoint:
    def test_health(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


class TestCompetitorsCRUD:
    def _sample_competitor(self):
        return {
            "id": "acme",
            "name": "Acme Corp",
            "domain": "acme.com",
            "monitoring": {
                "watch_urls": ["https://acme.com/products"],
                "pricing_urls": ["https://acme.com/pricing"],
                "news_keywords": ["Acme"],
                "rss_feeds": [],
                "frequency": "hourly",
            },
        }

    def test_create_competitor(self, client):
        resp = client.post("/api/v1/competitors/", json=self._sample_competitor())
        assert resp.status_code == 201
        assert resp.json()["id"] == "acme"

    def test_list_competitors(self, client):
        client.post("/api/v1/competitors/", json=self._sample_competitor())
        resp = client.get("/api/v1/competitors/")
        assert resp.status_code == 200
        assert len(resp.json()) == 1

    def test_get_competitor(self, client):
        client.post("/api/v1/competitors/", json=self._sample_competitor())
        resp = client.get("/api/v1/competitors/acme")
        assert resp.status_code == 200
        assert resp.json()["name"] == "Acme Corp"

    def test_get_competitor_not_found(self, client):
        resp = client.get("/api/v1/competitors/nonexistent")
        assert resp.status_code == 404

    def test_update_competitor(self, client):
        client.post("/api/v1/competitors/", json=self._sample_competitor())
        updated = self._sample_competitor()
        updated["name"] = "Acme Inc"
        resp = client.put("/api/v1/competitors/acme", json=updated)
        assert resp.status_code == 200
        assert resp.json()["name"] == "Acme Inc"

    def test_delete_competitor(self, client):
        client.post("/api/v1/competitors/", json=self._sample_competitor())
        resp = client.delete("/api/v1/competitors/acme")
        assert resp.status_code == 204
        resp = client.get("/api/v1/competitors/acme")
        assert resp.status_code == 404

    def test_duplicate_create(self, client):
        client.post("/api/v1/competitors/", json=self._sample_competitor())
        resp = client.post("/api/v1/competitors/", json=self._sample_competitor())
        assert resp.status_code == 409

    def test_trigger_scan(self, client):
        client.post("/api/v1/competitors/", json=self._sample_competitor())
        resp = client.post("/api/v1/competitors/acme/scan")
        assert resp.status_code == 202


class TestAlertEndpoints:
    def test_list_alerts_empty(self, client):
        resp = client.get("/api/v1/alerts/")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_alert_stats_empty(self, client):
        resp = client.get("/api/v1/alerts/stats")
        assert resp.status_code == 200
        assert resp.json()["total"] == 0


class TestReportEndpoints:
    def test_list_reports_empty(self, client):
        resp = client.get("/api/v1/reports/")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_get_report_not_found(self, client):
        resp = client.get("/api/v1/reports/nonexistent")
        assert resp.status_code == 404
