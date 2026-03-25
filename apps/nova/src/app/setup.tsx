import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useState, useId } from "react";
import { motion, AnimatePresence } from "motion/react";
import { api, ApiError } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import {
  Check,
  X,
  Loader2,
  Rocket,
  ChevronLeft,
  ChevronRight,
  Zap,
  Bot,
  Shield,
} from "lucide-react";

// --------------- Route Definition ---------------

export const Route = createFileRoute("/setup")({
  component: SetupPage,
});

// --------------- Constants ---------------

const TOTAL_STEPS = 5;

// --------------- Shared Cosmic Background ---------------

function CosmicBackground() {
  return (
    <>
      <div className="starfield" aria-hidden="true" />
      <div className="nebula" aria-hidden="true" />
      {/* Aurora beam */}
      <motion.div
        className="pointer-events-none fixed inset-x-0 top-0 z-3 h-0.5"
        aria-hidden="true"
        style={{
          background:
            "linear-gradient(90deg, transparent, #06d6a0, #a855f7, #3b82f6, transparent)",
          backgroundSize: "200% 100%",
        }}
        animate={{ backgroundPosition: ["200% 0%", "-200% 0%"], opacity: [0.5, 0.85, 0.5] }}
        transition={{
          backgroundPosition: { duration: 8, repeat: Infinity, ease: "linear" },
          opacity: { duration: 4, repeat: Infinity, ease: "easeInOut" },
        }}
      />
    </>
  );
}

// --------------- Step Indicator ---------------

interface StepDotsProps {
  current: number;
}

function StepDots({ current }: StepDotsProps) {
  return (
    <div className="flex items-center justify-center gap-2 mb-8">
      {Array.from({ length: TOTAL_STEPS }).map((_, i) => (
        <motion.div
          key={i}
          className="rounded-full"
          animate={{
            width: i === current - 1 ? 24 : 8,
            height: 8,
            backgroundColor:
              i < current - 1
                ? "#06d6a0"
                : i === current - 1
                  ? "#a855f7"
                  : "rgba(255,255,255,0.15)",
          }}
          transition={{ duration: 0.3, ease: "easeInOut" }}
        />
      ))}
    </div>
  );
}

// --------------- Step Navigation ---------------

interface NavProps {
  step: number;
  onBack: () => void;
  onNext: () => void;
  nextLabel?: string;
  nextDisabled?: boolean;
  loading?: boolean;
  showBack?: boolean;
}

function StepNav({
  step,
  onBack,
  onNext,
  nextLabel = "Continue",
  nextDisabled = false,
  loading = false,
  showBack = true,
}: NavProps) {
  return (
    <div className="flex items-center justify-between mt-6 pt-4 border-t border-cosmic-border">
      {showBack && step > 1 ? (
        <button
          onClick={onBack}
          disabled={loading}
          className="flex items-center gap-1.5 text-sm text-moonlight hover:text-star-white transition-colors disabled:opacity-40"
        >
          <ChevronLeft size={16} />
          Back
        </button>
      ) : (
        <div />
      )}
      <motion.div whileHover={{ scale: nextDisabled ? 1 : 1.02 }} whileTap={{ scale: nextDisabled ? 1 : 0.97 }}>
        <Button
          onClick={onNext}
          disabled={nextDisabled || loading}
          className="h-10 px-6 border-0 font-semibold text-sm"
          style={{
            background:
              nextDisabled || loading
                ? "rgba(168,85,247,0.35)"
                : "linear-gradient(135deg, #06d6a0 0%, #a855f7 100%)",
            color: "#030308",
          }}
        >
          {loading ? (
            <span className="flex items-center gap-2">
              <Loader2 size={14} className="animate-spin" />
              Saving...
            </span>
          ) : (
            <span className="flex items-center gap-2">
              {nextLabel}
              {nextLabel === "Continue" && <ChevronRight size={14} />}
            </span>
          )}
        </Button>
      </motion.div>
    </div>
  );
}

// --------------- Step 1: Welcome ---------------

interface Step1Props {
  onNext: () => void;
}

