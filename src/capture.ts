/**
 * src/live_capture.ts ( Part 1: In-Memory Store & Traceback Line Parser)
 * ---------------------------------------------------------------------
 * Megane's Part: Live Direct Notebook Execution Capture.
 *
 * How it works without AST:
 * - Listens directly to JupyterLab's `NotebookActions.executed` signal.
 * - Reads runtime cell outputs (`ename`, `evalue`, `traceback`) directly from
 *   the executed code cell model.
 * - Tracks unresolved errors per cell (`openErrorsByCell`) so when the student
 *   fixes the cell and re-runs it, we automatically compute active time-to-fix
 *   and store the `brokenCode` vs. `fixedCode` diff.
 */

/** Extends DashboardEvent with the notebook file path so the right sidebar
 *  can filter live runs to whichever notebook tab is currently active. */
export interface LiveDashboardEvent extends DashboardEvent {
  notebookPath: string;
}


import { CodeCell } from '@jupyterlab/cells';
import { NotebookActions, INotebookTracker } from '@jupyterlab/notebook';
import { IOutput } from '@jupyterlab/nbformat';
import rawCatalog from './error_catalog.json';
import {
  CodeContext,
  DashboardEvent,
  ErrorCategory
} from './types';

/** Typed lookup table matching the keys in `src/error_catalog.json` */
interface CatalogEntry {
  defaultCategory: ErrorCategory;
  shortTooltip: string;
  vocabDefinition: string;
  checklist: string[];
  exampleBefore: string;
  exampleAfter: string;
}
const ERROR_CATALOG = rawCatalog as Record<string, CatalogEntry>;

/** Idle pause threshold (5 minutes in ms) excluded from active time-to-fix */
const IDLE_THRESHOLD_MS = 5 * 60 * 1000;

/** In-memory chronological list of live-captured cell runs */
const capturedEvents: LiveDashboardEvent[] = [];


/** Maps `cellId` -> unresolved error events waiting for a successful re-run */
const openErrorsByCell = new Map<string, DashboardEvent[]>();

/** Tracks all execution timestamps (ms) to subtract idle breaks between runs */
const executionTimestampsMs: number[] = [];

/** Sequential counter for live-captured events in this browser session */
let liveExecutionCounter = 0;

/**
 * Strips ANSI terminal color codes (e.g. `\x1b[0;31m`) from Jupyter tracebacks
 * so line numbers and error messages can be parsed cleanly.
 */
