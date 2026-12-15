/**
 * src/components/AnalyticsDrawer.tsx
 * ----------------------------------
 * Student Progress & Analytics Drawer (Megane's Part)
 *
 * Purpose:
 * - Aggregates session-level learning metrics from `events`:
 *     1. Total Cell Runs & Total Errors Encountered
 *     2. Resolution Rate (% of errors fixed in a subsequent run)
 *     3. Average Active Time-to-Fix (idle gaps >= 5 min already excluded)
 *     4. Most Frequent Error Types (ranked by count)
 *     5. Earned Learning Milestones / Badges
 */

import React, { useMemo } from 'react';
import { DashboardEvent } from '../types';

export interface AnalyticsDrawerProps {
  /** All execution events in the active session */
  events: DashboardEvent[];
}

export const AnalyticsDrawer: React.FC<AnalyticsDrawerProps> = ({ events }) => {
  // Compute all pedagogical KPIs whenever the session `events` array updates
  const stats = useMemo(() => {
    const totalRuns = events.length;
    const errorEvents = events.filter(evt => evt.outcome === 'error');
    const resolvedErrors = errorEvents.filter(
      evt => evt.fixLink?.status === 'resolved'
    );

    // Resolution percentage (0% when no errors have occurred yet)
    const resolutionRate =
      errorEvents.length > 0
        ? Math.round((resolvedErrors.length / errorEvents.length) * 100)
        : 100;

    // Average active seconds spent fixing resolved errors
    const measuredFixTimes = resolvedErrors
      .map(evt => evt.fixLink?.activeTimeToFixSeconds)
      .filter((seconds): seconds is number => typeof seconds === 'number');
    const avgActiveFixSeconds =
      measuredFixTimes.length > 0
        ? Math.round(measuredFixTimes.reduce((sum, seconds) => sum + seconds, 0) /
                     measuredFixTimes.length)
        : null;

    // Count occurrences of each Python exception type (e.g., NameError: 2)
    const errorCounts = new Map<string, number>();
    for (const evt of errorEvents) {
      const label = evt.errorType ?? 'UnknownError';
      errorCounts.set(label, (errorCounts.get(label) ?? 0) + 1);
    }
    const topErrors = Array.from(errorCounts.entries())
      .sort((a, b) => b[1] - a[1])
      .slice(0, 3);

    // Award positive, non-judgmental debugging badges
    const badges: string[] = [];
    if (resolvedErrors.length >= 1) {
      badges.push('First Fix Completed');
    }
    if (resolvedErrors.length >= 3) {
      badges.push('Persistent Debugger (3+ Fixes)');
    }
    if (avgActiveFixSeconds !== null && avgActiveFixSeconds <= 60) {
      badges.push('Quick Troubleshooter (< 1m avg)');
    }
    if (totalRuns >= 5 && errorEvents.length === 0) {
      badges.push('Clean Streak (5+ Runs)');
    }

    return {
      totalRuns,
      totalErrors: errorEvents.length,
      resolvedCount: resolvedErrors.length,
      resolutionRate,
      avgActiveFixSeconds,
      topErrors,
      badges
    };
  }, [events]);

  return (
    <section
      aria-label="Student Progress and Analytics"
      className="jp-ErrorDashboard-analyticsDrawer"
    >
      {/* Row 1: 4 Summary KPI Cards */}
      <div className="jp-ErrorDashboard-kpiGrid">
        <div className="jp-ErrorDashboard-kpiCard">
          <span className="jp-ErrorDashboard-kpiLabel">Total Cell Runs</span>
          <strong className="jp-ErrorDashboard-kpiValue">
            {stats.totalRuns}
          </strong>
        </div>

        <div className="jp-ErrorDashboard-kpiCard">
          <span className="jp-ErrorDashboard-kpiLabel">Errors Resolved</span>
          <strong className="jp-ErrorDashboard-kpiValue">
            {stats.resolvedCount} / {stats.totalErrors} ({stats.resolutionRate}%)
          </strong>
        </div>

        <div className="jp-ErrorDashboard-kpiCard">
          <span className="jp-ErrorDashboard-kpiLabel">
            Avg. Active Time to Fix
          </span>
          <strong className="jp-ErrorDashboard-kpiValue">
            {stats.avgActiveFixSeconds !== null
              ? `${stats.avgActiveFixSeconds}s`
              : '—'}
          </strong>
        </div>

        <div className="jp-ErrorDashboard-kpiCard">
          <span className="jp-ErrorDashboard-kpiLabel">
            Remaining Open Errors
          </span>
          <strong className="jp-ErrorDashboard-kpiValue">
            {Math.max(0, stats.totalErrors - stats.resolvedCount)}
          </strong>
        </div>
      </div>

      {/* Row 2: Top Recurring Errors + Earned Learning Badges */}
      <div className="jp-ErrorDashboard-drawerDetails">
        <div>
          <strong>Top Error Types:</strong>
          {stats.topErrors.length === 0 ? (
            <span className="jp-ErrorDashboard-eventTime"> None logged yet</span>
          ) : (
            stats.topErrors.map(([errName, count]) => (
              <span key={errName} className="jp-ErrorDashboard-tag">
                {errName} ({count})
              </span>
            ))
          )}
        </div>

        <div className="jp-ErrorDashboard-badgesRow">
          <strong>Milestones:</strong>
          {stats.badges.length === 0 ? (
            <span className="jp-ErrorDashboard-eventTime">
              Fix an error to unlock your first badge
            </span>
          ) : (
            stats.badges.map(badge => (
              <span key={badge} className="jp-ErrorDashboard-badgeEarned">
                ★ {badge}
              </span>
            ))
          )}
        </div>
      </div>
    </section>
  );
};
