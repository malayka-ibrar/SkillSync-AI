import { useState } from "react";
import { Link } from "react-router-dom";
import { Sparkles } from "lucide-react";
import api, { errMsg } from "../services/api";
import { useAsync } from "../hooks/useAsync";
import { useSavedIds } from "../hooks/useSaved";
import JobCard from "../components/JobCard";
import { Button, EmptyState, ErrorBox, Notice, PageHeader, Spinner } from "../components/ui";

export default function Recommendations() {
  const { ids, toggle } = useSavedIds();
  const [busy, setBusy] = useState(false);
  const [run, setRun] = useState(null);
  const [err, setErr] = useState("");
  const { data, loading, error, reload } = useAsync(async () => (await api.get("/matching/results", { params: { page_size: 50 } })).data);
  const recalc = async () => {
    setBusy(true); setErr(""); setRun(null);
    try { const { data: d } = await api.post("/matching/run", {}); setRun(d); await reload(); } catch (e) { setErr(errMsg(e)); }
    setBusy(false);
  };
  return (
    <div>
      <PageHeader title="Personalized recommendations" subtitle="Ranked by match score and freshness, using your latest profile."
        actions={<Button onClick={recalc} loading={busy}><Sparkles className="h-4 w-4" />Recalculate</Button>} />
      <ErrorBox message={err} />
      {run && <div className="mb-4"><Notice tone={run.no_results ? "amber" : "green"}>
        {run.no_results ? `No jobs reached the match threshold after ${run.retries} relaxed retries. Add skills or refresh jobs.` : `Scored ${run.jobs_scored} jobs; ${run.suitable_count} suitable.`}
        <span className="mt-1 block text-xs text-slate-600">Workflow: {run.workflow_trace.join(" → ")}</span></Notice></div>}
      {loading ? <Spinner /> : error ? <ErrorBox message={error} onRetry={reload} /> : data.items.length === 0 ? (
        <EmptyState title="No recommendations yet" text="Make sure your profile lists your skills, and fetch jobs from the Job discovery page."
          action={<div className="flex gap-3"><Link to="/app/settings" className="font-semibold text-brand-600">Edit profile</Link><Link to="/app/jobs" className="font-semibold text-brand-600">Fetch jobs</Link></div>} />
      ) : (
        <div className="space-y-4">{data.items.map((r) => <JobCard key={r.job.id} job={r.job} match={r.match} saved={ids.has(r.job.id)} onToggleSave={toggle} />)}</div>
      )}
    </div>
  );
}
