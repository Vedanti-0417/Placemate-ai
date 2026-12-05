function scoreColor(score) {
  if (score >= 75) return "#16a34a";
  if (score >= 50) return "#d97706";
  return "#dc2626";
}

export default function ResumeResult({ result }) {
  const a = result.analysis;
  const color = scoreColor(a.score);
  return (
    <div className="card">
      <div className="result-head">
        <div className="score-ring" style={{ borderColor: color, color }}>
          <strong>{a.score}</strong>
          <span>/ 100</span>
        </div>
        <div>
          <h2>{result.filename}</h2>
          <p className="muted">
            {result.target_role ? `Target role: ${result.target_role} - ` : ""}
            <span className={`badge ${a.source}`}>{a.source === "ai" ? "AI review" : "Rule-based review"}</span>
          </p>
          {a.summary && <p>{a.summary}</p>}
        </div>
      </div>

      {a.notice && <div className="notice">{a.notice}</div>}

      <div className="two-col">
        <div>
          <h3>Strengths</h3>
          {a.strengths.length ? <ul>{a.strengths.map((s, i) => <li key={i}>{s}</li>)}</ul> : <p className="muted">None found yet.</p>}
        </div>
        <div>
          <h3>Improvements</h3>
          {a.improvements.length ? <ul>{a.improvements.map((s, i) => <li key={i}>{s}</li>)}</ul> : <p className="muted">Nothing major.</p>}
        </div>
      </div>

      {a.missing_keywords.length > 0 && (
        <>
          <h3>Keywords to consider (only add what you truly know)</h3>
          <div className="chips">
            {a.missing_keywords.map((k) => <span key={k} className="chip">{k}</span>)}
          </div>
        </>
      )}
    </div>
  );
}
