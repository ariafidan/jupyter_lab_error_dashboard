import React from 'react';
import { ErrorCategory } from '../types';

interface DashboardFilterBarProps {
  activeCategories: Record<ErrorCategory, boolean>;
  onToggleCategory: (category: ErrorCategory) => void;
  showSuccesses: boolean;
  onToggleSuccesses: () => void;
  availableErrorTypes: string[];
  errorTypeFilter: string;
  onChangeErrorTypeFilter: (value: string) => void;
  filteredCount: number;
  totalCount: number;
}

export const DashboardFilterBar: React.FC<DashboardFilterBarProps> = ({
  activeCategories,
  onToggleCategory,
  showSuccesses,
  onToggleSuccesses,
  availableErrorTypes,
  errorTypeFilter,
  onChangeErrorTypeFilter,
  filteredCount,
  totalCount
}) => {
  return (
    <section
      aria-label="Error Severity Filters"
      className="jp-ErrorDashboard-filterBar"
    >
      <div className="jp-ErrorDashboard-filterGroup">
        <label className="jp-ErrorDashboard-checkboxLabel">
          <input
            type="checkbox"
            checked={activeCategories.critical}
            onChange={() => onToggleCategory('critical')}
          />
          🔴 Critical
        </label>

        <label className="jp-ErrorDashboard-checkboxLabel">
          <input
            type="checkbox"
            checked={activeCategories.warning}
            onChange={() => onToggleCategory('warning')}
          />
          🟡 Warning
        </label>

        <label className="jp-ErrorDashboard-checkboxLabel">
          <input
            type="checkbox"
            checked={activeCategories.hint}
            onChange={() => onToggleCategory('hint')}
          />
          🔵 Hint
        </label>

        <label className="jp-ErrorDashboard-checkboxLabel">
          <input
            type="checkbox"
            checked={showSuccesses}
            onChange={onToggleSuccesses}
          />
          🟢 Successes
        </label>

        <select
          aria-label="Filter by Python Error Type"
          className="jp-ErrorDashboard-select"
          value={errorTypeFilter}
          onChange={e => onChangeErrorTypeFilter(e.target.value)}
        >
          <option value="all">All Error Types</option>
          {availableErrorTypes.map(errType => (
            <option key={errType} value={errType}>
              {errType}
            </option>
          ))}
        </select>

        {errorTypeFilter !== 'all' && (
          <button
            type="button"
            className="jp-ErrorDashboard-btn"
            onClick={() => onChangeErrorTypeFilter('all')}
          >
            Reset
          </button>
        )}
      </div>

      <span className="jp-ErrorDashboard-filterCount">
        Showing {filteredCount} of {totalCount} events
      </span>
    </section>
  );
};
