/**
 * Client-side Greek approximations using Black-76 model.
 * These are display-only approximations — the server-side Qarvest module
 * provides accurate Greeks via py_vollib.
 *
 * Black-76 is used because Indian index options are European-style
 * and priced off futures, not spot.
 */

/** Standard normal CDF approximation (Abramowitz & Stegun) */
function normCdf(x: number): number {
  const a1 = 0.254829592;
  const a2 = -0.284496736;
  const a3 = 1.421413741;
  const a4 = -1.453152027;
  const a5 = 1.061405429;
  const p = 0.3275911;

  const sign = x < 0 ? -1 : 1;
  const absX = Math.abs(x);
  const t = 1.0 / (1.0 + p * absX);
  const y = 1.0 - ((((a5 * t + a4) * t + a3) * t + a2) * t + a1) * t * Math.exp(-absX * absX / 2);
  return 0.5 * (1.0 + sign * y);
}

/** Standard normal PDF */
function normPdf(x: number): number {
  return Math.exp(-0.5 * x * x) / Math.sqrt(2 * Math.PI);
}

interface GreeksInput {
  /** Underlying spot price */
  spot: number;
  /** Option strike price */
  strike: number;
  /** Time to expiry in years (e.g., 7 days = 7/365) */
  tte: number;
  /** Risk-free rate (annualized, e.g., 0.07 for 7%) */
  rate: number;
  /** Implied volatility (annualized, e.g., 0.15 for 15%) */
  iv: number;
  /** Option type */
  optionType: "CE" | "PE";
}

export interface Greeks {
  delta: number;
  gamma: number;
  theta: number;
  vega: number;
  rho: number;
  theoreticalPrice: number;
}

/**
 * Calculate option Greeks using Black-76 model.
 * Forward price is approximated as spot * exp(rate * tte).
 */
export function calculateGreeks(input: GreeksInput): Greeks {
  const { spot, strike, tte, rate, iv, optionType } = input;

  // Guard against edge cases
  if (tte <= 0 || iv <= 0 || strike <= 0 || spot <= 0) {
    return { delta: 0, gamma: 0, theta: 0, vega: 0, rho: 0, theoreticalPrice: 0 };
  }

  const forward = spot * Math.exp(rate * tte);
  const sqrtT = Math.sqrt(tte);
  const d1 = (Math.log(forward / strike) + 0.5 * iv * iv * tte) / (iv * sqrtT);
  const d2 = d1 - iv * sqrtT;
  const discount = Math.exp(-rate * tte);

  let delta: number;
  let theoreticalPrice: number;
  let rho: number;

  if (optionType === "CE") {
    delta = discount * normCdf(d1);
    theoreticalPrice = discount * (forward * normCdf(d1) - strike * normCdf(d2));
    rho = tte * theoreticalPrice / 100;
  } else {
    delta = -discount * normCdf(-d1);
    theoreticalPrice = discount * (strike * normCdf(-d2) - forward * normCdf(-d1));
    rho = -tte * theoreticalPrice / 100;
  }

  const gamma = (discount * normPdf(d1)) / (forward * iv * sqrtT);
  const theta = -(forward * normPdf(d1) * iv * discount) / (2 * sqrtT) / 365;
  const vega = forward * sqrtT * normPdf(d1) * discount / 100;

  return {
    delta: roundTo(delta, 4),
    gamma: roundTo(gamma, 6),
    theta: roundTo(theta, 2),
    vega: roundTo(vega, 2),
    rho: roundTo(rho, 4),
    theoreticalPrice: roundTo(theoreticalPrice, 2),
  };
}

/**
 * Approximate implied volatility using Newton-Raphson iteration.
 * Converges in 5-10 iterations for most cases.
 */
export function approximateIV(
  marketPrice: number,
  spot: number,
  strike: number,
  tte: number,
  rate: number,
  optionType: "CE" | "PE",
  maxIterations: number = 20,
): number {
  if (marketPrice <= 0 || tte <= 0) return 0;

  let iv = 0.3; // Initial guess: 30%

  for (let i = 0; i < maxIterations; i++) {
    const greeks = calculateGreeks({ spot, strike, tte, rate, iv, optionType });
    const diff = greeks.theoreticalPrice - marketPrice;

    if (Math.abs(diff) < 0.01) break;

    // Newton-Raphson: iv_new = iv - f(iv)/f'(iv)
    // f'(iv) = vega * 100 (since our vega is per 1% move)
    const vegaPerUnit = greeks.vega * 100;
    if (vegaPerUnit < 0.0001) break;

    iv = iv - diff / vegaPerUnit;

    // Clamp to reasonable range
    if (iv < 0.01) iv = 0.01;
    if (iv > 5.0) iv = 5.0;
  }

  return roundTo(iv, 4);
}

/** Calculate time to expiry in years from expiry date */
export function timeToExpiry(expiryDate: Date): number {
  const now = new Date();
  const diff = expiryDate.getTime() - now.getTime();
  return Math.max(diff / (365.25 * 24 * 60 * 60 * 1000), 0);
}

/** Round to N decimal places */
function roundTo(value: number, decimals: number): number {
  const factor = Math.pow(10, decimals);
  return Math.round(value * factor) / factor;
}
