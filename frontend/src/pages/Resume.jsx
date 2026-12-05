import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useAuth } from "../AuthContext";
import Header from "../components/Header";
import ResumeResult from "../components/ResumeResult";

const MAX_MB = 5;

export default function Resume() {
  const { logout } = useAuth();
  const fileRef = useRef(null);
  const [file, setFile] = useState(null);
  const [role, setRole] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);

  const loadHistory = useCallback(async () => {
    try {
      setHistory(await api.listResumes());
    } catch (err) {
      if (err.status === 401) logout();
    }
  }, [logout]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const onFileChange = (e) => {
    const f = e.target.files[0];
    setError("");
    if (f && !f.name.toLowerCase().endsWith(".pdf")) {
      setError("Please choose a PDF file.");
      setFile(null);
      return;
    }
    if (f && f.size > MAX_MB * 1024 * 1024) {
      setError(`File is larger than ${MAX_MB} MB.`);
      setFile(null);
      return;
    }
    setFile(f || null);
  };

  const submit = async (e) => {
    e.preventDefault();
    if (!file) {
      setError("Choose a PDF resume first.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const res = await api.analyzeResume(file, role.trim());
      setResult(res);
      setFile(null);
      if (fileRef.current) fileRef.current.value = "";
      await loadHistory();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const open = async (id) => {
    try {
      setResult(await api.getResume(id));
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setError(err.message);
    }
  };

  const remove = async (item) => {
    if (!window.confirm(`Delete analysis of ${item.filename}?`)) return;
    await api.deleteResume(item.id);
    if (result?.id === item.id) setResult(null);
    await loadHistory();
  };

  return (
    <div className="container">
      <Header />

      <form className="card" onSubmit={submit}>
        <h2>Resume analyzer</h2>
        <p className="muted">
          Upload a text-based PDF. Your resume text is sent to an AI service for review and is not stored; only the feedback is saved.
        </p>
        {error && <div className="error">{error}</div>}
        <div className="grid">
          <div>
            <label>Resume (PDF, max {MAX_MB} MB)</label>
            <input ref={fileRef} type="file" accept="application/pdf,.pdf" onChange={onFileChange} />
          </div>
          <div>
            <label>Target role (optional)</label>
            <input value={role} onChange={(e) => setRole(e.target.value)} maxLength={100} placeholder="e.g. Backend Developer" />
          </div>
        </div>
        <button disabled={busy || !file}>{busy ? "Analyzing... (can take up to a minute)" : "Analyze resume"}</button>
      </form>

      {result && <ResumeResult result={result} />}

      {history.length > 0 && (
        <div className="card">
          <h2>Past analyses</h2>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>File</th><th>Role</th><th>Score</th><th></th></tr></thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.id}>
                    <td>{new Date(h.created_at).toLocaleDateString()}</td>
                    <td>{h.filename}</td>
                    <td>{h.target_role || "-"}</td>
                    <td><strong>{h.ai_score}</strong></td>
                    <td className="actions">
                      <button className="link" onClick={() => open(h.id)}>View</button>
                      <button className="link danger" onClick={() => remove(h)}>Delete</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
