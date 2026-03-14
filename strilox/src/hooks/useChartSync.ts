/**
 * Cross-chart time-scale and crosshair synchronization.
 * Uses TradingView Lightweight Charts v5 APIs.
 * Throttled to 60fps via requestAnimationFrame.
 */

import { useCallback, useEffect, useRef } from "react";
import type { IChartApi, LogicalRange, MouseEventParams } from "lightweight-charts";
import { useChartStore } from "../store/chartStore";

/** Shared registry of all chart instances */
const chartRegistry: Map<string, IChartApi> = new Map();

export function useChartSync() {
  const rafRef = useRef<number | null>(null);
  const syncingRef = useRef(false);
  const crosshairSyncEnabled = useChartStore((s) => s.crosshairSyncEnabled);
  const timeScaleSyncEnabled = useChartStore((s) => s.timeScaleSyncEnabled);

  /** Register a chart instance for sync */
  const registerChart = useCallback((id: string, chart: IChartApi) => {
    chartRegistry.set(id, chart);
  }, []);

  /** Unregister a chart instance */
  const unregisterChart = useCallback((id: string) => {
    chartRegistry.delete(id);
  }, []);

  /** Sync time scale (visible range) from source to all other charts */
  const syncTimeScale = useCallback(
    (sourceId: string, range: LogicalRange | null) => {
      if (!timeScaleSyncEnabled || syncingRef.current || !range) return;

      syncingRef.current = true;

      // Use RAF for throttling to 60fps
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
      rafRef.current = requestAnimationFrame(() => {
        chartRegistry.forEach((chart, id) => {
          if (id !== sourceId) {
            try {
              chart.timeScale().setVisibleLogicalRange(range);
            } catch {
              // Chart may be disposed
            }
          }
        });
        syncingRef.current = false;
      });
    },
    [timeScaleSyncEnabled],
  );

  /** Sync crosshair position from source to all other charts */
  const syncCrosshair = useCallback(
    (sourceId: string, param: MouseEventParams) => {
      if (!crosshairSyncEnabled || syncingRef.current) return;

      const time = param.time;
      if (!time) {
        // Clear crosshairs on other charts when mouse leaves
        chartRegistry.forEach((chart, id) => {
          if (id !== sourceId) {
            try {
              chart.clearCrosshairPosition();
            } catch {
              // Chart may be disposed
            }
          }
        });
        return;
      }

      chartRegistry.forEach((chart, id) => {
        if (id !== sourceId) {
          try {
            // Get the main series of the chart to set crosshair position
            // We use setCrosshairPosition with price from the logical point
            const point = param.point;
            if (point) {
              chart.setCrosshairPosition(
                point.y,
                time,
                chart.timeScale() as unknown as Parameters<typeof chart.setCrosshairPosition>[2],
              );
            }
          } catch {
            // Chart may be disposed or series not available
          }
        }
      });
    },
    [crosshairSyncEnabled],
  );

  /** Set up sync subscriptions for a chart */
  const setupSync = useCallback(
    (id: string, chart: IChartApi) => {
      registerChart(id, chart);

      // Subscribe to time scale changes
      const timeScaleHandler = (range: LogicalRange | null) => {
        syncTimeScale(id, range);
      };
      chart.timeScale().subscribeVisibleLogicalRangeChange(timeScaleHandler);

      // Subscribe to crosshair moves
      const crosshairHandler = (param: MouseEventParams) => {
        syncCrosshair(id, param);
      };
      chart.subscribeCrosshairMove(crosshairHandler);

      // Return cleanup function
      return () => {
        chart.timeScale().unsubscribeVisibleLogicalRangeChange(timeScaleHandler);
        chart.unsubscribeCrosshairMove(crosshairHandler);
        unregisterChart(id);
      };
    },
    [registerChart, unregisterChart, syncTimeScale, syncCrosshair],
  );

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (rafRef.current) {
        cancelAnimationFrame(rafRef.current);
      }
    };
  }, []);

  return {
    registerChart,
    unregisterChart,
    setupSync,
    syncTimeScale,
    syncCrosshair,
  };
}
