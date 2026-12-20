<!-- # jupyter_lab_extension_not_named_yet -->

# Pedagogical Python Error Dashboard for JupyterLab

A learner-focused Error Dashboard extension for **JupyterLab 4** designed to reduce beginner frustration and build debugging competence. Unlike production monitoring tools, this dashboard translates Python errors into plain language, provides interactive hover tooltips, visualizes session timelines, and surfaces a learner's own previously solved errors of the same type.

---

## Project Structure

```text
jupyter_lab_error_dashboard/
├── Design.md                         # Core pedagogical & UI design concept
├── README.md                         # Setup guide & repository overview
├── .gitignore                        # Excluded build outputs, caches & virtual environments
└── docs/
    └── technical/
        ├── architecture.md           # System structure & decoupled technical approach
        ├── components.md             # Modular React UI component specifications
        ├── data-contract.md          # Shared JSON schema (xAPI / direct capture)
        ├── interaction-rules.md      # UI state transitions & edge-case rules
        ├── implementation-plan.md    # Task breakdown & team ownership
        ├── verification-plan.md      # Functional checklist & demo script
        └── fixtures/
            ├── error_catalog.json    # Static beginner error tooltips & glossary
            └── sample_session.json   # Shared test session fixture
```

---

## Team Roles & Ownership

- **Megane:** Technical blueprint, dashboard UI components, timeline & tooltip interactions, direct JupyterLab execution capture.
- **Dicle:** xAPI log import/normalization (`@juxl/logging`), error-to-fix record pairing, joint data contract maintenance.
- **Tristan:** UI prototype design & interaction rules review.
- **Emily:** Pedagogical evaluation & study alignment.

---

## Local Setup Guide (Windows / `cmd.exe`)

### Prerequisites

Make sure the following tools are installed and available in your system `PATH`:

- **Git**
- **Python 3.11** (installable side-by-side alongside newer Python versions via the Windows Python Launcher `py`)
- **Node.js (v18 or v20 LTS)** & `npm`

### 1. Clone Repository & Create Virtual Environment

Open **Windows Command Prompt (`cmd`)** (not PowerShell) and run:

```cmd
git clone https://github.com
cd jupyter_lab_error_dashboard

py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
```

### 2. Install JupyterLab 4.6.4 & Juxl Extensions

Install JupyterLab and the `@juxl` logging extensions (`--no-build` defers compilation until dependency conflicts are resolved):

```cmd
pip install jupyterlab==4.6.4
jupyter labextension install @juxl/juxl-extension@4.0.0 @juxl/logging@4.0.0 @juxl/log-console@4.0.0 --no-build
```

### 3. Build Frontend Assets & Resolve Dependency Conflicts

Run the initial build and apply the staging fixes for `deep-equal` and `@types/react`:

```cmd
jupyter lab build --dev-build=False --minimize=False

npm install --prefix "%VIRTUAL_ENV%\share\jupyter\lab\staging" deep-equal --no-save
copy /Y "%VIRTUAL_ENV%\Lib\site-packages\jupyterlab\staging\yarn.lock" "%VIRTUAL_ENV%\share\jupyter\lab\staging\yarn.lock"
jupyter lab build --dev-build=False --minimize=False

pushd "%VIRTUAL_ENV%\share\jupyter\lab\staging"
jlpm dedupe @types/react
popd

jupyter lab build --dev-build=False --minimize=False
```

### 4. Verify Installation

Confirm all extensions are enabled without errors:

```cmd
jupyter labextension list
```

---

## Starting JupyterLab

Whenever you return to work on the project, open `cmd` inside the repository folder, activate `.venv`, and start JupyterLab:

```cmd
.venv\Scripts\activate
jupyter lab
```

_(Tip: If browser caching hides newly built extensions after a rebuild, press `Ctrl + Shift + R` in the browser to perform a hard refresh)._

---

## Documentation & Handover Status

- **Current Phase:** Technical Planning & Architecture Handover (`docs/technical/`).
- **Next Phase:** Extension scaffolding (`copier`), parallel implementation of Dicle's xAPI normalizer and Megane's React dashboard components against `docs/technical/data-contract.md`.

## Extension Scaffolding ('copier')

### 1. Open cmd and Activate .venv

```cmd
.venv\Scripts\activate
pip install copier jinja2-time
```

### 2. Run copier to generate the extension template

```cmd
copier copy --trust gh:jupyterlab/extension-template .
```

### 3. Install and Link the Extension in Dev Mode

The JupyterLab frontend-and-server extension template is now generated. Next, link it to the .venv in editable development mode so JupyterLab loads both the React frontend and the Python server extension.

```cmd
pip install -e .
jupyter labextension develop . --overwrite
jlpm build
```

### 4. Verify Both Parts Are Registered

```cmd
jupyter server extension list
jupyter labextension list
```

Expected output:

