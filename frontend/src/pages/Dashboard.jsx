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

  const refresh = useCallback(async () => {
    try {
      const [nextDocuments, nextHistory] = await Promise.all([getDocuments(), getChatHistory()]);
      setDocuments(nextDocuments);
      setHistory(nextHistory);
      setError("");
    } catch (requestError) {
      setError(requestError.response?.data?.detail || "Could not load your study workspace.");
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  useEffect(() => {
    getProfile().then(setProfile).catch(() => setError("Could not load your profile."));
  }, []);

  useEffect(() => () => {
    if (preview?.url) URL.revokeObjectURL(preview.url);
  }, [preview]);

  async function openPreview(filename, page = 1) {
    try {
      const file = await getDocumentFile(filename);
      setPreview({ url: URL.createObjectURL(file), filename, page });
    } catch (requestError) {
      setError(requestError.response?.data?.detail || "Could not open this PDF.");
    }
  }

  async function removeDocument(filename) {
    if (!window.confirm(`Delete ${filename}?`)) return;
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
      <main className="p-4 sm:p-6 max-w-7xl mx-auto space-y-6">
        {error && <p role="alert" className="rounded-lg bg-red-50 text-red-700 p-3">{error}</p>}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <UploadPanel onUploaded={refresh} />
          <ChatPanel onAsked={refresh} onPreview={openPreview} />
        </div>
        <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="rounded-xl bg-white p-6 shadow-lg">
            <h2 className="text-xl font-semibold mb-4">Your documents</h2>
            {documents.length === 0 ? <p className="text-gray-500">Upload a PDF to get started.</p> : <ul className="divide-y">
              {documents.map((document) => <li key={document.filename} className="flex items-center justify-between gap-4 py-3">
                <div className="min-w-0"><p className="truncate font-medium">{document.filename}</p><p className="text-sm text-gray-500">{document.chunks} text sections</p></div>
                <div className="flex shrink-0 gap-3">
                  <button onClick={() => openPreview(document.filename)} className="text-sm text-blue-700 hover:underline">Preview</button>
                  <button onClick={() => removeDocument(document.filename)} className="text-sm text-red-600 hover:underline">Delete</button>
                </div>
              </li>)}
            </ul>}
          </div>
          <div className="rounded-xl bg-white p-6 shadow-lg">
            <h2 className="text-xl font-semibold mb-4">Recent questions</h2>
            {history.length === 0 ? <p className="text-gray-500">Your questions and answers will appear here.</p> : <ul className="space-y-4 max-h-80 overflow-y-auto">
              {history.map((item) => <li key={item.id} className="border-b pb-3"><p className="font-medium">{item.question}</p><p className="text-sm text-gray-600 mt-1 line-clamp-3">{item.answer}</p><time className="text-xs text-gray-400">{new Date(item.created_at).toLocaleString()}</time></li>)}
            </ul>}
          </div>
        </section>
        <section className="rounded-xl bg-white p-6 shadow-lg">
          <h2 className="text-xl font-semibold mb-2">Your profile</h2>
          {profile ? <div className="text-gray-600"><p className="font-medium text-gray-900">{profile.name}</p><p>{profile.email}</p><p className="text-sm mt-1">Member since {profile.created_at ? new Date(profile.created_at).toLocaleDateString() : "—"}</p></div> : <p className="text-gray-500">Loading profile…</p>}
        </section>
      </main>
      {preview && <div role="dialog" aria-modal="true" aria-label={`Preview ${preview.filename}`} className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-3 sm:p-6">
        <section className="flex h-full w-full max-w-6xl flex-col overflow-hidden rounded-xl bg-white">
          <header className="flex items-center justify-between gap-4 border-b px-4 py-3">
            <h2 className="truncate font-semibold">{preview.filename} — page {preview.page}</h2>
            <button onClick={() => setPreview(null)} className="rounded-lg bg-gray-100 px-3 py-2 hover:bg-gray-200">Close</button>
          </header>
          <iframe title={`PDF preview: ${preview.filename}`} src={`${preview.url}#page=${preview.page}`} className="min-h-0 flex-1" />
        </section>
      </div>}
    </MainLayout>
  );
}

export default Dashboard;
