import { useState } from "react";
import { RefreshCw } from "lucide-react";
import api, { errMsg } from "../services/api";
import { Button, ErrorBox, Notice } from "../components/ui";

export default function RefreshJobs({ onDone }) {
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState(null);
  const [err, setErr] = useState("");
  const run = async () => {
    setBusy(true); setErr(""); setRes(null);
    try { const { data } = await api.post("/jobs/refresh"); setRes(data); onDone?.(data); } catch (e) { setErr(errMsg(e)); }
    setBusy(false);
  };
  return (
    <div className="space-y-2">
      <Button onClick={run} loading={busy}><RefreshCw className="h-4 w-4" />{busy ? "Fetching jobs…" : "Refresh jobs"}</Button>
      <ErrorBox message={err} />
      {res && (
        <Notice tone="green">
          <p className="font-semibold">{res.discovery.new} new, {res.discovery.updated} updated, {res.discovery.duplicates} duplicates skipped, {res.discovery.expired} expired. Your matches were recalculated ({res.suitable_count} suitable).</p>
          <ul className="mt-1 text-xs">
            {res.discovery.sources.map((s) => <li key={s.source}>{s.source}: {s.status}{s.status === "success" ? ` (${s.fetched} fetched)` : s.error ? ` — ${s.error}` : ""}</li>)}
          </ul>
        </Notice>
      )}
    </div>
  );
}
