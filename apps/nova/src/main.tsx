import React from "react";
import ReactDOM from "react-dom/client";
import { RouterProvider, createRouter } from "@tanstack/react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "motion/react";
import { routeTree } from "./routeTree.gen";
import "@/styles/globals.css";

// TanStack Query client — tuned for live market data cadence
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000, // 30s stale before background refetch
      gcTime: 300_000, // 5min in-memory cache
      retry: 1,
      refetchOnWindowFocus: false, // Don't thrash on tab switch during trading
    },
  },
});

// TanStack Router
const router = createRouter({
  routeTree,
  defaultPreload: "intent",
  defaultPreloadDelay: 100,
});

// Module augmentation for full type-safety on router.navigate, Link[to], etc.
declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}

const rootEl = document.getElementById("root");
if (!rootEl) throw new Error("Root element #root not found in index.html");

ReactDOM.createRoot(rootEl).render(
  <React.StrictMode>
    <MotionConfig reducedMotion="user">
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    </MotionConfig>
  </React.StrictMode>,
);
