import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useState, useId } from "react";
import { motion, AnimatePresence } from "motion/react";
import { api, ApiError } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { User, SettingsResponse } from "@/lib/types";
import { AlertCircle, Loader2, Zap, UserPlus } from "lucide-react";

// --------------- Route Definition ---------------

export const Route = createFileRoute("/login")({
  component: LoginPage,
});

// --------------- Cosmic Background Layers ---------------

/** Motion-animated floating nebula orbs for layered depth beyond CSS nebula */
function FloatingOrbs() {
  const orbs = [
    {
      left: "12%",
      top: "18%",
      size: 400,
      color: "rgba(168,85,247,0.04)",
      duration: 22,
      delay: 0,
    },
    {
      left: "78%",
      top: "12%",
      size: 480,
      color: "rgba(6,214,160,0.03)",
      duration: 28,
      delay: 4,
    },
    {
      left: "68%",
      top: "72%",
      size: 360,
      color: "rgba(59,130,246,0.04)",
      duration: 18,
      delay: 2,
    },
    {
      left: "8%",
      top: "68%",
      size: 420,
      color: "rgba(168,85,247,0.03)",
      duration: 24,
      delay: 6,
    },
    {
      left: "45%",
      top: "45%",
      size: 600,
      color: "rgba(6,214,160,0.015)",
      duration: 35,
      delay: 1,
    },
  ] as const;

  return (
    <div
      className="pointer-events-none fixed inset-0 z-1 overflow-hidden"
      aria-hidden="true"
    >
      {orbs.map((orb, i) => (
        <motion.div
          key={i}
          className="absolute rounded-full"
          style={{
            left: orb.left,
            top: orb.top,
            width: orb.size,
            height: orb.size,
            background: `radial-gradient(ellipse at center, ${orb.color} 0%, transparent 70%)`,
            transform: "translate(-50%, -50%)",
          }}
          animate={{
            scale: [1, 1.18, 0.93, 1.1, 1],
            opacity: [0.7, 1, 0.65, 0.9, 0.7],
            x: [0, 22, -18, 12, 0],
            y: [0, -18, 24, -12, 0],
          }}
          transition={{
            duration: orb.duration,
            delay: orb.delay,
            repeat: Infinity,
            ease: "easeInOut",
          }}
        />
      ))}
    </div>
  );
}

/** Individual twinkling star particles on top of the CSS starfield */
function TwinkleStars() {
  // Deterministic star data (no random at render time for SSR safety)
  const stars = [
    { id: 0, x: "8%", y: "12%", s: 1, d: 3.2, delay: 0.5 },
    { id: 1, x: "22%", y: "5%", s: 1.5, d: 2.8, delay: 1.1 },
    { id: 2, x: "37%", y: "18%", s: 1, d: 4.1, delay: 0.2 },
    { id: 3, x: "55%", y: "8%", s: 2, d: 3.6, delay: 2.3 },
    { id: 4, x: "71%", y: "22%", s: 1, d: 2.5, delay: 0.8 },
    { id: 5, x: "88%", y: "9%", s: 1.5, d: 4.8, delay: 1.7 },
    { id: 6, x: "94%", y: "35%", s: 1, d: 3.0, delay: 0.3 },
    { id: 7, x: "82%", y: "55%", s: 2, d: 2.2, delay: 2.9 },
    { id: 8, x: "91%", y: "72%", s: 1, d: 4.4, delay: 0.6 },
    { id: 9, x: "76%", y: "88%", s: 1.5, d: 3.7, delay: 1.4 },
    { id: 10, x: "60%", y: "95%", s: 1, d: 2.6, delay: 2.1 },
    { id: 11, x: "44%", y: "90%", s: 2, d: 4.0, delay: 0.9 },
    { id: 12, x: "28%", y: "82%", s: 1, d: 3.3, delay: 1.8 },
    { id: 13, x: "14%", y: "92%", s: 1.5, d: 2.9, delay: 0.4 },
    { id: 14, x: "5%", y: "62%", s: 1, d: 4.5, delay: 2.6 },
    { id: 15, x: "3%", y: "42%", s: 2, d: 3.1, delay: 1.2 },
    { id: 16, x: "18%", y: "35%", s: 1, d: 2.4, delay: 0.7 },
    { id: 17, x: "33%", y: "48%", s: 1.5, d: 3.9, delay: 2.0 },
    { id: 18, x: "49%", y: "58%", s: 1, d: 2.7, delay: 1.5 },
    { id: 19, x: "64%", y: "44%", s: 2, d: 4.2, delay: 0.1 },
  ];

  return (
    <div
      className="pointer-events-none fixed inset-0 z-2 overflow-hidden"
      aria-hidden="true"
    >
      {stars.map((star) => (
        <motion.div
          key={star.id}
          className="absolute rounded-full bg-white"
          style={{
            left: star.x,
            top: star.y,
            width: star.s,
            height: star.s,
          }}
          animate={{
            opacity: [0.35, 0.08, 0.5, 0.1, 0.35],
            scale: [1, 0.6, 1.2, 0.7, 1],
          }}
          transition={{
            duration: star.d,
            delay: star.delay,
            repeat: Infinity,
            ease: "easeInOut",
          }}
        />
      ))}
    </div>
  );
}