function Step1Welcome({ onNext }: Step1Props) {
  return (
    <div className="text-center">
      {/* Logo */}
      <motion.div
        className="relative mx-auto flex h-20 w-20 items-center justify-center rounded-2xl mb-6"
        style={{ background: "linear-gradient(135deg, #06d6a0 0%, #a855f7 100%)" }}
        animate={{
          boxShadow: [
            "0 0 10px rgba(168,85,247,0.15), 0 0 20px rgba(6,214,160,0.08)",
            "0 0 28px rgba(168,85,247,0.38), 0 0 56px rgba(6,214,160,0.18)",
            "0 0 10px rgba(168,85,247,0.15), 0 0 20px rgba(6,214,160,0.08)",
          ],
        }}
        transition={{ duration: 2.8, repeat: Infinity, ease: "easeInOut" }}
      >
        <span className="text-4xl font-black select-none" style={{ color: "#030308" }}>K</span>
        <div
          className="pointer-events-none absolute inset-0 rounded-2xl"
          style={{ background: "linear-gradient(135deg, rgba(255,255,255,0.18) 0%, transparent 55%)" }}
        />
      </motion.div>

      <motion.h1
        className="text-3xl font-black mb-2"
        style={{
          background: "linear-gradient(135deg, #06d6a0 0%, #a855f7 50%, #3b82f6 100%)",
          WebkitBackgroundClip: "text",
          WebkitTextFillColor: "transparent",
          backgroundClip: "text",
        }}
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1, duration: 0.5 }}
      >
        Welcome to KalamIQ Nova
      </motion.h1>

      <motion.p
        className="text-moonlight text-base mb-2"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.2, duration: 0.4 }}
      >
        The Intelligent Trading Arena
      </motion.p>

      <motion.p
        className="text-dim text-sm max-w-sm mx-auto mb-8 leading-relaxed"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.3, duration: 0.4 }}
      >
        Connect your broker, choose your AI engine, and configure risk limits.
        It only takes a minute.
      </motion.p>

      <motion.div
        whileHover={{ scale: 1.03 }}
        whileTap={{ scale: 0.97 }}
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.4 }}
      >
        <Button
          onClick={onNext}
          className="h-11 px-8 border-0 font-semibold text-sm"
          style={{ background: "linear-gradient(135deg, #06d6a0 0%, #a855f7 100%)", color: "#030308" }}
        >
          <Rocket size={16} className="mr-2" />
          Let&apos;s get you set up
        </Button>
      </motion.div>
    </div>
  );
}

// --------------- Step 2: Connect Broker ---------------

interface Step2Props {
  onBack: () => void;
  onNext: () => void;
  onSkip: () => void;
}

