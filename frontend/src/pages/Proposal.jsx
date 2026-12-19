import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { CheckCircle2, RefreshCw, Save, Sparkles } from "lucide-react";
import api, { errMsg } from "../services/api";
import { useAsync } from "../hooks/useAsync";
import { Badge, Button, Card, ErrorBox, Notice, PageHeader, Spinner, inputCls } from "../components/ui";

const TONES = ["professional", "friendly", "concise", "detailed"];

export default function Proposal() {
  const { jobId } = useParams();
  const job = useAsync(async () => (await api.get(`/jobs/${jobId}`)).data, [jobId]);
  const [prop, setProp] = useState(null);
  const [text, setText] = useState("");
  const [tone, setTone] = useState("professional");
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState(""); const [msg, setMsg] = useState(""); const [loadingP, setLoadingP] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const { data } = await api.get("/proposals", { params: { job_id: jobId } });
        if (data.length) { setProp(data[0]); setText(data[0].content); setTone(data[0].tone); }
      } catch (e) { setErr(errMsg(e)); }
      setLoadingP(false);
    })();
  }, [jobId]);

  const apply = (p) => { setProp(p); setText(p.content); setTone(p.tone); };
  const act = (name, fn) => async () => { setBusy(name); setErr(""); setMsg(""); try { await fn(); } catch (e) { setErr(errMsg(e)); } setBusy(""); };

  const generate = act("gen", async () => { const { data } = await api.post("/proposals/generate", { job_id: Number(jobId), tone, proposal_id: prop?.id ?? null }); apply(data); setMsg(prop ? "Regenerated. Your previous text was replaced." : "Draft created."); });
  const save = act("save", async () => { const { data } = await api.put(`/proposals/${prop.id}`, { content: text, tone }); setProp(data); setMsg("Draft saved."); });
  const approve = act("approve", async () => {
    const { data } = await api.post(`/proposals/${prop.id}/approve`, { content: text });
    setProp(data.proposal); setText(data.proposal.content); setMsg(data.note);
  });

  if (job.loading || loadingP) return <Spinner />;
  if (job.error) return <ErrorBox message={job.error} />;
  const j = job.data; const dirty = prop && text !== prop.content;
  return (
    <div className="max-w-3xl">
      <PageHeader title="Proposal" subtitle={`${j.title}${j.company ? ` · ${j.company}` : ""}`} actions={<Link to={`/app/jobs/${j.id}`} className="text-sm font-semibold text-brand-600">Job details</Link>} />
      <Card className="space-y-4">
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-sm"><span className="mb-1 block font-semibold text-navy-900">Tone</span>
            <select className={inputCls} value={tone} onChange={(e) => setTone(e.target.value)}>{TONES.map((t) => <option key={t} value={t}>{t[0].toUpperCase() + t.slice(1)}</option>)}</select></label>
          <Button onClick={generate} loading={busy === "gen"}>{prop ? <RefreshCw className="h-4 w-4" /> : <Sparkles className="h-4 w-4" />}{prop ? "Regenerate" : "Generate proposal"}</Button>
          {prop && <div className="ml-auto flex gap-2"><Badge tone={prop.status === "approved" ? "green" : "amber"}>{prop.status === "approved" ? "Approved" : "Draft"}</Badge><Badge>v{prop.version}</Badge></div>}
        </div>
        {prop ? (
          <>
            {prop.is_template ? <Notice tone="amber"><b>Template-generated.</b> {prop.generation_note} It only uses facts from your profile; review it before using it.</Notice>
              : <Notice>{prop.generation_note}</Notice>}
            <textarea className={`${inputCls} min-h-[22rem] leading-relaxed`} value={text} onChange={(e) => setText(e.target.value)} aria-label="Proposal text" />
            <p className="text-xs text-slate-500">{text.length} characters. Add details you want to include, but only claims you can back up.</p>
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={save} loading={busy === "save"} disabled={!dirty && prop.status === "draft"}><Save className="h-4 w-4" />Save draft</Button>
              <Button variant="navy" onClick={approve} loading={busy === "approve"}><CheckCircle2 className="h-4 w-4" />Approve proposal</Button>
            </div>
          </>
        ) : <p className="text-sm text-slate-600">Pick a tone and generate a draft from your profile. You can edit it before approving.</p>}
        <ErrorBox message={err} />
        <Notice tone="green">{msg}</Notice>
        {prop?.status === "approved" && (
          <Notice><p>Approved proposals are recorded in your <Link to="/app/applications" className="font-semibold text-brand-600">application tracker</Link> as “Proposal Draft”. SkillSync does not send anything to the employer. Copy the text, apply on <a className="font-semibold text-brand-600" href={j.url} target="_blank" rel="noopener noreferrer nofollow">the original listing</a>, then mark it Applied.</p>
            <Button variant="outline" className="mt-2" onClick={() => navigator.clipboard?.writeText(text).then(() => setMsg("Copied to clipboard."))}>Copy proposal text</Button></Notice>
        )}
      </Card>
    </div>
  );
}