/** Animated aurora ribbon at the very top of the screen */
function AuroraBeam() {
  return (
    <motion.div
      className="pointer-events-none fixed inset-x-0 top-0 z-3 h-0.5"
      aria-hidden="true"
      style={{
        background:
          "linear-gradient(90deg, transparent, #06d6a0, #a855f7, #3b82f6, transparent)",
        backgroundSize: "200% 100%",
      }}
      animate={{
        backgroundPosition: ["200% 0%", "-200% 0%"],
        opacity: [0.5, 0.85, 0.5],
      }}
      transition={{
        backgroundPosition: {
          duration: 8,
          repeat: Infinity,
          ease: "linear",
        },
        opacity: {
          duration: 4,
          repeat: Infinity,
          ease: "easeInOut",
        },
      }}
    />
  );
}

// --------------- Logo Mark ---------------

/**
 * The KalamIQ "K" logomark — gradient background with breathing glow.
 */
function LogoMark() {
  return (
    <motion.div
      className="relative mx-auto flex h-18 w-18 items-center justify-center rounded-2xl"
      style={{
        background: "linear-gradient(135deg, #06d6a0 0%, #a855f7 100%)",
      }}
      initial={{ scale: 0.75, opacity: 0 }}
      animate={{
        scale: 1,
        opacity: 1,
        boxShadow: [
          "0 0 10px rgba(168,85,247,0.12), 0 0 20px rgba(6,214,160,0.06)",
          "0 0 22px rgba(168,85,247,0.32), 0 0 44px rgba(6,214,160,0.15), 0 0 8px rgba(59,130,246,0.1)",
          "0 0 10px rgba(168,85,247,0.12), 0 0 20px rgba(6,214,160,0.06)",
        ],
      }}
      transition={{
        scale: { duration: 0.5, ease: [0.16, 1, 0.3, 1] },
        opacity: { duration: 0.5 },
        boxShadow: {
          duration: 2.8,
          repeat: Infinity,
          ease: "easeInOut",
          delay: 0.5,
        },
      }}
    >
      {/* Gradient letter */}
      <span
        className="select-none text-3xl font-black"
        style={{ color: "#030308", letterSpacing: "-0.02em" }}
      >
        K
      </span>

      {/* Inner highlight sheen */}
      <div
        className="pointer-events-none absolute inset-0 rounded-2xl"
        style={{
          background:
            "linear-gradient(135deg, rgba(255,255,255,0.18) 0%, transparent 55%)",
        }}
      />
    </motion.div>
  );
}

// --------------- Error Alert ---------------

interface ErrorAlertProps {
  message: string;
}

function ErrorAlert({ message }: ErrorAlertProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: -6, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, y: -6, scale: 0.97 }}
      transition={{ duration: 0.2, ease: "easeOut" }}
      className="flex items-start gap-2.5 rounded-lg border border-destructive/30 bg-destructive/10 px-3.5 py-2.5 text-sm"
      role="alert"
      aria-live="polite"
    >
      <AlertCircle
        size={15}
        className="mt-0.5 shrink-0 text-destructive"
        aria-hidden="true"
      />
      <span className="text-destructive">{message}</span>
    </motion.div>
  );
}

// --------------- Post-auth navigation ---------------

/**
 * After successful auth, check settings to decide where to redirect.
 * If OpenAlgo API key is not configured → setup wizard.
 * Otherwise → chat.
 */
async function navigateAfterAuth(navigate: ReturnType<typeof useNavigate>) {
  try {
    const settings = await api.get<SettingsResponse>("/settings");
    const needsSetup = !settings?.api_keys_configured?.openalgo_api_key;
    await navigate({ to: needsSetup ? "/setup" : "/chat" });
  } catch {
    // If settings fetch fails, go straight to chat
    await navigate({ to: "/chat" });
  }
}

// --------------- Login Form ---------------

interface LoginFormProps {
  onSwitchToRegister: () => void;
}

