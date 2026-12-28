import { useUI } from "../context/useUI";
import { useNavigate, useLocation } from "react-router-dom";
import { MessageCircle, Send } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import {
  askQuestionStream, createConversation, deleteConversation,
  listConversations, readMessages, updateConversation,
} from "../api/api";

function Message({ message, documents, onPreview }) {
  const mine = message.role === "user";
  return (
    <article className={`max-w-[94%] rounded-2xl px-4 py-3 text-sm leading-6 [overflow-wrap:anywhere] ${mine
      ? "self-end rounded-tr-sm bg-blue-700 text-white"
      : "self-start rounded-tl-sm border border-slate-200 bg-white text-slate-800"}`}>
      <h4 className="mb-1 text-xs font-bold">{mine ? "You" : "Study assistant"}</h4>
      <p className="whitespace-pre-wrap">{message.content}</p>
      {message.sources?.length > 0 && <details className="mt-2">
        <summary className="cursor-pointer text-xs font-semibold text-blue-700">Sources ({message.sources.length})</summary>
        {message.sources.map((source, i) => {
          const available = documents.some(doc => doc.id === source.document_id && doc.status === "ready");
          return (
            <button key={i} disabled={!available} type="button"
              onClick={() => onPreview(source.filename, source.page)}
              className="mt-2 block w-full rounded-lg bg-blue-50 p-2 text-left text-xs text-blue-800 hover:bg-blue-100 disabled:text-slate-500">
              <strong>[{source.label}] {source.filename} · p. {source.page}</strong>
              <span className="mt-1 block">{source.excerpt}</span>
              {!available && <span className="mt-1 block">Preview unavailable</span>}
            </button>
          );
        })}
      </details>}
    </article>
  );
}

async function loadPage(offset = 0, selected) {
  const page = await listConversations(offset);
  const id = selected || page.conversations[0]?.id;
  const data = id ? await readMessages(id) : { messages: [] };
  return { ...page, offset, ...data };
}

const empty = { conversations: [], messages: [], offset: 0 };

