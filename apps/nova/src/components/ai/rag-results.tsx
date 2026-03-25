/**
 * RAGResults — displays RAG retrieved sources in an expandable accordion.
 *
 * Used by the chat tool-renderer when the AI response includes RAG sources.
 * - Answer text is rendered by the chat message as markdown (already handled)
 * - This component renders the collapsible "Sources" section below the answer
 */

import { useState } from "react";
import type { RAGQueryResponse, RAGSource } from "@/lib/types";
import { cn } from "@/lib/cn";

interface RAGResultsProps {
  data: RAGQueryResponse;
}

interface SourceItemProps {
  source: RAGSource;
  index: number;
}

function SourceItem({ source, index }: SourceItemProps) {
  const [expanded, setExpanded] = useState(false);
  const preview = source.text.slice(0, 200).trim();
  const hasMore = source.text.length > 200;
  const scoreColor =
    source.score > 0.8
      ? "bg-emerald-500"
      : source.score > 0.5
        ? "bg-amber-500"
        : "bg-moonlight/40";

  const filename =
    source.metadata["file_path"]?.split("/").pop() ??
    source.metadata["filename"] ??
    source.metadata["source"] ??
    `Source ${index + 1}`;

  const docType =
    source.metadata["type"] ?? source.metadata["file_type"] ?? "doc";

  return (
    <div className="border border-cosmic-border/20 rounded bg-stardust/10">
      <button
        onClick={() => setExpanded((e) => !e)}
        className="w-full flex items-start gap-2 p-2.5 text-left hover:bg-stardust/20 transition-colors"
      >
        {/* Score bar */}
        <div className="flex flex-col items-center gap-1 pt-0.5 shrink-0">
          <div className="w-1.5 h-12 bg-stardust/30 rounded-full overflow-hidden flex flex-col justify-end">
            <div
              className={cn("rounded-full transition-all", scoreColor)}
              style={{ height: `${Math.round(source.score * 100)}%` }}
            />
          </div>
          <span className="text-[9px] text-moonlight/40 font-mono">
            {Math.round(source.score * 100)}
          </span>
        </div>

        <div className="flex-1 min-w-0">
          {/* Metadata tags */}
          <div className="flex items-center gap-1 mb-1 flex-wrap">
            <span className="text-[10px] px-1.5 py-0.5 bg-purple-500/10 border border-purple-500/20 text-purple-400 rounded font-mono truncate max-w-32">
              {filename}
            </span>
            <span className="text-[10px] px-1.5 py-0.5 bg-stardust/30 border border-cosmic-border/20 text-moonlight/60 rounded">
              {docType}
            </span>
          </div>

          {/* Text preview */}
          <p className="text-xs text-moonlight/70 line-clamp-2">
            {preview}
            {hasMore && !expanded && (
              <span className="text-purple-400"> …</span>
            )}
          </p>
        </div>

        {/* Expand indicator */}
        {hasMore && (
          <span className="text-moonlight/40 text-xs shrink-0 pt-1">
            {expanded ? "▲" : "▼"}
          </span>
        )}
      </button>

      {/* Expanded full text */}
      {expanded && (
        <div className="px-4 pb-3 border-t border-cosmic-border/20">
          <p className="text-xs text-moonlight/60 mt-2 whitespace-pre-wrap leading-relaxed">
            {source.text}
          </p>
        </div>
      )}
    </div>
  );
}

export function RAGResults({ data }: RAGResultsProps) {
  const [open, setOpen] = useState(false);

  if (!data.sources || data.sources.length === 0) {
    return null;
  }

  return (
    <div className="mt-2 rounded-lg border border-cosmic-border/30 bg-void/40 overflow-hidden">
      {/* Accordion trigger */}
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center justify-between px-3 py-2 text-left hover:bg-stardust/10 transition-colors"
      >
        <div className="flex items-center gap-2">
          <span className="text-[10px] text-moonlight/60 uppercase tracking-wider">
            Sources
          </span>
          <span className="text-[10px] px-1.5 py-0.5 rounded bg-purple-500/10 border border-purple-500/20 text-purple-400">
            {data.sources.length}
          </span>
          <span className="text-[10px] text-moonlight/40 font-mono">
            {data.query_time_ms.toFixed(0)}ms
          </span>
        </div>
        <span className="text-moonlight/40 text-xs">{open ? "▲" : "▼"}</span>
      </button>

      {/* Sources list */}
      {open && (
        <div className="px-2 pb-2 space-y-1.5">
          {data.sources.map((source, i) => (
            <SourceItem key={i} source={source} index={i} />
          ))}
        </div>
      )}
    </div>
  );
}
