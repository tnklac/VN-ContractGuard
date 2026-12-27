# VN-ContractGuard — Full Pipeline & Codebase Review

**Reviewed Commit:** `main @ a7e08a7` (after merging PR #1 `feat/react-vite-fastapi-ui` and PR #2 `feat/live-llm-debate`)  
**Scope:** Full audit of `src/`, `frontend/`, `tests/`, `eval/`, `data/laws/`, `README.md`, `SPECS.md`, `problem.md`, and `.env.example`.

---

## Overall Verdict: **PASS (Ready for Live-LLM Benchmark & Defense)**

- **Lint (`uv run ruff check src/ tests/ eval/`):** `All checks passed!` (0 errors).
- **Tests (`uv run pytest -v`):** **40/40 passed** in `2.39s` (including 10 Spy LLM prompt & KB coverage tests in [test_live_llm_prompts.py](file:///home/cyme/tnisl/cs311/do_an_new/tests/test_live_llm_prompts.py) and 3 FastAPI integration tests in [test_api.py](file:///home/cyme/tnisl/cs311/do_an_new/tests/test_api.py)).
- **Frontend Build (`cd frontend && npm run build`):** `tsc -b && vite build` passed with 0 TypeScript errors; FastAPI serves the compiled SPA on `/`.
- **200-Sample Offline Ablation ([eval_report.md](file:///home/cyme/tnisl/cs311/do_an_new/eval/results/eval_report.md)):** Monotonic progression across all 4 modes (`full`: `ILLEGAL` P=`92.9%`, R=`55.7%`, F1=`69.6%`, `Macro-F1`=`60.7%`, `SAFE FPR`=`3.8%`, `Citation P`=`76.1%`, `Citation EM`=`45.7%`, `Self-Correction Gain`=`+21.0%`, `MCP Success`=`100.0%`).

---

## Component-by-Component Audit

| Component | Status | Evidence & Notes |
| :--- | :---: | :--- |
| **1. Static & Lint Check** | **PASS** | `uv run ruff check src/ tests/ eval/` exited `0` (`All checks passed!`). |
| **2. Test Suite (40 tests)** | **PASS** | 40/40 passed covering parser/PII, MCP (`in_process` & `stdio`), rules, Agentic RAG, Debate/LangGraph, Memory/CLI, FastAPI endpoints, E2E, Spy LLM prompt integrity, and 17/17 KB citation coverage. |
| **3. Statutory Data (`data/laws/`)** | **PASS** | `blld_2019.json` (38 articles including Điều 40), `blds_2015_ltm_2005.json` (18 articles), `legal_updates.json` (NĐ 145/2020, NĐ 293/2025 lương tối thiểu vùng 2026, NĐ 283/2026 xử phạt lao động, LDN 2020). Covers 100% (17/17) expected citations in `dataset_200.json`. |
| **4. Parser & PII Masking (`parser/`)** | **PASS** | Deterministic (0 LLM): masks Email, Bank Account, CCCD/CMND (with currency guard), VN Phone; parses `.txt`, `.md`, `.pdf`, `.docx`, raw text; splits clauses and routes into 5 specialist categories. |
| **5. LLM Providers (`llm/`)** | **PASS** | Tiered `fast_llm` vs `reasoning_llm`; `GeminiProvider` uses `x-goog-api-key` header + `retryDelay` backoff + thinking-part filtering; `OpenAICompatibleProvider` supports reasoning models (`o1`/`o3`/`o4`/`gpt-5` without `temperature`) + 429 retry/fail-fast + token tracking. |
| **6. MCP Server & Client** | **PASS** | 4 Tools (`search_law_db`, `web_search_legal_update`, `check_labor_rules`, `export_review_report`), 3 Resources, 1 Prompt; both `in_process` and real `stdio` transports verified. |
| **7. Agentic RAG (`rag/agentic_rag.py`)** | **PASS** | Adaptive routing (`NO_RETRIEVAL`, `SIMPLE_RAG`, `AGENTIC_RAG`), full statutory `content` carried in `LegalCitation.prompt_text`, concise query rewrite, web/decree fallback, hard `max_retries=2`. |
| **8. Multi-Agent Debate & LangGraph** | **PASS** | True 2-way debate: shared `law_context` + `rule_context` across all 3 agents, round 2 `Advocate` directly rebuts round 1 `Counsel`, fair live-LLM ablation (`LABEL_GUIDE`, regex isolated to `is_offline`), `tool_error` mechanism for Judge to overturn misread rule checks, Citation Guardrail + clean citations on `SAFE`/`UNFAVORABLE`. |
| **9. FastAPI + React/Vite UI & CLI** | **PASS** | `api.py` + `frontend/` (React 19 + Vite + Tailwind v4) + `cli.py` (`audit`, `mcp-info`, `serve`). Replaces Streamlit cleanly and runs on 1 port. |
| **10. Eval & 200-Sample Benchmark** | **PASS** | `dataset_200.json` (70 `ILLEGAL` incl. 28 colloquial traps, 50 `UNFAVORABLE`, 80 `SAFE` incl. 30 tricky lawful traps), zero leakage, `eval/run_eval.py` supports `--provider`, `--limit`, `--concurrency`, `--delay`, `--output-suffix`. |

---

## Next Steps for Final Course Report

1. **Run Official Live-LLM Benchmark:** Execute `eval/run_eval.py` with a live provider (`openai`, `gemini`, or `deepseek` via OpenAI-compatible base URL) on 20–40 stratified samples first, then full 200 samples to publish live-LLM ablation metrics post-PR #2.
2. **Optional UI Enhancement:** Surface `LegalCitation.content` (full statutory text now returned by the API) inside [ClauseInspector.tsx](file:///home/cyme/tnisl/cs311/do_an_new/frontend/src/components/ClauseInspector.tsx) alongside `summary`.
3. **Optional Contract-Level E2E Benchmark:** Complement the 200 clause-level benchmark with 15–20 full contracts to measure Parser accuracy, PII Masking Recall, Missing Mandatory Clause F1, and real Parallel Analysis speedup.