function LoginForm({ onSwitchToRegister }: LoginFormProps) {
  const navigate = useNavigate();
  const emailId = useId();
  const passwordId = useId();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const canSubmit = !loading && email.trim().length > 0 && password.length > 0;

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!canSubmit) return;

    setError(null);
    setLoading(true);

    try {
      await api.post<User>("/auth/login", {
        email: email.trim().toLowerCase(),
        password,
      });
      await navigateAfterAuth(navigate);
    } catch (err) {
      if (err instanceof ApiError) {
        switch (err.status) {
          case 401:
            setError("Invalid email or password. Please try again.");
            break;
          case 422:
            setError("Validation error: check email format and password (12+ characters required).");
            break;
          case 429:
            setError("Too many login attempts. Please wait a moment.");
            break;
          default:
            setError(err.message || "Login failed. Please try again.");
        }
      } else {
        setError("Unable to connect to the server. Check your network.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      {/* Card header */}
      <div className="mb-5 border-b border-cosmic-border pb-4">
        <h2 className="text-base font-semibold text-star-white">
          Sign in to your account
        </h2>
        <p className="mt-0.5 text-xs text-moonlight">
          Your session uses secure httpOnly cookies — no tokens stored in the
          browser
        </p>
      </div>

      {/* Form */}
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {/* Email */}
        <div className="space-y-1.5">
          <Label
            htmlFor={emailId}
            className="text-sm font-medium text-moonlight"
          >
            Email address
          </Label>
          <Input
            id={emailId}
            type="email"
            name="email"
            autoComplete="email"
            // eslint-disable-next-line jsx-a11y/no-autofocus
            autoFocus
            required
            placeholder="trader@kalamiq.com"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              if (error) setError(null);
            }}
            disabled={loading}
            aria-describedby={error ? "login-error" : undefined}
            className="h-10 border-cosmic-border bg-void/60 text-star-white placeholder:text-dim focus-visible:border-nova-cyan focus-visible:ring-nova-cyan/20"
          />
        </div>

        {/* Password */}
        <div className="space-y-1.5">
          <Label
            htmlFor={passwordId}
            className="text-sm font-medium text-moonlight"
          >
            Password
          </Label>
          <Input
            id={passwordId}
            type="password"
            name="password"
            autoComplete="current-password"
            required
            placeholder="Enter your password"
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
              if (error) setError(null);
            }}
            disabled={loading}
            aria-describedby={error ? "login-error" : undefined}
            className="h-10 border-cosmic-border bg-void/60 text-star-white placeholder:text-dim focus-visible:border-nova-cyan focus-visible:ring-nova-cyan/20"
          />
        </div>

        {/* Animated error message */}
        <div id="login-error">
          <AnimatePresence mode="wait">
            {error && <ErrorAlert key="error-msg" message={error} />}
          </AnimatePresence>
        </div>

        {/* Submit button */}
        <motion.div
          whileHover={{ scale: canSubmit ? 1.015 : 1 }}
          whileTap={{ scale: canSubmit ? 0.975 : 1 }}
          transition={{ duration: 0.12 }}
        >
          <Button
            type="submit"
            disabled={!canSubmit}
            className="relative h-11 w-full overflow-hidden border-0 font-semibold"
            style={{
              background: canSubmit
                ? "linear-gradient(135deg, #06d6a0 0%, #a855f7 100%)"
                : "rgba(168,85,247,0.35)",
              color: "#030308",
            }}
          >
            {loading ? (
              <span className="flex items-center justify-center gap-2">
                <Loader2
                  size={16}
                  className="animate-spin"
                  aria-hidden="true"
                />
                <span>Authenticating...</span>
              </span>
            ) : (
              <span className="flex items-center justify-center gap-2">
                <Zap size={16} aria-hidden="true" />
                <span>Enter the Arena</span>
              </span>
            )}

            {/* Moving shimmer on ready state */}
            {canSubmit && !loading && (
              <motion.span
                className="pointer-events-none absolute inset-0"
                style={{
                  background:
                    "linear-gradient(105deg, transparent 35%, rgba(255,255,255,0.12) 50%, transparent 65%)",
                  backgroundSize: "250% 100%",
                }}
                animate={{ backgroundPosition: ["250% 0%", "-250% 0%"] }}
                transition={{
                  duration: 2.8,
                  repeat: Infinity,
                  ease: "linear",
                  repeatDelay: 0.5,
                }}
              />
            )}
          </Button>
        </motion.div>
      </form>

      {/* Switch to register */}
      <div className="mt-4 text-center">
        <button
          type="button"
          onClick={onSwitchToRegister}
          className="text-xs text-moonlight hover:text-nova-cyan transition-colors"
        >
          Don&apos;t have an account?{" "}
          <span className="font-semibold text-nova-cyan">Register</span>
        </button>
      </div>
    </>
  );
}

