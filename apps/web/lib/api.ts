export type SummaryCard = {
  label: string;
  value: string;
  tone: string;
};

export type EarningsItem = {
  ticker: string;
  name: string;
  sector: string;
  industry: string;
  business_model_template: string;
  next_earnings_date: string | null;
  short_term_call: string | null;
  long_term_call: string | null;
  short_term_confidence: number | null;
  long_term_confidence: number | null;
  bet_type: string | null;
};

export type DashboardData = {
  generated_at: string;
  summary_cards: SummaryCard[];
  macro_backdrop: Record<string, number | string | null>;
  upcoming_earnings: EarningsItem[];
  latest_catalysts: Array<Record<string, string | number>>;
  latest_macro_events: Array<Record<string, string | number>>;
  highlighted_evidence: Array<Record<string, string | number>>;
  backtest: Record<string, unknown>;
};

export type ChartPoint = {
  label: string;
  value: number;
  tone: string;
};

export type HistoryPoint = {
  date: string;
  label: string;
  source_type: string;
  sentiment: number;
  uncertainty: number;
  short_return: number | null;
  long_return: number | null;
};

export type TickerAnalysis = {
  ticker: string;
  name: string;
  sector: string;
  industry: string;
  business_model_template: string;
  next_earnings_date: string | null;
  short_term_call: string;
  long_term_call: string;
  likely_post_earnings_move: string;
  short_term_confidence: number;
  long_term_confidence: number;
  short_term_expected_move: number;
  twelve_month_expected_alpha: number;
  bet_type: string;
  summary: string[];
  collection_summary: Array<Record<string, string | number>>;
  source_counts: Record<string, number>;
  /** Legacy shape; newer API uses `ml_validation` */
  accuracy?: {
    sample_size: number;
    short_term: Record<string, number | null>;
    long_term: Record<string, number | null>;
  };
  ml_validation?: {
    sample_size: number;
    short_term: Record<string, unknown>;
    long_term: Record<string, unknown>;
  };
  graphs: {
    accuracy: ChartPoint[];
    strength: ChartPoint[];
    history: HistoryPoint[];
    coverage: ChartPoint[];
  };
  macro_backdrop: Record<string, number | string | null>;
  latest_catalysts: Array<Record<string, string | number>>;
  evidence: Array<{
    driver_type: string;
    source_ref: string;
    phrase_or_metric: string;
    direction: string;
    impact_score: number;
  }>;
  generated_at: string;
};

