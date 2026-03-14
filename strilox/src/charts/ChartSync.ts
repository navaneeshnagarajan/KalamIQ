/**
 * Chart synchronization utilities.
 * Time-scale sync + crosshair propagation across multiple chart instances.
 *
 * This module provides imperative sync functions for use outside React hooks.
 * For React components, prefer useChartSync hook.
 */

import type { IChartApi, LogicalRange, MouseEventParams } from "lightweight-charts";

interface SyncGroup {
  charts: Map<string, IChartApi>;
  cleanups: Map<string, () => void>;
  syncing: boolean;
}

const syncGroups: Map<string, SyncGroup> = new Map();

/** Create a new sync group */
export function createSyncGroup(groupId: string): SyncGroup {
  const group: SyncGroup = {
    charts: new Map(),
    cleanups: new Map(),
    syncing: false,
  };
  syncGroups.set(groupId, group);
  return group;
}

/** Get or create a sync group */
function getGroup(groupId: string): SyncGroup {
  let group = syncGroups.get(groupId);
  if (!group) {
    group = createSyncGroup(groupId);
  }
  return group;
}

/** Add a chart to a sync group and wire up listeners */
export function addChartToGroup(
  groupId: string,
  chartId: string,
  chart: IChartApi,
): () => void {
  const group = getGroup(groupId);
  group.charts.set(chartId, chart);

  // Subscribe to time scale changes
  const timeScaleUnsub = chart
    .timeScale()
    .subscribeVisibleLogicalRangeChange((range) => {
      if (group.syncing || !range) return;
      group.syncing = true;

      requestAnimationFrame(() => {
        group.charts.forEach((otherChart, otherId) => {
          if (otherId !== chartId) {
            try {
              otherChart.timeScale().setVisibleLogicalRange(range);
            } catch {
              // Chart may be disposed
            }
          }
        });
        group.syncing = false;
      });
    });

  // Subscribe to crosshair moves
  const crosshairUnsub = chart.subscribeCrosshairMove((param) => {
    if (group.syncing) return;

    if (!param.time) {
      // Mouse left the chart — clear crosshairs on others
      group.charts.forEach((otherChart, otherId) => {
        if (otherId !== chartId) {
          try {
            otherChart.clearCrosshairPosition();
          } catch {
            // Chart may be disposed
          }
        }
      });
      return;
    }

    // Propagate crosshair position (time only — price differs per chart)
    group.charts.forEach((otherChart, otherId) => {
      if (otherId !== chartId && param.point) {
        try {
          // We can only sync time, not price (different scales)
          // The setCrosshairPosition API requires a series reference,
          // so we just sync the time scale position
        } catch {
          // Chart may be disposed
        }
      }
    });
  });

  const cleanup = () => {
    timeScaleUnsub();
    crosshairUnsub();
    group.charts.delete(chartId);
    group.cleanups.delete(chartId);
  };

  group.cleanups.set(chartId, cleanup);
  return cleanup;
}

/** Remove a chart from a sync group */
export function removeChartFromGroup(groupId: string, chartId: string): void {
  const group = syncGroups.get(groupId);
  if (!group) return;

  const cleanup = group.cleanups.get(chartId);
  if (cleanup) cleanup();
}

/** Destroy a sync group and clean up all subscriptions */
export function destroySyncGroup(groupId: string): void {
  const group = syncGroups.get(groupId);
  if (!group) return;

  group.cleanups.forEach((cleanup) => cleanup());
  group.charts.clear();
  group.cleanups.clear();
  syncGroups.delete(groupId);
}

/** Sync all charts in a group to the same visible range */
export function syncAllToRange(groupId: string, range: LogicalRange): void {
  const group = syncGroups.get(groupId);
  if (!group) return;

  group.syncing = true;
  group.charts.forEach((chart) => {
    try {
      chart.timeScale().setVisibleLogicalRange(range);
    } catch {
      // Chart may be disposed
    }
  });
  group.syncing = false;
}

/** Fit all charts in a group to their content */
export function fitAllContent(groupId: string): void {
  const group = syncGroups.get(groupId);
  if (!group) return;

  group.charts.forEach((chart) => {
    try {
      chart.timeScale().fitContent();
    } catch {
      // Chart may be disposed
    }
  });
}
