import { fallbackAnalysis, getDashboardOverview } from "../lib/api";
import { TickerWorkbench } from "./ticker-workbench";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  const initialAnalysis = fallbackAnalysis;
  const marketOverview = await getDashboardOverview();

  return (
    <main className="page-shell">
      <header className="app-topbar" aria-label="Product">
        <span className="app-brand">Earnings Tone Intelligence</span>
        <span className="app-tagline">Local API · Document + ML overlay</span>
      </header>
      <TickerWorkbench initialAnalysis={initialAnalysis} marketOverview={marketOverview} />
    </main>
  );
}
