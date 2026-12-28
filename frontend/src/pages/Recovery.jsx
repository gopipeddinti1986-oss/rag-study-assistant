import AuthLayout from "../components/AuthLayout";
import PasswordField from "../components/PasswordField";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import API from "../api/api";

export default function Recovery({ reset = false }) {
  const navigate = useNavigate();
  const [token] = useState(() => new URLSearchParams(window.location.hash.slice(1)).get("token"));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const invalid = reset && !token;

  useEffect(() => {
    if (reset) window.history.replaceState(window.history.state, "", window.location.pathname);
  }, [reset]);

  async function submit(event) {
    event.preventDefault();
    const value = new FormData(event.currentTarget).get("value");
    setBusy(true);
    setError("");
    try {
      const { data } = reset
        ? await API.post("/auth/reset-password", { token, password: value })
        : await API.post("/auth/forgot-password", { email: value.trim() });
      if (reset) {
        sessionStorage.removeItem("token");
        window.dispatchEvent(new Event("session-ended"));
      }
      navigate("/login", { replace: true, state: { message: data.message } });
    } catch (err) {
      setError(err.response?.data?.detail || "Could not reach the service. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return <AuthLayout>
    <h1>{reset ? "Choose a password" : "Reset your password"}</h1>
    {invalid ? <p role="alert">This link is incomplete. Request another email.</p> :
      <form onSubmit={submit}>
        {reset ? <PasswordField name="value" /> :
          <label>Account email<input name="value" type="email" required autoComplete="email" maxLength={254} /></label>}
        {error && <div className="problem" role="alert">{error}</div>}
        <button disabled={busy} className="button-primary">{busy ? "Working…" : reset ? "Change password" : "Email a reset link"}</button>
      </form>}
    {reset && <Link to="/forgot-password">Request a new link</Link>}
    <Link to="/login">Back to sign in</Link>
  </AuthLayout>;
}
