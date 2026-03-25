import { useEffect, useState } from "react";
import { Search, Wifi } from "lucide-react";
import { useLayoutStore } from "@/stores/layout-store";

function useISTClock() {
  const [time, setTime] = useState(() =>
    new Date().toLocaleTimeString("en-IN", {
      timeZone: "Asia/Kolkata",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: false,
    })
  );

  useEffect(() => {
    const id = setInterval(() => {
      setTime(
        new Date().toLocaleTimeString("en-IN", {
          timeZone: "Asia/Kolkata",
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
          hour12: false,
        })
      );
    }, 1000);
    return () => clearInterval(id);
  }, []);

  return time;
}

export function Header() {
  const { openCommandPalette } = useLayoutStore();
  const time = useISTClock();

  return (
    <header className="h-14 border-b border-cosmic-border bg-nebula/80 backdrop-blur-xl flex items-center justify-between px-6 shrink-0">
      {/* Search / command palette trigger */}
      <button
        onClick={openCommandPalette}
        aria-label="Open command palette"
        className="flex items-center gap-2 text-moonlight hover:text-star-white transition-colors text-sm group"
      >
        <Search
          size={15}
          className="group-hover:text-nova-cyan transition-colors"
        />
        <span className="hidden sm:inline">Search pages &amp; actions...</span>
        <span className="sm:hidden">Search...</span>
        <kbd className="ml-1 hidden sm:inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded border border-cosmic-border text-xs text-dim font-mono">
          <span className="text-[10px]">Ctrl</span>
          <span className="text-[10px]">+K</span>
        </kbd>
      </button>

      {/* Right side status bar */}
      <div className="flex items-center gap-5">
        {/* Connection indicator */}
        <div className="flex items-center gap-1.5">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-profit opacity-50" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-profit" />
          </span>
          <Wifi size={13} className="text-profit" />
          <span className="text-xs text-profit font-medium hidden md:inline">
            Connected
          </span>
        </div>

        {/* IST Clock */}
        <time
          dateTime={new Date().toISOString()}
          aria-label="Current IST time"
          className="text-sm font-mono text-moonlight tabular-nums tracking-wide"
        >
          {time}{" "}
          <span className="text-xs text-dim font-sans">IST</span>
        </time>
      </div>
    </header>
  );
}