- Under jupyter server extension list: jupyter_lab_error_dashboard enabled OK
- Under jupyter labextension list: jupyter_lab_error_dashboard v0.1.0 enabled OK (alongside the @juxl/* extensions).

### Actual Status:

- Extension Scaffolding & Server Route: The JupyterLab 4 extension is linked in dev mode and actively receiving Juxl xAPI statements into juxl_logs/raw_statements.jsonl

## Next Step: Build the Dashboard Backend API & Frontend UI

### Opened Question:

What can be used as an alternative to AST(Abstract Syntax Tree used to inspect the stucture of a student's code safely without executing i. It is used for Static Linting, MameError Help, SyntaxError Detection and Generating Fix Previews ) ???


**Possible solution: Runtime Traceback Parsing + Pedagogical Error Catalog (Alternative to AST)**

Rather than statically parsing student code with Python’s ast module, we built a lightweight three-part pipeline:

1. Runtime Traceback & Line-Pointer Extraction (normalizer.py & live_capture.ts): Extracts the exact exception type, error message, and faulty line number directly from Python 3.11’s native runtime tracebacks and @juxl/logging xAPI outputs.
2. Static Pedagogical Mapping (error_catalog.json): Maps each extracted exception type to curated plain-language explanations, traffic-light severity tiers, vocabulary definitions, debugging checklists, and safe Before/After code patterns.
3. Cell-Level Execution Diffing (fixLink): Pairs each failed cell execution with the learner’s next successful run on that same cell to surface their own real brokenCode vs. fixedCode diff.

**Why This Approach Is Better Than ast for Our Use Case**:

* Handles Broken & Incomplete Code (SyntaxError): ast.parse() crashes immediately on syntax or indentation errors—precisely when beginners need help most—whereas runtime traceback parsing captures and explains syntax errors reliably.
* Catches Runtime & Data Errors: Many beginner errors (KeyError, IndexError, ZeroDivisionError, ValueError, TypeError) depend on runtime variable values that static AST inspection cannot see.
* Zero Spoiler Risk & Higher Pedagogical Value: Auto-generating fixes via AST risks giving wrong hints or revealing homework answers; comparing the student's own failed run against their successful fix reinforces self-guided debugging.
* Lower Complexity & Faster Maintenance: Eliminates brittle AST tree-walking logic while keeping all beginner explanations centralized in an editable JSON catalog for easy iteration with Emily and Tristan.


10.12.2026


## 2. Python Backend & Juxl xAPI Normalizer (`jupyter_lab_error_dashboard/`)

* **Server Extension Routes (`routes.py` & `__init__.py`)**:
  * `POST /jupyter-lab-error-dashboard/xapi/statements`: Receives incoming `@juxl/logging` xAPI statements and appends them to `juxl_logs/raw_statements.jsonl`.
  * `GET /jupyter-lab-error-dashboard/events`: Normalizes logged statements into the v1.1 dashboard schema and serves them to the React frontend.


* Verify the Normalizer Setup

• POST /jupyter-lab-error-dashboard/xapi/statements (routes.py): Continues receiving live @juxl/logging statements into juxl_logs/raw_statements.jsonl.
• GET /jupyter-lab-error-dashboard/events (routes.py -> normalizer.py): Serves normalized JSON output directly in the browser at http://localhost:8888/jupyter-lab-error-dashboard/events (or via python -c "from pathlib import Path; from jupyter_lab_error_dashboard.normalizer import normalize_juxl_logs; print(normalize_juxl_logs(Path('juxl_logs/raw_statements.jsonl')))").

* **xAPI Log Normalizer (`normalizer.py`)**: Parses Juxl xAPI statements, extracts cell IDs, source code, and error messages, links errors to later successful executions in the same notebook/cell scope, and excludes the excess over 120 seconds per gap from the Juxl active-time estimate.

### 2.1 Explanations on how routes.py and normalizer.py work


1. **routes.py — The HTTP API Layer**

routes.py attaches custom URL endpoints to JupyterLab's Tornado web server so external extensions and browsers can send and request data:
* POST /jupyter-lab-error-dashboard/xapi/statements (XapiReceiverHandler):
	* Acts as a local Learning Record Store (LRS) for the @juxl/logging extension.
	* Whenever a student runs a cell in JupyterLab, @juxl/logging sends an HTTP POST request containing raw xAPI JSON statements to this endpoint.
	* routes.py accepts those statements (bypassing XSRF/CORS blocks for local logging) and appends each JSON object as a new line in juxl_logs/raw_statements.jsonl.

* GET /jupyter-lab-error-dashboard/events (EventsHandler):
	* Serves clean session data to any client (the React UI later, or the browser/curl while testing with Dicle).
	* When requested, it passes juxl_logs/raw_statements.jsonl into normalizer.py and returns the resulting structured JSON over HTTP.

2. **normalizer.py — The xAPI Log Translator & Fix-Pairer**

Raw xAPI statements from @juxl/logging are deeply nested, noisy, and record every cell run as an isolated event. normalizer.py (normalize_juxl_logs) transforms that raw log 
file into the data contract's format:

* Filters & Parses Raw xAPI Statements: Reads raw_statements.jsonl line by line, keeps cell execution events, and extracts the cell ID, timestamp, Python source code, and raw error/traceback message.

* Classifies Outcomes & Errors: Distinguishes "success" runs from "error" runs and identifies the Python exception type (e.g., ZeroDivisionError, NameError, SyntaxError).

* Pairs Errors with Their Fixes (fixLink): Tracks unresolved errors per cell (open_errors_by_cell). When that same cell later runs without error, normalizer.py links the earlier error event to the successful fix event, saving both the brokenCode and fixedCode.
* Calculates Active Time-to-Fix: Measures how many seconds elapsed between the error and the successful fix, automatically subtracting idle gaps (>= 5 minutes) so coffee breaks don't skew learning metrics.

![alt text](image.png)

### 2.2 How Errors Are Captured After a Student Runs Code

When a student writes Python code in a JupyterLab cell and presses Shift + Enter, errors are captured through two independent pipelines that both output the exact same schemaVersion: "1.1" event structure:

Path A: Juxl xAPI Logging Pipeline (@juxl/logging → routes.py → normalizer.py)

1. Cell Execution Event: The @juxl/logging JupyterLab extension detects the cell execution and kernel result, packaging it into an xAPI statement (including cell ID, timestamp, cell source code, and any error name/traceback).
2. HTTP Ingestion (routes.py): @juxl/logging sends a POST request to /jupyter-lab-error-dashboard/xapi/statements, which appends the raw JSON statement to juxl_logs/raw_statements.jsonl.
3. Normalization & Fix Pairing (normalizer.py): When /jupyter-lab-error-dashboard/events is requested, normalizer.py reads raw_statements.jsonl, extracts the exception type and faulty line, pairs unresolved errors with the next successful run on that same cell (fixLink), and computes active time-to-fix (excluding idle pauses ≥ 5 minutes).

Path B: Direct JupyterLab Execution Capture (src/live_capture.ts)

1. Notebook Signal Listener: live_capture.ts attaches directly to JupyterLab's INotebookTracker and listens to NotebookActions.executed whenever any cell finishes running.
2. Output Inspection: It inspects the executed cell's outputs—if an error output (ename, evalue, traceback) is present, it extracts the error type, line number, and source lines into a schemaVersion: "1.1" event in browser memory.
3. Instant Fix Linking: If that same cell previously had an open error and now runs with zero error outputs, live_capture.ts immediately marks the earlier error as resolved and attaches the brokenCode vs. fixedCode diff.



## 3. Windows Build, TypeScript 6, & JupyterLab 4.6.4 Fixes

* **TypeScript 6 Compatibility (`tsconfig.json`)**: Added `"moduleResolution": "bundler"`, `"resolveJsonModule": true`, `"skipLibCheck": true`, and `"include": ["src/*", "src/*.json","src/**/*.ts", "src/**/*.tsx"]` so JSON fixtures compile cleanly without third-party `@jupyterlab/*` declaration conflicts.
* **JupyterLab 4.6.4 Dependency Alignment (`package.json`)**: Updated pinned `"4.0.0"` `@jupyterlab/*` dependencies to `"^4.0.0"` so `jupyter labextension list` validates `jupyter_lab_error_dashboard v0.1.0 enabled ok`.
* **Editable Install & Linking**: Installed `hatchling`, `hatch-jupyter-builder`, `hatch-nodejs-version`, and `editables` into `.venv` and linked both the server extension and prebuilt labextension in development mode.

## 4. Megane (live capture, dashboard layout, error detail view, analytics) & Dicle (Debugging Assistant(rules, concepts), timeline, past solutions)

1. Step 1: the Dashboard Layout Shell (src/dashboard_layout.tsx) + Types (src/types.ts)
	* Sets up the responsive 4-zone layout (Header, Dicle's Timeline Slot, Traffic-Light Filter Bar, and Split-Panel Workspace) with clean plug-in slots where Dicle can later drop in her Timeline, Concepts, Rules, and Past Solutions components.

2. Step 2: the Live Notebook Execution Capture (src/live_capture.ts)
	* Captures cell executions in real time via INotebookTracker and pairs errors with fixes (fixLink).

3. Step 3: the Error Detail View (src/components/ErrorDetailView.tsx)
	* Renders the plain-language explanation, line-highlighted code pointer, Before/After fix diff, and a clean slot for Dicle's Concepts & Past Solutions tabs.

4. Step 4: the Student Analytics Drawer (src/components/AnalyticsDrawer.tsx)
	* Computes total runs, resolution rate, average active time to fix, and recurring error stats.