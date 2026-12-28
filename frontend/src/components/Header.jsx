import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { Menu, Search, Plus, FileText, ChevronRight } from "lucide-react";
import { Dialog, ThemeButton } from "./Elements";
import { destinations } from "../layout/navigation";

export default function Header({ title, documents, openMenu, upload }) {
  const [searching, setSearching] = useState(false);
  const [query, setQuery] = useState("");
  useEffect(() => {
    function key(e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k" && !document.querySelector("dialog[open]")) {
        e.preventDefault();
        setSearching(true);
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  function close() { setSearching(false); setQuery(""); }
  const matches = [...destinations, ...documents.map(d => ["/documents/" + d.id, d.filename, FileText])]
    .filter(([, label]) => label.toLowerCase().includes(query.trim().toLowerCase()));
  return <header className="topbar">
    <button className="icon-btn menu-open" onClick={openMenu} aria-label="Open navigation"><Menu /></button>
    <span className="crumb"><span>Workspace</span><ChevronRight size={15} />{title}</span>
    <button className="search-btn" aria-keyshortcuts="Control+k Meta+k" onClick={() => setSearching(true)}>
      <Search /><span>Search workspace</span> <kbd>Ctrl K</kbd>
    </button>
    <ThemeButton />
    <button className="button-primary" onClick={upload}><Plus size={17} />Upload<span className="wide">document</span></button>
    {searching && <Dialog title="Search workspace" close={close}>
      <input data-initial aria-label="Search pages and documents" placeholder="Search pages and documents" value={query} onChange={e => setQuery(e.target.value)} />
      <div className="search-results">{matches.map(([path, label, Icon]) =>
        <Link key={path} to={path} onClick={close}><Icon size={18} /><span className="truncate">{label}</span></Link>)}
        {!matches.length && <p role="status">No matching pages or documents.</p>}
      </div>
    </Dialog>}
  </header>;
}
