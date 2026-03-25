import {
  createRootRoute,
  Outlet,
  useRouterState,
} from "@tanstack/react-router";
import { AppShell } from "@/components/layout/app-shell";

export const Route = createRootRoute({
  component: RootLayout,
  errorComponent: RootErrorBoundary,
});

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

function RootLayout() {
  const { location } = useRouterState();
  const isLoginPage = location.pathname === "/login";

  // Login page renders its own full-screen cosmic layout
  if (isLoginPage) {
    return <Outlet />;
  }

  return (
    <AppShell>
      <Outlet />
    </AppShell>
  );
}
