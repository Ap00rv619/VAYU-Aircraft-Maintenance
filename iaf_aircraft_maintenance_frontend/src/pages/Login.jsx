import React, { useState } from "react";
import { Navigate } from "react-router-dom";
import { Plane, ShieldCheck, ArrowRight, LockKeyhole } from "lucide-react";
import { useAuth } from "../auth";
import { errorMessage } from "../api";

export default function Login() {
  const { user, login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (user) return <Navigate to="/" replace />;

  const submit = async (e) => {
    e.preventDefault(); setError(""); setBusy(true);
    try { await login(username.trim(), password); }
    catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  return <div className="login-page">
    <div className="login-visual">
      <div className="login-brand"><div className="brand-mark"><Plane size={25}/></div><div><b>VAYU</b><small>AIRCRAFT ENGINEERING</small></div></div>
      <div className="login-hero"><div className="eyebrow">SERVICEABILITY · READINESS · DISCIPLINE</div>
        <h1>Mission readiness<br/><em>begins on the ground.</em></h1>
        <p>Integrated aircraft maintenance operations, technical records and engineering oversight.</p>
        <div className="runway-line"><span/><span/><span/><span/><span/></div>
      </div>
      <div className="login-bottom"><span>AVIATION ENGINEERING OPERATIONS</span><span>INDIA · 24/7 READINESS</span></div>
    </div>
    <div className="login-form-side"><form className="login-card" onSubmit={submit}>
      <div className="login-icon"><LockKeyhole size={22}/></div>
      <div className="eyebrow">RESTRICTED ACCESS</div><h2>Welcome back</h2>
      <p>Sign in with your authorised maintenance system account.</p>
      {error && <div className="notice error">{error}</div>}
      <label className="field"><span>Username</span><input value={username} onChange={e=>setUsername(e.target.value)} autoComplete="username" required placeholder="Enter username"/></label>
      <label className="field"><span>Password</span><input type="password" value={password} onChange={e=>setPassword(e.target.value)} autoComplete="current-password" required placeholder="Enter password"/></label>
      <button className="primary-button full" disabled={busy}>{busy ? "Authenticating..." : "Secure sign in"} <ArrowRight size={17}/></button>
      <div className="login-assurance"><ShieldCheck size={16}/> JWT AUTHENTICATION · ROLE-BASED API ACCESS</div>
    </form></div>
  </div>;
}
