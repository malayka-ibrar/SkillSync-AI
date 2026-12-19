import { useState } from "react";
import { Link } from "react-router-dom";
import { ExternalLink } from "lucide-react";
import api, { errMsg } from "../services/api";
import { useAsync } from "../hooks/useAsync";
import { Badge, Card, EmptyState, ErrorBox, Notice, PageHeader, Spinner, STATUS_LABEL, STATUS_TONE, cx, inputCls, money, timeAgo } from "../components/ui";

const FLOW = ["saved", "proposal_draft", "applied", "pending", "shortlisted", "completed"];

function Progress({ status }) {
  if (status === "rejected") return <p className="text-xs font-semibold text-red-700">Rejected</p>;
  const idx = FLOW.indexOf(status);
  return (
    <ol className="flex gap-1" aria-label={`Progress: ${STATUS_LABEL[status]}`}>
      {FLOW.map((s, i) => <li key={s} title={STATUS_LABEL[s]} className={cx("h-1.5 flex-1 rounded-full", i <= idx ? "bg-brand-600" : "bg-slate-200")} />)}
    </ol>
  );
}

export default function Applications() {
  const [filter, setFilter] = useState("");
  const { data, loading, error, reload } = useAsync(async () => (await api.get("/applications", { params: filter ? { status: filter } : {} })).data, [filter]);
  const stats = useAsync(async () => (await api.get("/applications/stats")).data, [data]);
  const [err, setErr] = useState("");
  const change = async (id, status) => { setErr(""); try { await api.put(`/applications/${id}/status`, { status }); reload(); } catch (e) { setErr(errMsg(e)); } };
  const saveNote = async (a, notes) => { if (notes === a.notes) return; setErr(""); try { await api.put(`/applications/${a.id}/status`, { status: a.status, notes }); } catch (e) { setErr(errMsg(e)); } };
  return (
    <div>
      <PageHeader title="Application tracker" subtitle="You update statuses yourself. SkillSync never submits applications for you." />
      <div className="mb-4 flex flex-wrap gap-2">
        <button onClick={() => setFilter("")} className={cx("rounded-full border px-3 py-1 text-sm font-semibold", filter === "" ? "border-navy-900 bg-navy-900 text-white" : "border-slate-300 bg-white")}>All{stats.data ? ` (${stats.data.total})` : ""}</button>
        {Object.keys(STATUS_LABEL).map((s) => <button key={s} onClick={() => setFilter(s)} className={cx("rounded-full border px-3 py-1 text-sm font-semibold", filter === s ? "border-navy-900 bg-navy-900 text-white" : "border-slate-300 bg-white")}>{STATUS_LABEL[s]}{stats.data ? ` (${stats.data.by_status[s]})` : ""}</button>)}
      </div>
      {stats.data?.shortlist_rate != null && <div className="mb-4"><Notice>Shortlist rate across submitted applications: <b>{Math.round(stats.data.shortlist_rate * 100)}%</b> ({stats.data.submitted} submitted).</Notice></div>}
      <ErrorBox message={err} />
      {loading ? <Spinner /> : error ? <ErrorBox message={error} onRetry={reload} /> : data.length === 0 ? (
        <EmptyState title="No applications here" text="Approve a proposal or use Track application on a job to start tracking." action={<Link to="/app/recommendations" className="font-semibold text-brand-600">Find a job</Link>} />
      ) : (
        <div className="space-y-3">{data.map((a) => (
          <Card key={a.id} className="space-y-3">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0"><Link to={`/app/jobs/${a.job.id}`} className="font-bold text-navy-900 hover:text-brand-600">{a.job.title}</Link>
                <p className="text-sm text-slate-600">{a.job.company} · {money(a.job)} · updated {timeAgo(a.updated_at)}</p></div>
              <div className="flex items-center gap-2"><Badge tone={STATUS_TONE[a.status]}>{STATUS_LABEL[a.status]}</Badge>
                <select aria-label="Change status" className={`${inputCls} !w-auto`} value={a.status} onChange={(e) => change(a.id, e.target.value)}>
                  {Object.entries(STATUS_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>
            </div>
            <Progress status={a.status} />
            <textarea defaultValue={a.notes} onBlur={(e) => saveNote(a, e.target.value)} placeholder="Notes (saved when you click away)" rows={2} className={inputCls} aria-label="Notes" />
            <div className="flex flex-wrap gap-4 text-sm font-semibold">
              {a.proposal_id && <Link to={`/app/proposal/${a.job.id}`} className="text-brand-600">View proposal</Link>}
              <Link to="/app/feedback" className="text-brand-600">Give feedback</Link>
              <a href={a.job.url} target="_blank" rel="noopener noreferrer nofollow" className="inline-flex items-center gap-1 text-brand-600"><ExternalLink className="h-4 w-4" />Original listing</a>
            </div>
            <details className="text-xs text-slate-500"><summary className="cursor-pointer font-semibold">History</summary>
              <ul className="mt-1 space-y-0.5">{(a.status_history || []).map((h, i) => <li key={i}>{STATUS_LABEL[h.status]} · {new Date(h.at).toLocaleString()}{h.note ? ` · ${h.note}` : ""}</li>)}</ul></details>
          </Card>))}</div>
      )}
    </div>
  );
}
