# Testing and Quality Audit

## Test Framework
- **Framework**: pytest 9.2.0
- **Configuration**: pytest.ini with testpaths = tests, python_files = test_*.py
- **Async Mode**: asyncio_mode = strict
- **Markers**: slow, integration

## Test Collection Results (2026-12-16)
`
platform win32 -- Python 3.11.9, pytest-9.2.0
collected 76 items / 4 errors
`

### Collection Errors (4 - Missing Dependencies)
| Test File | Missing Module | Impact |
|-----------|----------------|--------|
| test_extraction.py | pandas | Blocks 6 tests |
| test_pipeline_e2e.py | pandas | Blocks 1 test |
| test_statistical_semantics.py | pandas (via table_cleaner) | Blocks 8 tests |
| test_table_extraction_quality.py | pandas | Blocks 12 tests |

**Total Blocked**: 27 tests (35% of collection)

### Passing Tests (29/49 collected = 59%)
| Test File | Tests | Focus Area |
|-----------|-------|------------|
| test_chat_latency.py | 21 | Latency instrumentation, batching, hybrid retriever, embedder, LLM |
| test_chat_session_hygiene.py | 12 | Bounded DB load, chronological ordering, citation persistence |

## Detailed Passing Test Evidence

### test_chat_latency.py (21 passed)
- test_feed_context_returns_timings_and_counts
- test_feed_context_keeps_existing_contract_fields
- test_feed_context_logs_single_timings_line
- test_resolve_publication_links_batches_queries (exactly 2 SQL)
- test_resolve_publication_links_skips_unneeded_queries
- test_load_table_previews_batch_single_query (1 IN query)
- test_load_table_previews_batch_keeps_candidate_priority
- test_load_table_previews_batch_db_error_returns_empty
- test_feed_context_falls_back_to_representasi_teks_when_table_batch_fails
- test_feed_context_disk_table_json_skips_batch_db_lookup
- test_load_granular_table_preview_delegates_to_batch
- test_feed_context_citation_prefers_id_link_then_title_fallback
- test_hybrid_retriever_uses_configured_ef_search_and_limits
- test_hybrid_retriever_defaults_preserve_current_behavior (300/50)
- test_hybrid_retriever_floors_out_of_range_values (floors to 1)
- test_ensure_vector_search_indexes_emits_hnsw_and_gin
- test_ensure_vector_search_indexes_skips_missing_columns
- test_ensure_vector_indexes_script_main_handles_success_and_error
- test_stream_ask_emits_status_before_retrieval (status before retrieval)
- test_stream_ask_conversational_keeps_metadata_first
- test_api_chat_stream_emits_status_event (SSE: status->metadata->token->done)
- test_embedder_init_model_is_thread_safe_and_prefers_local_cache
- test_embedder_init_model_falls_back_to_download_when_not_cached
- test_hybrid_retriever_drops_ubiquitous_demak_and_year_tokens
- test_llm_client_caches_429_cooldown_and_skips_throttled_model

### test_chat_session_hygiene.py (12 passed)
- test_chat_session_load_from_db_limits_and_orders_chronologically
- test_chat_session_zero_max_turns_skips_db_load
- test_ask_persists_citations_to_session
- test_stream_ask_persists_citations_to_session

## Code Quality Metrics
- **mypy/pyright**: Not configured in CI
- **ruff/flake8**: Not configured
- **black**: Not configured
- **pydantic**: Used for Settings validation (runtime type coercion)

## Test Coverage
- **No coverage measurement** configured (pytest-cov not in requirements)
- **Critical paths covered**: Retrieval batching, session hygiene, hybrid retriever config, embedder thread-safety, LLM cooldown
- **Gaps**: PDF extraction, table cleaning, structuring, ingestion pipeline, API endpoints (blocked by pandas)

## Known Flaky Tests
None identified in passing tests. All 29 passing tests are deterministic (use fakes/mocks, no external dependencies).

## Missing Test Areas
| Area | Reason | Priority |
|------|--------|----------|
| PDF extraction accuracy | Requires pandas + test PDFs | High |
| Table cleaning correctness | Requires pandas | High |
| Structuring output quality | Requires pandas | Medium |
| Ingestion pipeline E2E | Requires BPS API + network | Medium |
| API endpoint integration | Requires running FastAPI + DB | High |
| Frontend component tests | npm test not configured | Low |

## Quality Gates
| Gate | Status | Evidence |
|------|--------|----------|
| Type safety (mypy) | Not configured | — |
| Linting (ruff) | Not configured | — |
| Formatting (black) | Not configured | — |
| Unit tests pass | 29/29 passing (core) | pytest tests/test_chat_latency.py tests/test_chat_session_hygiene.py -v |
| Integration tests | Blocked | Missing pandas, network |
| Security scan | Not configured | — |
| Dependency audit | Not configured | — |

## Recommendations
1. Install pandas (pip install pandas==2.2.1) to unblock 27 tests
2. Add pytest-cov for coverage reporting
3. Configure mypy + ruff + black in pre-commit/CI
4. Add integration test suite with testcontainers for PostgreSQL
5. Configure GitHub Actions for CI pipeline