function Step2Broker({ onBack, onNext, onSkip }: Step2Props) {
  const hostId = useId();
  const keyId = useId();
  const [host, setHost] = useState("http://127.0.0.1:5000");
  const [apiKey, setApiKey] = useState("");
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testResult, setTestResult] = useState<"success" | "error" | null>(null);
  const [testError, setTestError] = useState<string | null>(null);

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    setTestError(null);
    try {
      const result = await api.post<{ ok: boolean; error?: string }>("/settings/test-connection", {
        host,
        api_key: apiKey,
      });
      setTestResult(result.ok ? "success" : "error");
      if (!result.ok) setTestError(result.error ?? "Connection failed");
    } catch (err) {
      setTestResult("error");
      setTestError(err instanceof ApiError ? err.message : "Connection failed");
    } finally {
      setTesting(false);
    }
  };

  const handleNext = async () => {
    setSaving(true);
    try {
      await api.put("/settings", {
        api_keys: { openalgo_host: host, openalgo_api_key: apiKey },
      });
      onNext();
    } catch {
      // non-fatal — continue anyway
      onNext();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="flex items-center gap-3 mb-5">
        <div className="w-10 h-10 rounded-xl bg-nova-cyan/10 border border-nova-cyan/20 flex items-center justify-center">
          <Zap size={18} className="text-nova-cyan" />
        </div>
        <div>
          <h2 className="text-base font-semibold text-star-white">Connect Broker</h2>
          <p className="text-xs text-moonlight">Link your OpenAlgo instance</p>
        </div>
      </div>

      <div className="space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor={hostId} className="text-sm font-medium text-moonlight">
            OpenAlgo Host URL
          </Label>
          <Input
            id={hostId}
            type="url"
            value={host}
            onChange={(e) => { setHost(e.target.value); setTestResult(null); }}
            placeholder="http://127.0.0.1:5000"
            className="h-10 border-cosmic-border bg-void/60 text-star-white placeholder:text-dim focus-visible:border-nova-cyan focus-visible:ring-nova-cyan/20"
          />
        </div>

        <div className="space-y-1.5">
          <Label htmlFor={keyId} className="text-sm font-medium text-moonlight">
            API Key
          </Label>
          <Input
            id={keyId}
            type="password"
            value={apiKey}
            onChange={(e) => { setApiKey(e.target.value); setTestResult(null); }}
            placeholder="Your OpenAlgo API key"
            className="h-10 border-cosmic-border bg-void/60 text-star-white placeholder:text-dim focus-visible:border-nova-cyan focus-visible:ring-nova-cyan/20"
          />
        </div>

        {/* Test connection */}
        <div className="flex items-center gap-3">
          <Button
            type="button"
            variant="outline"
            onClick={handleTest}
            disabled={testing || !host}
            className="h-9 text-sm border-cosmic-border text-moonlight hover:text-star-white hover:border-nova-cyan/40"
          >
            {testing ? (
              <span className="flex items-center gap-2">
                <Loader2 size={13} className="animate-spin" /> Testing...
              </span>
            ) : (
              "Test Connection"
            )}
          </Button>

          <AnimatePresence mode="wait">
            {testResult === "success" && (
              <motion.span
                key="ok"
                className="flex items-center gap-1.5 text-sm text-profit"
                initial={{ opacity: 0, x: -6 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0 }}
              >
                <Check size={14} /> Connected
              </motion.span>
            )}
            {testResult === "error" && (
              <motion.span
                key="err"
                className="flex items-center gap-1.5 text-sm text-loss"
                initial={{ opacity: 0, x: -6 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0 }}
              >
                <X size={14} /> {testError ?? "Failed"}
              </motion.span>
            )}
          </AnimatePresence>
        </div>
      </div>

      <StepNav
        step={2}
        onBack={onBack}
        onNext={handleNext}
        loading={saving}
        nextDisabled={!host}
      />
      <div className="mt-3 text-center">
        <button
          onClick={onSkip}
          className="text-xs text-dim hover:text-moonlight transition-colors"
        >
          Skip — configure later
        </button>
      </div>
    </div>
  );
}

// --------------- Step 3: Choose AI ---------------

type LLMProvider = "claude" | "lmstudio" | "ollama" | "skip";

interface ProviderCard {
  id: LLMProvider;
  name: string;
  description: string;
  needsKey: boolean;
  keyLabel?: string;
  keyPlaceholder?: string;
  urlLabel?: string;
  urlDefault?: string;
}

const LLM_PROVIDERS: ProviderCard[] = [
  {
    id: "claude",
    name: "Claude",
    description: "Anthropic Claude — best reasoning for trading",
    needsKey: true,
    keyLabel: "Anthropic API Key",
    keyPlaceholder: "sk-ant-...",
  },
  {
    id: "lmstudio",
    name: "Local (LM Studio)",
    description: "Run models locally — no API key needed",
    needsKey: false,
    urlLabel: "LM Studio URL",
    urlDefault: "http://127.0.0.1:1234",
  },
  {
    id: "ollama",
    name: "Ollama",
    description: "Open-source local inference — no API key",
    needsKey: false,
    urlLabel: "Ollama URL",
    urlDefault: "http://127.0.0.1:11434",
  },
  {
    id: "skip",
    name: "Skip for now",
    description: "Configure AI provider later in Settings",
    needsKey: false,
  },
];

interface Step3Props {
  onBack: () => void;
  onNext: () => void;
}

