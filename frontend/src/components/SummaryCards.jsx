const TREND_LABEL = {
  improving: "Improving",
  declining: "Declining",
  steady: "Steady",
  not_enough_data: "Add 4+ tests",
};

export default function SummaryCards({ summary }) {
  if (!summary) return null;
  const fmt = (v) => (v === null || v === undefined ? "-" : `${v}%`);
  return (
    <div className="stats">
      <div className="card stat"><span className="muted">Tests taken</span><strong>{summary.total_tests}</strong></div>
      <div className="card stat"><span className="muted">Average</span><strong>{fmt(summary.average_percentage)}</strong></div>
      <div className="card stat"><span className="muted">Best</span><strong>{fmt(summary.best_percentage)}</strong></div>
      <div className="card stat"><span className="muted">Latest</span><strong>{fmt(summary.latest_percentage)}</strong></div>
      <div className="card stat"><span className="muted">Trend</span><strong>{TREND_LABEL[summary.trend]}</strong></div>
    </div>
  );
}
