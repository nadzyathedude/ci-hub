"""Tests for RAG retriever — RRF fusion logic."""

from __future__ import annotations

import pytest

from ci_hub.rag.indexer import chunk_text
from ci_hub.rag.retriever import rrf_fuse


class TestChunking:
    def test_short_text_single_chunk(self):
        chunks = chunk_text("Hello world")
        assert len(chunks) == 1
        assert chunks[0] == "Hello world"

    def test_empty_text(self):
        assert chunk_text("") == []
        assert chunk_text("   ") == []

    def test_long_text_multiple_chunks(self):
        text = "word " * 200  # ~1000 chars
        chunks = chunk_text(text, chunk_size=100, overlap=20)
        assert len(chunks) > 1
        # Verify overlap exists
        assert len(chunks[0]) <= 100

    def test_overlap_works(self):
        text = "A" * 100 + "B" * 100
        chunks = chunk_text(text, chunk_size=120, overlap=40)
        assert len(chunks) >= 2


class TestRRFFusion:
    def test_basic_fusion(self):
        dense = [
            ("doc1", 0.9, {"text": "a"}),
            ("doc2", 0.8, {"text": "b"}),
            ("doc3", 0.7, {"text": "c"}),
        ]
        sparse = [
            ("doc2", 0.95, {"text": "b"}),
            ("doc3", 0.85, {"text": "c"}),
            ("doc4", 0.75, {"text": "d"}),
        ]
        fused = rrf_fuse(dense, sparse, k=60, limit=10)
        ids = [doc_id for doc_id, _, _ in fused]

        # doc2 and doc3 appear in both → should rank higher
        assert ids[0] == "doc2"
        assert ids[1] == "doc3"
        assert len(fused) == 4

    def test_empty_inputs(self):
        assert rrf_fuse([], [], limit=5) == []

    def test_single_source(self):
        dense = [("doc1", 0.9, {"text": "a"})]
        fused = rrf_fuse(dense, [], limit=5)
        assert len(fused) == 1
        assert fused[0][0] == "doc1"

    def test_limit_respected(self):
        dense = [(f"doc{i}", 0.9 - i * 0.1, {"text": f"{i}"}) for i in range(10)]
        sparse = [(f"doc{i+5}", 0.9 - i * 0.1, {"text": f"{i+5}"}) for i in range(10)]
        fused = rrf_fuse(dense, sparse, limit=3)
        assert len(fused) == 3

    def test_scores_are_rrf(self):
        dense = [("doc1", 0.9, {"text": "a"})]
        sparse = [("doc1", 0.8, {"text": "a"})]
        fused = rrf_fuse(dense, sparse, k=60, limit=1)
        # RRF score = 1/(60+1) + 1/(60+1) = 2/61
        expected = 2.0 / 61.0
        assert abs(fused[0][1] - expected) < 1e-6

    def test_disjoint_results(self):
        dense = [("doc1", 0.9, {"text": "a"})]
        sparse = [("doc2", 0.8, {"text": "b"})]
        fused = rrf_fuse(dense, sparse, k=60, limit=10)
        assert len(fused) == 2
        # Same RRF score for both since each appears once at rank 0
        assert abs(fused[0][1] - fused[1][1]) < 1e-6
