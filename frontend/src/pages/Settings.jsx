import { Link } from "react-router-dom";
import { useUI } from "../context/useUI";
import { useAuth } from "../context/useAuth";
import ProfileEditor from "../components/ProfileEditor";
import { PageTitle, ThemeButton } from "../components/Elements";

export default function Settings({ profile, setProfile }) {
  const { confirmAction, notify, dark } = useUI();
  const { logout } = useAuth();
  return <>
    <PageTitle title="Settings" hint="Manage your profile, appearance and account access." />
    <section className="surface-card panel space-y-4"><h2>Profile</h2>
      {profile && <>
        <div className="row"><div><strong>{profile.name}</strong><p>{profile.email}</p></div>
          <ProfileEditor profile={profile} onSave={next => { setProfile(next); notify("Name updated"); }} /></div>
        {profile.created_at && <small>Member since {new Date(profile.created_at).toLocaleDateString()}</small>}
      </>}
    </section>
    <section className="surface-card panel row"><div><h2>Appearance</h2><p>{dark ? "Dark" : "Light"} theme</p></div>
      <ThemeButton /></section>
    <section className="surface-card panel space-y-4"><h2>Account access</h2>
      <div className="row"><Link className="text-link" to="/forgot-password">Reset password</Link>
        <button className="button-secondary danger" onClick={async () => {
          if (await confirmAction("Sign out everywhere?", "All of your active sessions will end.", "Sign out")) logout();
        }}>Sign out everywhere</button></div>
    </section>
  </>;
}
