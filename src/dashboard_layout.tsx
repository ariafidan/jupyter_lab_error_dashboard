/**
 * src/dashboard_layout.tsx
 * --------------
 *  Megane's part: 
 * 
 * 1. Modular Dashboard Layout Shell
 *
 * Design Goals:
 * - Provides a clean, flexible 4-zone layout inside JupyterLab's MainAreaWidget:
 *     1. Header Bar: Title, Data Source Selector, Analytics Toggle, Refresh
 *     2. Timeline Zone: Dedicated slot for Dicle's horizontal Timeline component
 *     3. Traffic-Light Filter Bar: Filters runs by severity & outcome
 *     4. Split-Pane Workspace: Left Event List + Right Error Detail View
 * - Keeps your components and Dicle's components decoupled so both of you
 *   can develop in separate files without Git merge conflicts.
 *
 * 2. Live Notebook Execution Capture (`getLiveCapturedEvents`)
 * 3. Error Detail View (`ErrorDetailView`)
 * 4. Student Progress & Analytics Drawer (`AnalyticsDrawer`)
 *
 * Keeps dedicated slots open for Dicle's parts (`Timeline`, `Past Solutions`,
 * `Concepts`, and `Rules`).
 */

import { ReactWidget } from '@jupyterlab/apputils';
import { ServerConnection } from '@jupyterlab/services';
import { URLExt } from '@jupyterlab/coreutils';
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import sampleSessionData from './sample_session.json';
import { getLiveCapturedEvents } from './live_capture';
import { AnalyticsDrawer } from './components/AnalyticsDrawer';
import { ErrorDetailView } from './components/ErrorDetailView';
import {
  DashboardEvent,
  DashboardSession,
  DataSourceMode,
  ErrorCategory
} from './types';

interface ErrorDashboardViewProps {
  /** Incremented automatically by `src/index.ts` whenever a cell finishes running */
  refreshSignal: number;
}

