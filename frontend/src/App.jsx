import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./AuthContext";
import ServerBanner from "./components/ServerBanner";
import Coach from "./pages/Coach";
import Dashboard from "./pages/Dashboard";
import Login from "./pages/Login";
import Resume from "./pages/Resume";
import Register from "./pages/Register";

// Redirects to /login when not signed in
function Protected({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <p className="center">Loading...</p>;
  return user ? children : <Navigate to="/login" replace />;
}

// Redirects to dashboard when already signed in
function PublicOnly({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <p className="center">Loading...</p>;
  return user ? <Navigate to="/" replace /> : children;
}

export default function App() {
  return (
    <>
    <ServerBanner />
    <Routes>
      <Route path="/" element={<Protected><Dashboard /></Protected>} />
      <Route path="/coach" element={<Protected><Coach /></Protected>} />
      <Route path="/resume" element={<Protected><Resume /></Protected>} />
      <Route path="/login" element={<PublicOnly><Login /></PublicOnly>} />
      <Route path="/register" element={<PublicOnly><Register /></PublicOnly>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    </>
  );
}
