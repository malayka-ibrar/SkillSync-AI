import { Link } from "react-router-dom";
import { Bookmark, BookmarkCheck, ExternalLink, MapPin, Clock, Wallet } from "lucide-react";
import { Badge, Button, Card, ScoreRing, Skills, money, timeAgo } from "./ui";

export default function JobCard({ job, match, percent, saved, onToggleSave, busy }) {
  const pct = match?.percent ?? percent;
  return (
    <Card className="flex gap-4">
      {pct != null && <ScoreRing percent={pct} />}
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <Link to={`/app/jobs/${job.id}`} className="block truncate text-base font-bold text-navy-900 hover:text-brand-600">{job.title}</Link>
            <p className="text-sm text-slate-600">{job.company || "Company not listed"}</p>
          </div>
          <div className="flex gap-1.5">
            <Badge tone="navy">{job.source.display_name}</Badge>
            <Badge>{job.category}</Badge>
          </div>
        </div>
        <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
          <span className="inline-flex items-center gap-1"><Wallet className="h-3.5 w-3.5" />{money(job)}</span>
          <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" />{job.remote_status}{job.location ? ` · ${job.location}` : ""}</span>
          <span className="inline-flex items-center gap-1" title={`Discovered ${timeAgo(job.discovered_at)}`}><Clock className="h-3.5 w-3.5" />Published {timeAgo(job.published_at)}</span>
          {job.experience_level && <span>Level: {job.experience_level}</span>}
        </div>
        {match && (
          <div className="mt-3 space-y-2">
            <p className="text-sm text-slate-700">{match.explanation}</p>
            <div className="flex flex-wrap gap-x-6 gap-y-2">
              <div><span className="mr-2 text-xs font-semibold text-emerald-700">Matched</span>{match.matched_skills.length ? <Skills items={match.matched_skills} tone="green" /> : <span className="text-xs text-slate-500">none</span>}</div>
              <div><span className="mr-2 text-xs font-semibold text-amber-700">Missing</span>{match.missing_skills.length ? <Skills items={match.missing_skills} tone="amber" /> : <span className="text-xs text-slate-500">none</span>}</div>
            </div>
            {match.rank_explanation && <p className="text-xs text-slate-500">Ranked #{match.rank}: {match.rank_explanation}</p>}
          </div>
        )}
        {!match && <div className="mt-3"><Skills items={job.skills} /></div>}
        <div className="mt-3 flex flex-wrap gap-2">
          <Link to={`/app/jobs/${job.id}`}><Button variant="navy" className="!py-1.5">Details</Button></Link>
          {onToggleSave && (
            <Button variant="outline" className="!py-1.5" onClick={() => onToggleSave(job.id)} loading={busy}>
              {saved ? <BookmarkCheck className="h-4 w-4 text-brand-600" /> : <Bookmark className="h-4 w-4" />}{saved ? "Saved" : "Save"}
            </Button>
          )}
          <a href={job.url} target="_blank" rel="noopener noreferrer nofollow" className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-semibold text-brand-700 hover:bg-brand-50">
            <ExternalLink className="h-4 w-4" />View on {job.source.display_name}
          </a>
        </div>
      </div>
    </Card>
  );
}
