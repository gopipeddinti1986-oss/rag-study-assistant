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
      navigate("/", { replace: true });
    } catch (requestError) {
      setError(requestError.response?.data?.detail || (requestError.code === "ERR_NETWORK" ? "We couldn’t reach the sign-in service. Try again in a moment." : "Could not sign in. Check your details and try again."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-slate-950 px-4 py-10">
      <div className="pointer-events-none absolute -left-32 -top-40 h-96 w-96 rounded-full bg-blue-600/30 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-40 -right-24 h-96 w-96 rounded-full bg-cyan-500/20 blur-3xl" />
      <section className="surface-card relative grid w-full max-w-5xl overflow-hidden md:grid-cols-[1.05fr_.95fr]">
        <aside className="hidden flex-col justify-between bg-gradient-to-br from-blue-700 via-blue-600 to-indigo-700 p-10 text-white md:flex">
          <div><div className="mb-10 grid h-12 w-12 place-items-center rounded-2xl bg-white/15 text-2xl">✦</div><p className="text-sm font-semibold uppercase tracking-[.2em] text-blue-100">Your learning space</p><h1 className="mt-4 max-w-sm text-4xl font-bold leading-tight">Make every document easier to understand.</h1><p className="mt-5 max-w-sm leading-7 text-blue-100">Bring your course notes and study material together, then ask focused questions.</p></div>
          <p className="text-sm text-blue-100">RAG Study Assistant</p>
        </aside>
        <form onSubmit={handleLogin} className="p-7 sm:p-10 md:p-12">
          <div className="mb-8 md:hidden"><span className="icon-tile">✦</span><h1 className="mt-4 text-2xl font-bold text-slate-900">RAG Study Assistant</h1></div>
          <p className="text-sm font-semibold text-blue-700">Welcome back</p>
          <h2 className="mt-2 text-3xl font-bold tracking-tight text-slate-950">Sign in</h2>
          <p className="mt-2 text-sm text-slate-500">Continue where your studying left off.</p>
          {location.state?.message && <p role="status" className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{location.state.message}</p>}
          {error && <p role="alert" className="mt-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</p>}
          <div className="mt-7 space-y-5">
            <div><label htmlFor="login-email" className="mb-2 block text-sm font-semibold text-slate-700">Email</label><input id="login-email" name="email" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" className="w-full rounded-xl border border-slate-200 px-4 py-3 text-slate-900 placeholder:text-slate-400 focus:border-blue-400 focus:outline-none focus:ring-4 focus:ring-blue-100" /></div>
            <div><label htmlFor="login-password" className="mb-2 block text-sm font-semibold text-slate-700">Password</label><input id="login-password" name="password" type="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" className="w-full rounded-xl border border-slate-200 px-4 py-3 text-slate-900 placeholder:text-slate-400 focus:border-blue-400 focus:outline-none focus:ring-4 focus:ring-blue-100" /></div>
          </div>
          <button type="submit" disabled={loading} className="button-primary mt-7 w-full disabled:opacity-60">{loading ? "Signing in…" : "Sign in"}</button>
          <p className="mt-6 text-center text-sm text-slate-500">New to the workspace? <Link to="/signup" className="font-semibold text-blue-700 hover:text-blue-800">Create an account</Link></p>
        </form>
      </section>
    </main>
  );
}

export default Login;
