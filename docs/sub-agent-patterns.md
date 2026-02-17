# Sub-Agent Patterns

## Base Classes

### BaseSubAgent
Stateless unit of work. Every sub-agent:
- Has a `name` and `parent_agent` for identification
- Implements `execute(input_data) -> result` for single-item processing
- Gets `execute_batch(items)` for free — fan-out with `asyncio.Semaphore`
- Has `call_llm()` for LLM access with retry
- Has `as_node()` to become a LangGraph node

### BaseAgent
Orchestrator that owns N sub-agents:
- `_init_sub_agents()` — register sub-agents by name
- `execute(input_data) -> dict` — returns partial state update
- `run()` wraps execute with metrics tracking
- Optional `_build_subgraph()` for LangGraph subgraphs

## Fan-Out Pattern

```python
# BaseSubAgent.execute_batch handles this automatically:
# 1. Create semaphore(settings.sub_agent_concurrency)
# 2. asyncio.gather all items through semaphore
# 3. Filter out None results (partial failures)
# 4. Record metrics per item

results = await sub_agent.execute_batch(items)
```

## Two-Level Parallelism

```
Orchestrator Fan-Out (3 agents parallel)
├── WebWatcher
│   └── SiteCrawler.execute_batch(20 URLs, semaphore=5)
├── NewsAgent
│   └── NewsSearcher.execute_batch(10 keywords, semaphore=10)
└── PricingAgent
    └── PriceExtractor.execute_batch(15 pages, semaphore=5)
```

## Circuit Breaker Pattern

`DomainCircuitBreaker` maintains per-domain breakers:
- After 5 consecutive failures → circuit opens for 120s
- Prevents hammering a failing domain
- Other domains continue normally

## Subgraph Pattern (Analyst)

```python
graph = StateGraph(AnalystSubState)
graph.add_node("rag_retrieve", retriever.as_node())
graph.add_node("analyze", analyzer.as_node())
graph.add_node("fact_check", checker.as_node())
graph.add_node("compare", comparator.as_node())

# Conditional retry loop
graph.add_conditional_edges("fact_check", route_fn, {
    "pass": "compare",
    "retry": "rag_retrieve",
    "give_up": "compare",
})
```
