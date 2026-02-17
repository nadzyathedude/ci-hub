# CI Hub — AI Competitive Intelligence Hub

[![CI](https://github.com/nadzyathedude/ci-hub/actions/workflows/ci.yml/badge.svg)](https://github.com/nadzyathedude/ci-hub/actions/workflows/ci.yml)

A production-grade multi-agent system for automated competitive intelligence. Monitors competitors via web scraping, news tracking, price monitoring, trend analysis, alerting, and weekly digest reports.

## Architecture

```mermaid
graph TB
    subgraph Orchestrator["LangGraph Orchestrator"]
        Entry{Mode?}
        Entry -->|monitor| FanOut["Fan-Out Scrapers"]
        Entry -->|digest| LoadData["Load Week Data"]

        FanOut --> WW["Web Watcher"]
        FanOut --> NA["News Agent"]
        FanOut --> PA["Pricing Agent"]

        WW --> Analyst
        NA --> Analyst
        PA --> Analyst

        Analyst --> Alert["Alert Agent"]
        Alert -->|critical/high| Notify["Notify"]
        Alert -->|low/info| Store["Store Results"]
        Notify --> Store

        LoadData --> Analyst
        Analyst --> Digest["Digest Agent"]
        Digest --> Notify
    end

    subgraph Infrastructure
        Redis["Redis Streams"]
        Qdrant["Qdrant Vector DB"]
        Temporal["Temporal Workflows"]
        Prometheus["Prometheus + Grafana"]
    end

    Store --> Redis
    Store --> Qdrant
    Temporal --> Orchestrator
```

## Agent Map

```mermaid
graph LR
    subgraph WebWatcher
        SC[SiteCrawler] --> DD[DiffDetector] --> CP[ContentParser]
    end

    subgraph NewsAgent
        NS[NewsSearcher] --> RP[RSSParser]
        NS --> SU[Summarizer]
        RP --> SU
    end

    subgraph PricingAgent
        PE[PriceExtractor] --> NM[Normalizer] --> AD[AnomalyDetector]
    end

    subgraph AnalystAgent["Analyst (LangGraph Subgraph)"]
        RAG[RAGRetriever] --> TA[TrendAnalyzer] --> FC[FactChecker]
        FC -->|retry| RAG
        FC -->|pass| CM[Comparator]
    end

    subgraph AlertAgent
        CL[Classifier] --> DU[Deduplicator] --> NO[Notifier]
    end

    subgraph DigestAgent
        SW[SectionWriter] --> CG[ChartGenerator] --> FM[Formatter] --> PDF[PDFRenderer]
    end
```

## Quick Start

```bash
# 1. Clone and install
git clone <repo-url> && cd ci-hub
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# 2. Configure
cp .env.example .env
# Edit .env with your API keys

# 3. Start infrastructure
docker compose up -d redis qdrant temporal prometheus

# 4. Run tests
pytest tests/unit/ -v

# 5. Start the API
uvicorn ci_hub.api.app:create_app --factory --reload
```

## Design Decisions

| Decision | Rationale |
|---|---|
| **LangGraph** orchestration | Conditional routing, fan-out/fan-in, subgraph retry loops |
| **Sub-agent pattern** | Stateless, composable units with semaphore-controlled fan-out |
| **Qdrant hybrid search** | Dense + BM25 sparse vectors with RRF fusion — no separate BM25 index |
| **Redis Streams** (not Pub/Sub) | Durability, consumer groups, acknowledgment, replay |
| **Temporal** workflows | Durable scheduling with retries, timeouts, continue_as_new |
| **structlog + ContextVar** | Correlation IDs for full traceability across agent hierarchy |
| **Pydantic v2** | Validation, serialization, structured LLM output everywhere |
| **Two-level parallelism** | Top-level fan-out (3 agents) x sub-agent fan-out (N items each) |

## Project Structure

```
ci-hub/
├── src/ci_hub/
│   ├── agents/           # 6 agent groups with sub-agents
│   │   ├── base.py       # BaseAgent + BaseSubAgent ABCs
│   │   ├── web_watcher/  # Site crawl → diff → classify
│   │   ├── news/         # Search + RSS → dedup → summarize
│   │   ├── pricing/      # Extract → normalize → anomaly detect
│   │   ├── analyst/      # RAG → trends → fact-check → compare (subgraph)
│   │   ├── alerts/       # Classify → dedup → notify
│   │   └── digest/       # Write → chart → format → PDF
│   ├── orchestrator/     # LangGraph state, nodes, edges, graph
│   ├── rag/              # Embeddings, indexer, hybrid retriever, KB
│   ├── event_bus/        # Redis Streams publisher/consumer
│   ├── workflows/        # Temporal monitor + digest workflows
│   ├── api/              # FastAPI routes + WebSocket
│   ├── notifications/    # Slack + Telegram
│   ├── schemas/          # Pydantic data contracts
│   ├── utils/            # Logging, LLM wrapper, metrics, circuit breaker
│   └── config.py         # Settings with env_prefix
├── tests/
│   ├── unit/             # 100+ unit tests, all LLM calls mocked
│   └── integration/      # RAG pipeline, event bus (require containers)
├── infra/
│   ├── k8s/              # Kubernetes manifests
│   └── monitoring/       # Prometheus + Grafana configs
├── docker-compose.yml
├── Dockerfile
└── pyproject.toml
```

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `GET/POST` | `/api/v1/competitors/` | List / create competitors |
| `GET/PUT/DELETE` | `/api/v1/competitors/{id}` | CRUD single competitor |
| `POST` | `/api/v1/competitors/{id}/scan` | Trigger monitoring scan |
| `GET` | `/api/v1/reports/` | List weekly digests |
| `GET` | `/api/v1/reports/{id}/pdf` | Download digest PDF |
| `GET` | `/api/v1/alerts/` | Alert history (filterable) |
| `GET` | `/api/v1/alerts/stats` | Alert statistics |
| `WS` | `/ws/events` | Real-time agent progress |
