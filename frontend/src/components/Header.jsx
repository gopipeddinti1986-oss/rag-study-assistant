import { useAuth } from "../context/useAuth";

function Header() {
  const { logout } = useAuth();
  return (
    <header className="border-b border-slate-200 bg-white/90 shadow-sm backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-4 sm:px-6 sm:py-5">
        <div>
          <div className="flex items-center gap-3"><span className="icon-tile" aria-hidden="true">✦</span><div>
            <h1 className="text-xl font-bold tracking-tight text-slate-950 sm:text-2xl">RAG Study Assistant</h1>
            <p className="mt-0.5 text-sm text-slate-500">Your personal study workspace</p>
          </div></div>
        </div>
        <button onClick={logout} className="button-secondary min-h-10 px-3 text-sm sm:px-4">Sign out</button>
      </div>
    </header>
  );
}

export default Header;
