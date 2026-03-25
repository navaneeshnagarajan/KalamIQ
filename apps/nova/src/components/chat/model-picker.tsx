/**
 * Model picker — provider selector for the chat.
 *
 * Allows user to choose: Auto / Claude / Local (LM Studio) / OpenClaw.
 * Displayed in the chat input bar area.
 *
 * Spec ref: Section 16 M1 (user-selectable model picker)
 */
import { Cpu, Cloud, Bot, Sparkles } from "lucide-react";
import { useChatStore, type LLMProvider } from "../../stores/chat-store";
import { cn } from "../../lib/cn";

const PROVIDERS: Array<{
  id: LLMProvider;
  label: string;
  icon: React.ElementType;
  description: string;
}> = [
  {
    id: "auto",
    label: "Auto",
    icon: Sparkles,
    description: "Intelligent routing",
  },
  {
    id: "claude",
    label: "Claude",
    icon: Cloud,
    description: "Best reasoning",
  },
  {
    id: "lmstudio",
    label: "Local",
    icon: Cpu,
    description: "Fast, private",
  },
  {
    id: "openclaw",
    label: "OpenClaw",
    icon: Bot,
    description: "Agent tasks",
  },
];

export function ModelPicker() {
  const { selectedProvider, setProvider } = useChatStore();

  return (
    <div className="flex items-center gap-1">
      {PROVIDERS.map(({ id, label, icon: Icon }) => (
        <button
          key={id}
          onClick={() => setProvider(id)}
          title={label}
          className={cn(
            "flex items-center gap-1 px-2 py-1 rounded-md text-xs transition-all duration-150",
            selectedProvider === id
              ? "bg-nova-purple/20 text-nova-purple border border-nova-purple/30"
              : "text-dim hover:text-moonlight hover:bg-stardust",
          )}
        >
          <Icon size={12} />
          <span>{label}</span>
        </button>
      ))}
    </div>
  );
}

/**
 * Model badge — shows which provider responded, inline in message metadata.
 */
export function ModelBadge({ provider }: { provider: string }) {
  const config = PROVIDERS.find((p) => p.id === provider);
  const Icon = config?.icon || Cloud;
  const label = config?.label || provider;

  return (
    <span className="inline-flex items-center gap-1 text-xs text-dim">
      <Icon size={10} />
      <span>{label}</span>
    </span>
  );
}
