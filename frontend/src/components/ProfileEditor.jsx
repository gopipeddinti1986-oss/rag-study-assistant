import { useState } from "react";
import API from "../api/api";

export default function ProfileEditor({ profile, onSave }) {
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function save(event) {
    event.preventDefault();
    const name = new FormData(event.currentTarget).get("name").trim();
    setBusy(true);
    try {
      const { data } = await API.patch("/auth/me", { name });
      onSave(data);
      setEditing(false);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update your profile.");
    } finally {
      setBusy(false);
    }
  }

  if (!editing) return (
    <button className="font-semibold text-blue-700" onClick={() => { setError(""); setEditing(true); }}>
      Edit name
    </button>
  );

  return (
    <form className="mt-3 flex w-full flex-wrap items-center gap-3" onSubmit={save}>
      <input aria-label="Display name" name="name" autoComplete="name" required minLength={3} maxLength={50}
        defaultValue={profile.name} className="rounded-xl border border-slate-300 p-2" />
      <button disabled={busy} className="button-primary">Save</button>
      <button disabled={busy} type="button" onClick={() => setEditing(false)}>Cancel</button>
      {error && <p role="alert" className="text-rose-700">{error}</p>}
    </form>
  );
}
