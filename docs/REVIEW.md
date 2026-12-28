# VN-ContractGuard — Full Pipeline & Codebase Review

**Reviewed Commit:** `main @ bcf48d9` (after merging PR #1 $\rightarrow$ PR #8: React/Vite/FastAPI UI, Live LLM Debate, Judge Closed Citations, Smart Contract Parser, Debate `tool_error` & Transcript Hardening, Docs Consolidation & Offline Mode Removal)  
**Scope:** Full audit of `src/`, `frontend/`, `tests/`, `eval/`, `data/laws/`, `docs/`, `README.md`, and `.env.example`.

---

## Overall Verdict: **PASS (Production-Clean & Ready for Live-LLM Benchmark / Defense)**

- **Lint (`uv run ruff check src/ tests/ eval/`):** `All checks passed!` (0 errors).
- **Tests (`uv run pytest -v`):** **73/73 passed** in `2.37s` (covering parser/DOCX tables/auto-numbering, PII masking, MCP `in_process` & `stdio`, deterministic rules, Agentic RAG, Multi-Agent Debate + grounded `tool_error` + full transcript, closed `law_catalog`, FastAPI endpoints, E2E, Spy LLM prompt integrity, and 17/17 KB citation coverage).
- **Frontend Build (`cd frontend && npm run build`):** `tsc -b && vite build` passed in `1.07s` with 0 TypeScript errors; FastAPI serves the compiled SPA on `/`.
- **Zero Offline Dead Code:** `HeuristicOfflineProvider` and all `is_offline` regex branches completely removed from `src/`, `frontend/`, `eval/run_eval.py`, and `.env.example`; unit tests use isolated `StubLLMProvider` in `tests/conftest.py`.

---

## Component-by-Component Audit

| Component | Status | Evidence & Notes |
| :--- | :---: | :--- |
| **1. Static & Lint Check** | **PASS** | `uv run ruff check src/ tests/ eval/` exited `0` (`All checks passed!`). |
| **2. Test Suite (73 tests)** | **PASS** | 73/73 passed including 23 real-contract parser tests, 15 Spy LLM & debate hardening tests, 3 FastAPI tests, and 17/17 KB coverage check. |
| **3. Statutory Data (`data/laws/`)** | **PASS** | `blld_2019.json` (38 articles incl. Điều 40), `blds_2015_ltm_2005.json` (18 articles), `legal_updates.json` (NĐ 145/2020, NĐ 293/2025 lương tối thiểu vùng 2026, NĐ 283/2026 xử phạt lao động, LDN 2020). Covers 100% (17/17) expected citations in `dataset_200.json`. |
| **4. Smart Parser & PII Masking (`parser/`)** | **PASS** | Deterministic (0 LLM): `docx_reader.py` reads Word tables in-place & restores Word XML auto-numbering; `document_parser.py` normalizes NFC accents, splits long articles (`D3-1`, `D3-2`) repeating list lead-ins, handles signature/appendix blocks; `PIIMasker` masks Email, Bank Account, CCCD/CMND (with currency guard), VN Phone. |
| **5. LLM Providers (`llm/`)** | **PASS** | Live-only (`gemini`, `openai`, `ollama`) with explicit missing-key errors; `GeminiProvider` uses `x-goog-api-key` header + `Semaphore(4)` + `retryDelay` backoff + thinking-part filtering; `OpenAICompatibleProvider` supports OpenAI/DeepSeek/OpenRouter reasoning models + 429 retry/fail-fast + token tracking. |
| **6. MCP Server & Client** | **PASS** | 4 Tools (`search_law_db`, `web_search_legal_update`, `check_labor_rules`, `export_review_report`), 3 Resources, 1 Prompt; both `in_process` and real `stdio` transports verified. |
| **7. Agentic RAG (`rag/agentic_rag.py`)** | **PASS** | Adaptive routing (`NO_RETRIEVAL`, `SIMPLE_RAG`, `AGENTIC_RAG`), full statutory `content` carried in `LegalCitation.prompt_text`, concise query rewrite ($\le 40$ words), web/decree fallback, hard `max_retries=2`. |
| **8. Multi-Agent Debate & LangGraph** | **PASS** | True 2-way debate: shared `law_context` + `rule_context`, full multi-round `debate_transcript`, balanced `employer` role, closed `law_catalog` citation picking, grounded `_normalize_tool_error` (rejects `"Không có"`/`"None"` & ungrounded excuses), Citation Guardrail, and per-article `safety_score` deduction. |
| **9. FastAPI + React/Vite UI & CLI** | **PASS** | `api.py` + `frontend/` (React 19 + Vite + Tailwind v4) + `cli.py` (`audit`, `mcp-info`, `serve`), all running on 1 port. |
| **10. Docs & Benchmark (`docs/`, `eval/`)** | **PASS** | All docs consolidated under `docs/` (`problem.md`, `SPECS.md`, `REVIEW.md`, `Buổi 7_Agentic.pdf`); `dataset_200.json` verified 200/200 unique, balanced, 0 leakage. |

---

## Remaining Minor / Next Steps

1. **Run Official Live-LLM Benchmark:** Execute `eval/run_eval.py` with a live provider (`openai` / DeepSeek / `gemini`) on 20 stratified samples first, then full 200 samples for the final course report.
2. **Minor Polish (Optional):** Replace the character-based `estimated_tokens` formula in `graph.py` with the actual `total_prompt_tokens + total_completion_tokens` already tracked by `BaseLLMProvider`.
3. **Optional Contract-Level E2E Benchmark:** Complement the 200 clause-level benchmark with 15–20 full contracts to measure Parser, PII Masking Recall, and Missing Mandatory Clause F1 end-to-end.
