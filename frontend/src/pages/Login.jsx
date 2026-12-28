import AuthLayout from "../components/AuthLayout";
import PasswordField from "../components/PasswordField";
import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/useAuth";
import { login as loginRequest } from "../api/api";

function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleLogin(event) {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      const response = await loginRequest(email.trim(), password);
      login(response.access_token);
      navigate(location.state?.from || "/", { replace: true });
    } catch (requestError) {
      setError(requestError.response?.data?.detail || (requestError.code === "ERR_NETWORK" ? "We couldn’t reach the sign-in service. Try again in a moment." : "Could not sign in. Check your details and try again."));
    } finally {
      setLoading(false);
    }
  }

  return <AuthLayout>
    <h1>Welcome back</h1>
    <p>Sign in to your study workspace.</p>
    {location.state?.message && <p role="status">{location.state.message}</p>}
    {error && <div role="alert" className="problem">{error}</div>}
    <form onSubmit={handleLogin}>
      <label>Email address<input type="email" name="email" autoComplete="email" placeholder="you@example.com" required value={email} onChange={e => setEmail(e.target.value)} /></label>
      <PasswordField login value={password} onChange={e => setPassword(e.target.value)} />
      <Link to="/forgot-password" className="justify-self-end">Forgot password?</Link>
      <button className="button-primary" disabled={loading}>{loading ? "Signing in…" : "Sign in"}</button>
    </form>
    <p className="text-center">New here? <Link to="/signup">Create an account</Link></p>
  </AuthLayout>;
}

export default Login;
