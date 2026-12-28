import { useEffect, useState } from "react";
import { CheckCircle2, X } from "lucide-react";
import { UI } from "./useUI";
import { Dialog } from "../components/Elements";

export default function UIProvider({ children }) {
  const [dark, setDark] = useState(() => {
    const saved = localStorage.getItem("study-theme");
    return saved ? saved === "dark" : !!window.matchMedia?.("(prefers-color-scheme: dark)").matches;
  });
  const [notice, setNotice] = useState(null);
  const [pending, setPending] = useState(null);
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
  }, [dark]);
  useEffect(() => {
    if (!notice) return;
    const timeout = setTimeout(() => setNotice(null), 4000);
    return () => clearTimeout(timeout);
  }, [notice]);
  function toggle() {
    localStorage.setItem("study-theme", dark ? "light" : "dark");
    setDark(!dark);
  }
  function confirmAction(title, description, action) {
    return new Promise(resolve => setPending({ title, description, action, resolve }));
  }
  function finish(answer) {
    pending.resolve(answer);
    setPending(null);
  }
  return <UI.Provider value={{ dark, toggle, confirmAction, notify: message => setNotice({ message }) }}>
    {children}
    {pending && <Dialog title={pending.title} close={() => finish(false)}>
      <p>{pending.description}</p>
      <div className="flex justify-end gap-3">
        <button className="button-secondary" data-initial onClick={() => finish(false)}>Cancel</button>
        <button className="button-primary destructive" onClick={() => finish(true)}>{pending.action}</button>
      </div>
    </Dialog>}
    {notice && <div role="status" className="toast"><CheckCircle2 />{notice.message}
      <button onClick={() => setNotice(null)} aria-label="Dismiss notification"><X /></button></div>}
  </UI.Provider>;
}
