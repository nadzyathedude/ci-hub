"""Tests for orchestrator: mode routing, edge conditions, state."""

from __future__ import annotations

import pytest

from ci_hub.orchestrator.edges import route_by_mode, route_by_severity
from ci_hub.orchestrator.state import CIHubState, RunMode


class TestRouteByMode:
    def test_monitor_mode(self):
        state = {"mode": RunMode.MONITOR}
        assert route_by_mode(state) == "monitor_path"

    def test_digest_mode(self):
        state = {"mode": RunMode.DIGEST}
        assert route_by_mode(state) == "digest_path"

    def test_default_is_monitor(self):
        state = {}
        assert route_by_mode(state) == "monitor_path"


class TestRouteBySeverity:
    def test_critical_alerts_trigger_notify(self):
        state = {
            "alerts": [
                {"severity": "critical", "title": "Major change"},
            ],
        }
        assert route_by_severity(state) == "notify"

    def test_high_alerts_trigger_notify(self):
        state = {
            "alerts": [
                {"severity": "high", "title": "Important change"},
            ],
        }
        assert route_by_severity(state) == "notify"

    def test_low_alerts_go_to_store(self):
        state = {
            "alerts": [
                {"severity": "low", "title": "Minor update"},
                {"severity": "info", "title": "FYI"},
            ],
        }
        assert route_by_severity(state) == "store"

    def test_no_alerts_go_to_store(self):
        state = {"alerts": []}
        assert route_by_severity(state) == "store"

    def test_mixed_severity_triggers_notify(self):
        state = {
            "alerts": [
                {"severity": "low", "title": "Minor"},
                {"severity": "critical", "title": "Major"},
            ],
        }
        assert route_by_severity(state) == "notify"


class TestCIHubState:
    def test_state_creation(self):
        state: CIHubState = {
            "mode": RunMode.MONITOR,
            "competitors": [{"id": "acme", "name": "Acme", "domain": "acme.com"}],
            "web_changes": [],
            "news_items": [],
            "price_changes": [],
            "errors": [],
        }
        assert state["mode"] == "monitor"
        assert len(state["competitors"]) == 1

    def test_state_partial(self):
        state: CIHubState = {"mode": RunMode.DIGEST}
        assert state["mode"] == "digest"
