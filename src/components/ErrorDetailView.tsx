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

import React, { useEffect, useState } from 'react';
import { DashboardEvent } from '../types';
import { DebuggingAssistantTab } from './DebuggingAssistantTab';
import { ERROR_CATALOG, VocabGlossaryModal } from './VocabGlossaryModal';

export interface ErrorDetailViewProps {
  selectedEvent: DashboardEvent | null;
  allEvents: DashboardEvent[];
}

type InspectorTab = 'explanation' | 'past_solutions' | 'debugging_assistant';

export const ErrorDetailView: React.FC<ErrorDetailViewProps> = ({
  selectedEvent,
  allEvents
}) => {
  const [activeTab, setActiveTab] = useState<InspectorTab>('explanation');
  const [showVocabModal, setShowVocabModal] = useState<boolean>(false);

  useEffect(() => {
    setShowVocabModal(false);
  }, [selectedEvent?.eventId]);

  void allEvents;

  if (!selectedEvent) {
    return (
      <div className="jp-ErrorDashboard-emptyState">
        Select any run in the event list (or run a Python cell in a notebook)
        to inspect its details here.
      </div>
    );
  }

  const isSuccess = selectedEvent.outcome === 'success';
  const sourceLines = selectedEvent.codeContext?.sourceLines ?? [];
  const errorLine = selectedEvent.codeContext?.errorLine ?? null;
  const catalogEntry = selectedEvent.errorType
    ? ERROR_CATALOG[selectedEvent.errorType] ?? null
    : null;

  return (
    <div>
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
          aria-selected={activeTab === 'debugging_assistant'}
          className={`jp-ErrorDashboard-tab ${
            activeTab === 'debugging_assistant'
              ? 'jp-ErrorDashboard-tabActive'
              : ''
          }`}
          onClick={() => setActiveTab('debugging_assistant')}
        >
          Debugging Assistant
        </button>
      </div>

      {activeTab === 'explanation' && (
        <div className="jp-ErrorDashboard-tabBody">
          <div className="jp-ErrorDashboard-detailHeader">
            <h3>
              {selectedEvent.executionCount === null
                ? ''
                : `Run #${selectedEvent.executionCount}: `}
              {isSuccess
                ? 'Cell Executed Cleanly'
                : selectedEvent.errorType ?? 'Python Error'}
            </h3>

            {!isSuccess && (
              <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                {catalogEntry && selectedEvent.errorType && (
                  <button
                    type="button"
                    className="jp-ErrorDashboard-linkBtn"
                    onClick={() => setShowVocabModal(true)}
                  >
                    What is a {selectedEvent.errorType}?
                  </button>
                )}

                <span
                  className={`jp-ErrorDashboard-pill ${
                    selectedEvent.fixLink?.status === 'resolved'
                      ? 'jp-ErrorDashboard-badgeSuccess'
                      : 'jp-ErrorDashboard-badgeCritical'
                  }`}
                >
                  {selectedEvent.fixLink?.status === 'resolved'
                    ? selectedEvent.fixLink?.activeTimeToFixSeconds === null
                      ? 'Resolved'
                      : `✓ Resolved in ${selectedEvent.fixLink?.activeTimeToFixSeconds}s`
                    : 'Unresolved'}
                </span>
              </div>
            )}
          </div>

          <div className="jp-ErrorDashboard-card">
            <h4>What Happened</h4>
            <p>
              {isSuccess
                ? 'This cell ran without raising any Python exceptions.'
                : selectedEvent.plainExplanation ??
                  catalogEntry?.shortTooltip ??
                  selectedEvent.rawMessage ??
                  'An exception occurred while running this cell.'}
            </p>
            {!isSuccess && selectedEvent.rawMessage && (
              <p
                className="jp-ErrorDashboard-eventTime"
                style={{ marginTop: 8 }}
              >
                Raw Python message: <code>{selectedEvent.rawMessage}</code>
              </p>
            )}
          </div>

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

          {!isSuccess && selectedEvent.fixLink?.status === 'resolved' && (
            <div className="jp-ErrorDashboard-card jp-ErrorDashboard-resolvedCard">
              <h4>
                Next Successful Run
                {selectedEvent.fixLink?.activeTimeToFixSeconds === null
                  ? ''
                  : ` (Estimated active time: ${selectedEvent.fixLink?.activeTimeToFixSeconds}s)`}
              </h4>

              {selectedEvent.fixLink?.codeChanged === false ? (
                <p>The cell source was unchanged.</p>
              ) : (
                <div className="jp-ErrorDashboard-diffGrid">
                  <div>
                    <span className="jp-ErrorDashboard-diffLabel">
                      Source at Failed Run
                    </span>
                    <pre className="jp-ErrorDashboard-codeBlock">
                      {selectedEvent.fixLink?.brokenCode === null
                        ? '(source unavailable)'
                        : selectedEvent.fixLink?.brokenCode || '(empty cell)'}
                    </pre>
                  </div>

                  <div>
                    <span className="jp-ErrorDashboard-diffLabel">
                      Source at Successful Run
                    </span>
                    <pre className="jp-ErrorDashboard-codeBlock">
                      {selectedEvent.fixLink?.fixedCode === null
                        ? '(source unavailable)'
                        : selectedEvent.fixLink?.fixedCode || '(empty cell)'}
                    </pre>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {activeTab === 'debugging_assistant' && (
        <DebuggingAssistantTab
          eventId={selectedEvent.eventId}
          catalogEntry={catalogEntry}
        />
      )}

      <VocabGlossaryModal
        errorType={selectedEvent.errorType}
        isOpen={showVocabModal}
        onClose={() => setShowVocabModal(false)}
      />
    </div>
  );
};

// import React, { useState } from 'react';
// import rawCatalog from '../error_catalog.json';
// import { DashboardEvent, ErrorCategory } from '../types';

// interface CatalogEntry {
//   defaultCategory: ErrorCategory;
//   shortTooltip: string;
//   vocabDefinition: string;
//   checklist: string[];
//   exampleBefore: string;
//   exampleAfter: string;
// }

// const ERROR_CATALOG = rawCatalog as Record<string, CatalogEntry>;

// export interface ErrorDetailViewProps {
//   /** Currently selected execution event (null when the session has no runs yet) */
//   selectedEvent: DashboardEvent | null;
//   /** All events in the session (passed to Dicle's Past Solutions slot) */
//   allEvents: DashboardEvent[];
// }

// /** Available tabs inside the right-hand Detail Inspector */
// type InspectorTab = 'explanation' | 'past_solutions' | 'debugging_assistant';

// export const ErrorDetailView: React.FC<ErrorDetailViewProps> = ({
//   selectedEvent,
//   allEvents
// }) => {
//   // Tracks which inspector tab the student is currently viewing
//   const [activeTab, setActiveTab] = useState<InspectorTab>('explanation');

//   // Empty state when no execution event is selected yet
//   if (!selectedEvent) {
//     return (
//       <div className="jp-ErrorDashboard-emptyState">
//         Select any run in the event list (or run a Python cell in a notebook)
//         to inspect its details here.
//       </div>
//     );
//   }

//   const isSuccess = selectedEvent.outcome === 'success';
//   const sourceLines = selectedEvent.codeContext?.sourceLines ?? [];
//   const errorLine = selectedEvent.codeContext?.errorLine ?? null;
//   const genericExplanation =
//     selectedEvent.errorType === 'NameError' ||
//     selectedEvent.errorType === 'SyntaxError' ||
//     selectedEvent.errorType === 'IndentationError'
//       ? ERROR_CATALOG[selectedEvent.errorType].shortTooltip
//       : null;

//   // const [showGlossary, setShowGlossary] = useState<boolean>(true);
//   const [checkedSteps, setCheckedSteps] = useState<Record<number, boolean>>({});

//   const catalogEntry = selectedEvent.errorType
//     ? ERROR_CATALOG[selectedEvent.errorType] ?? null
//     : null;

//   return (
//     <div>
//       {/* =====================================================================
//           1. INSPECTOR TAB NAVIGATION BAR
//              - Tab 1 (Megane): Error Explanation, Code Context & Fix Diff
//              - Tab 2 (Dicle Slot): Past Solutions for this error type
//              - Tab 3 : Concepts & Debugging Rules
//          ====================le Slot)================================================= */}
//       <div role="tablist" className="jp-ErrorDashboard-tabs">
//         <button
//           type="button"
//           role="tab"
//           aria-selected={activeTab === 'explanation'}
//           className={`jp-ErrorDashboard-tab ${
//             activeTab === 'explanation' ? 'jp-ErrorDashboard-tabActive' : ''
//           }`}
//           onClick={() => setActiveTab('explanation')}
//         >
//           Error Detail &amp; Code
//         </button>

//         {/* <button
//           type="button"
//           role="tab"
//           aria-selected={activeTab === 'past_solutions'}
//           className={`jp-ErrorDashboard-tab ${
//             activeTab === 'past_solutions'
//               ? 'jp-ErrorDashboard-tabActive'
//               : ''
//           }`}
//           onClick={() => setActiveTab('past_solutions')}
//         >
//           Past Solutions (Dicle)
//         </button> */}
//         {/* Concept and Rules (Dicle) */}
//         <button
//           type="button"
//           role="tab"
//           aria-selected={activeTab === 'debugging_assistant'}
//           className={`jp-ErrorDashboard-tab ${
//             activeTab === 'debugging_assistant'
//               ? 'jp-ErrorDashboard-tabActive'
//               : ''
//           }`}
//           onClick={() => setActiveTab('debugging_assistant')}
//         >
//           Debugging Assistant
//         </button>
//       </div>

//       {/* =====================================================================
//           2. TAB 1 CONTENT: MEGANE'S ERROR DETAIL VIEW
//          ===================================================================== */}
//       {activeTab === 'explanation' && (
//         <div className="jp-ErrorDashboard-tabBody">
//           {/* Header Row: Error Type Title + Resolution Status Pill */}
//           <div className="jp-ErrorDashboard-detailHeader">
//             <h3>
//               {selectedEvent?.executionCount === null ? '' : `Run #${selectedEvent?.executionCount}: `}
//               {isSuccess ? 'Cell Executed Cleanly' : selectedEvent?.errorType ?? 'Python Error'}
//             </h3>

//             {!isSuccess && (
//               <span
//                 className={`jp-ErrorDashboard-pill ${
//                   selectedEvent?.fixLink?.status === 'resolved'
//                     ? 'jp-ErrorDashboard-badgeSuccess'
//                     : 'jp-ErrorDashboard-badgeCritical'
//                 }`}
//               >
//                 {selectedEvent?.fixLink?.status === 'resolved'
//                   ? selectedEvent?.fixLink?.activeTimeToFixSeconds === null
//                     ? 'Resolved'
//                     : `✓ Resolved in ${selectedEvent?.fixLink?.activeTimeToFixSeconds}s`
//                   : 'Unresolved'}
//               </span>
//             )}
//           </div>

//           {/* Card A: Plain-Language Explanation & Raw Python Message */}
//           <div className="jp-ErrorDashboard-card">
//             <h4>What Happened</h4>
//             <p>
//               {isSuccess
//                 ? 'This cell ran without raising any Python exceptions.'
//                 : selectedEvent?.plainExplanation ??
//                   genericExplanation ??
//                   selectedEvent?.rawMessage ??
//                   'An exception occurred while running this cell.'}
//             </p>
//             {!isSuccess && selectedEvent?.rawMessage && (
//               <p className="jp-ErrorDashboard-eventTime" style={{ marginTop: 8 }}>
//                 Raw Python message: <code>{selectedEvent?.rawMessage}</code>
//               </p>
//             )}
//           </div>

//           {/* Card B: Line-Highlighted Code Context Pointer */}
//           {sourceLines.length > 0 && (
//             <div className="jp-ErrorDashboard-card">
//               <h4>
//                 Code Context{' '}
//                 {errorLine !== null ? `(Error on Line ${errorLine})` : ''}
//               </h4>
//               <pre className="jp-ErrorDashboard-codeBlock">
//                 {sourceLines.map((lineText, idx) => {
//                   const lineNumber = idx + 1;
//                   const isFaultyLine =
//                     !isSuccess && errorLine !== null && lineNumber === errorLine;

//                   return (
//                     <div
//                       key={lineNumber}
//                       className={`jp-ErrorDashboard-codeLine ${
//                         isFaultyLine ? 'jp-ErrorDashboard-codeLineError' : ''
//                       }`}
//                     >
//                       <span className="jp-ErrorDashboard-lineNum">
//                         {lineNumber}
//                       </span>
//                       <span>{lineText || ' '}</span>
//                     </div>
//                   );
//                 })}
//               </pre>
//             </div>
//           )}
//           {/* Card C: Before/After Code Diff (Shown automatically once resolved) */}
//           {!isSuccess && selectedEvent?.fixLink?.status === 'resolved' && (
//             <div className="jp-ErrorDashboard-card jp-ErrorDashboard-resolvedCard">
//               <h4>
//                 Next Successful Run
//                 {selectedEvent?.fixLink?.activeTimeToFixSeconds === null
//                   ? ''
//                   : ` (Estimated active time: ${selectedEvent?.fixLink?.activeTimeToFixSeconds}s)`}
//               </h4>

//               {selectedEvent?.fixLink?.codeChanged === false ? (
//                 <p>The cell source was unchanged.</p>
//               ) : (
//                 <div className="jp-ErrorDashboard-diffGrid">
//                   {/* Left Column: Broken Code from the Failed Run */}
//                   <div>
//                     <span className="jp-ErrorDashboard-diffLabel">
//                       Source at Failed Run
//                     </span>
//                     <pre className="jp-ErrorDashboard-codeBlock">
//                       {selectedEvent?.fixLink?.brokenCode === null
//                         ? '(source unavailable)'
//                         : selectedEvent?.fixLink?.brokenCode || '(empty cell)'}
//                     </pre>
//                   </div>

//                   {/* Right Column: Fixed Code from the Subsequent Successful Run */}
//                   <div>
//                     <span className="jp-ErrorDashboard-diffLabel">
//                       Source at Successful Run
//                     </span>
//                     <pre className="jp-ErrorDashboard-codeBlock">
//                       {selectedEvent?.fixLink?.fixedCode === null
//                         ? '(source unavailable)'
//                         : selectedEvent?.fixLink?.fixedCode || '(empty cell)'}
//                     </pre>
//                   </div>
//                 </div>
//               )}
//             </div>
//           )}
//         </div>
//       )}

//       {/* =====================================================================
//           3. TAB 2 CONTENT: DICLE'S PAST SOLUTIONS SLOT
//              - Dicle can import and render her PastSolutions component here
//                using `event` and `allEvents`.
//          ===================================================================== */}
//       {/* {activeTab === 'past_solutions' && (
//         <div className="jp-ErrorDashboard-tabBody">
//           <div className="jp-ErrorDashboard-emptyState">
//             [Slot: Dicle&apos;s Past Solutions View — receives current{' '}
//             <code>{event.errorType ?? 'event'}</code> and {allEvents.length}{' '}
//             session events]
//           </div>
//         </div>
//       )} */}

//       {/* =====================================================================
//           4. TAB 3 CONTENT: DICLE'S CONCEPTS & RULES SLOT
//              - Dicle can import and render her Concepts & Rules helper here
//                using `event`.
//          ===================================================================== */}
//       {activeTab === 'debugging_assistant' && (
//       <div className="jp-ErrorDashboard-card">
//         <h4>Concept</h4>
//         {catalogEntry ? (
//           <>
//             <p>{catalogEntry.vocabDefinition}</p>

//             <h5>Step-by-Step Debugging Checklist</h5>
//             <ul style={{ paddingLeft: 18, margin: '6px 0 14px' }}>
//               {catalogEntry.checklist.map((step, idx) => (
//                 <li key={idx} style={{ marginBottom: 6 }}>
//                   <label style={{ cursor: 'pointer', display: 'flex', gap: 6 }}>
//                     <input
//                       type="checkbox"
//                       checked={Boolean(checkedSteps[idx])}
//                       onChange={() =>
//                         setCheckedSteps(prev => ({
//                           ...prev,
//                           [idx]: !prev[idx]
//                         }))
//                       }
//                     />
//                     <span>{step}</span>
//                   </label>
//                 </li>
//               ))}
//             </ul>

//             <h5>General Pattern Example</h5>
//             <div className="jp-ErrorDashboard-diffGrid">
//               <div>
//                 <span className="jp-ErrorDashboard-diffLabel">❌ Common Mistake</span>
//                 <pre className="jp-ErrorDashboard-codeBlock">
//                   {catalogEntry.exampleBefore}
//                 </pre>
//               </div>
//               <div>
//                 <span className="jp-ErrorDashboard-diffLabel">✅ Typical Fix</span>
//                 <pre className="jp-ErrorDashboard-codeBlock">
//                   {catalogEntry.exampleAfter}
//                 </pre>
//               </div>
//             </div>
//           </>
//         ) : (
//           <p>Select an error event to inspect its debugging checklist and rules.</p>
//         )}
//       </div>
//     )}

//     </div>
//   );
// };
