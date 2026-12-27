import { useState } from "react";
import { askQuestionStream } from "../api/api";

function ChatPanel({ onAsked, onPreview }) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("Upload a text-based PDF, then ask a focused question about what you’re studying.");
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSend(event) {
    event?.preventDefault();
    if (!question.trim() || loading) return;
    setLoading(true);
    setError("");
    setAnswer("");
    setSources([]);
    try {
      await askQuestionStream(question.trim(), {
        onToken: (token) => setAnswer((current) => current + token),
        onSources: setSources,
      });
      setQuestion("");
      onAsked?.();
    } catch (requestError) {
      setError(requestError.message || "Could not get an answer. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="surface-card flex min-h-[390px] flex-col p-5 sm:p-7" aria-labelledby="chat-title">
      <div className="mb-5 flex items-center gap-3">
        <span className="icon-tile" aria-hidden="true">✦</span>
        <div>
          <h2 id="chat-title" className="text-xl font-bold tracking-tight text-slate-900">Study chat</h2>
          <p className="mt-0.5 text-sm text-slate-500">Answers are grounded in your uploaded documents.</p>
        </div>
      </div>
      <div className="flex min-h-48 flex-1 flex-col gap-4 overflow-y-auto rounded-2xl bg-slate-50 p-4 sm:p-5" aria-live="polite" aria-busy={loading}>
        {!answer && !loading && !error && <p className="text-sm text-slate-500">Your answer will appear here.</p>}
        {answer && <div className="max-w-full self-start rounded-2xl rounded-tl-md border border-blue-100 bg-white px-4 py-3 text-[.95rem] leading-7 text-slate-700 shadow-sm"><p className="whitespace-pre-wrap">{answer}</p></div>}
        {loading && <div className="flex items-center gap-2 self-start text-sm font-medium text-blue-700"><span className="h-2 w-2 animate-pulse rounded-full bg-blue-600" /> Writing your answer…</div>}
        {error && <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</p>}
        {sources.length > 0 && <div className="self-start rounded-xl border border-slate-200 bg-white p-3">
          <p className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">Sources</p>
          <div className="flex flex-wrap gap-2">{sources.map((source, index) => <button key={`${source.filename}-${source.page}-${index}`} type="button" onClick={() => onPreview?.(source.filename, source.page)} className="rounded-lg bg-blue-50 px-3 py-1.5 text-left text-xs font-semibold text-blue-700 hover:bg-blue-100">{source.filename} · p. {source.page}</button>)}</div>
        </div>}
      </div>
      <form onSubmit={handleSend} className="mt-4 flex items-end gap-2">
        <label className="sr-only" htmlFor="study-question">Your question</label>
        <textarea id="study-question" rows="1" placeholder="Ask a question about your documents…" value={question} onChange={(event) => setQuestion(event.target.value)} disabled={loading} className="min-h-12 min-w-0 flex-1 resize-y rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-800 placeholder:text-slate-400 focus:border-blue-400 focus:outline-none focus:ring-4 focus:ring-blue-100 disabled:bg-slate-50" />
        <button type="submit" disabled={loading || !question.trim()} className="button-primary min-w-20 disabled:cursor-not-allowed disabled:opacity-50">{loading ? "Wait…" : "Ask"}</button>
      </form>
      <p className="mt-2 text-xs text-slate-400">Press the Ask button to search your documents.</p>
    </section>
  );
}

export default ChatPanel;
