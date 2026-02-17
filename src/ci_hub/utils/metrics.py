"""Prometheus metrics for agents and sub-agents."""

from __future__ import annotations

from prometheus_client import Counter, Histogram

agent_runs_total = Counter(
    "ci_hub_agent_runs_total",
    "Total agent executions",
    ["agent_name", "status"],
)

agent_duration_seconds = Histogram(
    "ci_hub_agent_duration_seconds",
    "Agent execution duration",
    ["agent_name"],
    buckets=(0.5, 1, 2, 5, 10, 30, 60, 120),
)

sub_agent_runs_total = Counter(
    "ci_hub_sub_agent_runs_total",
    "Total sub-agent executions",
    ["agent_name", "sub_agent_name", "status"],
)

sub_agent_duration_seconds = Histogram(
    "ci_hub_sub_agent_duration_seconds",
    "Sub-agent execution duration",
    ["agent_name", "sub_agent_name"],
    buckets=(0.1, 0.5, 1, 2, 5, 10, 30),
)

llm_calls_total = Counter(
    "ci_hub_llm_calls_total",
    "Total LLM API calls",
    ["model", "status"],
)

llm_latency_seconds = Histogram(
    "ci_hub_llm_latency_seconds",
    "LLM call latency",
    ["model"],
    buckets=(0.5, 1, 2, 5, 10, 30),
)


class AgentMetrics:
    """Helper to record agent-level metrics."""

    def __init__(self, agent_name: str) -> None:
        self.agent_name = agent_name

    def record_run(self, status: str = "success") -> None:
        agent_runs_total.labels(agent_name=self.agent_name, status=status).inc()

    def observe_duration(self, duration: float) -> None:
        agent_duration_seconds.labels(agent_name=self.agent_name).observe(duration)


class SubAgentMetrics:
    """Helper to record sub-agent-level metrics."""

    def __init__(self, agent_name: str, sub_agent_name: str) -> None:
        self.agent_name = agent_name
        self.sub_agent_name = sub_agent_name

    def record_run(self, status: str = "success") -> None:
        sub_agent_runs_total.labels(
            agent_name=self.agent_name,
            sub_agent_name=self.sub_agent_name,
            status=status,
        ).inc()

    def observe_duration(self, duration: float) -> None:
        sub_agent_duration_seconds.labels(
            agent_name=self.agent_name,
            sub_agent_name=self.sub_agent_name,
        ).observe(duration)