function stripAnsiCodes(text: string): string {
  // eslint-disable-next-line no-control-regex
  return text.replace(/\u001b\[[0-9;]*m/g, '');
}

/**
 * Extracts the 1-based line number inside the notebook cell from Python's
 * runtime traceback (e.g. `Cell In[4], line 3` or `----> 3 x = 1 / 0`).
 */
function extractErrorLineFromTraceback(traceback: string[]): number | null {
  for (let i = traceback.length - 1; i >= 0; i--) {
    const cleanLine = stripAnsiCodes(traceback[i]);

    // Match Jupyter/IPython cell pointer arrow: `----> 3 ...`
    const arrowMatch = cleanLine.match(/--->\s*(\d+)/);
    if (arrowMatch) {
      return parseInt(arrowMatch[1], 10);
    }

    // Fallback: match `Cell In[...], line 3` or `File "<ipython-input-...>", line 3`
    const lineMatch = cleanLine.match(/line\s+(\d+)/i);
    if (lineMatch) {
      return parseInt(lineMatch[1], 10);
    }
  }
  return null;
}

/**
 * Assigns a default traffic-light severity tier when Dicle's rules catalog
 * has not yet classified the exception type.
 */
function inferDefaultCategory(errorType: string): ErrorCategory {
  if (errorType === 'SyntaxError' || errorType === 'IndentationError') {
    return 'critical';
  }
  if (errorType === 'DeprecationWarning' || errorType === 'UserWarning') {
    return 'hint';
  }
  return 'warning';
}

/**
 * Computes active seconds elapsed between `startMs` and `endMs`, subtracting
 * any idle gaps >= 5 minutes where the learner stepped away.
 */
function computeActiveTimeToFix(
  startMs: number,
  endMs: number
): { activeSeconds: number; idleExcludedSeconds: number } {
  const totalMs = Math.max(0, endMs - startMs);
  let idleMs = 0;

  // Gather all timestamps strictly inside [startMs, endMs]
  const points = [
    startMs,
    ...executionTimestampsMs.filter(t => t > startMs && t < endMs),
    endMs
  ].sort((a, b) => a - b);

  for (let i = 1; i < points.length; i++) {
    const gap = points[i] - points[i - 1];
    if (gap >= IDLE_THRESHOLD_MS) {
      idleMs += gap;
    }
  }

  return {
    activeSeconds: Math.round((totalMs - idleMs) / 1000),
    idleExcludedSeconds: Math.round(idleMs / 1000)
  };
}

/** Returns a shallow copy of all live-captured events for the Dashboard UI */
// export function getLiveCapturedEvents(): DashboardEvent[] {
//   return [...capturedEvents];
// }

/**
 * Part 2: Live Execution Listener & Error-to-Fix Pairing
 * ----------------------------------------------------------------------------
 * Subscribes to JupyterLab's `NotebookActions.executed` signal whenever any
 * code cell finishes running in any open notebook.
 */

/** Guard flag so we only attach the global execution listener once */
let isListenerAttached = false;

/**
 * Attaches the live cell execution listener to JupyterLab's `INotebookTracker`.
 *
 * @param notebookTracker - JupyterLab's active notebook tracker service
 * @param onEventCaptured - Callback invoked after each cell run so the Dashboard
 *                          widget refreshes automatically in real time
 */
export function attachDirectExecutionListener(
  notebookTracker: INotebookTracker,
  onEventCaptured: ((outcome: any) => void) | undefined
): void {
  // Keep `notebookTracker` referenced for future active-notebook scoping
  void notebookTracker;

  if (isListenerAttached) {
    return;
  }
  isListenerAttached = true;

  NotebookActions.executed.connect((_sender, args) => {
    const { cell, notebook, success } = args;

    // Only track Python CodeCells (ignore Markdown or Raw cells)
    if (!(cell instanceof CodeCell)) {
      return;
    }

    // Identify which notebook tab executed this cell (e.g. "Untitled.ipynb")
    const matchingPanel = 
      notebookTracker.find(panel => panel.content === notebook) ?? notebookTracker.currentWidget;

    const notebookPath = matchingPanel?.context.path ?? 'unknown.ipynb';

    const nowMs = Date.now();
    const isoTimestamp = new Date(nowMs).toISOString();
    executionTimestampsMs.push(nowMs);
    liveExecutionCounter += 1;

    // Stable cell identifier used to pair an error run with its subsequent fix
    const cellId = cell.model.id;
    const rawSource = cell.model.sharedModel.getSource();
    const sourceLines = rawSource.split('\n');
    const eventId = `live-${nowMs}-${liveExecutionCounter}`;

    // Inspect cell outputs for a Python error payload (`output_type === 'error'`)
    const outputs = cell.model.outputs;
    let errorOutput: IOutput | null = null;
    for (let i = 0; i < outputs.length; i++) {
      const candidate = outputs.get(i).toJSON();
      if (candidate.output_type === 'error') {
        errorOutput = candidate;
        break;
      }
    }

    // =========================================================================
    // CASE A: CELL RAISED AN EXCEPTION ('error')
    // =========================================================================
    if (!success || errorOutput !== null) {

      const errorType = String(errorOutput?.ename ?? 'RuntimeError');

      // Look up pedagogical category & plain explanation from error_catalog.json
      const catalogMatch = ERROR_CATALOG[errorType];

      const rawMessage = stripAnsiCodes(
        String(errorOutput?.evalue ?? 'Cell execution failed')
      );
      const traceback = Array.isArray(errorOutput?.traceback)
        ? (errorOutput?.traceback as string[])
        : [];
      const errorLine = extractErrorLineFromTraceback(traceback);

      const codeContext: CodeContext = {
        sourceLines,
        errorLine,
        columnOffset: null,
        faultyToken:
          errorLine !== null && sourceLines[errorLine - 1]
            ? sourceLines[errorLine - 1].trim()
            : null
      };

      const errorEvent: LiveDashboardEvent = {
        eventId,
        timestamp: isoTimestamp,
        cellId,
        executionCount: liveExecutionCounter,
        outcome: 'error',
        category: catalogMatch?.defaultCategory ?? inferDefaultCategory(errorType),
        errorType,
        errorSubPattern: null,
        rawMessage,
        // Placeholder until Dicle's Rules/Concepts catalog enriches it
        plainExplanation: catalogMatch?.shortTooltip ?? `${errorType}: ${rawMessage}`,
        notebookPath,
        codeContext,
        variableSnapshot: null,
        fixLink: null
      };

      capturedEvents.push(errorEvent);

      // Register this error as open for `cellId` until the student fixes it
      const existingOpen = openErrorsByCell.get(cellId) ?? [];
      existingOpen.push(errorEvent);
      openErrorsByCell.set(cellId, existingOpen);

      onEventCaptured?.(errorEvent);
      return;
    }

    // =========================================================================
    // CASE B: CELL EXECUTED CLEANLY ('success')
    // =========================================================================
    const successEvent: LiveDashboardEvent = {
      eventId,
      timestamp: isoTimestamp,
      cellId,
      executionCount: liveExecutionCounter,
      outcome: 'success',
      category: null,
      errorType: null,
      errorSubPattern: null,
      rawMessage: null,
      plainExplanation: null,
      notebookPath,
      codeContext: {
        sourceLines,
        errorLine: null,
        columnOffset: null,
        faultyToken: null
      },
      variableSnapshot: null,
      fixLink: null
    };

    capturedEvents.push(successEvent);

    // Check if this cell had any unresolved errors — if so, mark them resolved!
    const pendingErrors = openErrorsByCell.get(cellId);
    if (pendingErrors && pendingErrors.length > 0) {
      for (const errEvt of pendingErrors) {
        const timing = errEvt.timestamp === null
          ? { activeSeconds: null, idleExcludedSeconds: null }
          : computeActiveTimeToFix(Date.parse(errEvt.timestamp), nowMs);
        const brokenLines = errEvt.codeContext?.sourceLines ?? [];

        errEvt.fixLink = {
          status: 'resolved',
          fixEventId: eventId,
          resolvedTimestamp: isoTimestamp,
          activeTimeToFixSeconds: timing.activeSeconds,
          idleSecondsExcluded: timing.idleExcludedSeconds,
          brokenCode: brokenLines.join('\n'),
          fixedCode: sourceLines.join('\n')
        };
      }
      // Clear resolved errors for this cell
      openErrorsByCell.delete(cellId);
    }

    onEventCaptured?.(successEvent);
  });
}

/**
 * Returns live-captured events, optionally filtered to a specific notebook
 * tab path (e.g. "Untitled.ipynb").
 */
export function getLiveCapturedEvents(
  notebookPath?: string | null
): LiveDashboardEvent[] {
  if (!notebookPath) {
    return [...capturedEvents];
  }
  return capturedEvents.filter(evt => evt.notebookPath === notebookPath);
}

