import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Play, Loader2 } from "lucide-react";
import { api } from "@/lib/api-client";
import { useBacktestStore } from "@/stores/backtest-store";
import { useStrategyStore } from "@/stores/strategy-store";

const LOT_SIZES: Record<string, number> = {
  NIFTY: 75,
  BANKNIFTY: 30,
  FINNIFTY: 65,
  MIDCPNIFTY: 120,
};

const SYMBOLS = ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"];

const schema = z
  .object({
    strategyId: z.string().min(1, "Select a strategy"),
    symbol: z.string().min(1, "Select a symbol"),
    fromDate: z.string().min(1, "Select start date"),
    toDate: z.string().min(1, "Select end date"),
    lotSize: z.number().min(1, "Lot size must be at least 1"),
  })
  .refine((d) => new Date(d.fromDate) < new Date(d.toDate), {
    message: "Start date must be before end date",
    path: ["toDate"],
  })
  .refine(
    (d) => {
      const diff =
        new Date(d.toDate).getTime() - new Date(d.fromDate).getTime();
      return diff <= 2 * 365 * 24 * 60 * 60 * 1000;
    },
    { message: "Date range cannot exceed 2 years", path: ["toDate"] },
  )
  .refine((d) => new Date(d.fromDate) <= new Date(), {
    message: "Start date cannot be in the future",
    path: ["fromDate"],
  });

type FormValues = z.infer<typeof schema>;

interface BacktestRunResponse {
  id: string;
  status: string;
}

export function BacktestForm() {
  const strategies = useStrategyStore((s) => s.strategies);
  const { formDefaults, setFormDefaults, addJob, setViewedRunId, activeJobs } =
    useBacktestStore();
  const queryClient = useQueryClient();

  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      strategyId: formDefaults.strategyId,
      symbol: formDefaults.symbol,
      fromDate: formDefaults.fromDate,
      toDate: formDefaults.toDate,
      lotSize: LOT_SIZES[formDefaults.symbol] ?? 75,
    },
  });

  const watchedSymbol = watch("symbol");

  const mutation = useMutation({
    mutationFn: (values: FormValues) =>
      api.post<BacktestRunResponse>("/backtest/run", {
        strategy_id: values.strategyId,
        symbol: values.symbol,
        from_date: values.fromDate,
        to_date: values.toDate,
        lot_size: values.lotSize,
      }),
    onSuccess: (data, variables) => {
      addJob(data.id);
      setViewedRunId(data.id);
      setFormDefaults({
        strategyId: variables.strategyId,
        symbol: variables.symbol,
        fromDate: variables.fromDate,
        toDate: variables.toDate,
      });
      void queryClient.invalidateQueries({ queryKey: ["backtest-runs"] });
    },
  });

  const onSubmit = (values: FormValues) => {
    mutation.mutate(values);
  };

  const handleSymbolChange = (sym: string) => {
    setValue("symbol", sym);
    setValue("lotSize", LOT_SIZES[sym] ?? 75);
  };

  const activeJobCount = Object.keys(activeJobs).length;

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
      {/* Strategy selector */}
      <div>
        <label className="text-moonlight text-xs block mb-1">Strategy</label>
        <select
          {...register("strategyId")}
          className="w-full bg-void border border-cosmic-border rounded-lg px-3 py-2 text-sm text-star-white focus:border-nova-cyan/60 focus:outline-none"
        >
          <option value="">Select strategy...</option>
          {strategies.map((s) => (
            <option key={s.id} value={s.id}>
              {s.displayName}
            </option>
          ))}
        </select>
        {errors.strategyId && (
          <p className="text-loss text-xs mt-1">{errors.strategyId.message}</p>
        )}
      </div>

      {/* Symbol selector */}
      <div>
        <label className="text-moonlight text-xs block mb-1">Underlying</label>
        <div className="flex rounded-lg border border-cosmic-border overflow-hidden">
          {SYMBOLS.map((sym) => (
            <button
              key={sym}
              type="button"
              onClick={() => handleSymbolChange(sym)}
              className={`flex-1 py-2 text-sm transition-colors ${
                watchedSymbol === sym
                  ? "bg-nova-cyan/20 text-nova-cyan"
                  : "text-moonlight hover:text-star-white"
              }`}
            >
              {sym}
            </button>
          ))}
        </div>
      </div>

      {/* Date range */}
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="text-moonlight text-xs block mb-1">From</label>
          <input
            type="date"
            {...register("fromDate")}
            className="w-full bg-void border border-cosmic-border rounded-lg px-3 py-2 text-sm text-star-white focus:border-nova-cyan/60 focus:outline-none"
          />
          {errors.fromDate && (
            <p className="text-loss text-xs mt-1">{errors.fromDate.message}</p>
          )}
        </div>
        <div>
          <label className="text-moonlight text-xs block mb-1">To</label>
          <input
            type="date"
            {...register("toDate")}
            className="w-full bg-void border border-cosmic-border rounded-lg px-3 py-2 text-sm text-star-white focus:border-nova-cyan/60 focus:outline-none"
          />
          {errors.toDate && (
            <p className="text-loss text-xs mt-1">{errors.toDate.message}</p>
          )}
        </div>
      </div>

      {/* Lot size */}
      <div>
        <label className="text-moonlight text-xs block mb-1">Lot Size</label>
        <input
          type="number"
          {...register("lotSize", { valueAsNumber: true })}
          className="w-full bg-void border border-cosmic-border rounded-lg px-3 py-2 text-sm text-star-white font-price focus:border-nova-cyan/60 focus:outline-none"
        />
        {errors.lotSize && (
          <p className="text-loss text-xs mt-1">{errors.lotSize.message}</p>
        )}
      </div>

      {/* Submit */}
      <button
        type="submit"
        disabled={mutation.isPending}
        className="w-full flex items-center justify-center gap-2 py-2.5 rounded-lg bg-nova-cyan/10 text-nova-cyan border border-nova-cyan/30 hover:bg-nova-cyan/20 transition-colors text-sm font-medium disabled:opacity-50 disabled:cursor-not-allowed"
      >
        {mutation.isPending ? (
          <>
            <Loader2 size={16} className="animate-spin" />
            Queuing...
          </>
        ) : (
          <>
            <Play size={16} />
            Run Backtest
          </>
        )}
      </button>

      {mutation.isError && (
        <p className="text-loss text-xs text-center">
          Failed to start backtest. Try again.
        </p>
      )}

      {/* Active jobs indicator */}
      {activeJobCount > 0 && (
        <div className="border border-nova-cyan/20 rounded-lg p-3 bg-nova-cyan/5">
          <p className="text-nova-cyan text-xs font-medium">
            {activeJobCount} job{activeJobCount > 1 ? "s" : ""} running
          </p>
          {Object.values(activeJobs).map((job) => (
            <div key={job.id} className="mt-2">
              <div className="flex justify-between text-xs text-moonlight mb-1">
                <span>{job.id.slice(0, 8)}...</span>
                <span className="capitalize">{job.status}</span>
              </div>
              <div className="h-1.5 bg-void rounded-full overflow-hidden">
                <div
                  className="h-full rounded-full transition-all"
                  style={{
                    width: `${job.progress}%`,
                    background: "linear-gradient(90deg, #00e5ff, #00c853)",
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </form>
  );
}
