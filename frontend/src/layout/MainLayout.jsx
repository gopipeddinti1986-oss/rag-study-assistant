import { useEffect, useState } from "react";
import { NavLink, Link, useLocation } from "react-router-dom";
import { LogOut } from "lucide-react";
import { Brand, Dialog } from "../components/Elements";
import Header from "../components/Header";
import { useAuth } from "../context/useAuth";
import { useUI } from "../context/useUI";
import { destinations } from "./navigation";

function Sidebar({ profile, close }) {
  const { logout } = useAuth();
  const { confirmAction } = useUI();
  async function signOut() {
    if (await confirmAction("Sign out everywhere?", "All of your active sessions will end.", "Sign out")) logout();
  }
  return <div className="sidebar">
    <Link to="/" className="brand-link" onClick={close}><Brand /></Link>
    <nav aria-label="Main">
      {destinations.map(([path, label, Icon], i) => <div key={path}>
        {[0, 3, 6].includes(i) && <div className="nav-group">{i === 0 ? "Workspace" : i === 3 ? "Study tools" : "Account"}</div>}
        <NavLink end={path === "/"} to={path} onClick={close}><Icon />{label}</NavLink>
      </div>)}
    </nav>
    <footer>
      <Link to="/settings" onClick={close}><span className="avatar">{profile?.name?.[0]?.toUpperCase() || "S"}</span>
        <div className="min-w-0"><strong className="block truncate">{profile?.name || "Student"}</strong>
          <small className="block truncate">{profile?.email || "My profile"}</small></div></Link>
      <button className="icon-btn" title="Sign out everywhere" aria-label="Sign out everywhere" onClick={signOut}><LogOut /></button>
    </footer>
  </div>;
}

export default function MainLayout({ children, documents, profile, upload }) {
  const [menu, setMenu] = useState(false);
  const { pathname } = useLocation();
  const title = destinations.find(([path]) => pathname === path || pathname.startsWith(path + "/"))?.[1] || "Dashboard";
  useEffect(() => {
    document.title = title + " · RAG Study Assistant";
    document.getElementById("main")?.focus();
    window.scrollTo(0, 0);
  }, [pathname, title]);
  return <div className="shell">
    <a href="#main" className="skip">Skip to content</a>
    <aside className="rail"><Sidebar profile={profile} /></aside>
    {menu && <Dialog title="Navigation" className="drawer" close={() => setMenu(false)}>
      <Sidebar profile={profile} close={() => setMenu(false)} />
    </Dialog>}
    <div className="min-w-0">
      <Header {...{ title, upload, documents }} openMenu={() => setMenu(true)} />
      <main id="main" tabIndex={-1}>{children}</main>
    </div>
  </div>;
}
