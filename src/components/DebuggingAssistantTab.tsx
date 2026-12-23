import React, { useEffect, useState } from 'react';
import { CatalogEntry } from './VocabGlossaryModal';

interface DebuggingAssistantTabProps {
  eventId: string;
  catalogEntry: CatalogEntry | null;
}

export const DebuggingAssistantTab: React.FC<DebuggingAssistantTabProps> = ({
  eventId,
  catalogEntry
}) => {
  const [checkedSteps, setCheckedSteps] = useState<Record<number, boolean>>({});

  useEffect(() => {
    setCheckedSteps({});
  }, [eventId]);

  return (
    <div className="jp-ErrorDashboard-tabBody">
      <div className="jp-ErrorDashboard-card">
        <h4>Concept</h4>
        {catalogEntry ? (
          <>
            <p>{catalogEntry.vocabDefinition}</p>

            <h5>Step-by-Step Debugging Checklist</h5>
            <ul style={{ paddingLeft: 18, margin: '6px 0 14px' }}>
              {catalogEntry.checklist.map((step, idx) => (
                <li key={idx} style={{ marginBottom: 6 }}>
                  <label
                    style={{ cursor: 'pointer', display: 'flex', gap: 6 }}
                  >
                    <input
                      type="checkbox"
                      checked={Boolean(checkedSteps[idx])}
                      onChange={() =>
                        setCheckedSteps(prev => ({
                          ...prev,
                          [idx]: !prev[idx]
                        }))
                      }
                    />
                    <span>{step}</span>
                  </label>
                </li>
              ))}
            </ul>

            <h5>General Pattern Example</h5>
            <div className="jp-ErrorDashboard-diffGrid">
              <div>
                <span className="jp-ErrorDashboard-diffLabel">
                  ❌ Common Mistake
                </span>
                <pre className="jp-ErrorDashboard-codeBlock">
                  {catalogEntry.exampleBefore}
                </pre>
              </div>
              <div>
                <span className="jp-ErrorDashboard-diffLabel">
                  ✅ Typical Fix
                </span>
                <pre className="jp-ErrorDashboard-codeBlock">
                  {catalogEntry.exampleAfter}
                </pre>
              </div>
            </div>
          </>
        ) : (
          <p className="jp-ErrorDashboard-muted">
            Select an error event to inspect its debugging checklist and rules.
          </p>
        )}
      </div>
    </div>
  );
};
