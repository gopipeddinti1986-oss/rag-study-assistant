import { useAuth } from "../context/AuthContext";

function Header() {
  const { logout } = useAuth();
  return (
    <header className="bg-blue-600 text-white shadow-md">
      <div className="max-w-7xl mx-auto px-6 py-5 flex items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold">RAG Study Assistant</h1>
          <p className="mt-2 text-blue-100">Ask focused questions about your study documents</p>
        </div>
        <button onClick={logout} className="rounded-lg border border-white/50 px-4 py-2 hover:bg-white/10">Sign out</button>
      </div>
    </header>
  );
}

export default Header;
