import { useLayoutEffect, useId, useRef } from "react";
import { BookOpen, Moon, Sun, X, LoaderCircle } from "lucide-react";
import { useUI } from "../context/useUI";

export function Brand() {
  return <span className="brand"><span><BookOpen size={21} /></span>Study Assistant</span>;
}

export function ThemeButton() {
  const { dark, toggle } = useUI();
  const label = dark ? "Switch to light theme" : "Switch to dark theme";
  return <button className="icon-btn" onClick={toggle} aria-label={label} title={label}>
    {dark ? <Sun /> : <Moon />}
  </button>;
}

export function Dialog({ title, close, className = "", children }) {
  const ref = useRef(null);
  const id = useId();
  useLayoutEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    dialog.querySelector("[data-initial]")?.focus();
    return () => dialog.close();
  }, []);
  return <dialog ref={ref} className={className} aria-labelledby={id}
    onCancel={e => { e.preventDefault(); close(); }}
    onClick={e => { if (e.target === ref.current) close(); }}>
    <div className="dialog-inner">
      <div className="row"><h2 id={id}>{title}</h2>
        <button className="icon-btn" onClick={close} aria-label="Close"><X /></button>
      </div>
      {children}
    </div>
  </dialog>;
}

export function Loading({ children = "Loading…" }) {
  return <div className="loading" role="status"><LoaderCircle className="animate-spin" />{children}</div>;
}

export function Failure({ children, retry }) {
  return <div className="problem" role="alert"><span>{children}</span>
    {retry && <button className="underline" onClick={retry}>Retry</button>}
  </div>;
}

export function Empty({ icon: Icon, title, children }) {
  return <div className="empty"><Icon size={28} /><h3>{title}</h3>{children}</div>;
}

export function PageTitle({ title, hint, children }) {
  return <div className="row page-title"><div><h1>{title}</h1>{hint && <p>{hint}</p>}</div>{children}</div>;
}
