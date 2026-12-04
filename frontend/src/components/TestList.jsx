export default function TestList({ tests, onEdit, onDelete }) {
  if (tests.length === 0) return null;
  // newest first for reading
  const rows = [...tests].reverse();
  return (
    <div className="card">
      <h2>Your tests</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr><th>Date</th><th>Company</th><th>Type</th><th>Score</th><th>%</th><th></th></tr>
          </thead>
          <tbody>
            {rows.map((t) => (
              <tr key={t.id}>
                <td>{t.taken_on}</td>
                <td>{t.company}</td>
                <td>{t.test_type === "ai_mock" ? "AI mock" : "Company"}</td>
                <td>{t.score} / {t.max_score}</td>
                <td><strong>{t.percentage}%</strong></td>
                <td className="actions">
                  <button className="link" onClick={() => onEdit(t)}>Edit</button>
                  <button className="link danger" onClick={() => onDelete(t)}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