export default function ChatPanel({ documents, history, onPreview, initialId }) {
  const { confirmAction, notify } = useUI();
  const navigate = useNavigate();
  const offset = useLocation().state?.offset || 0;
  const [view, setView] = useState(empty);
  const [question, setQuestion] = useState("");
  const [edit, setEdit] = useState(null);
  const [busy, setBusy] = useState("Loading conversations…");
  const [error, setError] = useState("");
  const [draft, setDraft] = useState(null);
  const log = useRef(null);
  const scroll = useRef(true);
  const thread = view.conversation;
  const ready = documents.filter(doc => doc.status === "ready" && !doc.needs_reindex);
  const unavailable = thread?.document_id && !ready.some(doc => doc.id === thread.document_id);

  useEffect(() => {
    let active = true;
    loadPage(offset, initialId).then(page => { if (active) setView(page); })
      .catch(() => { if (active) setError("Could not load your conversations."); })
      .finally(() => { if (active) setBusy(""); });
    return () => { active = false; };
  }, [initialId, offset]);

  useEffect(() => {
    if (scroll.current && log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [view.messages, draft]);

  async function run(label, task) {
    if (busy) return;
    setError("");
    setBusy(label);
    try {
      await task();
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Unable to update this conversation.");
    } finally {
      setBusy("");
    }
  }

  function open(offset, id) {
    run("Opening conversation…", async () => {
      const page = await loadPage(offset, id);
      scroll.current = true;
      setView(page);
      setQuestion("");
      setEdit(null);
    });
  }

  function start(historyId) {
    run("Creating conversation…", async () => {
      const created = await createConversation(null, historyId);
      scroll.current = true;
      navigate("/chat/" + created.id);
      if (thread || historyId) setQuestion("");
      setEdit(null);
    });
  }

  function change(fields) {
    run("Saving changes…", async () => {
      const next = await updateConversation(thread.id, fields);
      setView(await loadPage(0, next.id));
      setEdit(null);
    });
  }

  async function remove() {
    if (!await confirmAction("Delete conversation?", "This removes the conversation and all its messages.", "Delete")) return;
    run("Deleting conversation…", async () => {
      await deleteConversation(thread.id);
      setView(empty);
      setEdit(null);
      setQuestion("");
      notify("Conversation deleted");
      if (initialId) navigate("/chat", { replace: true });
      else setView(await loadPage());
    });
  }

  function earlier() {
    run("Loading earlier messages…", async () => {
      const data = await readMessages(thread.id, view.next_before);
      const height = log.current.scrollHeight;
      scroll.current = false;
      setView({ ...view, next_before: data.next_before, messages: [...data.messages, ...view.messages] });
      requestAnimationFrame(() => {
        if (log.current) log.current.scrollTop += log.current.scrollHeight - height;
      });
    });
  }

  function send(event) {
    event.preventDefault();
    const text = question.trim();
    if (!text || unavailable) return;
    run("Writing an answer…", async () => {
      scroll.current = true;
      const current = thread || await createConversation(null);
      if (!thread) setView({ ...empty, conversations: [current], conversation: current });
      setDraft({ role: "assistant", content: "" });
      try {
        await askQuestionStream(text, {
          conversation: current,
          onToken: part => setDraft(old => ({ ...old, content: old.content + part })),
          onSources: sources => setDraft(old => ({ ...old, sources })),
        });
        setView(await loadPage(0, current.id));
        setQuestion("");
      } finally {
        setDraft(null);
      }
    });
  }

  return (
    <div className="chat-grid">
      <section className="surface-card conversations">
        <h2>History</h2>
        <div className="thread-list">
          {view.conversations.map(c => <button key={c.id} disabled={!!busy}
            aria-pressed={c.id === thread?.id} onClick={() => navigate("/chat/" + c.id, { state: { offset: view.offset } })}>
            <MessageCircle size={16} /><span className="truncate">{c.title}</span>
          </button>)}
          {!busy && !view.conversations.length && <small>No saved conversations yet.</small>}
        </div>
        {(view.offset > 0 || view.next_offset != null) && <div className="row text-sm">
          <button disabled={!!busy || !view.offset} onClick={() => open(view.offset - 10)}>Newer chats</button>
          <button disabled={!!busy || view.next_offset == null} onClick={() => open(view.next_offset)}>Older chats</button>
        </div>}
      </section>
      <section className="surface-card panel flex min-w-0 flex-col gap-3" aria-label="Study chat">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-xl font-bold text-slate-900">Study chat</h2>
        <button className="button-secondary text-sm" disabled={!!busy} onClick={() => start()}>+ New chat</button>
      </div>
      <fieldset disabled={!!busy} className="min-w-0 space-y-2 text-sm">
        {history.length > 0 && <select aria-label="Continue an earlier question" value=""
          onChange={event => start(Number(event.target.value))}
          className="w-full truncate rounded-lg border border-slate-200 p-2 text-sm">
          <option disabled value="">Continue an earlier question…</option>
          {history.map(item => <option key={item.id} value={item.id}>{item.question}</option>)}
        </select>}
        {thread && <>
          <div className="flex flex-wrap items-center gap-3">
            <strong className="min-w-0 flex-1 truncate">{thread.title}</strong>
            <button className="text-blue-700" onClick={() => setEdit(thread.title)}>Rename</button>
            <button className="text-rose-700" onClick={remove}>Delete</button>
          </div>

          {edit !== null && <form className="flex gap-2" onSubmit={e => { e.preventDefault(); change({ title: edit.trim() }); }}>
            <input aria-label="Conversation title" className="min-w-0 flex-1 rounded-lg border p-2" required maxLength={120}
              value={edit} onChange={e => setEdit(e.target.value)} />
            <button disabled={!edit.trim()} className="font-semibold text-blue-700">Save</button>
            <button type="button" onClick={() => setEdit(null)}>Cancel</button>
          </form>}
          <label className="flex items-center gap-2 text-xs text-slate-600">Sources
            <select value={thread.document_id || ""} onChange={e => change({ document_id: e.target.value || null })}
              className="min-w-0 flex-1 truncate rounded-lg bg-slate-100 p-2">
              <option value="">All indexed documents</option>
              {unavailable && <option disabled value={thread.document_id}>Document unavailable</option>}
              {ready.map(doc => <option key={doc.id} value={doc.id}>{doc.filename}</option>)}
            </select>
          </label>
        </>}
      </fieldset>
      <div ref={log} role="log" aria-label="Conversation messages"
        className="thread-log flex h-80 flex-col gap-3 overflow-auto rounded-2xl bg-slate-50 p-3">
        {view.next_before != null && <button className="text-xs font-semibold text-blue-700" disabled={!!busy} onClick={earlier}>Load earlier messages</button>}
        {!busy && !view.messages.length && <p className="m-auto max-w-xs text-center text-sm text-slate-500">
          {ready.length ? "Ask a question about your study material. Follow-ups stay in this chat." : "Index a document to start asking questions."}
        </p>}
        {view.messages.map(message => <Message key={message.id} {...{ message, documents, onPreview }} />)}
        {draft && <>
          <Message message={{ role: "user", content: question }} />
          {draft.content && <Message message={draft} documents={documents} onPreview={onPreview} />}
        </>}
      </div>
      {busy && <p role="status" className="text-sm text-blue-700">{busy}</p>}
      {unavailable && <p role="alert" className="text-sm text-amber-800">Choose another source to continue.</p>}
      {error && <div role="alert" className="rounded-xl bg-rose-50 p-3 text-sm text-rose-800">
        {error} <button className="font-semibold underline" disabled={!!busy} onClick={() => open(0)}>Reload chats</button>
      </div>}
      <form onSubmit={send} className="flex items-end gap-2">
        <textarea onKeyDown={event => {
          if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing && ready.length) {
            event.preventDefault();
            event.currentTarget.form.requestSubmit();
          }
        }} aria-label="Study question" rows={2} maxLength={4000} placeholder="Ask about your documents…"
          value={question} onChange={e => setQuestion(e.target.value)} disabled={!!busy}
          className="min-w-0 flex-1 resize-none rounded-xl border border-slate-200 p-3 text-sm" />
        <button className="button-primary disabled:opacity-50" disabled={!!busy || !question.trim() || unavailable || !ready.length}><Send size={16} />Ask</button>
      </form>
      </section>
    </div>
  );
}
