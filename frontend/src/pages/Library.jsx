import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, ArrowUpRight, LibraryBig, FileText, Search, Upload } from "lucide-react";
import { Empty, PageTitle } from "../components/Elements";

export function FileIcon({ name }) {
  const ext = name.split(".").pop().toLowerCase();
  return <span className={"file-icon " + ext}><FileText size={21} /><small>{ext.toUpperCase()}</small></span>;
}

export function State({ doc }) {
  return <span className={"badge " + (doc.needs_reindex ? "" : doc.status)}>
    {doc.needs_reindex ? "Reindex needed" : doc.status.replace("_", " ")}
  </span>;
}

export function DocumentList({ documents, upload }) {
  if (!documents.length) return <Empty icon={LibraryBig} title="Your library is empty">
    <p>Start with a PDF, DOCX, PPTX or text file.</p>
    <button className="button-secondary" onClick={upload}><Upload size={16} />Choose a document</button>
  </Empty>;
  return <ul className="items">{documents.map(doc => <li key={doc.id}>
    <Link to={"/documents/" + doc.id}>
      <FileIcon name={doc.filename} />
      <div className="min-w-0 flex-1"><strong className="block truncate">{doc.filename}</strong>
        <small>{doc.pages ? doc.pages + (doc.pages === 1 ? " page" : " pages") : "Pending"} · {doc.chunks} sections</small>
      </div><State doc={doc} /><ArrowUpRight size={16} />
    </Link>
  </li>)}</ul>;
}

export function Library({ documents, upload }) {
  const [term, setTerm] = useState("");
  const filtered = documents.filter(doc => doc.filename.toLowerCase().includes(term.toLowerCase()));
  return <>
    <PageTitle title="Documents" hint="Open a document to preview it, check indexing, or manage the file." />
    <section className="surface-card panel">
      <div className="row">
        <h2>Library <span className="muted">({documents.length})</span></h2>
        <label className="filter"><Search size={17} /><input type="search" aria-label="Filter documents" placeholder="Filter documents" value={term} onChange={e => setTerm(e.target.value)} /></label>
      </div>
      {term && !filtered.length ? <Empty icon={Search} title="No matching documents" /> : <DocumentList documents={filtered} upload={upload} />}
    </section>
  </>;
}

export function DocumentDetail({ documents, retry, remove, preview, working }) {
  const { id } = useParams();
  const doc = documents.find(d => d.id === id);
  return <>
    <Link to="/documents" className="text-link"><ArrowLeft />Back to library</Link>
    {!doc ? <h1>Document unavailable</h1> : <article className="surface-card panel detail">
      <FileIcon name={doc.filename} />
      <h1>{doc.filename}</h1><State doc={doc} />
      <p>{doc.pages || "—"} pages · {doc.chunks} indexed sections · {doc.attempts} processing attempts</p>
      {doc.error && <div role="alert" className="problem">{doc.error}</div>}
      <div className="flex flex-wrap gap-3">
        {doc.status === "ready" && <button className="button-primary" onClick={() => preview(doc.filename)}>Preview</button>}
        {["ready", "failed"].includes(doc.status) && <button disabled={working} className="button-secondary" onClick={() => retry(doc.filename)}>
          {doc.status === "failed" ? "Retry indexing" : "Reindex"}</button>}
        {!["processing", "deleting"].includes(doc.status) && <button disabled={working} className="button-secondary danger" onClick={() => remove(doc.filename)}>Delete</button>}
      </div>
    </article>}
  </>;
}
