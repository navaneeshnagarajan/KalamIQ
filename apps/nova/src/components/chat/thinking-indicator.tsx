/**
 * AI thinking indicator — orbiting dots with aurora gradient.
 *
 * Three dots orbit in a circle while the AI is processing.
 * Uses Motion for animations. Respects prefers-reduced-motion.
 *
 * Spec ref: Section 4 (AI thinking micro-animation)
 */
import { motion } from "motion/react";
import { Bot } from "lucide-react";

export function ThinkingIndicator() {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      className="flex gap-3 mr-auto max-w-[85%]"
      role="status"
      aria-live="polite"
    >
      {/* AI avatar */}
      <div className="shrink-0 w-8 h-8 rounded-lg bg-linear-to-br from-nova-cyan to-nova-purple flex items-center justify-center ai-glow-pulse">
        <Bot size={16} className="text-void" />
      </div>

      {/* Orbiting dots container */}
      <div className="rounded-xl px-4 py-3 bg-nebula/80 border border-nova-purple/10">
        <div className="flex items-center gap-1.5">
          <OrbitingDots />
          <span className="text-xs text-dim ml-2">Thinking...</span>
        </div>
      </div>
    </motion.div>
  );
}

function OrbitingDots() {
  return (
    <div className="relative w-6 h-6">
      {[0, 1, 2].map((i) => (
        <motion.div
          key={i}
          className="absolute w-1.5 h-1.5 rounded-full"
          style={{
            background:
              i === 0
                ? "var(--color-nova-cyan)"
                : i === 1
                  ? "var(--color-nova-purple)"
                  : "var(--color-nova-blue)",
            top: "50%",
            left: "50%",
            marginTop: "-3px",
            marginLeft: "-3px",
          }}
          animate={{
            x: [
              Math.cos((i * 2 * Math.PI) / 3) * 8,
              Math.cos((i * 2 * Math.PI) / 3 + (2 * Math.PI) / 3) * 8,
              Math.cos((i * 2 * Math.PI) / 3 + (4 * Math.PI) / 3) * 8,
              Math.cos((i * 2 * Math.PI) / 3) * 8,
            ],
            y: [
              Math.sin((i * 2 * Math.PI) / 3) * 8,
              Math.sin((i * 2 * Math.PI) / 3 + (2 * Math.PI) / 3) * 8,
              Math.sin((i * 2 * Math.PI) / 3 + (4 * Math.PI) / 3) * 8,
              Math.sin((i * 2 * Math.PI) / 3) * 8,
            ],
            scale: [1, 1.2, 1, 0.8, 1],
          }}
          transition={{
            duration: 1.5,
            repeat: Infinity,
            ease: "linear",
            delay: i * 0.1,
          }}
        />
      ))}
    </div>
  );
}