// --------------- Register Form ---------------

interface RegisterFormProps {
  onSwitchToLogin: () => void;
}

function RegisterForm({ onSwitchToLogin }: RegisterFormProps) {
  const navigate = useNavigate();
  const emailId = useId();
  const passwordId = useId();
  const confirmId = useId();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const canSubmit =
    !loading &&
    email.trim().length > 0 &&
    password.length >= 12 &&
    password === confirm;

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!canSubmit) return;

    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }

    setError(null);
    setLoading(true);

    try {
      await api.post<User>("/auth/register", {
        email: email.trim().toLowerCase(),
        password,
      });
      // After register, always go to setup (fresh account)
      await navigate({ to: "/setup" });
    } catch (err) {
      if (err instanceof ApiError) {
        switch (err.status) {
          case 409:
            setError("An account with this email already exists.");
            break;
          case 422:
            setError("Validation error: check email format and password (12+ characters required).");
            break;
          default:
            setError(err.message || "Registration failed. Please try again.");
        }
      } else {
        setError("Unable to connect to the server. Check your network.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      {/* Card header */}
      <div className="mb-5 border-b border-cosmic-border pb-4">
        <h2 className="text-base font-semibold text-star-white">
          Create your account
        </h2>
        <p className="mt-0.5 text-xs text-moonlight">
          Set up your KalamIQ Nova trading account
        </p>
      </div>

      {/* Form */}
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {/* Email */}
        <div className="space-y-1.5">
          <Label
            htmlFor={emailId}
            className="text-sm font-medium text-moonlight"
          >
            Email address
          </Label>
          <Input
            id={emailId}
            type="email"
            name="email"
            autoComplete="email"
            // eslint-disable-next-line jsx-a11y/no-autofocus
            autoFocus
            required
            placeholder="trader@kalamiq.com"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              if (error) setError(null);
            }}
            disabled={loading}
            aria-describedby={error ? "register-error" : undefined}
            className="h-10 border-cosmic-border bg-void/60 text-star-white placeholder:text-dim focus-visible:border-nova-cyan focus-visible:ring-nova-cyan/20"
          />
        </div>

        {/* Password */}
        <div className="space-y-1.5">
          <Label
            htmlFor={passwordId}
            className="text-sm font-medium text-moonlight"
          >
            Password
          </Label>
          <Input
            id={passwordId}
            type="password"
            name="password"
            autoComplete="new-password"
            required
            placeholder="Min 12 characters"
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
              if (error) setError(null);
            }}
            disabled={loading}
            aria-describedby={error ? "register-error" : undefined}
            className="h-10 border-cosmic-border bg-void/60 text-star-white placeholder:text-dim focus-visible:border-nova-cyan focus-visible:ring-nova-cyan/20"
          />
        </div>

        {/* Confirm */}
        <div className="space-y-1.5">
          <Label
            htmlFor={confirmId}
            className="text-sm font-medium text-moonlight"
          >
            Confirm password
          </Label>
          <Input
            id={confirmId}
            type="password"
            name="confirm-password"
            autoComplete="new-password"
            required
            placeholder="Repeat your password"
            value={confirm}
            onChange={(e) => {
              setConfirm(e.target.value);
              if (error) setError(null);
            }}
            disabled={loading}
            aria-describedby={error ? "register-error" : undefined}
            className="h-10 border-cosmic-border bg-void/60 text-star-white placeholder:text-dim focus-visible:border-nova-cyan focus-visible:ring-nova-cyan/20"
          />
        </div>

        {/* Animated error message */}
        <div id="register-error">
          <AnimatePresence mode="wait">
            {error && <ErrorAlert key="error-msg" message={error} />}
          </AnimatePresence>
        </div>

        {/* Submit button */}
        <motion.div
          whileHover={{ scale: canSubmit ? 1.015 : 1 }}
          whileTap={{ scale: canSubmit ? 0.975 : 1 }}
          transition={{ duration: 0.12 }}
        >
          <Button
            type="submit"
            disabled={!canSubmit}
            className="relative h-11 w-full overflow-hidden border-0 font-semibold"
            style={{
              background: canSubmit
                ? "linear-gradient(135deg, #06d6a0 0%, #a855f7 100%)"
                : "rgba(168,85,247,0.35)",
              color: "#030308",
            }}
          >
            {loading ? (
              <span className="flex items-center justify-center gap-2">
                <Loader2
                  size={16}
                  className="animate-spin"
                  aria-hidden="true"
                />
                <span>Creating account...</span>
              </span>
            ) : (
              <span className="flex items-center justify-center gap-2">
                <UserPlus size={16} aria-hidden="true" />
                <span>Create Account</span>
              </span>
            )}

            {/* Moving shimmer on ready state */}
            {canSubmit && !loading && (
              <motion.span
                className="pointer-events-none absolute inset-0"
                style={{
                  background:
                    "linear-gradient(105deg, transparent 35%, rgba(255,255,255,0.12) 50%, transparent 65%)",
                  backgroundSize: "250% 100%",
                }}
                animate={{ backgroundPosition: ["250% 0%", "-250% 0%"] }}
                transition={{
                  duration: 2.8,
                  repeat: Infinity,
                  ease: "linear",
                  repeatDelay: 0.5,
                }}
              />
            )}
          </Button>
        </motion.div>
      </form>

      {/* Switch to login */}
      <div className="mt-4 text-center">
        <button
          type="button"
          onClick={onSwitchToLogin}
          className="text-xs text-moonlight hover:text-nova-cyan transition-colors"
        >
          Already have an account?{" "}
          <span className="font-semibold text-nova-cyan">Sign in</span>
        </button>
      </div>
    </>
  );
}

