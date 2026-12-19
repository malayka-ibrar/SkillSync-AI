import { useState } from "react";
import { Link } from "react-router-dom";
import { Trash2 } from "lucide-react";
import api, { errMsg } from "../services/api";
import { useAsync } from "../hooks/useAsync";
import { Badge, Button, Card, EmptyState, ErrorBox, PageHeader, Spinner, money, timeAgo } from "../components/ui";

export default function Saved() {
  const { data, loading, error, reload } = useAsync(async () => (await api.get("/saved-jobs")).data);
  const [err, setErr] = useState("");
  const remove = async (id) => { setErr(""); try { await api.delete(`/saved-jobs/${id}`); reload(); } catch (e) { setErr(errMsg(e)); } };
  return (
    <div>
      <PageHeader title="Saved jobs" subtitle="Jobs you bookmarked to look at later." />
      <ErrorBox message={err} />
      {loading ? <Spinner /> : error ? <ErrorBox message={error} onRetry={reload} /> : data.length === 0 ? (
        <EmptyState title="No saved jobs" text="Use Save on any job card to keep it here." action={<Link to="/app/recommendations" className="font-semibold text-brand-600">Browse recommendations</Link>} />
      ) : (
        <div className="space-y-3">{data.map(({ job, saved_at }) => (
          <Card key={job.id} className="flex flex-wrap items-center justify-between gap-3">
            <div className="min-w-0"><Link to={`/app/jobs/${job.id}`} className="font-bold text-navy-900 hover:text-brand-600">{job.title}</Link>
              <p className="text-sm text-slate-600">{job.company} · {money(job)} · saved {timeAgo(saved_at)}</p>
              <div className="mt-1 flex gap-1.5"><Badge tone="navy">{job.source.display_name}</Badge><Badge>{job.category}</Badge>{!job.is_active && <Badge tone="red">Expired</Badge>}</div></div>
            <div className="flex gap-2"><Link to={`/app/jobs/${job.id}`}><Button variant="navy">Open details</Button></Link>
              <Button variant="danger" onClick={() => remove(job.id)}><Trash2 className="h-4 w-4" />Remove</Button></div>
          </Card>))}</div>
      )}
    </div>
  );
}
