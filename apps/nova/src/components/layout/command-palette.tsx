import { useEffect } from "react";
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
  CommandSeparator,
} from "cmdk";
import { useNavigate } from "@tanstack/react-router";
import {
  MessageSquare,
  LayoutDashboard,
  LineChart,
  Briefcase,
  Brain,
  FlaskConical,
  BarChart3,
  Settings,
  LogIn,
  type LucideIcon,
} from "lucide-react";
import { useLayoutStore } from "@/stores/layout-store";
import { cn } from "@/lib/cn";

interface PageEntry {
  to: string;
  icon: LucideIcon;
  label: string;
  keywords: string;
  group: string;
}

const PAGES: PageEntry[] = [
  {
    to: "/chat",
    icon: MessageSquare,
    label: "Chat with AI",
    keywords: "ai assistant chat kalam",
    group: "Navigation",
  },
  {
    to: "/dashboard",
    icon: LayoutDashboard,
    label: "Dashboard",
    keywords: "dashboard panels multi trading grid",
    group: "Navigation",
  },
  {
    to: "/charts",
    icon: LineChart,
    label: "Charts",
    keywords: "chart tradingview candle ohlcv technical",
    group: "Navigation",
  },
  {
    to: "/positions",
    icon: Briefcase,
    label: "Positions",
    keywords: "positions pnl orders trade portfolio",
    group: "Navigation",
  },
  {
    to: "/strategies",
    icon: Brain,
    label: "Strategies",
    keywords: "strategy auto straddle strangle orb semi-auto",
    group: "Navigation",
  },
  {
    to: "/backtest",
    icon: FlaskConical,
    label: "Backtest Lab",
    keywords: "backtest historical simulation backtesting",
    group: "Navigation",
  },
  {
    to: "/analytics",
    icon: BarChart3,
    label: "Analytics",
    keywords: "screener greeks iv implied volatility oi open interest",
    group: "Navigation",
  },
  {
    to: "/settings",
    icon: Settings,
    label: "Settings",
    keywords: "settings config api keys preferences",
    group: "Navigation",
  },
  {
    to: "/login",
    icon: LogIn,
    label: "Login",
    keywords: "login sign in auth",
    group: "Account",
  },
];

function CommandItemRow({
  icon: Icon,
  label,
  onSelect,
}: {
  icon: LucideIcon;
  label: string;
  onSelect: () => void;
}) {
  return (
    <CommandItem
      onSelect={onSelect}
      className={cn(
        "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm cursor-pointer",
        "text-moonlight",
        "data-[selected=true]:bg-stardust data-[selected=true]:text-star-white",
        "data-[selected=true]:border-nova-purple/10",
        "transition-colors duration-100 outline-none"
      )}
    >
      <Icon
        size={16}
        className="shrink-0 text-nova-cyan/70 data-[selected=true]:text-nova-cyan"
      />
      <span>{label}</span>
    </CommandItem>
  );
}