function Step3AI({ onBack, onNext }: Step3Props) {
  const [selected, setSelected] = useState<LLMProvider | null>(null);
  const [apiKey, setApiKey] = useState("");
  const [url, setUrl] = useState("");
  const [saving, setSaving] = useState(false);

  const provider = LLM_PROVIDERS.find((p) => p.id === selected);

  const handleNext = async () => {
    if (!selected) return;
    setSaving(true);
    try {
      if (selected !== "skip") {
        const patch: Record<string, unknown> = { llm: { default_provider: selected } };
        if (provider?.needsKey && apiKey) {
          patch.api_keys = { anthropic_api_key: apiKey };
        }
        if (!provider?.needsKey && url && provider?.urlLabel) {
          if (selected === "lmstudio") {
            patch.llm = { ...patch.llm as object, lmstudio_endpoint: url };
          } else if (selected === "ollama") {
            patch.llm = { ...patch.llm as object, ollama_endpoint: url };
          }
        }
        await api.put("/settings", patch);
      }
      onNext();
    } catch {
      onNext();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="flex items-center gap-3 mb-5">
        <div className="w-10 h-10 rounded-xl bg-nova-purple/10 border border-nova-purple/20 flex items-center justify-center">
          <Bot size={18} className="text-nova-purple" />
        </div>
        <div>
          <h2 className="text-base font-semibold text-star-white">Choose AI Engine</h2>
          <p className="text-xs text-moonlight">Select your language model provider</p>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2 mb-4">
        {LLM_PROVIDERS.map((p) => (
          <motion.button
            key={p.id}
            onClick={() => {
              setSelected(p.id);
              setApiKey("");
              setUrl(p.urlDefault ?? "");
            }}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.97 }}
            className={`relative text-left p-3 rounded-xl border transition-colors ${
              selected === p.id
                ? "border-nova-purple/50 bg-nova-purple/10"
                : "border-cosmic-border bg-void/40 hover:border-nova-purple/20"
            }`}
          >
            {selected === p.id && (
              <div className="absolute top-2 right-2 w-4 h-4 rounded-full bg-nova-purple/30 border border-nova-purple/60 flex items-center justify-center">
                <Check size={9} className="text-nova-purple" />
              </div>
            )}
            <p className="text-xs font-semibold text-star-white mb-0.5">{p.name}</p>
            <p className="text-[10px] text-moonlight leading-tight">{p.description}</p>
          </motion.button>
        ))}
      </div>

      {/* Conditional input */}
      <AnimatePresence mode="wait">
        {provider && provider.needsKey && (
          <motion.div
            key="key-input"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            className="overflow-hidden"
          >
            <div className="space-y-1.5 pt-1">
              <Label className="text-sm font-medium text-moonlight">{provider.keyLabel}</Label>
              <Input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={provider.keyPlaceholder}
                className="h-10 border-cosmic-border bg-void/60 text-star-white placeholder:text-dim focus-visible:border-nova-purple focus-visible:ring-nova-purple/20"
              />
            </div>
          </motion.div>
        )}
        {provider && !provider.needsKey && provider.urlLabel && (
          <motion.div
            key="url-input"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            className="overflow-hidden"
          >
            <div className="space-y-1.5 pt-1">
              <Label className="text-sm font-medium text-moonlight">{provider.urlLabel}</Label>
              <Input
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder={provider.urlDefault}
                className="h-10 border-cosmic-border bg-void/60 text-star-white placeholder:text-dim focus-visible:border-nova-purple focus-visible:ring-nova-purple/20"
              />
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <StepNav
        step={3}
        onBack={onBack}
        onNext={handleNext}
        loading={saving}
        nextDisabled={selected === null}
      />
    </div>
  );
}

// --------------- Step 4: Risk Limits ---------------

interface Step4Props {
  onBack: () => void;
  onNext: () => void;
}

function Step4Risk({ onBack, onNext }: Step4Props) {
  const dailyLossId = useId();
  const positionsId = useId();
  const lotsId = useId();

  const [maxDailyLoss, setMaxDailyLoss] = useState("10000");
  const [maxPositions, setMaxPositions] = useState("5");
  const [maxLots, setMaxLots] = useState("3");
  const [saving, setSaving] = useState(false);

  const handleNext = async () => {
    setSaving(true);
    try {
      await api.put("/settings", {
        risk: {
          max_daily_loss_inr: Number(maxDailyLoss) || 10000,
          max_positions: Number(maxPositions) || 5,
          max_lots_per_order: Number(maxLots) || 3,
          kill_switch_loss_inr: Number(maxDailyLoss) * 1.5 || 15000,
          kill_switch_enabled: true,
        },
      });
      onNext();
    } catch {
      onNext();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="flex items-center gap-3 mb-5">
        <div className="w-10 h-10 rounded-xl bg-supernova/10 border border-supernova/20 flex items-center justify-center">
          <Shield size={18} className="text-supernova" />
        </div>
        <div>
          <h2 className="text-base font-semibold text-star-white">Risk Limits</h2>
          <p className="text-xs text-moonlight">Protect your capital with guardrails</p>
        </div>
      </div>

      <div className="space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor={dailyLossId} className="text-sm font-medium text-moonlight">
            Max Daily Loss (INR)
          </Label>
          <Input
            id={dailyLossId}
            type="number"
            min={0}
            value={maxDailyLoss}
            onChange={(e) => setMaxDailyLoss(e.target.value)}
            className="h-10 border-cosmic-border bg-void/60 text-star-white placeholder:text-dim focus-visible:border-supernova focus-visible:ring-supernova/20"
          />
          <p className="text-[10px] text-dim">Trading halts if daily loss exceeds this</p>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-1.5">
            <Label htmlFor={positionsId} className="text-sm font-medium text-moonlight">
              Max Positions
            </Label>
            <Input
              id={positionsId}
              type="number"
              min={1}
              max={50}
              value={maxPositions}
              onChange={(e) => setMaxPositions(e.target.value)}
              className="h-10 border-cosmic-border bg-void/60 text-star-white placeholder:text-dim focus-visible:border-supernova focus-visible:ring-supernova/20"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={lotsId} className="text-sm font-medium text-moonlight">
              Max Lots / Trade
            </Label>
            <Input
              id={lotsId}
              type="number"
              min={1}
              max={100}
              value={maxLots}
              onChange={(e) => setMaxLots(e.target.value)}
              className="h-10 border-cosmic-border bg-void/60 text-star-white placeholder:text-dim focus-visible:border-supernova focus-visible:ring-supernova/20"
            />
          </div>
        </div>

        <div className="rounded-lg border border-supernova/20 bg-supernova/5 px-3 py-2.5">
          <p className="text-[11px] text-supernova/80 leading-relaxed">
            Kill switch auto-triggers at{" "}
            <span className="font-semibold text-supernova">
              ₹{Math.round((Number(maxDailyLoss) || 10000) * 1.5).toLocaleString("en-IN")}
            </span>{" "}
            (1.5× daily loss limit). You can adjust these in Settings anytime.
          </p>
        </div>
      </div>

      <StepNav step={4} onBack={onBack} onNext={handleNext} loading={saving} />
    </div>
  );
}

// --------------- Step 5: Ready — Star Particles ---------------

function StarParticle({ x, y, delay, size }: { x: number; y: number; delay: number; size: number }) {
  return (
    <motion.div
      className="absolute rounded-full pointer-events-none"
      style={{
        left: `${x}%`,
        top: `${y}%`,
        width: size,
        height: size,
        background: ["#06d6a0", "#a855f7", "#3b82f6", "#f59e0b"][Math.floor(delay * 10) % 4],
      }}
      initial={{ opacity: 0, scale: 0, x: 0, y: 0 }}
      animate={{
        opacity: [0, 1, 0],
        scale: [0, 1.2, 0],
        x: [(Math.random() - 0.5) * 80],
        y: [-(20 + Math.random() * 60)],
      }}
      transition={{ duration: 1.2, delay, ease: "easeOut" }}
    />
  );
}

const PARTICLES = Array.from({ length: 28 }).map((_, i) => ({
  id: i,
  x: 20 + (i * 2.3) % 60,
  y: 40 + (i * 3.1) % 30,
  delay: (i * 0.07) % 1.4,
  size: 4 + (i % 5),
}));

interface Step5Props {
  onFinish: () => void;
}

function Step5Ready({ onFinish }: Step5Props) {
  return (
    <div className="text-center relative overflow-visible">
      {/* Particle burst */}
      <div className="absolute inset-0 pointer-events-none">
        {PARTICLES.map((p) => (
          <StarParticle key={p.id} x={p.x} y={p.y} delay={p.delay} size={p.size} />
        ))}
      </div>

      <motion.div
        className="relative mx-auto flex h-20 w-20 items-center justify-center rounded-2xl mb-6"
        style={{ background: "linear-gradient(135deg, #06d6a0 0%, #a855f7 100%)" }}
        initial={{ scale: 0.5, opacity: 0 }}
        animate={{
          scale: 1,
          opacity: 1,
          boxShadow: [
            "0 0 20px rgba(6,214,160,0.2)",
            "0 0 60px rgba(168,85,247,0.5), 0 0 80px rgba(6,214,160,0.3)",
            "0 0 20px rgba(6,214,160,0.2)",
          ],
        }}
        transition={{
          scale: { duration: 0.5, ease: [0.16, 1, 0.3, 1] },
          opacity: { duration: 0.4 },
          boxShadow: { duration: 2.4, repeat: Infinity, ease: "easeInOut", delay: 0.5 },
        }}
      >
        <Check size={36} strokeWidth={3} className="text-void" />
        <div
          className="pointer-events-none absolute inset-0 rounded-2xl"
          style={{ background: "linear-gradient(135deg, rgba(255,255,255,0.18) 0%, transparent 55%)" }}
        />
      </motion.div>

      <motion.h2
        className="text-2xl font-black mb-2"
        style={{
          background: "linear-gradient(135deg, #06d6a0 0%, #a855f7 50%, #3b82f6 100%)",
          WebkitBackgroundClip: "text",
          WebkitTextFillColor: "transparent",
          backgroundClip: "text",
        }}
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
      >
        You&apos;re all set!
      </motion.h2>

      <motion.p
        className="text-moonlight text-sm mb-8 max-w-xs mx-auto leading-relaxed"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.35 }}
      >
        Your trading arena awaits. You can adjust all settings anytime from the Settings panel.
      </motion.p>

      <motion.div
        whileHover={{ scale: 1.04 }}
        whileTap={{ scale: 0.97 }}
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.45 }}
      >
        <Button
          onClick={onFinish}
          className="h-12 px-10 border-0 font-bold text-base"
          style={{ background: "linear-gradient(135deg, #06d6a0 0%, #a855f7 100%)", color: "#030308" }}
        >
          <Rocket size={18} className="mr-2" />
          Enter the Arena
        </Button>
      </motion.div>
    </div>
  );
}

