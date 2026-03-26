"use client";

import { useMemo, useState, useTransition } from "react";

import type { DashboardData, HistoryPoint, TickerAnalysis } from "../lib/api";
import { runTickerAnalysis, trainingSampleSize } from "../lib/api";

function formatPercent(value: number | null | undefined, digits = 0) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "n/a";
  }
  return `${(value * 100).toFixed(digits)}%`;
}

function formatSignedPercent(value: number | null | undefined) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "n/a";
  }
  const amount = (value * 100).toFixed(1);
  return `${value >= 0 ? "+" : ""}${amount}%`;
}

function toneClass(value: string | null | undefined) {
  if (value === "bullish" || value === "positive") {
    return "tone-positive";
  }
  if (value === "bearish" || value === "negative") {
    return "tone-negative";
  }
  return "tone-neutral";
}

function MeterStrip({
  title,
  points,
  mode = "percent",
}: {
  title: string;
  points: Array<{ label: string; value: number; tone: string }> | undefined;
  mode?: "percent" | "count";
}) {
  const safePoints = points?.length ? points : [{ label: "No data", value: 0, tone: "neutral" }];
  const max = useMemo(() => {
    if (!safePoints.length) {
      return 1;
    }
    if (mode === "count") {
      return Math.max(...safePoints.map((point) => point.value), 1);
    }
    return 1;
  }, [mode, safePoints]);

  return (
    <article className="card">
      <div className="section-head">
        <h2>{title}</h2>
      </div>
      <div className="meter-stack">
        {safePoints.map((point) => {
          const width = mode === "count" ? (point.value / max) * 100 : Math.min(point.value, 1) * 100;
          return (
            <div key={point.label} className="meter-row">
              <div className="meter-meta">
                <strong>{point.label}</strong>
                <span>{mode === "count" ? point.value : formatPercent(point.value)}</span>
              </div>
              <div className="meter-track">
                <span className={`meter-fill ${toneClass(point.tone)}`} style={{ width: `${width}%` }} />
              </div>
            </div>
          );
        })}
      </div>
    </article>
  );
}

function HistoryGraph({ history }: { history: HistoryPoint[] }) {
  const points = history.length ? history : [];
  const width = 520;
  const height = 220;

  const sentimentPath = points
    .map((point, index) => {
      const x = points.length === 1 ? width / 2 : (index / (points.length - 1)) * (width - 40) + 20;
      const y = height / 2 - point.sentiment * 120;
      return `${index === 0 ? "M" : "L"} ${x} ${y}`;
    })
    .join(" ");

  return (
    <article className="card history-card">
      <div className="section-head">
        <h2>Event History</h2>
        <span>sentiment vs realized returns</span>
      </div>
      <div className="history-visual">
        <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Sentiment history">
          <line x1="20" y1={height / 2} x2={width - 20} y2={height / 2} className="axis-line" />
          <path d={sentimentPath} className="sentiment-line" />
          {points.map((point, index) => {
            const x = points.length === 1 ? width / 2 : (index / (points.length - 1)) * (width - 40) + 20;
            const y = height / 2 - point.sentiment * 120;
            const barHeight = Math.min(Math.abs(point.short_return ?? 0) * 180, 80);
            const barY = point.short_return && point.short_return >= 0 ? height / 2 - barHeight : height / 2;
            return (
              <g key={`${point.date}-${point.label}`}>
                <rect
                  x={x - 10}
                  y={barY}
                  width="20"
                  height={barHeight}
                  className={point.short_return && point.short_return < 0 ? "return-bar negative" : "return-bar"}
                />
                <circle cx={x} cy={y} r="5" className="sentiment-dot" />
              </g>
            );
          })}
        </svg>
      </div>
      <div className="history-list">
        {points.map((point) => (
          <div key={`${point.date}-${point.label}`} className="history-row">
            <div>
              <strong>{point.label}</strong>
              <p>
                {point.date} · {point.source_type.replaceAll("_", " ")}
              </p>
            </div>
            <div className="history-metrics">
              <span>Sentiment {point.sentiment.toFixed(2)}</span>
              <span>5D {formatSignedPercent(point.short_return)}</span>
            </div>
          </div>
        ))}
      </div>
    </article>
  );
}

