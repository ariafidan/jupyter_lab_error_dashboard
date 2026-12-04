# Technical Blueprint: Pedagogical Python Error Dashboard

## 1. Architectural Vision: Local-First & Deterministic

To keep the dashboard **instantaneous (0 ms latency)**, **100% deterministic**, **offline-capable**, and **free of external API costs**, the system relies on **Python 3.11's built-in error pointers** and a **bundled static knowledge base (`error_catalog.json`)** rather than LLMs or custom AST parsers.

```text
[Student runs cell]
       │
       ├──► 1. Juxl (@juxl/logging) ──► POST /xapi/statements ──► juxl_logs/raw_statements.jsonl
       │
       └──► 2. Dashboard Extension (JupyterLab 4.6.4)
                  ├── Python Backend (normalizer.py)
                  │     ├── Parses RWTH xAPI statements & tracebacks
                  │     ├── Extracts Python 3.11 line & column pointers (PEP 657 / compile)
                  │     └── Pairs error runs with fixing runs (Error-to-Fix diffs)
                  │
                  └── React Frontend (src/)
                        ├── Direct NotebookActions listener (works even if Juxl is paused)
                        ├── error_catalog.json (instant hover tooltips & glossary)
                        └── Timeline, Error Detail View & Categorized Past Solutions
```

---

## 2. Currently Installed Components & Their Roles

| Component / Package                      | Version         | Role in the Project                                                                                                |
| :--------------------------------------- | :-------------- | :----------------------------------------------------------------------------------------------------------------- |
| **Python Virtual Environment (`.venv`)** | Python `3.11.9` | Isolated runtime providing Python 3.11's fine-grained PEP 657 error pointers (`~~~^~~~`).                          |
| **`jupyterlab`**                         | `4.6.4`         | Core web-based interactive development environment hosting the notebook and dashboard widget.                      |
| **`@juxl/juxl-extension`**               | `4.0.0`         | Main Juxl UI plugin providing logging settings and privacy controls (_Anonymous_, _Pseudonymous_, _Personalized_). |
| **`@juxl/logging`**                      | `4.0.0`         | Captures user interactions and cell execution outcomes as standardized RWTH xAPI statements.                       |
| **`@juxl/log-console`**                  | `4.0.0`         | Developer console widget for inspecting live xAPI log streams inside JupyterLab.                                   |
| **`copier` & `jinja2-time`**             | Latest          | Scaffolding tools used to generate the official `frontend-and-server` JupyterLab 4 extension structure.            |
| **`Node.js` & `jlpm`**                   | Node `22.x`     | Compiles TypeScript/React frontend components (`jlpm build`) and manages frontend dependencies.                    |

---

## 3. Built-In Tools & Static Assets (Zero Extra Dependencies)

Instead of adding external parsers or AI SDKs, the dashboard uses tools already built into Python 3.11 and our repository:

1. **Python 3.11 Traceback & `compile()` Offsets (`normalizer.py`):**
   - Extracts exact `errorLine`, `columnOffset`, and `faultyToken` directly from Python 3.11's PEP 657 caret lines (`~~~~^~~~~`) and built-in `SyntaxError` offsets—no custom AST tree walkers needed.
2. **Static Error Knowledge Base (`error_catalog.json`):**
   - Bundled JSON dictionary covering the top 12 Python beginner exceptions plus best-practice hints.
   - Powers **instant hover tooltips** (`shortTooltip`), **plain-text explanations** (`vocabDefinition`), **guided checklists**, and **before/after examples** with zero network latency.
3. **Direct JupyterLab Signal Listener (`NotebookActions.executed`):**
   - Captures cell executions, full `sourceLines`, and error-to-fix diffs directly in the frontend so the dashboard works independently even when Juxl logging is paused.
4. **Silent Kernel Variable Snapshot _(Optional Enhancement)_:**
   - Queries the active Python kernel via `kernel.requestExecute` (`silent: true`) upon runtime errors to populate the **Variable Inspector** (`name`, `type`, `value`).

---

## 4. Team Implementation Split

- **Dicle (`feature/backend-data-pipeline`):** Maintains `normalizer.py` and `routes.py`—parsing `raw_statements.jsonl`, extracting Python 3.11 pointers, computing active `timeToFixSeconds` (excluding idle gaps > 2 min), and serving `GET /jupyter-lab-error-dashboard/events`.
- **Megane (`feature/dashboard-ui`):** Maintains `src/` and `error_catalog.json`—building the JupyterLab React widget, interactive timeline with hover tooltips, error detail view, and categorized past solutions browser.
