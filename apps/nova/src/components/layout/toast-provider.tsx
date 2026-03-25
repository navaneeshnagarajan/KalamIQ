import { Toaster } from "sonner";

export function ToastProvider() {
  return (
    <Toaster
      position="bottom-right"
      expand={false}
      richColors
      closeButton
      toastOptions={{
        style: {
          background: "rgba(10, 10, 20, 0.92)",
          border: "1px solid rgba(26, 26, 46, 1)",
          color: "#e2e8f0",
          backdropFilter: "blur(16px)",
          fontFamily: "var(--font-sans, system-ui)",
        },
        classNames: {
          title: "text-star-white font-medium",
          description: "text-moonlight text-sm",
          success: "border-profit/30 shadow-[0_0_12px_rgba(34,197,94,0.08)]",
          error: "border-loss/30 shadow-[0_0_12px_rgba(239,68,68,0.08)]",
          info: "border-nova-blue/30 shadow-[0_0_12px_rgba(59,130,246,0.08)]",
          warning:
            "border-supernova/30 shadow-[0_0_12px_rgba(245,158,11,0.08)]",
          actionButton:
            "bg-nova-cyan/10 text-nova-cyan border border-nova-cyan/20 hover:bg-nova-cyan/20",
          cancelButton:
            "bg-stardust text-moonlight border border-cosmic-border hover:bg-stardust/80",
        },
      }}
    />
  );
}
