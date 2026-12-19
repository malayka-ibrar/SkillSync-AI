import { Link } from "react-router-dom";
import { Workflow, Radar, FileText, ShieldCheck, Cpu, RefreshCw, Users } from "lucide-react";

const agents = [
  [Radar, "Job Finder Agent", "Reads your skills, experience and preferences, collects listings from permitted public feeds, scores every job on skills, experience, category, budget and preferences with reasons, and ranks them by fit and freshness. If nothing fits, it widens the search on its own."],
  [FileText, "Application Agent", "Drafts a proposal from your verified profile only, which you edit and approve. Then it records your application and learns from your feedback to refine future results."],
];

export default function Landing() {
  return (
    <div className="min-h-full bg-white text-ink">
      <header className="bg-navy-950">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <span className="flex items-center gap-2 text-lg font-extrabold text-white"><Workflow className="h-5 w-5 text-brand-500" />SkillSync AI</span>
          <nav className="flex items-center gap-3 text-sm font-semibold">
            <Link to="/login" className="text-blue-100 hover:text-white">Log in</Link>
            <Link to="/register" className="rounded-lg bg-brand-600 px-4 py-2 text-white hover:bg-brand-700">Create account</Link>
          </nav>
        </div>
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-6 pb-20 pt-12 lg:grid-cols-2">
          <div>
            <h1 className="text-4xl font-extrabold leading-tight text-white sm:text-5xl">Find freelance work that actually fits your skills.</h1>
            <p className="mt-5 max-w-lg text-lg text-blue-100">SkillSync AI pulls current listings from public job feeds, scores each one against your profile, and shows you exactly why it matches and what is missing.</p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/register" className="rounded-lg bg-brand-600 px-6 py-3 font-bold text-white hover:bg-brand-700">Build my profile</Link>
              <Link to="/login" className="rounded-lg border border-blue-300/40 px-6 py-3 font-bold text-white hover:bg-navy-800">I have an account</Link>
            </div>
          </div>
          <div className="rounded-2xl bg-white p-5 shadow-2xl" aria-label="Example match breakdown">
            <div className="flex items-center justify-between"><div><p className="text-xs font-semibold text-slate-500">Example match</p><p className="font-bold text-navy-900">Senior Python Backend Engineer</p></div><span className="text-3xl font-extrabold text-emerald-600">86%</span></div>
            {[["Skills", 92, "40%"], ["Experience", 100, "25%"], ["Category", 100, "15%"], ["Budget", 70, "10%"], ["Preferences", 100, "10%"]].map(([n, v, w]) => (
              <div key={n} className="mt-3"><div className="flex justify-between text-xs font-semibold text-slate-600"><span>{n}</span><span>weight {w}</span></div>
                <div className="mt-1 h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-brand-600" style={{ width: `${v}%` }} /></div></div>
            ))}
            <p className="mt-4 text-xs text-slate-500">Matched: Python, SQL, PostgreSQL. Missing: Docker.</p>
          </div>
        </div>
      </header>

      <section className="mx-auto max-w-6xl px-6 py-16">
        <h2 className="text-3xl font-extrabold text-navy-900">How it works</h2>
        <ol className="mt-8 grid gap-6 md:grid-cols-4">
          {["Create your profile with skills, experience and budget.", "We discover and score current jobs for you.", "Pick a job and review a proposal drafted from your real profile.", "Track the application and rate the results to improve what you see next."].map((t, i) => (
            <li key={i} className="rounded-xl border border-slate-200 p-5"><span className="text-sm font-extrabold text-brand-600">Step {i + 1}</span><p className="mt-2 text-sm text-slate-700">{t}</p></li>
          ))}
        </ol>
      </section>

      <section className="bg-mist py-16">
        <div className="mx-auto max-w-6xl px-6">
          <h2 className="text-3xl font-extrabold text-navy-900">Two agents, one workflow</h2>
          <p className="mt-2 max-w-2xl text-slate-600">Two agents, orchestrated with LangGraph, do all the work. You stay in control at two points: choosing a job and approving a proposal.</p>
          <div className="mt-8 grid gap-4 md:grid-cols-2">
            {agents.map(([Icon, t, d]) => (
              <div key={t} className="rounded-xl border border-slate-200 bg-white p-5"><Icon className="h-6 w-6 text-brand-600" /><h3 className="mt-3 font-bold text-navy-900">{t}</h3><p className="mt-1 text-sm text-slate-600">{d}</p></div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-6 px-6 py-16 md:grid-cols-3">
        {[[ShieldCheck, "Honest proposals", "Proposals use only what is on your profile. Nothing is invented, and template drafts are labelled."], [RefreshCw, "Real, current listings", "Jobs come from public feeds that allow it, refreshed on a schedule that respects each source's limits."], [Users, "Built for you", "Every account has its own profile, matches, saved jobs, proposals and feedback."], [Cpu, "Works offline-first", "No paid AI key needed. Optional Ollama or Gemini can improve proposal wording."]].map(([Icon, t, d]) => (
          <div key={t} className="flex gap-3"><Icon className="mt-1 h-5 w-5 shrink-0 text-brand-600" /><div><h3 className="font-bold text-navy-900">{t}</h3><p className="text-sm text-slate-600">{d}</p></div></div>
        ))}
      </section>
      <footer className="bg-navy-950 py-6 text-center text-xs text-blue-200">SkillSync AI is a university project. It records applications locally and never submits them to employers for you.</footer>
    </div>
  );
}
