import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api from "../services/api";
import { useAsync } from "../hooks/useAsync";
import JobCard from "../components/JobCard";
import RefreshJobs from "./RefreshButton";
import { Card, EmptyState, ErrorBox, PageHeader, Spinner, STATUS_LABEL, timeAgo } from "../components/ui";

const Stat = ({ label, value, sub }) => (<Card><p className="text-sm font-semibold text-slate-500">{label}</p><p className="mt-1 text-3xl font-extrabold text-navy-900">{value}</p>{sub && <p className="text-xs text-slate-500">{sub}</p>}</Card>);
const COLORS = ["#94a3b8", "#f59e0b", "#2563eb", "#3b82f6", "#059669", "#dc2626", "#0b1f3a"];

export default function Dashboard() {
  const { data, loading, error, reload } = useAsync(async () => {
    const [s, a] = await Promise.all([api.get("/dashboard/stats"), api.get("/dashboard/recent-activity")]);
    return { s: s.data, a: a.data };
  });
  if (loading) return <Spinner />;
  if (error) return <ErrorBox message={error} onRetry={reload} />;
  const { s, a } = data;
  const statusData = Object.entries(s.applications_by_status).map(([k, v]) => ({ name: STATUS_LABEL[k], count: v }));
  return (
    <div>
      <PageHeader title="Dashboard" subtitle={s.last_discovery_at ? `Jobs last fetched ${timeAgo(s.last_discovery_at)}` : "No jobs fetched yet"} actions={<RefreshJobs onDone={reload} />} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Stat label="Discovered jobs" value={s.total_jobs} /><Stat label="Relevant for you" value={s.relevant_jobs} sub="50%+ match" />
        <Stat label="Saved jobs" value={s.saved_jobs} /><Stat label="Active applications" value={s.active_applications} /><Stat label="Shortlisted" value={s.shortlisted} />
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <h2 className="mb-3 font-bold text-navy-900">Applications by status</h2>
          <div className="h-60"><ResponsiveContainer width="100%" height="100%"><BarChart data={statusData}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="name" tick={{ fontSize: 11 }} /><YAxis allowDecimals={false} /><Tooltip />
            <Bar dataKey="count" radius={[4, 4, 0, 0]}>{statusData.map((_, i) => <Cell key={i} fill={COLORS[i]} />)}</Bar></BarChart></ResponsiveContainer></div>
        </Card>
        <Card>
          <h2 className="mb-3 font-bold text-navy-900">Profile strength</h2>
          <p className="text-3xl font-extrabold text-navy-900">{s.profile_completeness}%</p>
          <div className="mt-2 h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-brand-600" style={{ width: `${s.profile_completeness}%` }} /></div>
          <p className="mt-3 text-sm text-slate-600">Average match across your jobs: <b>{s.avg_match_percent}%</b></p>
          <h3 className="mb-1 mt-4 text-sm font-bold text-navy-900">Jobs by source</h3>
          {s.jobs_by_source.length ? s.jobs_by_source.map((x) => <p key={x.source} className="flex justify-between text-sm text-slate-600"><span>{x.source}</span><b>{x.count}</b></p>) : <p className="text-sm text-slate-500">None yet.</p>}
          <Link to="/app/settings" className="mt-4 inline-block text-sm font-semibold text-brand-600">Improve profile</Link>
        </Card>
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <h2 className="font-bold text-navy-900">Top recommendations</h2>
          {s.top_recommendations.length === 0 ? <EmptyState title="No recommendations yet" text="Add skills to your profile and refresh jobs to see matches." action={<Link to="/app/settings" className="font-semibold text-brand-600">Edit profile</Link>} />
            : s.top_recommendations.map((r) => <JobCard key={r.job.id} job={r.job} match={r.match} />)}
        </div>
        <Card className="h-fit"><h2 className="mb-3 font-bold text-navy-900">Recent activity</h2>
          {a.length === 0 ? <p className="text-sm text-slate-500">Nothing yet. Save a job or draft a proposal to get started.</p> :
            <ul className="space-y-3">{a.map((e, i) => <li key={i} className="text-sm"><p className="text-slate-800">{e.text}</p><p className="text-xs text-slate-500">{timeAgo(e.at)}</p></li>)}</ul>}
        </Card>
      </div>
    </div>
  );
}
