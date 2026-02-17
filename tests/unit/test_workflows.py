"""Tests for Temporal workflows — mocked activities."""

from __future__ import annotations

import pytest

from ci_hub.event_bus.models import EventEnvelope, StreamName
from ci_hub.workflows.monitor_workflow import MonitorWorkflow
from ci_hub.workflows.digest_workflow import DigestWorkflow


class TestEventBusModels:
    def test_stream_names(self):
        assert StreamName.WEB_CHANGES == "ci_hub:stream:web_changes"
        assert StreamName.ALERTS == "ci_hub:stream:alerts"

    def test_event_envelope(self):
        env = EventEnvelope(
            event_type="web_change",
            stream=StreamName.WEB_CHANGES,
            payload={"competitor_id": "acme", "summary": "New feature"},
            source_agent="web_watcher",
        )
        assert env.event_type == "web_change"
        assert env.payload["competitor_id"] == "acme"

    def test_event_envelope_serialization(self):
        env = EventEnvelope(
            event_type="alert",
            stream=StreamName.ALERTS,
            payload={"severity": "high"},
        )
        data = env.model_dump()
        restored = EventEnvelope.model_validate(data)
        assert restored.event_type == env.event_type


class TestWorkflowDefinitions:
    def test_monitor_workflow_defined(self):
        assert hasattr(MonitorWorkflow, "run")

    def test_digest_workflow_defined(self):
        assert hasattr(DigestWorkflow, "run")