/** Server-side and tooling: talk to FastAPI directly (no browser CORS). */
const internalApiBase = (process.env.INTERNAL_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

/**
 * Browser: use same-origin `/api/v1` (see `next.config.mjs` rewrites) unless
 * `NEXT_PUBLIC_API_BASE_URL` overrides (e.g. production split domains).
 * Server (RSC): always use internal base.
 */
function apiBaseUrl(): string {
  if (typeof window === "undefined") {
    return internalApiBase;
  }
  if (process.env.NEXT_PUBLIC_API_BASE_URL) {
    return process.env.NEXT_PUBLIC_API_BASE_URL.replace(/\/$/, "");
  }
  return "";
}

/** Backend may return `ml_validation` instead of legacy `accuracy`; keep UI stable. */
export function trainingSampleSize(analysis: TickerAnalysis): number {
  if (analysis.accuracy?.sample_size != null) {
    return analysis.accuracy.sample_size;
  }
  if (analysis.ml_validation?.sample_size != null) {
    return analysis.ml_validation.sample_size;
  }
  return 0;
}

export const fallbackDashboard: DashboardData = {
  generated_at: new Date().toISOString(),
  summary_cards: [
    { label: "Covered Tickers", value: "3", tone: "neutral" },
    { label: "Bullish Earnings Trades", value: "2", tone: "positive" },
    { label: "Bullish 12M Theses", value: "2", tone: "positive" },
    { label: "Macro Regime", value: "restrictive", tone: "neutral" },
  ],
  macro_backdrop: {
    effective_fed_funds_rate: 5.33,
    two_year_yield: 4.61,
    ten_year_yield: 4.23,
    curve_slope: -0.38,
    market_regime_tag: "restrictive",
  },
  upcoming_earnings: [
    {
      ticker: "NVDA",
      name: "NVIDIA Corporation",
      sector: "Technology",
      industry: "Semiconductors",
      business_model_template: "semiconductors_hardware",
      next_earnings_date: new Date(Date.now() + 1000 * 60 * 60 * 24 * 22).toISOString(),
      short_term_call: "bullish",
      long_term_call: "bullish",
      short_term_confidence: 0.79,
      long_term_confidence: 0.74,
      bet_type: "both",
    },
    {
      ticker: "JPM",
      name: "JPMorgan Chase & Co.",
      sector: "Financials",
      industry: "Banks",
      business_model_template: "banks",
      next_earnings_date: new Date(Date.now() + 1000 * 60 * 60 * 24 * 28).toISOString(),
      short_term_call: "neutral",
      long_term_call: "bullish",
      short_term_confidence: 0.58,
      long_term_confidence: 0.65,
      bet_type: "long-term only",
    },
  ],
  latest_catalysts: [
    {
      category: "capacity_expansion",
      materiality_score: 0.76,
      text_evidence: "raised our capacity outlook",
    },
  ],
  latest_macro_events: [
    {
      title: "Chair Powell remarks on inflation progress",
      event_type: "fed_speech",
      hawkish_dovish_score: 0.11,
      market_regime_tag: "restrictive",
    },
  ],
  highlighted_evidence: [
    { ticker: "NVDA", driver_type: "financial", phrase_or_metric: "financial quality", impact_score: 0.42 },
  ],
  backtest: {
    sample_size: 240,
    short_term: { accuracy: 0.77, precision: 0.78, recall: 0.74, roc_auc: 0.84 },
    long_term: { accuracy: 0.74, precision: 0.73, recall: 0.7, roc_auc: 0.81 },
  },
};

export const fallbackAnalysis: TickerAnalysis = {
  ticker: "NVDA",
  name: "NVIDIA Corporation",
  sector: "Technology",
  industry: "Semiconductors",
  business_model_template: "semiconductors_hardware",
  next_earnings_date: new Date(Date.now() + 1000 * 60 * 60 * 24 * 22).toISOString(),
  short_term_call: "bullish",
  long_term_call: "bullish",
  likely_post_earnings_move: "rise",
  short_term_confidence: 0.81,
  long_term_confidence: 0.76,
  short_term_expected_move: 0.058,
  twelve_month_expected_alpha: 0.121,
  bet_type: "both",
  summary: [
    "NVDA looks bullish into earnings with a solid document-driven accuracy profile.",
    "The longer-term thesis stays constructive because quality and demand commentary remain aligned.",
    "The model expects the stock to rise after earnings.",
  ],
  collection_summary: [
    { source: "sec_filings", count: 6 },
    { source: "market_news", count: 4 },
    { source: "reddit", count: 3 },
  ],
  source_counts: {
    sec_filing: 6,
    market_news: 4,
    reddit_post: 3,
    fed_speech: 2,
  },
  accuracy: {
    sample_size: 14,
    short_term: { accuracy: 0.79, precision: 0.8, recall: 0.76, roc_auc: 0.85 },
    long_term: { accuracy: 0.73, precision: 0.71, recall: 0.69, roc_auc: 0.8 },
  },
  graphs: {
    accuracy: [
      { label: "Short Accuracy", value: 0.79, tone: "positive" },
      { label: "Short ROC AUC", value: 0.85, tone: "positive" },
      { label: "Long Accuracy", value: 0.73, tone: "positive" },
      { label: "Long ROC AUC", value: 0.8, tone: "positive" },
    ],
    strength: [
      { label: "ST Confidence", value: 0.81, tone: "bullish" },
      { label: "LT Confidence", value: 0.76, tone: "bullish" },
      { label: "Expected Move", value: 0.58, tone: "bullish" },
      { label: "12M Alpha", value: 0.61, tone: "bullish" },
    ],
    history: [
      {
        date: "2025-11-20",
        label: "Q3 earnings filing",
        source_type: "sec_filing",
        sentiment: 0.21,
        uncertainty: 0.04,
        short_return: 0.051,
        long_return: 0.12,
      },
      {
        date: "2025-08-28",
        label: "Q2 earnings filing",
        source_type: "sec_filing",
        sentiment: 0.14,
        uncertainty: 0.06,
        short_return: 0.024,
        long_return: 0.08,
      },
      {
        date: "2025-05-22",
        label: "Q1 earnings filing",
        source_type: "sec_filing",
        sentiment: 0.11,
        uncertainty: 0.08,
        short_return: -0.015,
        long_return: 0.04,
      },
      {
        date: "2025-03-15",
        label: "AI capacity update",
        source_type: "market_news",
        sentiment: 0.19,
        uncertainty: 0.05,
        short_return: 0.03,
        long_return: 0.05,
      },
    ],
    coverage: [
      { label: "sec filing", value: 6, tone: "neutral" },
      { label: "market news", value: 4, tone: "neutral" },
      { label: "reddit post", value: 3, tone: "neutral" },
      { label: "fed speech", value: 2, tone: "neutral" },
    ],
  },
  macro_backdrop: {
    effective_fed_funds_rate: 5.33,
    curve_slope: -0.38,
    market_regime_tag: "restrictive",
  },
  latest_catalysts: [
    {
      category: "capacity_expansion",
      materiality_score: 0.76,
      text_evidence: "raised our capacity outlook",
    },
    {
      category: "strategic_partnership",
      materiality_score: 0.62,
      text_evidence: "AI server agreements remain strong",
    },
  ],
  evidence: [
    {
      driver_type: "financial",
      source_ref: "NVDA",
      phrase_or_metric: "financial quality",
      direction: "positive",
      impact_score: 0.42,
    },
    {
      driver_type: "ml",
      source_ref: "NVDA",
      phrase_or_metric: "sentiment",
      direction: "positive",
      impact_score: 0.31,
    },
    {
      driver_type: "macro",
      source_ref: "FED",
      phrase_or_metric: "macro alignment",
      direction: "negative",
      impact_score: 0.14,
    },
  ],
  generated_at: new Date().toISOString(),
};

export async function getDashboardOverview(): Promise<DashboardData> {
  try {
    const response = await fetch(`${apiBaseUrl()}/api/v1/dashboard/overview`, {
      next: { revalidate: 30 },
      signal: AbortSignal.timeout(12_000),
    });
    if (!response.ok) {
      return fallbackDashboard;
    }
    return (await response.json()) as DashboardData;
  } catch {
    return fallbackDashboard;
  }
}

function formatAnalysisError(payload: unknown, status: number): string {
  if (!payload || typeof payload !== "object") {
    return status ? `Request failed (${status}).` : "Unable to analyze ticker.";
  }
  const detail = (payload as { detail?: unknown }).detail;
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const parts = detail.map((item) => {
      if (typeof item === "string") {
        return item;
      }
      if (item && typeof item === "object" && "msg" in item) {
        return String((item as { msg: string }).msg);
      }
      return JSON.stringify(item);
    });
    return parts.join(" ") || `Request failed (${status}).`;
  }
  if ("message" in payload && typeof (payload as { message: string }).message === "string") {
    return (payload as { message: string }).message;
  }
  return status ? `Request failed (${status}).` : "Unable to analyze ticker.";
}

export async function runTickerAnalysis(ticker: string): Promise<TickerAnalysis> {
  let response: Response;
  try {
    response = await fetch(
      `${apiBaseUrl()}/api/v1/analysis/${encodeURIComponent(ticker.toUpperCase())}?refresh_live=true`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        cache: "no-store",
      },
    );
  } catch (err) {
    const isNetwork =
      err instanceof TypeError ||
      (err instanceof Error && /fetch|network|load failed|failed to fetch/i.test(err.message));
    if (isNetwork) {
      throw new Error(
        "Cannot reach the API. Run the FastAPI server on port 8000 (earnings-tone-api), then restart the Next dev server so /api/v1 proxy rewrites apply.",
      );
    }
    throw err;
  }

  if (!response.ok) {
    const raw = await response.text();
    let payload: unknown = null;
    try {
      payload = raw ? JSON.parse(raw) : null;
    } catch {
      payload = raw ? { detail: raw.slice(0, 500) } : null;
    }
    throw new Error(formatAnalysisError(payload, response.status));
  }

  return (await response.json()) as TickerAnalysis;
}

