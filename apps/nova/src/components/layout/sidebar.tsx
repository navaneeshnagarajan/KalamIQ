import { Link, useRouterState } from "@tanstack/react-router";
import {
  MessageSquare,
  LayoutDashboard,
  LineChart,
  Briefcase,
  Brain,
  FlaskConical,
  Zap,
  Radar,
  BarChart3,
  Settings,
  ChevronLeft,
} from "lucide-react";
import { cn } from "@/lib/cn";
import { useLayoutStore } from "@/stores/layout-store";

const NAV_ITEMS = [
  { to: "/chat", icon: MessageSquare, label: "Chat" },
  { to: "/dashboard", icon: LayoutDashboard, label: "Dashboard" },
  { to: "/charts", icon: LineChart, label: "Charts" },
  { to: "/positions", icon: Briefcase, label: "Positions" },
  { to: "/strategies", icon: Brain, label: "Strategies" },
  { to: "/backtest", icon: FlaskConical, label: "Backtest" },
  { to: "/optimize", icon: Zap, label: "Optimizer" },
  { to: "/simulation", icon: Radar, label: "Simulation" },
  { to: "/analytics", icon: BarChart3, label: "Analytics" },
  { to: "/settings", icon: Settings, label: "Settings" },
] as const;

export function Sidebar() {
  const { sidebarCollapsed, toggleSidebar } = useLayoutStore();
  const routerState = useRouterState();
  const currentPath = routerState.location.pathname;

  return (
    <aside
      className={cn(
        "fixed left-0 top-0 h-full z-40 flex flex-col",
        "border-r border-cosmic-border",
        "bg-nebula/90 backdrop-blur-xl",
        "transition-all duration-300 ease-in-out",
        sidebarCollapsed ? "w-16" : "w-56",
      )}
    >
      {/* Logo area */}
      <div
        className={cn(
          "flex items-center h-14 border-b border-cosmic-border shrink-0",
          sidebarCollapsed ? "justify-center px-0" : "gap-3 px-4",
        )}
      >
        <div className="w-8 h-8 shrink-0 rounded-lg bg-linear-to-br from-nova-cyan to-nova-purple flex items-center justify-center text-void font-bold text-sm ai-glow">
          K
        </div>
        {!sidebarCollapsed && (
          <span className="font-bold text-lg bg-linear-to-r from-nova-cyan to-nova-purple bg-clip-text text-transparent truncate">
            KalamIQ
          </span>
        )}
      </div>

      {/* Navigation links */}
      <nav
        aria-label="Main navigation"
        className="flex-1 py-3 space-y-0.5 px-2 overflow-y-auto"
      >
        {NAV_ITEMS.map(({ to, icon: Icon, label }) => {
          const isActive =
            currentPath === to || currentPath.startsWith(to + "/");
          return (
            <Link
              key={to}
              to={to}
              title={sidebarCollapsed ? label : undefined}
              className={cn(
                "flex items-center gap-3 rounded-lg text-sm font-medium",
                "transition-all duration-150",
                sidebarCollapsed ? "justify-center px-0 py-2.5" : "px-3 py-2.5",
                isActive
                  ? "bg-nova-cyan/10 text-nova-cyan border border-nova-cyan/20"
                  : "text-moonlight hover:text-star-white hover:bg-stardust border border-transparent",
              )}
            >
              <Icon
                size={18}
                className={cn(
                  "shrink-0 transition-colors",
                  isActive ? "text-nova-cyan" : "text-current",
                )}
              />
              {!sidebarCollapsed && <span className="truncate">{label}</span>}
            </Link>
          );
        })}
      </nav>

      {/* Nova label when expanded */}
      {!sidebarCollapsed && (
        <div className="px-4 pb-3">
          <div className="px-3 py-1.5 rounded-md bg-nova-purple/10 border border-nova-purple/20">
            <p className="text-xs text-nova-purple font-medium">Nova v2.0</p>
            <p className="text-xs text-dim mt-0.5">AI Trading Arena</p>
          </div>
        </div>
      )}

      {/* Collapse toggle button */}
      <button
        onClick={toggleSidebar}
        aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
        className={cn(
          "flex items-center justify-center h-10 shrink-0",
          "border-t border-cosmic-border",
          "text-moonlight hover:text-star-white hover:bg-stardust/50",
          "transition-all duration-150",
        )}
      >
        <ChevronLeft
          size={16}
          className={cn(
            "transition-transform duration-300",
            sidebarCollapsed && "rotate-180",
          )}
        />
      </button>
    </aside>
  );
}
