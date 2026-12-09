import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { useAuth } from "../AuthContext";
import Header from "../components/Header";
import ProgressChart from "../components/ProgressChart";
import ReminderCard from "../components/ReminderCard";
import SummaryCards from "../components/SummaryCards";
import TestForm from "../components/TestForm";
import TestList from "../components/TestList";

export default function Dashboard() {
  const { logout } = useAuth();
  const [tests, setTests] = useState([]);
  const [summary, setSummary] = useState(null);
  const [editing, setEditing] = useState(null);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      const [t, s] = await Promise.all([api.listTests(), api.summary()]);
      setTests(t);
      setSummary(s);
    } catch (err) {
      if (err.status === 401) logout(); // token expired
      else setError(err.message);
    }
  }, [logout]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const handleSubmit = async (payload) => {
    if (editing) {
      await api.updateTest(editing.id, payload);
      setEditing(null);
    } else {
      await api.createTest(payload);
    }
    await refresh();
  };

  const handleDelete = async (t) => {
    if (!window.confirm(`Delete ${t.company} test from ${t.taken_on}?`)) return;
    await api.deleteTest(t.id);
    if (editing?.id === t.id) setEditing(null);
    await refresh();
  };

  return (
    <div className="container">
      <Header />

      {error && <div className="error">{error}</div>}
      <SummaryCards summary={summary} />
      <ProgressChart tests={tests} />
      <ReminderCard />
      <TestForm onSubmit={handleSubmit} editing={editing} onCancel={() => setEditing(null)} />
      <TestList tests={tests} onEdit={(t) => { setEditing(t); window.scrollTo({ top: 0, behavior: "smooth" }); }} onDelete={handleDelete} />
    </div>
  );
}
