import { useEffect, useState } from "react";
import { api } from "../api";

export default function ReminderCard() {
  const [settings, setSettings] = useState(null);
  const [saved, setSaved] = useState(false);
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.getReminder().then(setSettings).catch((e) => setError(e.message));
  }, []);

  if (!settings) return error ? <div className="error">{error}</div> : null;

  const change = (patch) => {
    setSettings({ ...settings, ...patch });
    setSaved(false);
  };

  const save = async () => {
    setBusy(true);
    setError("");
    try {
      const res = await api.saveReminder({ frequency: settings.frequency, is_active: settings.is_active });
      setSettings(res);
      setSaved(true);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const showPreview = async () => {
    setError("");
    try {
      setPreview(await api.previewReminder());
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <div className="card">
      <h2>Prep reminders</h2>
      <p className="muted">
        Get a short progress email on a schedule. Emails are sent by an automation (n8n) to the address you registered with.
      </p>
      {error && <div className="error">{error}</div>}
      <div className="row reminder-row">
        <label className="check">
          <input
            type="checkbox"
            checked={settings.is_active}
            onChange={(e) => change({ is_active: e.target.checked })}
          />
          Email me reminders
        </label>
        <select value={settings.frequency} onChange={(e) => change({ frequency: e.target.value })} aria-label="Frequency">
          <option value="daily">Daily</option>
          <option value="weekly">Weekly</option>
        </select>
        <button onClick={save} disabled={busy}>{busy ? "Saving..." : "Save"}</button>
        <button className="secondary" onClick={showPreview}>Preview email</button>
      </div>
      {saved && <p className="ok">Saved.</p>}
      {settings.last_sent_at && (
        <p className="muted">Last sent: {new Date(settings.last_sent_at).toLocaleString()}</p>
      )}
      {preview && (
        <div className="preview">
          <strong>{preview.subject}</strong>
          <pre>{preview.body}</pre>
        </div>
      )}
    </div>
  );
}
