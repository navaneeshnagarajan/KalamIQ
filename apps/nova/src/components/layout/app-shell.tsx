import type { ReactNode } from "react";
import { cn } from "@/lib/cn";
import { useLayoutStore } from "@/stores/layout-store";
import { useSettingsStore } from "@/stores/settings-store";
import { useWebSocket } from "@/hooks/use-websocket";
import { useKeyboardShortcuts } from "@/hooks/use-keyboard";
import { Sidebar } from "./sidebar";
import { Header } from "./header";
import { CommandPalette } from "./command-palette";
import { ToastProvider } from "./toast-provider";

interface AppShellProps {
  children: ReactNode;
}

export function AppShell({ children }: AppShellProps) {
  const { sidebarCollapsed } = useLayoutStore();
  const { performanceMode, animationIntensity } = useSettingsStore();

  // Global hooks -- mount once at shell level
  useWebSocket();
  useKeyboardShortcuts();

  return (
    <div className={cn(
      "min-h-screen bg-void text-star-white",
      performanceMode && "performance-mode",
      animationIntensity === "none" && "animation-none",
    )}>
      {/* Cosmic background layers — fixed, below everything */}
      <div className="starfield" aria-hidden="true" />
      <div className="nebula" aria-hidden="true" />
      <div className="aurora" aria-hidden="true" />

      {/* Sidebar */}
      <Sidebar />

      {/* Main content shifts right based on sidebar width */}
      <div
        className={cn(
          "relative z-10 flex flex-col min-h-screen",
          "transition-all duration-300 ease-in-out",
          sidebarCollapsed ? "pl-16" : "pl-56"
        )}
      >
        <Header />
        <main className="flex-1 p-6 overflow-auto">
          {children}
        </main>
      </div>

      {/* Global overlays — rendered outside main layout flow */}
      <CommandPalette />
      <ToastProvider />
    </div>
  );
}
