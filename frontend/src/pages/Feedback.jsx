import { useState } from "react";
import api, { errMsg } from "../services/api";
import { useAsync } from "../hooks/useAsync";
import { Badge, Button, Card, ErrorBox, Notice, PageHeader, Spinner, StarInput, inputCls, timeAgo } from "../components/ui";

const KINDS = { job_relevance: "Job relevance", recommendation_quality: "Recommendation quality", proposal_quality: "Proposal quality" };

export default function Feedback() {
  const [kind, setKind] = useState("job_relevance");
  const [rating, setRating] = useState(0); const [target, setTarget] = useState(""); const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false); const [err, setErr] = useState(""); const [msg, setMsg] = useState("");
  const opts = useAsync(async () => {
    const [r, p] = await Promise.all([api.get("/matching/results", { params: { page_size: 30 } }), api.get("/proposals")]);
    return { jobs: r.data.items.map((i) => i.job), proposals: p.data };
  });
  const hist = useAsync(async () => (await api.get("/feedback")).data);
  const submit = async (e) => {
    e.preventDefault(); setErr(""); setMsg("");
    if (!rating) return setErr("Choose a star rating first.");
    if (kind === "job_relevance" && !target) return setErr("Choose which job you are rating.");
    if (kind === "proposal_quality" && !target) return setErr("Choose which proposal you are rating.");
    setBusy(true);
    try {
      const body = { kind, rating, comment };
      if (kind === "job_relevance") body.job_id = Number(target);
      if (kind === "proposal_quality") body.proposal_id = Number(target);
      const { data } = await api.post("/feedback", body);
      setMsg(`Thanks! ${data.learning.note}`); setRating(0); setComment(""); setTarget(""); hist.reload();
    } catch (x) { setErr(errMsg(x)); }
    setBusy(false);
  };
  return (
    <div className="grid max-w-5xl gap-6 lg:grid-cols-2">
      <div><PageHeader title="Feedback" subtitle="Ratings help SkillSync rank future jobs for you." />
        <Card><form onSubmit={submit} className="space-y-4">
          <label className="block text-sm"><span className="mb-1 block font-semibold text-navy-900">What are you rating?</span>
            <select className={inputCls} value={kind} onChange={(e) => { setKind(e.target.value); setTarget(""); }}>{Object.entries(KINDS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
          {kind === "job_relevance" && (opts.loading ? <Spinner /> : <label className="block text-sm"><span className="mb-1 block font-semibold text-navy-900">Job</span>
            <select className={inputCls} value={target} onChange={(e) => setTarget(e.target.value)}><option value="">Select a recommended job</option>{opts.data?.jobs.map((j) => <option key={j.id} value={j.id}>{j.title} — {j.company}</option>)}</select></label>)}
          {kind === "proposal_quality" && (opts.loading ? <Spinner /> : <label className="block text-sm"><span className="mb-1 block font-semibold text-navy-900">Proposal</span>
            <select className={inputCls} value={target} onChange={(e) => setTarget(e.target.value)}><option value="">Select a proposal</option>{opts.data?.proposals.map((p) => <option key={p.id} value={p.id}>{p.job_title} (v{p.version})</option>)}</select></label>)}
          <div><span className="mb-1 block text-sm font-semibold text-navy-900">Rating</span><StarInput value={rating} onChange={setRating} /></div>
          <label className="block text-sm"><span className="mb-1 block font-semibold text-navy-900">Comment (optional)</span><textarea rows={3} className={inputCls} value={comment} onChange={(e) => setComment(e.target.value)} maxLength={2000} /></label>
          <ErrorBox message={err} /><Notice tone="green">{msg}</Notice>
          <Button type="submit" loading={busy}>Submit feedback</Button>
        </form></Card></div>
      <div className="lg:pt-[4.5rem]">
        <Card>
          <h2 className="mb-3 font-bold text-navy-900">Your feedback and what it changed</h2>
          {hist.loading ? <Spinner /> : hist.error ? <ErrorBox message={hist.error} onRetry={hist.reload} /> : (
            <>
              <Notice tone={hist.data.summary.learned ? "green" : "blue"}>{hist.data.summary.note}</Notice>
              <dl className="mt-3 grid grid-cols-3 gap-2 text-center text-xs text-slate-600">
                <div><dd className="text-xl font-extrabold text-navy-900">{hist.data.summary.avg_job_relevance ?? "–"}</dd><dt>Job relevance</dt></div>
                <div><dd className="text-xl font-extrabold text-navy-900">{hist.data.summary.avg_recommendation_quality ?? "–"}</dd><dt>Recommendations</dt></div>
                <div><dd className="text-xl font-extrabold text-navy-900">{hist.data.summary.avg_proposal_quality ?? "–"}</dd><dt>Proposals</dt></div>
              </dl>
              <ul className="mt-4 space-y-2">{hist.data.items.length === 0 && <li className="text-sm text-slate-500">No feedback yet.</li>}
                {hist.data.items.map((f) => <li key={f.id} className="rounded-lg border border-slate-200 p-2 text-sm"><div className="flex items-center justify-between"><Badge tone="blue">{KINDS[f.kind]}</Badge><span className="text-xs text-slate-500">{timeAgo(f.created_at)}</span></div><p className="mt-1 font-semibold">{"★".repeat(f.rating)}<span className="text-slate-300">{"★".repeat(5 - f.rating)}</span></p>{f.comment && <p className="text-slate-600">{f.comment}</p>}</li>)}</ul>
            </>)}
        </Card>
      </div>
    </div>
  );
}