const ErrorDashboardView: React.FC<ErrorDashboardViewProps> = ({
  refreshSignal
}) => {
  // 1. Selected data pipeline('hybrid', 'juxl', 'live', 'sample') ('hybrid' merges Dicle's backend logs + Megane's live capture)
  const [sourceMode, setSourceMode] = useState<DataSourceMode>('hybrid');

  // 2. Toggle state for Megane's collapsible Analytics Drawer
  const [showAnalytics, setShowAnalytics] = useState<boolean>(false);

  // 3. Traffic-light filter checkboxes (Critical / Warning / Hint / Successes)
  const [activeCategories, setActiveCategories] = useState<
    Record<ErrorCategory, boolean>
  >({
    critical: true,
    warning: true,
    hint: true
  });
  const [showSuccesses, setShowSuccesses] = useState<boolean>(true);

  // 4. Backend events fetched from `/jupyter-lab-error-dashboard/events` route
  const [backendEvents, setBackendEvents] = useState<DashboardEvent[]>([]);
  const [manualRefreshCount, setManualRefreshCount] = useState<number>(0);

   // 5. Currently selected execution event ID
  const [selectedEventId, setSelectedEventId] = useState<string | null>(null);

   // Fetch normalized Juxl xAPI events from the Python backend (`routes.py` -> `normalizer.py`)
  const fetchBackendEvents = useCallback(async () => {
    try {
      const settings = ServerConnection.makeSettings();
      const requestUrl = URLExt.join(
        settings.baseUrl,
        'jupyter-lab-error-dashboard',
        'events'
      );
      const response = await ServerConnection.makeRequest(
        requestUrl,
        {},
        settings
      );
      if (response.ok) {
        const data = (await response.json()) as DashboardSession;
        setBackendEvents(Array.isArray(data.events) ? data.events : []);
      }
    } catch {
      // If backend endpoint is offline, gracefully keep local live-captured events
      setBackendEvents([]);
    }
  }, []);

  // Re-fetch backend events whenever a cell executes, sourceMode changes, or Refresh is clicked
  useEffect(() => {
    if (sourceMode === 'hybrid' || sourceMode === 'juxl') {
      void fetchBackendEvents();
    }
  }, [sourceMode, refreshSignal, manualRefreshCount, fetchBackendEvents]);

  // Combine events according to the active `sourceMode`
  const events: DashboardEvent[] = useMemo(() => {
    void refreshSignal;
    void manualRefreshCount;
    const liveEvents = getLiveCapturedEvents();

    if (sourceMode === 'live') {
      return liveEvents;
    }
    if (sourceMode === 'juxl') {
      return backendEvents;
    }
    if (sourceMode === 'hybrid') {
      // Merge backend Juxl logs + in-memory live capture, sorted chronologically
      return [...backendEvents, ...liveEvents].sort((a, b) => {
        if (a.timestamp === null || b.timestamp === null) {
          return Number(a.timestamp === null) - Number(b.timestamp === null);
        }
        return Date.parse(a.timestamp) - Date.parse(b.timestamp);
      });
    }
    if (sourceMode === 'sample') {
        return (sampleSessionData as DashboardSession).events ?? [];
    }
    return [];
  }, [sourceMode, backendEvents, refreshSignal, manualRefreshCount]);

  // Apply traffic-light category and success filters to the session events
  const filteredEvents = useMemo(() => {
    return events.filter(evt => {
      if (evt.outcome === 'success') {
        return showSuccesses;
      }
      const category = evt.category ?? 'critical';
      return activeCategories[category];
    });
  }, [events, activeCategories, showSuccesses]);

  // Resolve the active event object (defaults to the most recent filtered event)
  const selectedEvent = useMemo(() => {
    if (filteredEvents.length === 0) {
      return null;
    }
    return (
      filteredEvents.find(evt => evt.eventId === selectedEventId) ??
      filteredEvents[filteredEvents.length - 1]
    );
  }, [filteredEvents, selectedEventId]);

  const toggleCategory = (category: ErrorCategory) => {
    setActiveCategories(prev => ({
      ...prev,
      [category]: !prev[category]
    }));
  };

  return (
    <div className="jp-ErrorDashboard-root">
      {/* =====================================================================
          ZONE 1: TOP HEADER BAR (Megane's Dashboard Controls)
         ===================================================================== */}
      <header className="jp-ErrorDashboard-header">
        <div className="jp-ErrorDashboard-titleGroup">
          <h2 className="jp-ErrorDashboard-title">
            Pedagogical Python Error Dashboard
          </h2>
          <span className="jp-ErrorDashboard-sourcePill">
            Source: {sourceMode.toUpperCase()}
          </span>
        </div>

        <div className="jp-ErrorDashboard-controls">
          {/* Data pipeline switcher */}
          <select
            aria-label="Select Data Source"
            className="jp-ErrorDashboard-select"
            value={sourceMode}
            onChange={e => setSourceMode(e.target.value as DataSourceMode)}
          >
            <option value="hybrid">Hybrid (Juxl + Live Capture)</option>
            <option value="juxl">Juxl Backend Logs Only</option>
            <option value="live">Live Notebook Capture Only</option>
            <option value="sample">Sample Demo Session</option>
          </select>

          {/* Toggle button for Student Analytics drawer  */}
          <button
            type="button"
            className="jp-ErrorDashboard-btn"
            onClick={() => setManualRefreshCount(c => c + 1)}
          >
            Refresh
          </button>

          <button
            type="button"
            className="jp-ErrorDashboard-btn jp-ErrorDashboard-btnPrimary"
            onClick={() => setShowAnalytics(prev => !prev)}
          >
            {showAnalytics ? 'Hide Analytics' : 'Progress & Analytics'}
          </button>
        </div>
      </header>

      {/* =====================================================================
          MEGANE'S STUDENT ANALYTICS & PROGRESS DRAWER
         ===================================================================== */}
      {showAnalytics && <AnalyticsDrawer events={events} />}

      {/* =====================================================================
          ZONE 2: EXEDCUTION TIMELINE SLOT (Dicle's Part — Execution Timeline)
         ===================================================================== */}
      <section
        aria-label="Session Execution Timeline"
        className="jp-ErrorDashboard-timelineSection"
      >
        <div className="jp-ErrorDashboard-sectionHeader">
          <span className="jp-ErrorDashboard-sectionTitle">
            Session Execution Timeline ({events.length} runs)
          </span>
          <span className="jp-ErrorDashboard-legend">
            🔴 Critical &nbsp;|&nbsp; 🟡 Warning &nbsp;|&nbsp; 🔵 Hint
            &nbsp;|&nbsp; 🟢 Success
          </span>
        </div>

        <div className="jp-ErrorDashboard-emptyState">
          [Slot: Dicle&apos;s Interactive Execution Timeline — receives{' '}
          <code>events</code> ({events.length} runs) and{' '}
          <code>onSelectEvent</code>]
        </div>
      </section>

      {/* =====================================================================
          ZONE 3: TRAFFIC-LIGHT FILTER BAR (Megane's Dashboard Controls)
         ===================================================================== */}
      <section
        aria-label="Error Severity Filters"
        className="jp-ErrorDashboard-filterBar"
      >
        <div className="jp-ErrorDashboard-filterGroup">
          <label className="jp-ErrorDashboard-checkboxLabel">
            <input
              type="checkbox"
              checked={activeCategories.critical}
              onChange={() => toggleCategory('critical')}
            />
            🔴 Critical
          </label>

          <label className="jp-ErrorDashboard-checkboxLabel">
            <input
              type="checkbox"
              checked={activeCategories.warning}
              onChange={() => toggleCategory('warning')}
            />
            🟡 Warning
          </label>

          <label className="jp-ErrorDashboard-checkboxLabel">
            <input
              type="checkbox"
              checked={activeCategories.hint}
              onChange={() => toggleCategory('hint')}
            />
            🔵 Hint
          </label>

          <label className="jp-ErrorDashboard-checkboxLabel">
            <input
              type="checkbox"
              checked={showSuccesses}
              onChange={() => setShowSuccesses(prev => !prev)}
            />
            🟢 Successes
          </label>
        </div>

        <span className="jp-ErrorDashboard-eventTime">
          Showing {filteredEvents.length} of {events.length} events
        </span>
      </section>

      {/* =====================================================================
          ZONE 4: SPLIT-PANE WORKSPACE
          - Left Pane: Chronological Event List
          - Right Pane: Megane's Error Detail View + Dicle's Slots
         ===================================================================== */}
      <main className="jp-ErrorDashboard-workspace">
        {/* Left Pane: chronological Event Selector List */}
        <aside
          aria-label="Execution Event List"
          className="jp-ErrorDashboard-eventList"
        >
          {filteredEvents.length === 0 ? (
            <div className="jp-ErrorDashboard-emptyState">
              No events yet. Run a python cell in any notebook to capture it live!
            </div>
          ) : (
            filteredEvents.map(evt => (
              <button
                key={evt.eventId}
                type="button"
                className={`jp-ErrorDashboard-eventCard ${selectedEvent?.eventId === evt.eventId ? 
                    'jp-ErrorDashboard-eventCardActive': ''}`}
                onClick={() => setSelectedEventId(evt.eventId)}
              >
                <div className="jp-ErrorDashboard-eventCardTop">
                  <strong>
                    {evt.outcome === 'success'
                      ? `🟢 Run${evt.executionCount === null ? '' : ` #${evt.executionCount}`}`
                      : `🔴 ${evt.errorType ?? 'Error'}`}
                  </strong>
                  {evt.fixLink?.status === 'resolved' && (
                    <span className="jp-ErrorDashboard-resolvedTag">
                      ✓ Fixed
                    </span>
                  )}
                </div>

                <div className="jp-ErrorDashboard-eventMsg">
                  {evt.rawMessage ?? 'Executed without errors'}
                </div>
              </button>
            ))
          )}
        </aside>

        {/* Right Pane: Megane's Error Detail View + Dicle's Tab Slots */}
        <section
          aria-label="Error Detail View"
          className="jp-ErrorDashboard-inspector"
        >
          <ErrorDetailView event={selectedEvent} allEvents={events} />
        </section>
      </main>
    </div>
  );
};

/**
 * JupyterLab ReactWidget wrapper that hosts `ErrorDashboardView` inside
 * a MainAreaWidget tab and triggers re-renders whenever a notebook cell runs.
 */
export class ErrorDashboardWidget extends ReactWidget {
  private _refreshCounter = 0;

  constructor() {
    super();
    this.addClass('jp-ErrorDashboardWidget');
  }

  /** Called by `src/index.ts` whenever a notebook cell finishes running */
  public triggerRefresh(): void {
    this._refreshCounter += 1;
    this.update();
  }

  protected render(): React.ReactElement {
    return <ErrorDashboardView refreshSignal={this._refreshCounter} />;
  }
}
