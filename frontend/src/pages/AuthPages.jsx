import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Workflow } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { errMsg } from "../services/api";
import { Button, ErrorBox, Field, inputCls } from "../components/ui";

function Shell({ title, children, footer }) {
  return (
    <div className="flex min-h-full items-center justify-center bg-navy-950 px-4 py-10">
      <div className="w-full max-w-md rounded-2xl bg-white p-8 shadow-2xl">
        <Link to="/" className="mb-6 flex items-center gap-2 text-lg font-extrabold text-navy-900"><Workflow className="h-5 w-5 text-brand-600" />SkillSync AI</Link>
        <h1 className="mb-5 text-2xl font-extrabold text-navy-900">{title}</h1>{children}
        <p className="mt-5 text-center text-sm text-slate-600">{footer}</p>
      </div>
    </div>
  );
}

export function Login() {
  const { login } = useAuth(); const nav = useNavigate(); const loc = useLocation();
  const [email, setEmail] = useState(""); const [password, setPassword] = useState("");
  const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setErr("");
    try { await login(email, password); nav(loc.state?.from || "/app/dashboard", { replace: true }); } catch (x) { setErr(errMsg(x)); }
    setBusy(false);
  };
  return (
    <Shell title="Log in" footer={<>New here? <Link className="font-semibold text-brand-600" to="/register">Create an account</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        <ErrorBox message={err} />
        <Field label="Email"><input type="email" required className={inputCls} value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" /></Field>
        <Field label="Password"><input type="password" required className={inputCls} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" /></Field>
        <Button type="submit" loading={busy} className="w-full">Log in</Button>
      </form>
    </Shell>
  );
}

export function Register() {
  const { register } = useAuth(); const nav = useNavigate();
  const [f, setF] = useState({ full_name: "", email: "", password: "", confirm_password: "" });
  const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async (e) => {
    e.preventDefault(); setErr("");
    if (f.password.length < 8 || !/[A-Za-z]/.test(f.password) || !/\d/.test(f.password)) return setErr("Password needs at least 8 characters, including letters and numbers.");
    if (f.password !== f.confirm_password) return setErr("Passwords do not match.");
    setBusy(true);
    try { await register(f); nav("/onboarding", { replace: true }); } catch (x) { setErr(errMsg(x)); }
    setBusy(false);
  };
  return (
    <Shell title="Create your account" footer={<>Already registered? <Link className="font-semibold text-brand-600" to="/login">Log in</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        <ErrorBox message={err} />
        <Field label="Full name"><input required minLength={2} className={inputCls} value={f.full_name} onChange={set("full_name")} autoComplete="name" /></Field>
        <Field label="Email"><input type="email" required className={inputCls} value={f.email} onChange={set("email")} autoComplete="email" /></Field>
        <Field label="Password" hint="At least 8 characters with letters and numbers."><input type="password" required className={inputCls} value={f.password} onChange={set("password")} autoComplete="new-password" /></Field>
        <Field label="Confirm password"><input type="password" required className={inputCls} value={f.confirm_password} onChange={set("confirm_password")} autoComplete="new-password" /></Field>
        <Button type="submit" loading={busy} className="w-full">Create account</Button>
      </form>
    </Shell>
  );
}
