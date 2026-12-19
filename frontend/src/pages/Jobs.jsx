import { useState } from "react";
import api from "../services/api";
import { useAsync } from "../hooks/useAsync";
import { useSavedIds } from "../hooks/useSaved";
import JobCard from "../components/JobCard";
import RefreshJobs from "./RefreshButton";
import { Button, EmptyState, ErrorBox, PageHeader, Spinner, inputCls } from "../components/ui";

const initial = { q: "", category: "", skill: "", min_budget: "", max_budget: "", experience: "", remote: "", source: "", published_within_days: "", sort: "newest" };

export default function Jobs() {
  const [f, setF] = useState(initial);
  const [applied, setApplied] = useState(initial);
  const [page, setPage] = useState(1);
  const { ids, toggle } = useSavedIds();
  const meta = useAsync(async () => (await api.get("/jobs/meta")).data);
  const { data, loading, error, reload } = useAsync(async () => {
    const params = { page, page_size: 15, sort: applied.sort };
    for (const k of ["q", "category", "min_budget", "max_budget", "experience", "remote", "source", "published_within_days"]) if (applied[k] !== "") params[k] = applied[k];
    const skills = applied.skill.split(",").map((s) => s.trim()).filter(Boolean);
    if (skills.length) params.skill = skills;
    return (await api.get("/jobs", { params, paramsSerializer: { indexes: null } })).data;
  }, [applied, page]);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const apply = (e) => { e.preventDefault(); setPage(1); setApplied(f); };
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;
  const cats = meta.data?.categories || [], srcs = meta.data?.sources || [];

  return (
    <div>
      <PageHeader title="Job discovery" subtitle="Current listings collected from permitted public job feeds." actions={<RefreshJobs onDone={reload} />} />
      <form onSubmit={apply} className="mb-6 grid gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-4">
        <input className={inputCls} placeholder="Search title, company, description" value={f.q} onChange={set("q")} aria-label="Search" />
        <select className={inputCls} value={f.category} onChange={set("category")} aria-label="Category"><option value="">All categories</option>{cats.map((c) => <option key={c}>{c}</option>)}</select>
        <input className={inputCls} placeholder="Skills (comma separated)" value={f.skill} onChange={set("skill")} aria-label="Skills" />
        <select className={inputCls} value={f.source} onChange={set("source")} aria-label="Source"><option value="">All sources</option>{srcs.map((c) => <option key={c}>{c}</option>)}</select>
        <input type="number" min="0" className={inputCls} placeholder="Min budget" value={f.min_budget} onChange={set("min_budget")} aria-label="Minimum budget" />
        <input type="number" min="0" className={inputCls} placeholder="Max budget" value={f.max_budget} onChange={set("max_budget")} aria-label="Maximum budget" />
        <select className={inputCls} value={f.experience} onChange={set("experience")} aria-label="Experience"><option value="">Any experience</option><option value="entry">Entry</option><option value="intermediate">Intermediate</option><option value="expert">Expert</option></select>
        <select className={inputCls} value={f.remote} onChange={set("remote")} aria-label="Work mode"><option value="">Any work mode</option><option value="remote">Remote</option><option value="hybrid">Hybrid</option><option value="onsite">On-site</option><option value="unknown">Unknown</option></select>
        <select className={inputCls} value={f.published_within_days} onChange={set("published_within_days")} aria-label="Published"><option value="">Any publication date</option><option value="1">Last 24 hours</option><option value="7">Last 7 days</option><option value="30">Last 30 days</option></select>
        <select className={inputCls} value={f.sort} onChange={set("sort")} aria-label="Sort"><option value="newest">Newest published</option><option value="discovered">Recently discovered</option><option value="match">Best match</option></select>
        <div className="flex gap-2 sm:col-span-2"><Button type="submit">Apply filters</Button><Button type="button" variant="outline" onClick={() => { setF(initial); setApplied(initial); setPage(1); }}>Reset</Button></div>
      </form>
      {loading ? <Spinner /> : error ? <ErrorBox message={error} onRetry={reload} /> : data.items.length === 0 ? (
        <EmptyState title="No jobs found" text={data.total === 0 && applied === initial ? "No jobs are stored yet. Use Refresh jobs to fetch the latest listings." : "Nothing matches these filters. Try loosening them."} />
      ) : (
        <>
          <p className="mb-3 text-sm text-slate-600">{data.total} jobs</p>
          <div className="space-y-4">{data.items.map((j) => <JobCard key={j.id} job={j} percent={j.match_percent} saved={ids.has(j.id)} onToggleSave={toggle} />)}</div>
          <div className="mt-6 flex items-center justify-center gap-3 text-sm">
            <Button variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>Page {page} of {pages}
            <Button variant="outline" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
          </div>
        </>
      )}
    </div>
  );
}
