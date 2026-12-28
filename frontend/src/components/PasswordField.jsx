import { Eye, EyeOff } from "lucide-react";
import { useState } from "react";

export default function PasswordField({ login, ...props }) {
  const [visible, reveal] = useState(false);
  return <div><label htmlFor="password">{login ? "Password" : "New password"}</label>
    <div className="password">
      <input name="password" id="password" type={visible ? "text" : "password"} required
        autoComplete={login ? "current-password" : "new-password"}
        minLength={login ? undefined : 15} maxLength={128} aria-describedby={login ? undefined : "pass-hint"} {...props} />
      <button type="button" aria-label={visible ? "Hide password" : "Show password"}
        className="icon-btn" onClick={() => reveal(!visible)}>{visible ? <EyeOff /> : <Eye />}</button>
    </div>
    {!login && <small id="pass-hint">Use 15–128 characters. Avoid common phrases.</small>}
  </div>;
}
