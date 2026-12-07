import { NavLink } from "react-router-dom";
import { useAuth } from "../AuthContext";

// Shared top bar with navigation, used on every signed-in page
export default function Header() {
  const { user, logout } = useAuth();
  return (
    <header className="topbar">
      <div>
        <h1>PlaceMate AI</h1>
        <span className="muted">Welcome, {user.full_name}</span>
      </div>
      <nav className="nav">
        <NavLink to="/" end>Dashboard</NavLink>
        <NavLink to="/resume">Resume</NavLink>
        <NavLink to="/coach">Coach</NavLink>
        <button className="secondary" onClick={logout}>Log out</button>
      </nav>
    </header>
  );
}
