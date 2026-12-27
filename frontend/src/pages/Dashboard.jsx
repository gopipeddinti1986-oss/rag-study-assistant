import { useCallback, useEffect, useState } from "react";
import MainLayout from "../layout/MainLayout";
import Header from "../components/Header";
import UploadPanel from "../components/UploadPanel";
import ChatPanel from "../components/ChatPanel";
import { deleteDocument, getChatHistory, getDocuments, getDocumentFile, getProfile } from "../api/api";

function Dashboard() {
  const [documents, setDocuments] = useState([]);
  const [history, setHistory] = useState([]);
  const [profile, setProfile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const [nextDocuments, nextHistory] = await Promise.all([getDocuments(), getChatHistory()]);
      setDocuments(nextDocuments);
      setHistory(nextHistory);
      setError("");
    } catch (requestError) {
      setError(requestError.response?.data?.detail || "Could not load your study workspace.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    async function loadDashboard() {
      try {
        const [nextDocuments, nextHistory] = await Promise.all([getDocuments(), getChatHistory()]);
        if (active) {
          setDocuments(nextDocuments);
          setHistory(nextHistory);
          setError("");
        }
      } catch (requestError) {
        if (active) setError(requestError.response?.data?.detail || "Could not load your study workspace.");
      } finally {
        if (active) setLoading(false);
      }
    }
    loadDashboard();
    return () => { active = false; };
  }, []);
  useEffect(() => { getProfile().then(setProfile).catch(() => setError("Could not load your account details.")); }, []);
  useEffect(() => () => { if (preview?.url) URL.revokeObjectURL(preview.url); }, [preview]);

  async function openPreview(filename, page = 1) {
    try {
      const file = await getDocumentFile(filename);
      setPreview({ url: URL.createObjectURL(file), filename, page });
    } catch (requestError) {
      setError(requestError.response?.data?.detail || "Could not open this PDF.");
    }
  }

  async function removeDocument(filename) {
    if (!window.confirm(`Delete ${filename}? This also removes its indexed sections.`)) return;
    try {
      await deleteDocument(filename);
      await refresh();
    } catch (requestError) {
      setError(requestError.response?.data?.detail || "Could not delete the document.");
    }
  }

  return (
    <MainLayout>
      <Header />
      <main className="mx-auto max-w-7xl space-y-5 px-4 py-6 sm:space-y-6 sm:px-6 sm:py-8">
        <div className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-sm font-semibold text-blue-700">Study dashboard</p><h2 className="mt-1 text-2xl font-bold tracking-tight text-slate-950 sm:text-3xl">Your learning, organized.</h2></div><p className="max-w-md text-sm text-slate-500">Upload notes, then ask questions grounded in what you’re studying.</p></div>
        {error && <div role="alert" className="flex items-center justify-between gap-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"><span>{error}</span><button type="button" onClick={refresh} className="shrink-0 font-semibold underline">Retry</button></div>}
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2"><UploadPanel onUploaded={refresh} /><ChatPanel onAsked={refresh} onPreview={openPreview} /></div>
        <section className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <div className="surface-card p-5 sm:p-6">
            <div className="mb-4 flex items-center justify-between"><h2 className="text-lg font-bold text-slate-900">Your documents</h2><span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-600">{documents.length}</span></div>
            {loading ? <p className="animate-pulse text-sm text-slate-400">Loading documents…</p> : documents.length === 0 ? <div className="rounded-xl bg-slate-50 px-4 py-5 text-sm text-slate-500">Your library is empty. Upload your first PDF above to get started.</div> : <ul className="divide-y divide-slate-100">{documents.map((document) => <li key={document.filename} className="flex items-center justify-between gap-4 py-3"><div className="min-w-0"><p className="truncate font-semibold text-slate-800">{document.filename}</p><p className="text-xs text-slate-500">{document.chunks} indexed sections</p></div><div className="flex shrink-0 gap-3"><button type="button" onClick={() => openPreview(document.filename)} className="text-sm font-semibold text-blue-700 hover:underline">Preview</button><button type="button" onClick={() => removeDocument(document.filename)} className="text-sm font-semibold text-rose-700 hover:underline">Delete</button></div></li>)}</ul>}
          </div>
          <div className="surface-card p-5 sm:p-6">
            <h2 className="mb-4 text-lg font-bold text-slate-900">Recent questions</h2>
            {loading ? <p className="animate-pulse text-sm text-slate-400">Loading study history…</p> : history.length === 0 ? <div className="rounded-xl bg-slate-50 px-4 py-5 text-sm text-slate-500">Questions and answers will appear here after your first chat.</div> : <ul className="max-h-80 space-y-4 overflow-y-auto">{history.map((item) => <li key={item.id} className="border-b border-slate-100 pb-3"><p className="font-semibold text-slate-800">{item.question}</p><p className="mt-1 line-clamp-3 text-sm leading-6 text-slate-600">{item.answer}</p><time className="text-xs text-slate-400">{new Date(item.created_at).toLocaleString()}</time></li>)}</ul>}
          </div>
        </section>
        <section className="surface-card p-5 sm:p-6"><h2 className="mb-3 text-lg font-bold text-slate-900">Account</h2>{profile ? <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-600"><p className="font-semibold text-slate-900">{profile.name}</p><span aria-hidden="true">·</span><p>{profile.email}</p>{profile.created_at && <><span aria-hidden="true">·</span><p>Member since {new Date(profile.created_at).toLocaleDateString()}</p></>}</div> : <p className="text-sm text-slate-500">Loading account…</p>}</section>
      </main>
      {preview && <div role="dialog" aria-modal="true" aria-label={`Preview ${preview.filename}`} className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-3 backdrop-blur-sm sm:p-6"><section className="flex h-full w-full max-w-6xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl"><header className="flex items-center justify-between gap-4 border-b border-slate-100 px-4 py-3"><h2 className="truncate font-semibold text-slate-900">{preview.filename} · page {preview.page}</h2><button type="button" onClick={() => setPreview(null)} className="button-secondary min-h-9 px-3 text-sm">Close</button></header><iframe title={`PDF preview: ${preview.filename}`} src={`${preview.url}#page=${preview.page}`} className="min-h-0 flex-1" /></section></div>}
    </MainLayout>
  );
}

export default Dashboard;
