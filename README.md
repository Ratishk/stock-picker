# Earnings Tone Intelligence

Greenfield MVP for a multi-horizon earnings intelligence platform that combines:

- executive language from transcripts, filings, speeches, and press releases
- last-quarter and trailing financials
- industry-aware comparables and valuation
- macro context including Fed speeches and rates
- corporate catalysts and retail/news sentiment

The current implementation is intentionally local-first:

- `FastAPI` backend with a SQLite default for easy startup
- production-friendly data model shaped for `Postgres + pgvector`
- collectors for SEC, Fed, RSS/newswire, and public Reddit JSON
- phrase-level text analysis, catalyst classification, and macro scoring
- baseline short-term and long-term prediction engine
- minimal `Next.js` dashboard shell wired to the API with demo fallbacks

## Repo Layout

- `src/earnings_tone_intelligence/`: backend app, models, routers, collectors, and scoring services
- `tests/`: backend tests for features, predictions, and API behavior
- `apps/web/`: Next.js dashboard
- `data/`: local SQLite database and runtime artifacts

## Quickstart

### Backend

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
earnings-tone-api
```

The API starts on `http://127.0.0.1:8000` and seeds demo data automatically on first run.

Useful endpoints:

- `GET /api/v1/health`
- `GET /api/v1/companies`
- `POST /api/v1/companies/demo-seed`
- `POST /api/v1/analysis/{ticker}?refresh_live=true`
- `POST /api/v1/collect/sec/{ticker}`
- `POST /api/v1/collect/fed/speeches`
- `POST /api/v1/collect/rss?feed_url=...`
- `POST /api/v1/collect/reddit/{ticker}`
- `POST /api/v1/predictions/{ticker}/refresh`
- `GET /api/v1/predictions/{ticker}`
- `GET /api/v1/dashboard/overview`
- `GET /api/v1/backtests/demo`

### Frontend

```bash
cd apps/web
npm install
npm run dev
```

The dashboard expects the backend at `http://127.0.0.1:8000` by default.

Main workflow:

1. Start the backend.
2. Open the dashboard.
3. Enter a ticker such as `NVDA` or `JPM`.
4. The app will attempt to onboard the company, fetch recent filings/news/retail sentiment, train the ticker-specific language model, and return short-term vs long-term suggestions.

## Environment Variables

Set these in your shell or `.env`:

- `DATABASE_URL`: defaults to `sqlite:///./data/earnings_tone.db`
- `SEC_USER_AGENT`: required for polite SEC access
- `ALPHA_VANTAGE_API_KEY`: optional transcript enrichment
- `POLYGON_API_KEY`: optional Benzinga/Polygon news enrichment
- `REDDIT_USER_AGENT`: defaults to a public-read user agent
- `API_HOST`: backend host, default `127.0.0.1`
- `API_PORT`: backend port, default `8000`
- `NEXT_PUBLIC_API_BASE_URL`: frontend API base, default `http://127.0.0.1:8000`

## Design Notes

- The collectors prefer official feeds and APIs first, then public RSS, then HTML crawling.
- Long-term predictions use the most recent quarter plus trailing context, not a single quarter in isolation.
- `P/E` is only used where it makes sense. Industry templates determine relevant valuation multiples and KPI emphasis.
- Macro and catalyst features are separate layers so you can measure incremental value versus earnings-only models.

## Limits Of This MVP

- Live transcript coverage without premium vendors will be uneven.
- Reddit support is implemented via public JSON fallback, not full authenticated ingestion.
- Baseline predictions are weighted heuristics with backtest-ready interfaces; production modeling will need a larger historical dataset.

## Push to GitHub

Create a new empty repository (for example **`stock-picker`** or **`earnings-stock-analyzer`**) under your GitHub account, then from this project directory:

```bash
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
git push -u origin main
```

Use SSH instead of HTTPS if you prefer: `git@github.com:YOUR_USERNAME/YOUR_REPO_NAME.git`
