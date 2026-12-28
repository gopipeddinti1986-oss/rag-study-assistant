import { Link } from "react-router-dom";
import { useEffect, useState } from "react";
import { ArrowRight, ArrowUpRight, MessagesSquare, Layers, NotebookPen, ListChecks, MessageCircle, CalendarDays } from "lucide-react";
import { listConversations } from "../api/api";
import { Empty, Failure, Loading } from "../components/Elements";
import { DocumentList } from "./Library";

const links = [
  ["/chat", "AI Chat", "Ask your documents", MessagesSquare, "mint"],
  ["/quizzes", "Create a quiz", "Test your knowledge", ListChecks, "apricot"],
  ["/flashcards", "Flashcards", "Practice active recall", Layers, "lilac"],
  ["/notes", "Study notes", "Summarize key ideas", NotebookPen, "sky"],
];

function RecentChats() {
  const [chats, setChats] = useState(null);
  useEffect(() => {
    let active = true;
    listConversations(0).then(data => { if (active) setChats(data.conversations.slice(0, 4)); })
      .catch(() => { if (active) setChats(false); });
    return () => { active = false; };
  }, []);
  if (chats === null) return <Loading />;
  if (!chats) return <Failure>Unable to load conversations.</Failure>;
  if (!chats.length) return <Empty icon={MessageCircle} title="No conversations yet">
    <p>Get answers with citations from your files.</p><Link className="text-link" to="/chat">Start a chat <ArrowRight /></Link>
  </Empty>;
  return <ul className="items">{chats.map(chat => <li key={chat.id}>
    <Link to={"/chat/" + chat.id}><MessageCircle size={18} />
      <div className="min-w-0"><strong className="block truncate">{chat.title}</strong>
        <small>{new Date(chat.updated_at).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}</small></div>
    </Link></li>)}</ul>;
}

export default function Overview({ profile, documents, upload }) {
  const date = new Date();
  const hour = date.getHours();
  const name = profile?.name?.split(" ")[0];
  const ready = documents.filter(d => d.status === "ready" && !d.needs_reindex).length;
  return <>
    <section className="welcome">
      <div><p className="dateline"><CalendarDays size={16} />{date.toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })}</p>
        <h1>Good {hour < 12 ? "morning" : hour < 18 ? "afternoon" : "evening"}{name && ", " + name}.</h1>
        <p>{ready ? `${ready} document${ready === 1 ? " is" : "s are"} ready to study. What would you like to explore?` : "Upload a document to start your study session."}</p>
      </div>
      <img src="/desk.svg" alt="" />
    </section>
    <section aria-label="Quick actions">
      <h2 className="section-label">Quick actions</h2>
      <div className="actions">{links.map(([path, label, hint, Icon, color]) =>
        <Link key={path} to={path} className="surface-card action">
          <span className={"tile " + color}><Icon /></span><ArrowUpRight size={17} />
          <strong>{label}</strong><small>{hint}</small>
        </Link>)}</div>
    </section>
    <div className="overview-grid">
      <section className="surface-card panel">
        <div className="row"><h2>Document library</h2><Link className="text-link" to="/documents">View all <ArrowRight /></Link></div>
        <DocumentList documents={documents.slice(0, 4)} upload={upload} />
      </section>
      <section className="surface-card panel">
        <div className="row"><h2>Recent chats</h2><Link className="text-link" to="/chat">View all <ArrowRight /></Link></div>
        <RecentChats />
      </section>
    </div>
  </>;
}
