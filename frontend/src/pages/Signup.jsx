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

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-slate-950 px-4 py-10">
      <div className="pointer-events-none absolute -left-32 -top-40 h-96 w-96 rounded-full bg-blue-600/30 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-40 -right-24 h-96 w-96 rounded-full bg-cyan-500/20 blur-3xl" />
      <section className="surface-card relative grid w-full max-w-5xl overflow-hidden md:grid-cols-[1.05fr_.95fr]">
        <aside className="hidden flex-col justify-between bg-gradient-to-br from-blue-700 via-blue-600 to-indigo-700 p-10 text-white md:flex">
          <div><div className="mb-10 grid h-12 w-12 place-items-center rounded-2xl bg-white/15 text-2xl">✦</div><p className="text-sm font-semibold uppercase tracking-[.2em] text-blue-100">Study with clarity</p><h1 className="mt-4 max-w-sm text-4xl font-bold leading-tight">A calmer way to work through your notes.</h1><p className="mt-5 max-w-sm leading-7 text-blue-100">Upload a document, ask a question, and follow the answer back to its source.</p></div>
          <p className="text-sm text-blue-100">RAG Study Assistant</p>
        </aside>
        <form onSubmit={handleSignup} className="p-7 sm:p-10 md:p-12">
          <div className="mb-8 md:hidden"><span className="icon-tile">✦</span><h1 className="mt-4 text-2xl font-bold text-slate-900">RAG Study Assistant</h1></div>
          <p className="text-sm font-semibold text-blue-700">Start your workspace</p>
          <h2 className="mt-2 text-3xl font-bold tracking-tight text-slate-950">Create your account</h2>
          <p className="mt-2 text-sm text-slate-500">Your documents and study history stay tied to your account.</p>
          {error && <p role="alert" className="mt-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</p>}
          <div className="mt-7 space-y-5">
            <div><label htmlFor="signup-name" className="mb-2 block text-sm font-semibold text-slate-700">Full name</label><input id="signup-name" name="name" type="text" autoComplete="name" minLength="3" maxLength="50" required value={name} onChange={(event) => setName(event.target.value)} placeholder="Your name" className="w-full rounded-xl border border-slate-200 px-4 py-3 text-slate-900 placeholder:text-slate-400 focus:border-blue-400 focus:outline-none focus:ring-4 focus:ring-blue-100" /></div>
            <div><label htmlFor="signup-email" className="mb-2 block text-sm font-semibold text-slate-700">Email</label><input id="signup-email" name="email" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" className="w-full rounded-xl border border-slate-200 px-4 py-3 text-slate-900 placeholder:text-slate-400 focus:border-blue-400 focus:outline-none focus:ring-4 focus:ring-blue-100" /></div>
            <div><label htmlFor="signup-password" className="mb-2 block text-sm font-semibold text-slate-700">Password</label><input id="signup-password" name="password" type="password" autoComplete="new-password" minLength="8" maxLength="100" required value={password} onChange={(event) => setPassword(event.target.value)} placeholder="At least 8 characters" className="w-full rounded-xl border border-slate-200 px-4 py-3 text-slate-900 placeholder:text-slate-400 focus:border-blue-400 focus:outline-none focus:ring-4 focus:ring-blue-100" /></div>
          </div>
          <button type="submit" disabled={loading} className="button-primary mt-7 w-full disabled:opacity-60">{loading ? "Creating account…" : "Create account"}</button>
          <p className="mt-6 text-center text-sm text-slate-500">Already have an account? <Link to="/login" className="font-semibold text-blue-700 hover:text-blue-800">Sign in</Link></p>
        </form>
      </section>
    </main>
  );
}

export default Signup;
