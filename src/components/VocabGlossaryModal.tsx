/**
 * src/components/VocabGlossaryModal.tsx
 * -------------------------------------
 * Popup card displaying the vocabulary definition and Before/After pattern
 * for the currently inspected Python error type.
 */

import React from 'react';
import rawCatalog from '../error_catalog.json';
import { ErrorCategory } from '../types';

export interface CatalogEntry {
  defaultCategory: ErrorCategory;
  shortTooltip: string;
  vocabDefinition: string;
  checklist: string[];
  exampleBefore: string;
  exampleAfter: string;
}

export const ERROR_CATALOG = rawCatalog as Record<string, CatalogEntry>;

interface VocabGlossaryModalProps {
  errorType: string | null | undefined;
  isOpen: boolean;
  onClose: () => void;
}

export const VocabGlossaryModal: React.FC<VocabGlossaryModalProps> = ({
  errorType,
  isOpen,
  onClose
}) => {
  if (!isOpen || !errorType) {
    return null;
  }

  const catalogEntry = ERROR_CATALOG[errorType] ?? null;
  if (!catalogEntry) {
    return null;
  }

  return (
    <div className="jp-ErrorDashboard-modalBackdrop" onClick={onClose}>
      <div
        className="jp-ErrorDashboard-modalCard"
        onClick={e => e.stopPropagation()}
      >
        <div className="jp-ErrorDashboard-detailHeader">
          <h3>What is a {errorType}?</h3>
          <button
            type="button"
            className="jp-ErrorDashboard-btn"
            onClick={onClose}
          >
            Close
          </button>
        </div>

        <p>{catalogEntry.vocabDefinition}</p>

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
            <span className="jp-ErrorDashboard-diffLabel">✅ Typical Fix</span>
            <pre className="jp-ErrorDashboard-codeBlock">
              {catalogEntry.exampleAfter}
            </pre>
          </div>
        </div>
      </div>
    </div>
  );
};
