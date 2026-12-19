import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertTriangle, Bookmark, BookmarkCheck, ExternalLink, FileText, ClipboardPlus } from "lucide-react";
import api, { errMsg } from "../services/api";
import { useAsync } from "../hooks/useAsync";
import { useSavedIds } from "../hooks/useSaved";
import { Badge, Button, Card, ErrorBox, Notice, ScoreRing, Skills, Spinner, money, timeAgo } from "../components/ui";

const CRITERIA = [["skills_score", "Skills compatibility", "skills"], ["experience_score", "Experience compatibility", "experience"], ["category_score", "Category relevance", "category"], ["budget_score", "Budget compatibility", "budget"], ["preference_score", "Your preferences", "preferences"]];

export default function JobDetails() {
  const { id } = useParams(); const nav = useNavigate();
  const { ids, toggle } = useSavedIds();
  const [msg, setMsg] = useState(""); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const { data: j, loading, error, reload } = useAsync(async () => (await api.get(`/jobs/${id}`)).data, [id]);
  if (loading) return <Spinner />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  const m = j.match;
  const track = async () => {
    setBusy(true); setErr(""); setMsg("");
    try { await api.post("/applications", { job_id: j.id }); setMsg("Added to your application tracker as Saved."); } catch (e) { setErr(errMsg(e)); }
    setBusy(false);
  };
  return (
    <div className="space-y-6">
      <Link to={-1} onClick={(e) => { e.preventDefault(); nav(-1); }} className="text-sm font-semibold text-brand-600">Back</Link>
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div><h1 className="text-2xl font-extrabold text-navy-900">{j.title}</h1><p className="text-slate-600">{j.company || "Company not listed"}</p>
            <div className="mt-2 flex flex-wrap gap-2"><Badge tone="navy">{j.source.display_name}</Badge><Badge>{j.category}</Badge><Badge tone="blue">{j.remote_status}</Badge>{j.experience_level && <Badge>{j.experience_level}</Badge>}{!j.is_active && <Badge tone="red">Expired</Badge>}</div></div>
          {m && <ScoreRing percent={m.percent} size={80} />}
        </div>
        <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-4">
          <div><dt className="font-semibold text-slate-500">Budget</dt><dd>{money(j)}</dd></div>
          <div><dt className="font-semibold text-slate-500">Location</dt><dd>{j.location || "Not listed"}</dd></div>
          <div><dt className="font-semibold text-slate-500">Published</dt><dd>{j.published_at ? new Date(j.published_at).toLocaleDateString() : "Unknown"}</dd></div>
          <div><dt className="font-semibold text-slate-500">Discovered</dt><dd>{timeAgo(j.discovered_at)}</dd></div>
        </dl>
        <div className="mt-5 flex flex-wrap gap-2">
          <Link to={`/app/proposal/${j.id}`}><Button><FileText className="h-4 w-4" />Write a proposal</Button></Link>
          <Button variant="outline" onClick={() => toggle(j.id)}>{ids.has(j.id) ? <BookmarkCheck className="h-4 w-4 text-brand-600" /> : <Bookmark className="h-4 w-4" />}{ids.has(j.id) ? "Saved" : "Save job"}</Button>
          <Button variant="outline" onClick={track} loading={busy}><ClipboardPlus className="h-4 w-4" />Track application</Button>
          <a href={j.url} target="_blank" rel="noopener noreferrer nofollow" className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-semibold text-brand-700 hover:bg-brand-50"><ExternalLink className="h-4 w-4" />Open original listing</a>
        </div>
        <div className="mt-3 space-y-2"><ErrorBox message={err} /><Notice tone="green">{msg}</Notice></div>
        <p className="mt-3 text-xs text-slate-500">{j.source.attribution}</p>
      </Card>

      {m && (
        <Card>
          <h2 className="mb-1 text-lg font-bold text-navy-900">Why this score</h2>
          <p className="mb-4 text-sm text-slate-600">{m.explanation}</p>
          <div className="space-y-3">
            {CRITERIA.map(([k, label, wk]) => (
              <div key={k}><div className="flex justify-between text-sm"><span className="font-semibold text-navy-900">{label}</span><span className="text-slate-600">{Math.round(m[k] * 100)}% · weight {Math.round((m.details.weights?.[wk] || 0) * 100)}%</span></div>
                <div className="mt-1 h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-brand-600" style={{ width: `${Math.round(m[k] * 100)}%` }} /></div>
                <p className="mt-0.5 text-xs text-slate-500">{m.details[wk]}</p></div>
            ))}
          </div>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div><h3 className="mb-1 text-sm font-bold text-emerald-700">Skills you have</h3>{m.matched_skills.length ? <Skills items={m.matched_skills} tone="green" max={30} /> : <p className="text-sm text-slate-500">None of the listed skills match yet.</p>}</div>
            <div><h3 className="mb-1 text-sm font-bold text-amber-700">Skills you are missing</h3>{m.missing_skills.length ? <Skills items={m.missing_skills} tone="amber" max={30} /> : <p className="text-sm text-slate-500">None.</p>}</div>
          </div>
          <p className="mt-3 text-xs text-slate-500">Semantic text similarity: {Math.round(m.semantic_score * 100)}%. Scores are calculated by code, not by an AI model.</p>
        </Card>
      )}

      <Card>
        <h2 className="mb-2 text-lg font-bold text-navy-900">Requirements</h2>
        {j.skills.length ? <Skills items={j.skills} max={40} /> : <p className="text-sm text-slate-500">No recognisable skills were found in this listing.</p>}
        <h2 className="mb-2 mt-5 text-lg font-bold text-navy-900">Original description</h2>
        {j.suspicious_content && <div className="mb-3 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />This listing contained text that looked like instructions to an AI. It was removed and is never followed.</div>}
        <div className="whitespace-pre-wrap break-words text-sm leading-relaxed text-slate-800">{j.description || "No description provided."}</div>
      </Card>
    </div>
  );
}
