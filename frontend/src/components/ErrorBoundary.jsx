import { Component } from "react";

// Catches rendering crashes anywhere below it, so users see a message instead of a blank page
export default class ErrorBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error, info) {
    console.error("UI crashed:", error, info.componentStack);
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="auth-page">
        <div className="card auth-card">
          <h1>Something went wrong</h1>
          <p className="muted">The page hit an unexpected problem. Reloading usually fixes it.</p>
          <button onClick={() => window.location.reload()}>Reload page</button>
        </div>
      </div>
    );
  }
}
