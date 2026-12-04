import { useEffect, useState } from "react";

const today = () => new Date().toISOString().slice(0, 10);
const EMPTY = { company: "", test_type: "company", score: "", max_score: "", taken_on: today(), notes: "" };

// Used for both "add" and "edit": pass `editing` to prefill and change the button
export default function TestForm({ onSubmit, editing, onCancel }) {
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setForm(editing ? { ...editing, notes: editing.notes || "" } : EMPTY);
    setError("");
  }, [editing]);

  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    const score = Number(form.score);
    const max = Number(form.max_score);
    if (score > max) {
      setError("Score cannot be greater than max score");
      return;
    }
    setBusy(true);
    try {
      await onSubmit({
        company: form.company.trim(),
        test_type: form.test_type,
        score,
        max_score: max,
        taken_on: form.taken_on,
        notes: form.notes.trim() || null,
      });
      if (!editing) setForm(EMPTY);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card" onSubmit={submit}>
      <h2>{editing ? "Edit test" : "Add mock test"}</h2>
      {error && <div className="error">{error}</div>}
      <div className="grid">
        <div>
          <label>Company / Test name</label>
          <input value={form.company} onChange={set("company")} required maxLength={100} placeholder="e.g. TCS NQT" />
        </div>
        <div>
          <label>Type</label>
          <select value={form.test_type} onChange={set("test_type")}>
            <option value="company">Company test</option>
            <option value="ai_mock">AI mock</option>
          </select>
        </div>
        <div>
          <label>Score</label>
          <input type="number" min="0" step="any" value={form.score} onChange={set("score")} required />
        </div>
        <div>
          <label>Max score</label>
          <input type="number" min="1" step="any" value={form.max_score} onChange={set("max_score")} required />
        </div>
        <div>
          <label>Date</label>
          <input type="date" value={form.taken_on} onChange={set("taken_on")} required />
        </div>
      </div>
      <label>Notes (optional)</label>
      <textarea rows={2} value={form.notes} onChange={set("notes")} maxLength={1000} />
      <div className="row">
        <button disabled={busy}>{busy ? "Saving..." : editing ? "Update" : "Add test"}</button>
        {editing && <button type="button" className="secondary" onClick={onCancel}>Cancel</button>}
      </div>
    </form>
  );
}
