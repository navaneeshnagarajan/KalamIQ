/**
 * Reasoning chain — expandable "Why?" section.
 *
 * Shows the AI's step-by-step logic behind a response or recommendation.
 * Collapsed by default, expands on click.
 *
 * Spec ref: Section 5 (Trust & Transparency — reasoning chain)
 */
import { useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { ChevronDown, Brain } from "lucide-react";
import { cn } from "../../lib/cn";

interface ReasoningChainProps {
  reasoning: string;
  dataSources?: string[];
}

export function ReasoningChain({
  reasoning,
  dataSources,
}: ReasoningChainProps) {
  const [isOpen, setIsOpen] = useState(false);

  if (!reasoning) return null;

  return (
    <div className="mt-2 border-t border-cosmic-border/50 pt-2">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-1.5 text-xs text-dim hover:text-moonlight transition-colors"
      >
        <Brain size={12} />
        <span>Why?</span>
        <ChevronDown
          size={12}
          className={cn(
            "transition-transform duration-200",
            isOpen && "rotate-180",
          )}
        />
      </button>

      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="overflow-hidden"
          >
            <div className="mt-2 text-xs text-moonlight leading-relaxed space-y-1">
              {reasoning.split("\n").map((line, i) => (
                <p key={i}>{line}</p>
              ))}
            </div>

            {dataSources && dataSources.length > 0 && (
              <div className="mt-2 flex gap-1.5 flex-wrap">
                <span className="text-xs text-dim">Sources:</span>
                {dataSources.map((source) => (
                  <span
                    key={source}
                    className="text-xs px-1.5 py-0.5 rounded bg-stardust text-dim border border-cosmic-border"
                  >
                    {source}
                  </span>
                ))}
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
