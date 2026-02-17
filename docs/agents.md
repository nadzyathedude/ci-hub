# Agent Reference

## Web Watcher
Monitors competitor websites for changes.

| Sub-Agent | Purpose |
|---|---|
| SiteCrawler | httpx async crawl with robots.txt respect, per-domain semaphore |
| DiffDetector | difflib unified_diff against Redis-stored snapshots, noise filtering |
| ContentParser | LLM classifies changes into WebChange events (type, severity) |

**Pipeline:** crawl → diff → parse

## News Agent
Tracks competitor mentions in news and RSS feeds.

| Sub-Agent | Purpose |
|---|---|
| NewsSearcher | NewsAPI + Google News RSS, dedup by URL |
| RSSParser | feedparser with date filtering |
| Summarizer | LLM summarize + sentiment analysis + relevance scoring |

**Pipeline:** parallel(search, RSS) → merge/dedup → summarize

## Pricing Agent
Extracts and monitors competitor pricing.

| Sub-Agent | Purpose |
|---|---|
| PriceExtractor | Regex + LLM fallback for pricing page parsing |
| Normalizer | Currency conversion, billing period standardization (→ USD/monthly) |
| AnomalyDetector | Z-score vs 30-day rolling average for anomaly detection |

**Pipeline:** extract → normalize → detect anomalies

## Analyst Agent (LangGraph Subgraph)
The most complex agent — uses a LangGraph subgraph with a conditional retry loop.

| Sub-Agent | Purpose |
|---|---|
| RAGRetriever | Qdrant hybrid search for relevant context |
| TrendAnalyzer | LLM structured output for patterns, opportunities, threats |
| FactChecker | Cross-reference claims vs RAG KB, flag hallucinations |
| Comparator | Side-by-side competitive matrix + LLM narrative |

**Subgraph:** rag_retrieve → analyze_trends → fact_check → (pass→compare | retry→rag_retrieve | give_up→compare) → END

## Alert Agent
Classifies, deduplicates, and routes alerts.

| Sub-Agent | Purpose |
|---|---|
| Classifier | LLM few-shot severity classification (critical/high/medium/low/info) |
| Deduplicator | Embedding similarity to filter near-duplicate alerts |
| Notifier | Route by severity: CRITICAL→Telegram+Slack, HIGH→Slack, etc. |

**Pipeline:** classify → dedup → notify

## Digest Agent
Generates weekly competitive intelligence reports.

| Sub-Agent | Purpose |
|---|---|
| SectionWriter | LLM generates each section (exec summary, pricing, product, news, trends) |
| ChartGenerator | matplotlib charts for price trends, comparison bars |
| Formatter | Assemble Markdown with TOC, charts, consistent styling |
| PDFRenderer | weasyprint Markdown→HTML→PDF |

**Pipeline:** write sections → generate charts → format → render PDF
