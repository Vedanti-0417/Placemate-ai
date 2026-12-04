import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export default function ProgressChart({ tests }) {
  if (tests.length === 0) {
    return <div className="card"><p className="muted">Add your first mock test to see your progress chart.</p></div>;
  }
  const data = tests.map((t) => ({
    label: `${t.taken_on} (${t.company})`,
    date: t.taken_on,
    percentage: t.percentage,
  }));
  return (
    <div className="card">
      <h2>Progress over time</h2>
      <div style={{ width: "100%", height: 260 }}>
        <ResponsiveContainer>
          <LineChart data={data} margin={{ top: 10, right: 20, bottom: 0, left: -10 }}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" fontSize={12} />
            <YAxis domain={[0, 100]} unit="%" fontSize={12} />
            <Tooltip formatter={(v) => `${v}%`} labelFormatter={(_, p) => p?.[0]?.payload.label} />
            <Line type="monotone" dataKey="percentage" stroke="#4f46e5" strokeWidth={2} dot />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