export function CommandPalette() {
  const { commandPaletteOpen, openCommandPalette, closeCommandPalette } =
    useLayoutStore();
  const navigate = useNavigate();

  // Keyboard shortcut: Ctrl+K / Cmd+K
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        if (commandPaletteOpen) {
          closeCommandPalette();
        } else {
          openCommandPalette();
        }
      }
      if (e.key === "Escape" && commandPaletteOpen) {
        closeCommandPalette();
      }
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [commandPaletteOpen, openCommandPalette, closeCommandPalette]);

  const handleNavigate = (to: string) => {
    navigate({ to });
    closeCommandPalette();
  };

  // Group pages by their group field
  const groups = PAGES.reduce<Record<string, PageEntry[]>>((acc, page) => {
    if (!acc[page.group]) acc[page.group] = [];
    acc[page.group].push(page);
    return acc;
  }, {});

  return (
    <CommandDialog
      open={commandPaletteOpen}
      onOpenChange={(open) =>
        open ? openCommandPalette() : closeCommandPalette()
      }
      overlayClassName="fixed inset-0 z-[90] bg-void/70 backdrop-blur-sm"
      contentClassName="fixed left-1/2 top-[20vh] z-[100] -translate-x-1/2 w-full max-w-lg"
      className={cn(
        "cosmic-card overflow-hidden",
        "shadow-[0_0_40px_rgba(168,85,247,0.12),0_8px_32px_rgba(0,0,0,0.5)]"
      )}
      label="Command palette — search pages and actions"
    >
      {/* Search input */}
      <div className="flex items-center gap-2 px-4 border-b border-cosmic-border">
        <svg
          width="15"
          height="15"
          viewBox="0 0 15 15"
          fill="none"
          className="text-moonlight shrink-0"
          aria-hidden="true"
        >
          <path
            d="M10 6.5C10 8.433 8.433 10 6.5 10C4.567 10 3 8.433 3 6.5C3 4.567 4.567 3 6.5 3C8.433 3 10 4.567 10 6.5ZM9.30884 10.0159C8.53901 10.6318 7.56251 11 6.5 11C4.01472 11 2 8.98528 2 6.5C2 4.01472 4.01472 2 6.5 2C8.98528 2 11 4.01472 11 6.5C11 7.56251 10.6318 8.53901 10.0159 9.30884L12.8536 12.1464C13.0488 12.3417 13.0488 12.6583 12.8536 12.8536C12.6583 13.0488 12.3417 13.0488 12.1464 12.8536L9.30884 10.0159Z"
            fill="currentColor"
            fillRule="evenodd"
            clipRule="evenodd"
          />
        </svg>
        <CommandInput
          placeholder="Search pages, symbols, actions..."
          className="flex-1 py-3.5 bg-transparent text-star-white placeholder:text-dim outline-none text-sm border-none"
        />
        <kbd className="hidden sm:inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded border border-cosmic-border text-xs text-dim font-mono">
          ESC
        </kbd>
      </div>

      {/* Results list */}
      <CommandList className="max-h-80 overflow-y-auto p-2">
        <CommandEmpty className="py-8 text-center text-moonlight text-sm">
          No results found.
        </CommandEmpty>

        {Object.entries(groups).map(([groupName, items], idx) => (
          <div key={groupName}>
            {idx > 0 && <CommandSeparator className="my-1 border-cosmic-border" />}
            <CommandGroup
              heading={groupName}
              className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-xs [&_[cmdk-group-heading]]:text-dim [&_[cmdk-group-heading]]:uppercase [&_[cmdk-group-heading]]:tracking-wider"
            >
              {items.map(({ to, icon, label, keywords }) => (
                <CommandItem
                  key={to}
                  value={`${label} ${keywords}`}
                  onSelect={() => handleNavigate(to)}
                  className={cn(
                    "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm cursor-pointer",
                    "text-moonlight",
                    "data-[selected=true]:bg-stardust data-[selected=true]:text-star-white",
                    "transition-colors duration-100 outline-none"
                  )}
                >
                  {(() => {
                    const Icon = icon;
                    return (
                      <Icon
                        size={16}
                        className="shrink-0 text-nova-cyan/60"
                      />
                    );
                  })()}
                  <span>{label}</span>
                </CommandItem>
              ))}
            </CommandGroup>
          </div>
        ))}
      </CommandList>

      {/* Footer hint */}
      <div className="border-t border-cosmic-border px-4 py-2 flex items-center gap-4 text-xs text-dim">
        <span className="flex items-center gap-1">
          <kbd className="px-1 py-0.5 rounded border border-cosmic-border font-mono text-[10px]">
            ↑↓
          </kbd>{" "}
          navigate
        </span>
        <span className="flex items-center gap-1">
          <kbd className="px-1 py-0.5 rounded border border-cosmic-border font-mono text-[10px]">
            ↵
          </kbd>{" "}
          select
        </span>
        <span className="flex items-center gap-1">
          <kbd className="px-1 py-0.5 rounded border border-cosmic-border font-mono text-[10px]">
            ESC
          </kbd>{" "}
          close
        </span>
      </div>
    </CommandDialog>
  );
}

// Unused but exported for direct use in other components (e.g. header search button)
export { CommandItemRow };
