/**
 * src/components/ErrorDetailView.tsx (Part: Header, Explanation & Code Pointer)
 * ------------------------------------------------------------------------------------
 * Megane's Part: Right-pane Error Detail View inside the split workspace.
 *
 * Design Goals:
 * - Renders clear, beginner-friendly context for whichever execution event
 *   is selected on the left (or on Dicle's Timeline).
 * - Highlights the exact faulty line in dark code view (`codeContext.errorLine`).
 * - Provides dedicated tab slots where Dicle's `Concepts` and `Past Solutions`(Debugging Assistant)
 *   components plug in cleanly without touching your detail view logic.
 */

import React, { useState } from 'react';
import errorCatalog from '../error_catalog.json';
import { DashboardEvent } from '../types';

export interface ErrorDetailViewProps {
  /** Currently selected execution event (null when the session has no runs yet) */
  event: DashboardEvent | null;
  /** All events in the session (passed to Dicle's Past Solutions slot) */
  allEvents: DashboardEvent[];
}

/** Available tabs inside the right-hand Detail Inspector */
type InspectorTab = 'explanation' | 'past_solutions' | 'debugging_assistant';

export const ErrorDetailView: React.FC<ErrorDetailViewProps> = ({
  event,
  allEvents
}) => {
  // Tracks which inspector tab the student is currently viewing
  const [activeTab, setActiveTab] = useState<InspectorTab>('explanation');

  // Empty state when no execution event is selected yet
  if (!event) {
    return (
      <div className="jp-ErrorDashboard-emptyState">
        Select any run in the event list (or run a Python cell in a notebook)
        to inspect its details here.
      </div>
    );
  }

  const isSuccess = event.outcome === 'success';
  const sourceLines = event.codeContext?.sourceLines ?? [];
  const errorLine = event.codeContext?.errorLine ?? null;
  const genericExplanation =
    event.errorType === 'NameError' ||
    event.errorType === 'SyntaxError' ||
    event.errorType === 'IndentationError'
      ? errorCatalog[event.errorType].shortTooltip
      : null;

  return (
    <div>
      {/* =====================================================================
          1. INSPECTOR TAB NAVIGATION BAR
             - Tab 1 (Megane): Error Explanation, Code Context & Fix Diff
             - Tab 2 (Dicle Slot): Past Solutions for this error type
             - Tab 3 (Dicle Slot): Concepts & Debugging Rules
         ===================================================================== */}
      <div role="tablist" className="jp-ErrorDashboard-tabs">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'explanation'}
          className={`jp-ErrorDashboard-tab ${
            activeTab === 'explanation' ? 'jp-ErrorDashboard-tabActive' : ''
          }`}
          onClick={() => setActiveTab('explanation')}
        >
          Error Detail &amp; Code
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'past_solutions'}
          className={`jp-ErrorDashboard-tab ${
            activeTab === 'past_solutions'
              ? 'jp-ErrorDashboard-tabActive'
              : ''
          }`}
          onClick={() => setActiveTab('past_solutions')}
        >
          Past Solutions (Dicle)
        </button>
        {/* Concept and Rules (Dicle) */}
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'debugging_assistant'}
          className={`jp-ErrorDashboard-tab ${
            activeTab === 'debugging_assistant'
              ? 'jp-ErrorDashboard-tabActive'
              : ''
          }`}
          onClick={() => setActiveTab('debugging_assistant')}
        >
          Debugging Assistant (Dicle)
        </button>
      </div>

      {/* =====================================================================
          2. TAB 1 CONTENT: MEGANE'S ERROR DETAIL VIEW
         ===================================================================== */}
      {activeTab === 'explanation' && (
        <div className="jp-ErrorDashboard-tabBody">
          {/* Header Row: Error Type Title + Resolution Status Pill */}
          <div className="jp-ErrorDashboard-detailHeader">
            <h3>
              {event.executionCount === null ? '' : `Run #${event.executionCount}: `}
              {isSuccess ? 'Cell Executed Cleanly' : event.errorType ?? 'Python Error'}
            </h3>

            {!isSuccess && (
              <span
                className={`jp-ErrorDashboard-pill ${
                  event.fixLink?.status === 'resolved'
                    ? 'jp-ErrorDashboard-badgeSuccess'
                    : 'jp-ErrorDashboard-badgeCritical'
                }`}
              >
                {event.fixLink?.status === 'resolved'
                  ? event.fixLink.activeTimeToFixSeconds === null
                    ? 'Resolved'
                    : `✓ Resolved in ${event.fixLink.activeTimeToFixSeconds}s`
                  : 'Unresolved'}
              </span>
            )}
          </div>

          {/* Card A: Plain-Language Explanation & Raw Python Message */}
          <div className="jp-ErrorDashboard-card">
            <h4>What Happened</h4>
            <p>
              {isSuccess
                ? 'This cell ran without raising any Python exceptions.'
                : event.plainExplanation ??
                  genericExplanation ??
                  event.rawMessage ??
                  'An exception occurred while running this cell.'}
            </p>
            {!isSuccess && event.rawMessage && (
              <p className="jp-ErrorDashboard-eventTime" style={{ marginTop: 8 }}>
                Raw Python message: <code>{event.rawMessage}</code>
              </p>
            )}
          </div>

          {/* Card B: Line-Highlighted Code Context Pointer */}
          {sourceLines.length > 0 && (
            <div className="jp-ErrorDashboard-card">
              <h4>
                Code Context{' '}
                {errorLine !== null ? `(Error on Line ${errorLine})` : ''}
              </h4>
              <pre className="jp-ErrorDashboard-codeBlock">
                {sourceLines.map((lineText, idx) => {
                  const lineNumber = idx + 1;
                  const isFaultyLine =
                    !isSuccess && errorLine !== null && lineNumber === errorLine;

                  return (
                    <div
                      key={lineNumber}
                      className={`jp-ErrorDashboard-codeLine ${
                        isFaultyLine ? 'jp-ErrorDashboard-codeLineError' : ''
                      }`}
                    >
                      <span className="jp-ErrorDashboard-lineNum">
                        {lineNumber}
                      </span>
                      <span>{lineText || ' '}</span>
                    </div>
                  );
                })}
              </pre>
            </div>
          )}
          {/* Card C: Before/After Code Diff (Shown automatically once resolved) */}
          {!isSuccess && event.fixLink?.status === 'resolved' && (
            <div className="jp-ErrorDashboard-card jp-ErrorDashboard-resolvedCard">
              <h4>
                Next Successful Run
                {event.fixLink.activeTimeToFixSeconds === null
                  ? ''
                  : ` (Estimated active time: ${event.fixLink.activeTimeToFixSeconds}s)`}
              </h4>

              {event.fixLink.codeChanged === false ? (
                <p>The cell source was unchanged.</p>
              ) : (
                <div className="jp-ErrorDashboard-diffGrid">
                  {/* Left Column: Broken Code from the Failed Run */}
                  <div>
                    <span className="jp-ErrorDashboard-diffLabel">
                      Source at Failed Run
                    </span>
                    <pre className="jp-ErrorDashboard-codeBlock">
                      {event.fixLink.brokenCode === null
                        ? '(source unavailable)'
                        : event.fixLink.brokenCode || '(empty cell)'}
                    </pre>
                  </div>

                  {/* Right Column: Fixed Code from the Subsequent Successful Run */}
                  <div>
                    <span className="jp-ErrorDashboard-diffLabel">
                      Source at Successful Run
                    </span>
                    <pre className="jp-ErrorDashboard-codeBlock">
                      {event.fixLink.fixedCode === null
                        ? '(source unavailable)'
                        : event.fixLink.fixedCode || '(empty cell)'}
                    </pre>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* =====================================================================
          3. TAB 2 CONTENT: DICLE'S PAST SOLUTIONS SLOT
             - Dicle can import and render her PastSolutions component here
               using `event` and `allEvents`.
         ===================================================================== */}
      {activeTab === 'past_solutions' && (
        <div className="jp-ErrorDashboard-tabBody">
          <div className="jp-ErrorDashboard-emptyState">
            [Slot: Dicle&apos;s Past Solutions View — receives current{' '}
            <code>{event.errorType ?? 'event'}</code> and {allEvents.length}{' '}
            session events]
          </div>
        </div>
      )}

      {/* =====================================================================
          4. TAB 3 CONTENT: DICLE'S CONCEPTS & RULES SLOT
             - Dicle can import and render her Concepts & Rules helper here
               using `event`.
         ===================================================================== */}
      {activeTab === 'debugging_assistant' && (
        <div className="jp-ErrorDashboard-tabBody">
          <div className="jp-ErrorDashboard-emptyState">
            [Slot: Dicle&apos;s Debugging Assistant View — receives current{' '}
            <code>{event.errorType ?? 'event'}</code>]
          </div>
        </div>
      )}
    </div>
  );
};
