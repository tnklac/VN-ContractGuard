# VN-ContractGuard — Independent Full Pipeline & Codebase Review

**Reviewer:** `reviewer`  
**Scope:** Full audit of `src/`, `tests/`, `eval/`, `data/laws/`, `app.py`, `README.md`, and `.env.example` against [SPECS.md](file:///home/cyme/tnisl/cs311/do_an_new/SPECS.md) and [problem.md](file:///home/cyme/tnisl/cs311/do_an_new/problem.md).

---

## Overall Verdict: **PASS WITH MINOR NOTES**

Following resolution of the initial Major findings:
- **Lint (`uv run ruff check src/ tests/ eval/ app.py`):** `All checks passed!` (0 errors).
- **Tests (`uv run pytest -v`):** **27/27 passed** in 1.86s.
- **200-Sample Evaluation (`eval/results/eval_report.md`):** Freshly regenerated across all 4 ablation modes (`full` mode: `ILLEGAL` P=92.9%, R=55.7%, F1=69.6%, Macro-F1=60.7%, SAFE FPR=3.8%, Tricky SAFE Trap FPR=6.7%, Citation EM=51.4%, MCP Tool Success Rate=100.0%).

All Critical and Major issues are resolved; only Minor production-hardening notes remain.

---

## Component-by-Component Audit

| Component | Status | Evidence & Notes |
| :--- | :---: | :--- |
| **1. Static & Lint Check** | **PASS** | `uv run ruff check src/ tests/ eval/ app.py` exited with code `0` (`All checks passed!`). |
| **2. Test Suite** | **PASS** | `uv run pytest -v` passed **27/27** tests in 1.86s across parser/PII, MCP (`in_process` & `stdio`), deterministic rules, Agentic RAG, Debate/LangGraph, Memory/CLI, and 4-mode E2E. |
| **3. Statutory Data (`data/laws/`)** | **PASS** | `blld_2019.json`, `blds_2015_ltm_2005.json`, and `legal_updates.json` accurately encode BLLĐ 2019, BLDS 2015, LTM 2005, LDN 2020 (Art. 4.24), NĐ 145/2020, NĐ 12/2022, and NĐ 74/2024. |
| **4. Parser & PII Masking (`parser/`)** | **PASS** | `PIIMasker` masks Email, Bank Account, CCCD/CMND (with currency-unit guard), and VN Phone numbers; `document_parser.py` handles `.txt`, `.md`, `.pdf`, `.docx`, raw text, contract-type detection, and clause splitting. |
| **5. LLM Tiering (`llm/`)** | **PASS** | `factory.py` cleanly tiers `fast_llm` vs `reasoning_llm` across `heuristic`, `gemini`, `openai`, and `ollama`. `HeuristicOfflineProvider` provides deterministic offline execution. |
| **6. MCP Server & Client (`mcp_server/`, `mcp_client.py`)** | **PASS** | Real `FastMCP` server with 4 Tools, 3 Resources, 1 Prompt, and working `in_process` + `stdio` transports. `check_labor_rules` now exposes `repeated_probation`, `unlawful_termination_clause`, `clause_text`, and `contract_type` and is invoked genuinely via `mcp_client.call_tool(...)`. |
| **7. Agentic RAG (`rag/agentic_rag.py`)** | **PASS** | Adaptive routing (`NO_RETRIEVAL`, `SIMPLE_RAG`, `AGENTIC_RAG`), relevance grading, corrective loop (`Rewrite Query` -> `web_search_legal_update`), and hard `max_retries=2` bound are properly implemented. |
| **8. Multi-Agent Orchestration (`agents/`, `pipeline.py`)** | **PASS** | Real LangGraph `StateGraph` (`parse_and_mask` -> `parallel_specialist_analysis` -> `selective_debate` -> `synthesize_report`), `asyncio.gather` parallelism, `JudgeAgent` live JSON verdict parsing + Citation Guardrail, and `SessionMemory` + `FollowUpAgent`. |
| **9. CLI, UI & Docs (`cli.py`, `app.py`, `README.md`, `.env.example`)** | **PASS (Minor Note)** | `cli.py` (`audit`, `mcp-info`), `README.md`, and `.env.example` are clear and usable. See Minor note on `app.py` `stdio` lifecycle. |
| **10. Eval & 200-Sample Benchmark (`eval/`)** | **PASS** | `dataset_200.json` has exact 200 samples (`S001..S200`: 70 `ILLEGAL`, 50 `UNFAVORABLE`, 80 `SAFE`, 30 `safe_trap`, 28 `colloquial_illegal`), zero leakage in `src/`, and honest ablation metrics in `eval_report.md`. |

---

## Resolved Major Findings (Verified)

1. **Ruff Lint Errors (26 -> 0):** Fixed across `src/` and `eval/`; `uv run ruff check src/ tests/ eval/ app.py` now passes cleanly.
2. **`JudgeAgent` Live LLM Verdict Parsing ([debate.py](file:///home/cyme/tnisl/cs311/do_an_new/src/vn_contractguard/agents/debate.py#L148-L167)):** `JudgeAgent` now parses and applies `violation_type`, `severity`, `confidence_score`, and `suggested_redline` when running with non-heuristic `reasoning_llm` providers, while preserving deterministic offline behavior and Citation Guardrail enforcement.
3. **Genuine MCP `check_labor_rules` Invocation ([server.py](file:///home/cyme/tnisl/cs311/do_an_new/src/vn_contractguard/mcp_server/server.py#L71-L125), [specialists.py](file:///home/cyme/tnisl/cs311/do_an_new/src/vn_contractguard/agents/specialists.py#L172-L185)):** `server.py` exposes `repeated_probation`, `unlawful_termination_clause`, `clause_text`, and `contract_type`, and `specialists.py` invokes `mcp_client.call_tool("check_labor_rules", ...)` directly instead of bypassing MCP.

---

## Remaining Minor Notes

1. **Streamlit `stdio` Session Lifecycle Risk ([app.py](file:///home/cyme/tnisl/cs311/do_an_new/app.py#L49-L50), [app.py](file:///home/cyme/tnisl/cs311/do_an_new/app.py#L86-L93), [app.py](file:///home/cyme/tnisl/cs311/do_an_new/app.py#L153))**
   - `st.session_state.pipeline = ContractGuardPipeline()` persists across Streamlit reruns while `asyncio.run(...)` creates/closes a new event loop per action. This works for `in_process` (default), but if `MCP_TRANSPORT=stdio` is set, a persistent `stdio` `ClientSession` would be bound to a closed loop. Consider scoping `stdio` connections inside each `asyncio.run(...)` call and wrapping API calls with `st.error(...)` handling.
2. **`SAFE` False Positive Rate in `full` Mode (`3.8%` vs `2.5%` in `agentic_rag`)**
   - In [eval_report.md](file:///home/cyme/tnisl/cs311/do_an_new/eval/results/eval_report.md#L7-L10), `full` achieves major gains on `ILLEGAL F1` (`28.6%` -> `69.6%`), `Macro-F1` (`44.6%` -> `60.7%`), and `Citation EM` (`22.9%` -> `51.4%`), with `SAFE FPR` ticking up slightly from `2.5%` (2/80) to `3.8%` (3/80) and `Tricky SAFE Trap FPR` at `6.7%`.
3. **Minor Usability / Routing Notes**
   - [cli.py](file:///home/cyme/tnisl/cs311/do_an_new/src/vn_contractguard/cli.py): Exposes `audit` and `mcp-info`; an interactive follow-up Q&A subcommand could be added later.
   - [agentic_rag.py](file:///home/cyme/tnisl/cs311/do_an_new/src/vn_contractguard/rag/agentic_rag.py#L296-L301): `_law_filter` currently returns `"all"` regardless of `contract_type`.

---

## Production Readiness Notes (Live `gemini` / `openai` / `ollama` APIs)

1. **Retry/Backoff & Error Handling in [providers.py](file:///home/cyme/tnisl/cs311/do_an_new/src/vn_contractguard/llm/providers.py):** `GeminiProvider`, `OpenAICompatibleProvider`, and `OllamaProvider` call `resp.raise_for_status()` without retry on HTTP `429`/`503` rate limits.
2. **Concurrency Throttling:** Consider adding an `asyncio.Semaphore` in `SpecialistDispatcher.analyze_all()` and `ContractAuditGraph._node_selective_debate()` when calling external LLM APIs on large contracts to avoid burst rate-limit errors.
3. **Tavily Fallback:** `web_search_legal_update` safely falls back to `data/laws/legal_updates.json` with warning logging (`logger.warning(...)`) if `TAVILY_API_KEY` is unset or fails.