// --------------- Login Page ---------------

function LoginPage() {
  const [mode, setMode] = useState<"login" | "register">("login");

  return (
    /*
     * Full-screen cosmic background. This page intentionally renders without
     * the app shell (sidebar / header). The __root.tsx detects /login and
     * skips AppShell entirely.
     */
    <div className="relative min-h-screen overflow-hidden bg-void">
      {/* Layer 1 — CSS-driven starfield (very fast, GPU background-position) */}
      <div className="starfield" aria-hidden="true" />

      {/* Layer 2 — CSS nebula glows */}
      <div className="nebula" aria-hidden="true" />

      {/* Layer 3 — Motion floating orbs (extra depth) */}
      <FloatingOrbs />

      {/* Layer 4 — Twinkling individual stars */}
      <TwinkleStars />

      {/* Layer 5 — Aurora top beam */}
      <AuroraBeam />

      {/* Content */}
      <div className="relative z-10 flex min-h-screen flex-col items-center justify-center px-4 py-12">
        {/* Card entrance animation */}
        <motion.div
          className="w-full max-w-105"
          initial={{ opacity: 0, y: 36 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.65, ease: [0.16, 1, 0.3, 1] }}
        >
          {/* ─── Logo + title ─── */}
          <div className="mb-8 text-center">
            <LogoMark />

            <motion.h1
              className="mt-5 text-[2.1rem] font-black leading-tight tracking-tight"
              style={{
                background:
                  "linear-gradient(135deg, #06d6a0 0%, #a855f7 50%, #3b82f6 100%)",
                WebkitBackgroundClip: "text",
                WebkitTextFillColor: "transparent",
                backgroundClip: "text",
              }}
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.12, duration: 0.55, ease: "easeOut" }}
            >
              KalamIQ Nova
            </motion.h1>

            <motion.p
              className="mt-1.5 text-base text-moonlight"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.22, duration: 0.5 }}
            >
              The Intelligent Trading Arena
            </motion.p>
          </div>

          {/* ─── Glassmorphism card with animated mode switch ─── */}
          <motion.div
            className="cosmic-card ai-glow overflow-hidden"
            initial={{ opacity: 0, scale: 0.96 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{
              delay: 0.18,
              duration: 0.55,
              ease: [0.16, 1, 0.3, 1],
            }}
          >
            <AnimatePresence mode="wait">
              <motion.div
                key={mode}
                className="p-6"
                initial={{ opacity: 0, x: mode === "register" ? 24 : -24 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: mode === "register" ? -24 : 24 }}
                transition={{ duration: 0.22, ease: "easeInOut" }}
              >
                {mode === "login" ? (
                  <LoginForm onSwitchToRegister={() => setMode("register")} />
                ) : (
                  <RegisterForm onSwitchToLogin={() => setMode("login")} />
                )}
              </motion.div>
            </AnimatePresence>
          </motion.div>

          {/* Footer */}
          <motion.p
            className="mt-6 text-center text-[11px] text-dim"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.55, duration: 0.4 }}
          >
            KalamIQ Nova v2.0 &mdash; Powered by OpenAlgo v2 &mdash; Indian
            F&amp;O Markets
          </motion.p>
        </motion.div>
      </div>
    </div>
  );
}
