import AuthLayout from "../components/AuthLayout";
import PasswordField from "../components/PasswordField";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { signup as signupRequest } from "../api/api";

function Signup() {
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSignup(event) {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      await signupRequest({ name: name.trim(), email: email.trim(), password });
      navigate("/login", { replace: true, state: { message: "Your account is ready. Sign in to continue." } });
    } catch (requestError) {
      setError(requestError.response?.data?.detail || (requestError.code === "ERR_NETWORK" ? "We couldn’t reach the sign-up service. Try again in a moment." : "Could not create your account. Please try again."));
    } finally {
      setLoading(false);
    }
  }

  return <AuthLayout>
    <h1>Create your account</h1>
    <p>Save your documents, conversations, and progress.</p>
    {error && <div role="alert" className="problem">{error}</div>}
    <form onSubmit={handleSignup}>
      <label>Full name<input autoComplete="name" minLength={3} maxLength={50} required value={name} onChange={e => setName(e.target.value)} /></label>
      <label>Email address<input type="email" name="email" autoComplete="email" placeholder="you@example.com" required value={email} onChange={e => setEmail(e.target.value)} /></label>
      <PasswordField  value={password} onChange={e => setPassword(e.target.value)} />
      <button className="button-primary" disabled={loading}>{loading ? "Creating account…" : "Create account"}</button>
    </form>
    <p className="text-center">Already registered? <Link to="/login">Sign in</Link></p>
  </AuthLayout>;
}

export default Signup;
