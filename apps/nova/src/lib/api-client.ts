// ============================================================
// KalamIQ Nova — Typed API Client
//
// Design:
// - All requests use credentials: "same-origin" so the browser
//   automatically sends httpOnly auth cookies. No token storage
//   in localStorage or sessionStorage.
// - On 401, attempts a silent token refresh via /api/auth/refresh.
//   If refresh succeeds, retries the original request once.
//   If refresh fails, redirects to /login.
// - Auth endpoints (/auth/*) are excluded from the auto-refresh
//   loop to prevent infinite recursion.
// ============================================================

const BASE = "/api";

// --------------- Error Type ---------------

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
    public readonly detail?: unknown
  ) {
    super(message);
    this.name = "ApiError";
  }
}

// --------------- Internal Fetch Core ---------------

async function parseErrorBody(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: string; message?: string };
    return body.detail ?? body.message ?? res.statusText;
  } catch {
    return res.statusText;
  }
}

/**
 * Internal fetch wrapper. Does NOT retry on 401 — that is handled by `request`.
 */
async function fetchOnce<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers as Record<string, string> | undefined),
    },
    // httpOnly cookies are sent automatically — no manual token handling
    credentials: "same-origin",
  });

  if (!res.ok) {
    const message = await parseErrorBody(res);
    throw new ApiError(res.status, message);
  }

  // 204 No Content — return undefined cast as T
  if (res.status === 204) {
    return undefined as T;
  }

  return res.json() as Promise<T>;
}

// --------------- Silent Token Refresh ---------------

/** Whether a refresh is already in-flight (prevents concurrent refresh storms). */
let refreshing: Promise<boolean> | null = null;

async function attemptRefresh(): Promise<boolean> {
  if (refreshing) {
    return refreshing;
  }
  refreshing = (async () => {
    try {
      const res = await fetch(`${BASE}/auth/refresh`, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
      });
      return res.ok;
    } catch {
      return false;
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

// --------------- Main Request Function ---------------

/**
 * Make a type-safe API request with automatic token refresh on 401.
 *
 * @param path - API path relative to /api (e.g. "/trading/positions")
 * @param options - Standard RequestInit options
 */
async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  try {
    return await fetchOnce<T>(path, options);
  } catch (err) {
    if (
      err instanceof ApiError &&
      err.status === 401 &&
      !path.startsWith("/auth/")
    ) {
      // Attempt silent token refresh
      const refreshed = await attemptRefresh();
      if (refreshed) {
        // Retry original request once with fresh cookie
        return fetchOnce<T>(path, options);
      }
      // Refresh failed — session is expired, redirect to login
      if (typeof window !== "undefined") {
        window.location.href = "/login";
      }
      throw new ApiError(401, "Session expired. Please log in again.");
    }
    throw err;
  }
}

// --------------- HTTP Method Helpers ---------------

export const api = {
  /**
   * GET /api{path}
   * Example: api.get<Quote[]>("/market/quotes")
   */
  get<T>(path: string, options?: RequestInit): Promise<T> {
    return request<T>(path, { method: "GET", ...options });
  },

  /**
   * POST /api{path} with JSON body
   * Example: api.post<TokenResponse>("/auth/login", { email, password })
   */
  post<T>(path: string, body?: unknown, options?: RequestInit): Promise<T> {
    return request<T>(path, {
      method: "POST",
      body: body !== undefined ? JSON.stringify(body) : undefined,
      ...options,
    });
  },

  /**
   * PUT /api{path} with JSON body
   * Example: api.put<UserSettings>("/settings", settings)
   */
  put<T>(path: string, body?: unknown, options?: RequestInit): Promise<T> {
    return request<T>(path, {
      method: "PUT",
      body: body !== undefined ? JSON.stringify(body) : undefined,
      ...options,
    });
  },

  /**
   * PATCH /api{path} with JSON body
   */
  patch<T>(path: string, body?: unknown, options?: RequestInit): Promise<T> {
    return request<T>(path, {
      method: "PATCH",
      body: body !== undefined ? JSON.stringify(body) : undefined,
      ...options,
    });
  },

  /**
   * DELETE /api{path}
   * Example: api.delete<void>("/strategies/my-strategy")
   */
  delete<T>(path: string, options?: RequestInit): Promise<T> {
    return request<T>(path, { method: "DELETE", ...options });
  },
} as const;

// --------------- Auth-Specific Helpers ---------------

/**
 * Check whether the current session is valid by calling /api/auth/me.
 * Returns the user on success, null if not authenticated.
 */
export async function checkSession<T extends { id: number; email: string }>(): Promise<T | null> {
  try {
    return await fetchOnce<T>("/auth/me", { method: "GET" });
  } catch {
    return null;
  }
}

/**
 * Log out by calling /api/auth/logout and then redirecting to /login.
 */
export async function logout(): Promise<void> {
  try {
    await fetchOnce<void>("/auth/logout", { method: "POST" });
  } catch {
    // Ignore errors — proceed with redirect regardless
  }
  if (typeof window !== "undefined") {
    window.location.href = "/login";
  }
}