// --------------- Setup Page ---------------

function SetupPage() {
  const navigate = useNavigate();
  const [step, setStep] = useState(1);

  const next = () => setStep((s) => Math.min(s + 1, TOTAL_STEPS));
  const back = () => setStep((s) => Math.max(s - 1, 1));

  const finish = async () => {
    // Mark setup complete — localStorage as reliable fallback
    localStorage.setItem("kalamiq_setup_completed", "true");
    try {
      await api.put("/settings", { ui: { setup_complete: true } });
    } catch {
      // non-fatal — localStorage is the primary flag
    }
    await navigate({ to: "/chat" });
  };

  const stepVariants = {
    enter: (dir: number) => ({ opacity: 0, x: dir > 0 ? 40 : -40 }),
    center: { opacity: 1, x: 0 },
    exit: (dir: number) => ({ opacity: 0, x: dir > 0 ? -40 : 40 }),
  };

  const [dir, setDir] = useState(1);

  const goNext = () => { setDir(1); next(); };
  const goBack = () => { setDir(-1); back(); };

  return (
    <div className="relative min-h-screen overflow-hidden bg-void">
      <CosmicBackground />

      <div className="relative z-10 flex min-h-screen flex-col items-center justify-center px-4 py-12">
        <motion.div
          className="w-full max-w-lg"
          initial={{ opacity: 0, y: 32 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
        >
          {/* Header */}
          <div className="mb-2 text-center">
            <p className="text-xs text-dim uppercase tracking-widest font-semibold">
              Step {step} of {TOTAL_STEPS}
            </p>
          </div>

          {/* Step dots */}
          <StepDots current={step} />

          {/* Card */}
          <div className="cosmic-card ai-glow p-6 overflow-hidden">
            <AnimatePresence mode="wait" custom={dir}>
              <motion.div
                key={step}
                custom={dir}
                variants={stepVariants}
                initial="enter"
                animate="center"
                exit="exit"
                transition={{ duration: 0.28, ease: "easeInOut" }}
              >
                {step === 1 && <Step1Welcome onNext={goNext} />}
                {step === 2 && (
                  <Step2Broker
                    onBack={goBack}
                    onNext={goNext}
                    onSkip={goNext}
                  />
                )}
                {step === 3 && <Step3AI onBack={goBack} onNext={goNext} />}
                {step === 4 && <Step4Risk onBack={goBack} onNext={goNext} />}
                {step === 5 && <Step5Ready onFinish={finish} />}
              </motion.div>
            </AnimatePresence>
          </div>

          {/* Footer */}
          <motion.p
            className="mt-6 text-center text-[11px] text-dim"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.6 }}
          >
            KalamIQ Nova v2.0 &mdash; Powered by OpenAlgo v2 &mdash; Indian F&amp;O Markets
          </motion.p>
        </motion.div>
      </div>
    </div>
  );
}