export function TickerWorkbench({
  initialAnalysis,
  marketOverview,
}: {
  initialAnalysis: TickerAnalysis;
  marketOverview: DashboardData;
}) {
  const [ticker, setTicker] = useState(initialAnalysis.ticker);
  const [analysis, setAnalysis] = useState(initialAnalysis);
  const [error, setError] = useState<string | null>(null);
  const [isPending, startTransition] = useTransition();

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const symbol = ticker.trim().toUpperCase();
    if (!symbol) {
      setError("Enter a ticker symbol.");
      return;
    }

    setError(null);
    startTransition(async () => {
      try {
        const payload = await runTickerAnalysis(symbol);
        setAnalysis(payload);
      } catch (submitError) {
        setError(submitError instanceof Error ? submitError.message : "Unable to analyze ticker.");
      }
    });
  };

  return (
    <>
      <section className="hero hero-grid">
        <div>
          <p className="eyebrow">Single-Ticker Workbench</p>
          <h1>Drop in a ticker and let the dashboard pull, score, and rank the setup.</h1>
          <p className="hero-copy">
            The analysis blends company language, recent filings, retail chatter, macro context, and document-level
            machine learning to tell you whether the stock looks like a short-term earnings trade, a longer-term bet,
            or both.
          </p>
        </div>

        <form className="ticker-form" onSubmit={handleSubmit}>
          <label htmlFor="ticker-input">Ticker symbol</label>
          <div className="ticker-input-row">
            <input
              id="ticker-input"
              value={ticker}
              onChange={(event) => setTicker(event.target.value.toUpperCase())}
              placeholder="AAPL"
              autoCapitalize="characters"
              autoCorrect="off"
              spellCheck={false}
            />
            <button type="submit" disabled={isPending}>
              {isPending ? "Analyzing..." : "Analyze"}
            </button>
          </div>
          <p className="ticker-helper">
            Pulls filings, news, Reddit mentions, Fed context, then trains a company-specific language model.
          </p>
          {error ? <p className="error-text">{error}</p> : null}
        </form>
      </section>

      <section className="grid cards">
        <article className="card summary-card neutral">
          <p>Current Ticker</p>
          <strong>{analysis.ticker}</strong>
        </article>
        <article
          className={`card summary-card ${
            analysis.short_term_call === "bullish"
              ? "positive"
              : analysis.short_term_call === "bearish"
                ? "negative"
                : "neutral"
          }`}
        >
          <p>After Earnings</p>
          <strong>{analysis.likely_post_earnings_move}</strong>
        </article>
        <article
          className={`card summary-card ${
            analysis.long_term_call === "bullish"
              ? "positive"
              : analysis.long_term_call === "bearish"
                ? "negative"
                : "neutral"
          }`}
        >
          <p>Bet Type</p>
          <strong>{analysis.bet_type}</strong>
        </article>
        <article className="card summary-card neutral">
          <p>Training Samples</p>
          <strong>{trainingSampleSize(analysis)}</strong>
        </article>
      </section>

      <section className="grid two-up">
        <article className="card spotlight">
          <div className="section-head">
            <h2>
              {analysis.name} · {analysis.industry}
            </h2>
            <span>{analysis.business_model_template.replaceAll("_", " ")}</span>
          </div>
          <div className="recommendation-grid">
            <div className={`recommendation-block ${toneClass(analysis.short_term_call)}`}>
              <p>Short Term</p>
              <strong>{analysis.short_term_call}</strong>
              <span>{formatPercent(analysis.short_term_confidence)}</span>
            </div>
            <div className={`recommendation-block ${toneClass(analysis.long_term_call)}`}>
              <p>Long Term</p>
              <strong>{analysis.long_term_call}</strong>
              <span>{formatPercent(analysis.long_term_confidence)}</span>
            </div>
          </div>
          <div className="summary-list">
            {analysis.summary.map((line, index) => (
              <p key={`summary-${index}`}>{line}</p>
            ))}
          </div>
        </article>

        <article className="card">
          <div className="section-head">
            <h2>Signal Snapshot</h2>
            <span>{new Date(analysis.generated_at).toLocaleString()}</span>
          </div>
          <dl className="metric-grid">
            <div>
              <dt>ST confidence</dt>
              <dd>{formatPercent(analysis.short_term_confidence)}</dd>
            </div>
            <div>
              <dt>LT confidence</dt>
              <dd>{formatPercent(analysis.long_term_confidence)}</dd>
            </div>
            <div>
              <dt>Expected move</dt>
              <dd>{formatSignedPercent(analysis.short_term_expected_move)}</dd>
            </div>
            <div>
              <dt>12M alpha</dt>
              <dd>{formatSignedPercent(analysis.twelve_month_expected_alpha)}</dd>
            </div>
          </dl>
          <div className="mini-stream">
            {analysis.evidence.map((item, index) => (
              <div key={`${item.phrase_or_metric}-${index}`} className="stream-row">
                <div>
                  <strong>
                    {item.driver_type} · {item.direction}
                  </strong>
                  <p>{item.phrase_or_metric}</p>
                </div>
                <span>{item.impact_score.toFixed(2)}</span>
              </div>
            ))}
          </div>
        </article>
      </section>

      <section className="grid two-up">
        <MeterStrip title="Model metrics" points={analysis.graphs?.accuracy} />
        <MeterStrip title="Prediction strength" points={analysis.graphs?.strength} />
      </section>

      <section className="grid two-up">
        <HistoryGraph history={analysis.graphs?.history ?? []} />
        <MeterStrip title="Source coverage" points={analysis.graphs?.coverage} mode="count" />
      </section>

      <section className="grid two-up">
        <article className="card">
          <div className="section-head">
            <h2>Collection Log</h2>
            <span>live fetch status</span>
          </div>
          <div className="list compact">
            {analysis.collection_summary.map((item, index) => (
              <div key={`${item.source}-${index}`} className="list-row">
                <div>
                  <strong>{String(item.source).replaceAll("_", " ")}</strong>
                  {"error" in item ? <p>{String(item.error)}</p> : <p>Documents pulled this run.</p>}
                </div>
                <span>{String(item.count ?? 0)}</span>
              </div>
            ))}
          </div>
        </article>

        <article className="card macro-card">
          <div className="section-head">
            <h2>Macro Backdrop</h2>
            <span>{String(analysis.macro_backdrop.market_regime_tag ?? "unknown")}</span>
          </div>
          <dl className="metric-grid">
            {Object.entries(analysis.macro_backdrop).map(([key, value]) => (
              <div key={key}>
                <dt>{key.replaceAll("_", " ")}</dt>
                <dd>{String(value ?? "n/a")}</dd>
              </div>
            ))}
          </dl>
          <div className="mini-stream">
            {analysis.latest_catalysts.map((catalyst, index) => (
              <div key={`${catalyst.category}-${index}`} className="stream-row">
                <div>
                  <strong>{String(catalyst.category).replaceAll("_", " ")}</strong>
                  <p>{String(catalyst.text_evidence)}</p>
                </div>
                <span>{String(catalyst.materiality_score)}</span>
              </div>
            ))}
          </div>
        </article>
      </section>

      <section className="grid two-up market-grid">
        <article className="card">
          <div className="section-head">
            <h2>Market Pulse</h2>
            <span>watchlist context</span>
          </div>
          <div className="list">
            {marketOverview.upcoming_earnings.map((item) => (
              <div key={item.ticker} className="list-row">
                <div>
                  <strong>{item.ticker}</strong>
                  <p>{item.name}</p>
                </div>
                <div className="row-tags">
                  <span className={`pill ${toneClass(item.short_term_call)}`}>
                    ST {item.short_term_call ?? "n/a"} · {formatPercent(item.short_term_confidence)}
                  </span>
                  <span className={`pill ${toneClass(item.long_term_call)}`}>
                    LT {item.long_term_call ?? "n/a"} · {formatPercent(item.long_term_confidence)}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </article>

        <article className="card">
          <div className="section-head">
            <h2>Platform Backtest</h2>
            <span>global baseline</span>
          </div>
          <div className="list compact">
            {Object.entries(marketOverview.backtest).map(([key, value]) => (
              <div key={key} className="list-row">
                <div>
                  <strong>{key.replaceAll("_", " ")}</strong>
                  <p>{typeof value === "object" ? JSON.stringify(value) : String(value)}</p>
                </div>
              </div>
            ))}
          </div>
        </article>
      </section>
    </>
  );
}

