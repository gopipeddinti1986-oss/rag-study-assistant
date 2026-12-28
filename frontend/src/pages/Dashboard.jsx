import { useEffect, useState } from "react";
import { Navigate, Route, Routes, useNavigate, useParams } from "react-router-dom";
import MainLayout from "../layout/MainLayout";
import UploadPanel from "../components/UploadPanel";
import ChatPanel from "../components/ChatPanel";
import LearningTools from "../components/LearningTools";
import { Dialog, Failure, Loading, PageTitle } from "../components/Elements";
import { useUI } from "../context/useUI";
import { retryDocument, deleteDocument, getChatHistory, getDocuments, getDocumentFile, getProfile } from "../api/api";
import Overview from "./Overview";
import { Library, DocumentDetail } from "./Library";
import Settings from "./Settings";
import Analytics from "./Analytics";

function Preview({ filename, page, pages, close, show }) {
  const [file, setFile] = useState(null);
  useEffect(() => {
    let active = true;
    let url;
    getDocumentFile(filename, page).then(async blob => {
      if (!active) return;
      if (blob.type.startsWith("text/plain")) {
        const text = await blob.text();
        if (active) setFile({ text });
      } else {
        url = URL.createObjectURL(blob);
        setFile({ url });
      }
    }).catch(() => { if (active) setFile(false); });
    return () => { active = false; if (url) URL.revokeObjectURL(url); };
  }, [filename, page]);
  return <Dialog title={filename} className="preview" close={close}>
    {file === null ? <Loading>Opening preview…</Loading> : !file ? <Failure>Could not open this file.</Failure> :
      file.url ? <iframe title={filename} src={file.url + "#page=" + page} /> :
      <><pre>{file.text}</pre><div className="row">
        <button className="button-secondary" disabled={page === 1} onClick={() => show(filename, page - 1)}>Previous</button>
        {page} / {pages}
        <button className="button-secondary" disabled={page >= pages} onClick={() => show(filename, page + 1)}>Next</button>
      </div></>}
  </Dialog>;
}

function Chat({ documents, preview }) {
  const { id } = useParams();
  const [history, setHistory] = useState([]);
  useEffect(() => {
    let active = true;
    getChatHistory().then(items => { if (active) setHistory(items); })
      .catch(() => { if (active) setHistory(null); });
    return () => { active = false; };
  }, []);
  return <>
    <PageTitle title="AI Chat" hint="Ask about your sources and follow citations back to the original text." />
    <ChatPanel key={id} initialId={id} documents={documents} history={history || []} onPreview={preview} />
    {history === null && <Failure>Earlier questions are unavailable.</Failure>}
    {!!history?.length && <details className="surface-card panel">
      <summary>Earlier single questions</summary>
      {history.map(item => <article key={item.id} className="score">
        <strong>{item.question}</strong><p>{item.answer}</p>
        <small>{new Date(item.created_at).toLocaleString()}</small>
      </article>)}
    </details>}
  </>;
}

export default function Dashboard() {
  const { confirmAction, notify } = useUI();
  const navigate = useNavigate();
  const [profile, setProfile] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [modal, setModal] = useState(null);
  const [version, setVersion] = useState(0);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const [accountError, setAccountError] = useState(false);
  const refresh = () => setVersion(v => v + 1);
  useEffect(() => {
    let active = true;
    let timer;
    async function update() {
      try {
        const rows = await getDocuments();
        if (!active) return;
        setDocuments(rows);
        setError("");
        if (rows.some(d => ["queued", "processing", "deleting"].includes(d.status))) {
          timer = setTimeout(update, 4000);
        }
      } catch {
        if (active) setError("Could not load your document library.");
      } finally {
        if (active) setLoading(false);
      }
    }
    update();
    getProfile().then(user => {
      if (active) { setProfile(user); setAccountError(false); }
    }).catch(() => { if (active) setAccountError(true); });
    return () => { active = false; clearTimeout(timer); };
  }, [version]);

  function preview(filename, page = 1) {
    setModal({ filename, page, pages: documents.find(doc => doc.filename === filename)?.pages || page });
  }
  function upload() { setModal("upload"); }
  async function manage(filename, deleting) {
    if (deleting && !await confirmAction("Delete document?", "This removes " + filename + " and its indexed sections. Saved citations remain.", "Delete")) return;
    setWorking(true);
    try {
      await (deleting ? deleteDocument : retryDocument)(filename);
      if (deleting) navigate("/documents", { replace: true });
      notify(deleting ? "Document deleted" : "Indexing queued");
    } catch (err) {
      notify(err.response?.data?.detail || "Document update failed. Please retry.");
    } finally {
      setWorking(false);
      refresh();
    }
  }
  return <MainLayout {...{ profile, documents, upload }}>
    {(accountError || error) && <Failure retry={refresh}>{error || "Could not load your profile."}</Failure>}
    {loading ? <Loading>Opening workspace…</Loading> : <Routes>
      <Route index element={<Overview {...{ profile, documents, upload }} />} />
      <Route path="documents" element={<Library {...{ documents, upload }} />} />
      <Route path="documents/:id" element={<DocumentDetail {...{ documents, preview, working }}
        retry={name => manage(name, false)} remove={name => manage(name, true)} />} />
      <Route path="chat/:id?" element={<Chat {...{ documents, preview }} />} />
      {["quizzes", "flashcards", "notes"].map(path => <Route key={path} path={path}
        element={<LearningTools key={path} section={path} documents={documents} onPreview={preview} />} />)}
      <Route path="analytics" element={<Analytics />} />
      <Route path="settings" element={<Settings {...{ profile, setProfile }} />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>}
    {modal === "upload" ? <Dialog title="Upload document" close={() => setModal(null)}>
      <UploadPanel onUploaded={() => { setModal(null); refresh(); notify("Uploaded. Indexing your document…"); }} />
    </Dialog> : modal && <Preview key={modal.filename + modal.page} {...modal} show={preview} close={() => setModal(null)} />}
  </MainLayout>;
}
