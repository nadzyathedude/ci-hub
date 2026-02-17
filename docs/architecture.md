# Architecture

## Overview

CI Hub is a multi-agent system built on LangGraph for orchestration, with Temporal for durable scheduling and Redis Streams for event-driven communication.

## Data Flow

```
Temporal Scheduler
    │
    ▼
LangGraph Orchestrator (CIHubState)
    │
    ├─► Fan-Out: WebWatcher + NewsAgent + PricingAgent (parallel)
    │       │
    │       ▼
    │   AnalystAgent (LangGraph subgraph with retry loop)
    │       │
    │       ▼
    │   AlertAgent → Notifications (Slack/Telegram)
    │       │
    │       ▼
    │   Store → Qdrant (RAG KB) + Redis Streams (event bus)
    │
    └─► Digest Path: LoadData → Analyst → DigestAgent → PDF → Notify
```

## Component Responsibilities

### Orchestrator Layer
- **LangGraph StateGraph** — conditional entry (monitor/digest mode), fan-out/fan-in, state merging
- **Redis Checkpointer** — durable state persistence across graph invocations
- **Temporal Workflows** — hourly MonitorWorkflow, weekly DigestWorkflow with retry policies

### Agent Layer
- **BaseAgent** — owns sub-agents, metrics tracking, optional subgraph
- **BaseSubAgent** — stateless, semaphore-controlled fan-out, LLM access

### Data Layer
- **Qdrant** — hybrid vector search (dense + BM25 sparse with RRF fusion)
- **Redis Streams** — durable event bus with consumer groups
- **Pydantic Schemas** — typed contracts between all components

### API Layer
- **FastAPI** — REST CRUD + WebSocket for real-time progress
- **Prometheus** — metrics collection for all agents and sub-agents

## Key Patterns

1. **Two-level parallelism**: Top-level agents run in parallel, each internally fans out sub-agents with semaphore control
2. **Circuit breakers**: Per-domain breakers prevent cascading failures during web scraping
3. **Correlation IDs**: ContextVar-based IDs propagate through the entire agent hierarchy for tracing
4. **Structured LLM output**: Pydantic models used as response schemas for reliable parsing
