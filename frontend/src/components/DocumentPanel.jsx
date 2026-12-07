import { useRef, useState } from "react";
import { api } from "../api";

const MAX_MB = 5;

export default function DocumentPanel({ documents, onChanged }) {
  const fileRef = useRef(null);
  const [file, setFile] = useState(null);
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  const onFile = (e) => {
    const f = e.target.files[0];
    setError("");
    if (f && !/\.(pdf|txt|md)$/i.test(f.name)) {
      setError("Supported types: PDF, TXT, MD");
      setFile(null);
      return;
    }
    if (f && f.size > MAX_MB * 1024 * 1024) {
      setError(`File is larger than ${MAX_MB} MB`);
      setFile(null);
      return;
    }
    setFile(f || null);
  };

  const upload = async (e) => {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setError("");
    setInfo("");
    try {
      const doc = await api.uploadDocument(file, title.trim());
      setInfo(`Indexed ${doc.chunk_count} chunks (${doc.indexing === "vector" ? "meaning-based" : "keyword"} search).`);
      setFile(null);
      setTitle("");
      if (fileRef.current) fileRef.current.value = "";
      await onChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const remove = async (d) => {
    if (!window.confirm(`Delete "${d.title}"?`)) return;
    await api.deleteDocument(d.id);
    await onChanged();
  };

  return (
    <div className="card">
      <h2>Your study notes</h2>
      <p className="muted">Upload PDF, TXT or MD notes. The coach answers from them.</p>
      {error && <div className="error">{error}</div>}
      {info && <div className="success">{info}</div>}
      <form onSubmit={upload}>
        <input ref={fileRef} type="file" accept=".pdf,.txt,.md" onChange={onFile} />
        <label>Title (optional)</label>
        <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} placeholder="e.g. DBMS notes" />
        <button disabled={busy || !file}>{busy ? "Indexing..." : "Upload"}</button>
      </form>

      {documents.length > 0 && (
        <ul className="doc-list">
          {documents.map((d) => (
            <li key={d.id}>
              <div>
                <strong>{d.title}</strong>
                <div className="muted">{d.chunk_count} chunks</div>
              </div>
              <button className="link danger" onClick={() => remove(d)}>Delete</button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
