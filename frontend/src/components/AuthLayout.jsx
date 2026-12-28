import { Brand, ThemeButton } from "./Elements";
export default function AuthLayout({ children }) {
  return <main className="auth-page">
    <section className="auth-main">
      <header className="row"><Brand /><ThemeButton /></header>
      <div className="auth-form">{children}</div>
      <p className="muted text-xs">RAG Study Assistant</p>
    </section>
    <aside className="auth-art">
      <img src="/desk.svg" alt="" />
      <h2>Study from your own sources.</h2>
      <p>Ask questions, check the original passage, and build practice sets from your course material.</p>
    </aside>
  </main>;
}
