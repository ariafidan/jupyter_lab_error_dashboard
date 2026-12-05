# System Architecture & Technical Approach

**Owner:** Megane  
**Status:** Updated Draft for Team Review

---

## 1. System Structure (Decoupled Hybrid Architecture)

The dashboard is built as a **local-first JupyterLab 4 frontend extension** (TypeScript + React) that **does not fully depend on Juxl**. While it ingests xAPI logs from `@juxl/logging` (via our local `/xapi/statements` receiver or exported JSON files prepared by Dicle), it also captures native JupyterLab cell execution events, full code snapshots, and **Python 3.11 built-in error pointers + static `error_catalog.json` explanations** independently. This ensures full functionality even if Juxl logging is paused for privacy or lacks code-level diffs.

```text
+-----------------------------------------------------------------------+

|                        JupyterLab 4.6.4 Workspace                     |
|                                                                       |
|  +-----------------------+     Native Signals      +---------------+  |
|  |   Python Notebook     |------------------------>|  Direct Cell  |  |
|  |  (Learner runs code)  |                         |  & Py 3.11    |  |
|  +-----------------------+                         |  Pointers     |  |
|             |                                      +---------------+  |
|             | (Optional / Supplemental)                    |          |
|             v                                              |          |
|  +-----------------------+     Local Endpoint /            |          |
|  |    @juxl/logging      |----> raw_statements.jsonl       |          |
|  |   (xAPI Statements)   |             |                   |          |
|  +-----------------------+             v                   v          |
|                              +-------------------------------------+  |
|                              |   Data Normalizer & Local Store     |  |
|                              | (normalizer.py + error_catalog.json)|  |
|                              +-------------------------------------+  |
|                                                |                      |
|                                                v                      |
|  +-----------------------------------------------------------------+  |
|  |                 Error Dashboard UI (Megane)                     |  |
|  |                                                                 |  |
|  |  [Interactive Timeline + Tooltips]   [Traffic Light Filters]    |  |
|  |  [Chronological Event List]          [Error Detail & Vocab Box] |  |
|  |  [Categorized Past Solutions]        [Assistant & Variables]    |  |
|  +-----------------------------------------------------------------+  |
+-----------------------------------------------------------------------+
```

### Server & Database Decision

- **Database:** **No external database required.** Local JSONL logs (`juxl_logs/raw_statements.jsonl`) and browser storage (`IndexedDB` / `localStorage`) store session records and resolved error-to-fix pairs locally, paired with JSON import/export for reproducible demos.
- **Server:** **Lightweight Jupyter Server Extension (`routes.py` + `normalizer.py`).** Receives local Juxl xAPI POST requests (`200 OK`), extracts Python 3.11 built-in traceback line/column pointers, pairs errors with fixes, and serves normalized JSON to the frontend.

---

## 2. Technical Approach & Tool Comparison

| Option                                                              | Description                                                                                                                                  | Pros                                                                                                                                    | Cons                                                                                    | Decision     |
| :------------------------------------------------------------------ | :------------------------------------------------------------------------------------------------------------------------------------------- | :-------------------------------------------------------------------------------------------------------------------------------------- | :-------------------------------------------------------------------------------------- | :----------- |
| **1. Python 3.11 Built-In Pointers + Static Catalog (Recommended)** | Uses Python 3.11's native PEP 657 caret pointers, `compile()` offsets, and bundled `error_catalog.json` inside a JupyterLab React extension. | Zero extra dependencies; instant (0 ms) hover tooltips; works offline; resilient if Juxl is paused; no complex AST walkers to maintain. | Static explanations per error type rather than free-form AI prose.                      | **Selected** |
| **2. Custom Python AST Parser**                                     | Writing custom `ast.NodeVisitor` rules to analyze syntax and code structure.                                                                 | Fine-grained structural rules.                                                                                                          | High maintenance overhead; `ast.parse()` fails on `SyntaxError` before building a tree. | Rejected     |
| **3. Cloud LLM-Powered Dashboard**                                  | Sends every error to an external LLM API for explanations.                                                                                   | Flexible prose responses.                                                                                                               | High latency, API costs, privacy risks, and potential spoilers.                         | Rejected     |

### Confirmed Software & Assets

- **Environment:** JupyterLab `4.6.4` in Python `3.11` `.venv`, `@juxl/* v4.0.0` (optional input source).
- **Backend Stack:** Tornado handlers (`routes.py`) and Python 3.11 standard library (`json`, `re`, `traceback` / `compile` pointers in `normalizer.py`).
- **Frontend Stack:** TypeScript, React, JupyterLab UI tokens (`@jupyterlab/notebook`, `@jupyterlab/apputils`), and bundled `error_catalog.json` for instant hover tooltips, plain-text translations, and vocabulary definitions.

---

## 3. Unresolved Decisions

1. **Direct Capture Priority vs. Juxl Import:** Confirm with Dicle whether live sessions should merge direct JupyterLab execution events with Juxl xAPI records into a single store, while keeping standalone JSON file loading for offline evaluation.
2. **Cross-Session Persistence:** Confirm with Emily whether "Previous Solutions" (Error Categorization) should persist across multiple lab sessions in browser storage or reset per study session.
