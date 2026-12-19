/**
 * src/components/LiveSidePanel.tsx
 * ---------------------------------
 * Collapsible Right-Sidebar Live Capture Drawer with instant React reactivity.
 */

import { ReactWidget } from '@jupyterlab/apputils';
import { INotebookTracker, NotebookActions } from '@jupyterlab/notebook';
import React, { useEffect, useMemo, useState } from 'react';
import { getLiveCapturedEvents, LiveDashboardEvent } from '../capture';

interface LiveSidePanelViewProps {
  /** Subscribe callback so `triggerRefresh()` triggers an immediate React re-render */
  subscribe: (listener: () => void) => () => void;
  /** Reads the latest active notebook path directly from INotebookTracker */
  getActiveNotebookPath: () => string | null;
  /** Callback to open the full-screen Dashboard tab in the main area */
  onOpenFullDashboard: () => void;
}

const LiveSidePanelView: React.FC<LiveSidePanelViewProps> = ({
  subscribe,
  getActiveNotebookPath,
  onOpenFullDashboard
}) => {
  // Native React counter incremented directly whenever a cell executes or tab switches
  const [tick, setTick] = useState<number>(0);

  // Toggle between showing only the active notebook vs. all open notebooks
  const [scopeToActiveNotebook, setScopeToActiveNotebook] =
    useState<boolean>(true);

  // Currently selected event card inside the sidebar
  const [selectedEventId, setSelectedEventId] = useState<string | null>(null);

  // Subscribe to widget refresh events so React re-renders immediately on every run
  useEffect(() => {
    const onCellExecuted = () => {
        window.setTimeout(() => {
        setSelectedEventId(null);
        setTick(prev => prev + 1);
        }, 0);
    };

    NotebookActions.executed.connect(onCellExecuted);
    const unsubscribe = subscribe(() => {
        setSelectedEventId(null);
        setTick(prev => prev + 1);
    });

    return () => {
        NotebookActions.executed.disconnect(onCellExecuted);
        unsubscribe();
    };
  }, [subscribe]);



  const activeNotebookPath = getActiveNotebookPath();

  // Fetch live-captured events whenever `tick` or filter scope changes
  const events: LiveDashboardEvent[] = useMemo(() => {
    void tick;
    return getLiveCapturedEvents(
      scopeToActiveNotebook ? activeNotebookPath : null
    );
  }, [tick, scopeToActiveNotebook, activeNotebookPath]);

  // Default selection to the most recent execution so new errors appear immediately
  const selectedEvent = useMemo(() => {
    if (events.length === 0) {
      return null;
    }
    return (
      events.find(evt => evt.eventId === selectedEventId) ??
      events[events.length - 1]
    );
  }, [events, selectedEventId]);

  const notebookLabel = activeNotebookPath
    ? activeNotebookPath.split('/').pop() ?? activeNotebookPath
    : 'No active notebook';

  return (
    <div className="jp-ErrorDashboard-sideRoot">
      {/* 1. COMPACT SIDEBAR HEADER */}
      <header className="jp-ErrorDashboard-sideHeader">
        <div className="jp-ErrorDashboard-sideTitleRow">
          <h3 className="jp-ErrorDashboard-sideTitle">Current cells' executions</h3>
          <span className="jp-ErrorDashboard-sourcePill">{notebookLabel}</span>
        </div>

        <label className="jp-ErrorDashboard-checkboxLabel">
          <input
            type="checkbox"
            checked={scopeToActiveNotebook}
            onChange={e => setScopeToActiveNotebook(e.target.checked)}
          />
          Current notebook only ({events.length} runs)
        </label>

        <button
          type="button"
          className="jp-ErrorDashboard-btn jp-ErrorDashboard-btnPrimary"
          onClick={onOpenFullDashboard}
        >
          Open Full Session Dashboard for more infos
        </button>
      </header>

      {/* 2. LIVE RUN LIST (MOST RECENT AT TOP) */}
      {events.length === 0 ? (
        <div className="jp-ErrorDashboard-emptyState">
          Run any Python cell in <strong>{notebookLabel}</strong> to see live
          error explanations here.
        </div>
      ) : (
        <>
          <div className="jp-ErrorDashboard-sideList">
            {[...events].reverse().map(evt => (
              <button
                key={evt.eventId}
                type="button"
                className={`jp-ErrorDashboard-eventCard ${
                  selectedEvent?.eventId === evt.eventId
                    ? 'jp-ErrorDashboard-eventCardActive'
                    : ''
                }`}
                onClick={() => setSelectedEventId(evt.eventId)}
              >
                <div className="jp-ErrorDashboard-eventCardTop">
                  <strong>
                    {evt.outcome === 'success'
                      ? `🟢 Run #${evt.executionCount}`
                      : `🔴 ${evt.errorType ?? 'Error'}`}
                  </strong>
                  {evt.fixLink?.status === 'resolved' && (
                    <span className="jp-ErrorDashboard-resolvedTag">
                      ✓ Fixed ({evt.fixLink.activeTimeToFixSeconds}s)
                    </span>
                  )}
                </div>
                <div className="jp-ErrorDashboard-eventMsg">
                  {evt.rawMessage ?? 'Executed cleanly'}
                </div>
              </button>
            ))}
          </div>
          
          <div> <h3 className="jp-ErrorDashboard-sideTitle">Execution Details</h3></div>
          {/* 3. COMPACT DETAIL CARD FOR SELECTED LIVE RUN */}
          {selectedEvent && (
            <div className="jp-ErrorDashboard-card">
              <h4>
                {selectedEvent.outcome === 'success'
                  ? `Run #${selectedEvent.executionCount} Succeeded`
                  : `${selectedEvent.errorType} (Line ${
                      selectedEvent.codeContext?.errorLine ?? '?'})`}
              </h4>
              <p>
                {selectedEvent.outcome === 'success'
                  ? 'Cell ran without errors.'
                  : selectedEvent.plainExplanation}
              </p>

              {selectedEvent.fixLink?.status === 'resolved' && (
                <div style={{ marginTop: 10 }}>
                  <span className="jp-ErrorDashboard-diffLabel">
                    ✅ Fixed Code:
                  </span>
                  <pre className="jp-ErrorDashboard-codeBlock">
                    {selectedEvent.fixLink.fixedCode}
                  </pre>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
};

export class LiveCaptureSideWidget extends ReactWidget {
  private _notebookTracker: INotebookTracker;
  private _onOpenFullDashboard: () => void;
  private _listeners = new Set<() => void>();

  constructor(
    notebookTracker: INotebookTracker,
    onOpenFullDashboard: () => void
  ) {
    super();
    this._notebookTracker = notebookTracker;
    this._onOpenFullDashboard = onOpenFullDashboard;
    this.id = 'jp-python-error-live-sidebar';
    this.title.caption = 'Current runs in this notebook (click to expand)';
    this.addClass('jp-ErrorDashboardWidget');

    // Refresh immediately when switching notebook tabs or once a notebook context finishes loading
    this._notebookTracker.currentChanged.connect((_sender, panel) => {
      this.triggerRefresh();
      if (panel) {
        void panel.context.ready.then(() => {
          this.triggerRefresh();
        });
      }
    });


  }

  public triggerRefresh(): void {
    this._listeners.forEach(listener => listener());
    this.update();
  }

  private _subscribe = (listener: () => void): (() => void) => {
    this._listeners.add(listener);
    return () => {
      this._listeners.delete(listener);
    };
  };

  private _getActiveNotebookPath = (): string | null => {
    return this._notebookTracker.currentWidget?.context.path ?? null;
  };

  protected render(): React.ReactElement {
    return (
      <LiveSidePanelView
        subscribe={this._subscribe}
        getActiveNotebookPath={this._getActiveNotebookPath}
        onOpenFullDashboard={this._onOpenFullDashboard}
      />
    );
  }
}
