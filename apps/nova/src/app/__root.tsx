import {
  createRootRoute,
  Outlet,
  useNavigate,
  useRouterState,
} from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { motion } from "motion/react";
import { AppShell } from "@/components/layout/app-shell";
import { checkSession, api } from "@/lib/api-client";
import type { SettingsResponse, User } from "@/lib/types";

export const Route = createRootRoute({
  component: RootLayout,
  errorComponent: RootErrorBoundary,
});

// Routes that don't require authentication
const PUBLIC_PATHS = ["/login", "/setup"];

// --------------- Error Boundary ---------------

function RootErrorBoundary({ error }: { error: Error }) {
  return (
    <div className="min-h-screen bg-void flex items-center justify-center">
      <div className="starfield" />
      <div className="nebula" />
      <div className="relative z-10 cosmic-card p-8 max-w-lg text-center">
        <div className="w-12 h-12 mx-auto rounded-full bg-loss/20 flex items-center justify-center mb-4">
          <span className="text-loss text-xl">!</span>
        </div>
        <h1 className="text-xl font-bold text-star-white">Something went wrong</h1>
        <p className="mt-2 text-moonlight text-sm">{error.message}</p>
        <button
          onClick={() => window.location.reload()}
          className="mt-4 px-4 py-2 rounded-lg bg-nova-cyan/10 text-nova-cyan border border-nova-cyan/20 hover:bg-nova-cyan/20 transition-colors text-sm"
        >
          Reload
        </button>
      </div>
    </div>
  );
}

// --------------- Cosmic Loading Spinner ---------------

function CosmicSpinner() {
  return (
    <div className="relative min-h-screen overflow-hidden bg-void flex items-center justify-center">
      <div className="starfield" aria-hidden="true" />
      <div className="nebula" aria-hidden="true" />

      <div className="relative z-10 flex flex-col items-center gap-5">
        {/* Spinning ring */}
        <div className="relative w-14 h-14">
          <motion.div
            className="absolute inset-0 rounded-full"
            style={{
              border: "2px solid transparent",
              borderTopColor: "#06d6a0",
              borderRightColor: "#a855f7",
            }}
            animate={{ rotate: 360 }}
            transition={{ duration: 1.1, repeat: Infinity, ease: "linear" }}
          />
          {/* Inner logo */}
          <div
            className="absolute inset-2.5 rounded-full flex items-center justify-center"
            style={{ background: "linear-gradient(135deg, #06d6a0 0%, #a855f7 100%)" }}
          >
            <span className="text-sm font-black select-none" style={{ color: "#030308" }}>K</span>
          </div>
        </div>

        <motion.p
          className="text-sm text-moonlight"
          animate={{ opacity: [0.5, 1, 0.5] }}
          transition={{ duration: 1.6, repeat: Infinity, ease: "easeInOut" }}
        >
          Verifying session...
        </motion.p>
      </div>
    </div>
  );
}

// --------------- Auth Guard Hook ---------------

type AuthState = "checking" | "authenticated" | "unauthenticated";

function useAuthGuard(pathname: string) {
  const navigate = useNavigate();
  const [authState, setAuthState] = useState<AuthState>("checking");
  const isPublic = PUBLIC_PATHS.some((p) => pathname.startsWith(p));

  useEffect(() => {
    if (isPublic) {
      setAuthState("authenticated"); // skip check on public routes
      return;
    }

    let cancelled = false;

    (async () => {
      const user: User | null = await checkSession<User>();

      if (cancelled) return;

      if (!user) {
        setAuthState("unauthenticated");
        await navigate({ to: "/login" });
        return;
      }

      // Check if first-time setup is needed
      try {
        const settings = await api.get<SettingsResponse>("/settings");
        if (cancelled) return;
        // Check setup_completed flag (set by setup wizard step 5)
        const setupDone = settings?.setup_completed === true ||
          localStorage.getItem("kalamiq_setup_completed") === "true";
        if (!setupDone && pathname !== "/setup") {
          await navigate({ to: "/setup" });
          return;
        }
      } catch {
        // Settings fetch failed — allow through, don't block the user
      }

      if (!cancelled) {
        setAuthState("authenticated");
      }
    })();

    return () => {
      cancelled = true;
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname]);

  return authState;
}

// --------------- Root Layout ---------------

function RootLayout() {
  const { location } = useRouterState();
  const pathname = location.pathname;
  const authState = useAuthGuard(pathname);

  const isPublic = PUBLIC_PATHS.some((p) => pathname.startsWith(p));

  // Show cosmic spinner while checking auth (only on protected routes)
  if (!isPublic && authState === "checking") {
    return <CosmicSpinner />;
  }

  // Login and setup pages render their own full-screen cosmic layout
  if (isPublic) {
    return <Outlet />;
  }

  return (
    <AppShell>
      <Outlet />
    </AppShell>
  );
}
