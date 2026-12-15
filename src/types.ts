/**
 * src/types.ts
 * ------------
 * 
 * Megane's part:Shared TypeScript data contract (schemaVersion "1.1") between:
 *   - Megane's modules: Dashboard Layout, Live Capture, Error Detail View, Analytics
 *   - Dicle's modules: Rules, Concepts, Timeline, Past Solutions
 */

/** Traffic-light severity categories assigned by Dicle's error rules */
export type ErrorCategory = 'critical' | 'warning' | 'hint';

/** Execution outcome of a single notebook cell run */
export type ExecutionOutcome = 'error' | 'success';

/** Active data source mode selected in the dashboard header */
export type DataSourceMode = 'hybrid' | 'juxl' | 'live' | 'sample';

/**
 * Pinpoints the source code lines and faulty line number for an execution.
 * Extracted from Python 3.11 runtime tracebacks without needing AST parsing.
 */
export interface CodeContext {

  /** All lines of Python source code from the executed cell */
  sourceLines: string[];

  /** 1-based line number where the exception occurred (null if unknown/success) */
  errorLine: number | null;

  /** Optional 0-based column offset from Python 3.11 error pointers */
  columnOffset: number | null;

  /** Optional text snippet of the faulty token */
  faultyToken: string | null;
}

/**
 * Links an error run to the student's subsequent successful fix on the same cell.
 * Used by Megane's Detail View / Analytics and Dicle's Past Solutions / Timeline.
 */
export interface FixLink {

  /** Whether the student has successfully resolved this cell yet */
  status: 'resolved' | 'unresolved';

  /** Event ID of the subsequent successful cell execution */
  fixEventId: string;

  /** ISO-8601 timestamp when the cell succeeded */
  resolvedTimestamp: string;

  /** Active seconds between error and fix (idle pauses >= 5 min excluded) */
  activeTimeToFixSeconds: number;

  /** Total idle seconds (>= 5 min pauses) excluded from active time */
  idleSecondsExcluded: number;

  /** Cell source code when the error occurred */
  brokenCode: string;

  /** Cell source code when the error was fixed */
  fixedCode: string;
}

/**
 * Represents a single notebook cell execution event.
 */
export interface DashboardEvent {

  /** Unique identifier for this execution event */
  eventId: string;

  /** ISO-8601 UTC timestamp of when the cell finished executing */
  timestamp: string;

  /** Stable notebook cell identifier used to pair errors with fixes */
  cellId: string;

  /** Sequential execution counter within the session */
  executionCount: number;

  /** 'error' if an exception was raised, 'success' otherwise */
  outcome: ExecutionOutcome;

  /** Severity tier ('critical' | 'warning' | 'hint'), or null for successes */
  category: ErrorCategory | null;

  /** Python exception class name, e.g. 'SyntaxError', 'NameError', 'KeyError' */
  errorType: string | null;

  /** Optional finer sub-pattern classified by Dicle's rules */
  errorSubPattern: string | null;

  /** Raw Python exception message, e.g. "name 'total' is not defined" */
  rawMessage: string | null;

  /** Beginner-friendly explanation mapped by Dicle's rules/concepts */
  plainExplanation: string | null;

  /** Source code lines and error line pointer */
  codeContext: CodeContext | null;

  /** Optional snapshot of local variables at execution time */
  variableSnapshot: Record<string, string> | null;

  /** Populated once the student resolves this error in a later run of the same cell */
  fixLink: FixLink | null;
}

/**
 * Top-level session container consumed by the Dashboard UI.
 */
export interface DashboardSession {
  schemaVersion: string;
  sourceType: 'juxl_import' | 'direct_capture' | 'hybrid' | 'sample';
  sessionId: string;
  sessionStartTime: string;
  sessionEndTime: string;
  privacyMode: 'pseudonymous' | 'local_only';
  events: DashboardEvent[];
}
