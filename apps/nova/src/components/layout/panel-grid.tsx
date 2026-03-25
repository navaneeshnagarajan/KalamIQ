import {
  Panel,
  Group,
  Separator,
} from "react-resizable-panels";
import { cn } from "@/lib/cn";
import type { ReactNode } from "react";

interface PanelGridProps {
  children: ReactNode;
  direction?: "horizontal" | "vertical";
  className?: string;
}

export function PanelGrid({
  children,
  direction = "horizontal",
  className,
}: PanelGridProps) {
  return (
    <Group
      orientation={direction}
      className={cn("h-full", className)}
    >
      {children}
    </Group>
  );
}

interface PanelItemProps {
  children: ReactNode;
  defaultSize?: number;
  minSize?: number;
  maxSize?: number;
  className?: string;
  title?: string;
}

export function PanelItem({
  children,
  defaultSize = 50,
  minSize = 10,
  maxSize,
  className,
  title,
}: PanelItemProps) {
  return (
    <Panel defaultSize={defaultSize} minSize={minSize} maxSize={maxSize}>
      <div
        className={cn(
          "h-full flex flex-col cosmic-card overflow-hidden",
          className
        )}
      >
        {title && (
          <div className="px-3 py-1.5 border-b border-cosmic-border shrink-0">
            <span className="text-xs font-semibold text-moonlight uppercase tracking-wider">
              {title}
            </span>
          </div>
        )}
        <div className="flex-1 overflow-auto">{children}</div>
      </div>
    </Panel>
  );
}

export function PanelHandle({
  direction = "horizontal",
}: {
  direction?: "horizontal" | "vertical";
}) {
  return (
    <Separator
      className={cn(
        "group relative flex items-center justify-center",
        direction === "horizontal" ? "w-1 mx-0.5" : "h-1 my-0.5"
      )}
    >
      <div
        className={cn(
          "rounded-full bg-cosmic-border group-hover:bg-nova-purple/50 group-active:bg-nova-purple transition-colors",
          direction === "horizontal" ? "w-0.5 h-8" : "h-0.5 w-8"
        )}
      />
    </Separator>
  );
}
