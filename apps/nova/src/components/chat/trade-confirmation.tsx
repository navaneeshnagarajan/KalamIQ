/**
 * Trade confirmation card — shown when the AI calls a trade tool.
 *
 * Displays order details and Approve / Reject buttons.
 * In full-auto mode, this is skipped (within guardrails).
 *
 * Spec ref: Section 5 (Trust & Transparency — trade confirmation)
 */
import { motion } from "motion/react";
import { Check, X, AlertTriangle } from "lucide-react";
import { Button } from "../ui/button";
import type { ToolResult } from "../../hooks/use-chat";

interface TradeConfirmationProps {
  toolResult: ToolResult;
  onConfirm: () => void;
  onReject: () => void;
}

export function TradeConfirmation({
  toolResult,
  onConfirm,
  onReject,
}: TradeConfirmationProps) {
  const details = toolResult.result.order_details as Record<string, unknown>;
  const toolName = toolResult.toolName;

  const isDestructive =
    toolName === "kill_switch" || toolName === "close_all_positions";

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      className="mt-3 rounded-xl border border-supernova/30 bg-stardust/80 p-4"
    >
      {/* Header */}
      <div className="flex items-center gap-2 mb-3">
        <AlertTriangle
          size={16}
          className={isDestructive ? "text-loss" : "text-supernova"}
        />
        <span className="text-sm font-medium text-star-white">
          {isDestructive ? "Confirm Dangerous Action" : "Confirm Order"}
        </span>
      </div>

      {/* Order details */}
      <div className="grid grid-cols-2 gap-2 text-sm mb-4">
        {Boolean(details?.symbol) && (
          <Detail label="Symbol" value={String(details.symbol)} />
        )}
        {Boolean(details?.side) && (
          <Detail
            label="Side"
            value={String(details.side)}
            className={details.side === "BUY" ? "text-profit" : "text-loss"}
          />
        )}
        {Boolean(details?.quantity) && (
          <Detail label="Qty" value={String(details.quantity)} />
        )}
        {Boolean(details?.order_type) && (
          <Detail label="Type" value={String(details.order_type)} />
        )}
        {Boolean(details?.price) && Number(details.price) > 0 && (
          <Detail label="Price" value={String(details.price)} />
        )}
      </div>

      {/* Action buttons */}
      <div className="flex gap-2">
        <Button
          onClick={onConfirm}
          size="sm"
          className={
            isDestructive
              ? "bg-loss/20 text-loss hover:bg-loss/30 border border-loss/30"
              : "bg-profit/20 text-profit hover:bg-profit/30 border border-profit/30"
          }
        >
          <Check size={14} className="mr-1" />
          {isDestructive ? "Confirm" : "Approve"}
        </Button>
        <Button
          onClick={onReject}
          size="sm"
          variant="ghost"
          className="text-moonlight hover:text-star-white"
        >
          <X size={14} className="mr-1" />
          Reject
        </Button>
      </div>
    </motion.div>
  );
}

function Detail({
  label,
  value,
  className = "text-star-white",
}: {
  label: string;
  value: string;
  className?: string;
}) {
  return (
    <div>
      <span className="text-dim">{label}: </span>
      <span className={className}>{value}</span>
    </div>
  );
}
