import { useState } from "react";
import { Plus, Trash2, X } from "lucide-react";
import api, { errMsg } from "../services/api";
import { Badge, Button, Card, ErrorBox, Field, Notice, inputCls } from "./ui";

const blank = { exp: { title: "", company: "", start: "", end: "", description: "" }, edu: { institution: "", degree: "", field: "", year: "" }, cert: { name: "", issuer: "", year: "" } };

function ListEditor({ title, items, setItems, template, fields }) {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between"><h3 className="font-bold text-navy-900">{title}</h3>
        <Button type="button" variant="ghost" onClick={() => setItems([...items, { ...template }])}><Plus className="h-4 w-4" />Add</Button></div>
      {items.length === 0 && <p className="text-sm text-slate-500">Nothing added yet.</p>}
      {items.map((it, i) => (
        <div key={i} className="grid gap-2 rounded-lg border border-slate-200 p-3 sm:grid-cols-2">
          {fields.map(([k, label, wide]) => (
            <div key={k} className={wide ? "sm:col-span-2" : ""}>
              {wide ? <textarea className={inputCls} rows={2} placeholder={label} value={it[k] || ""} onChange={(e) => setItems(items.map((x, j) => j === i ? { ...x, [k]: e.target.value } : x))} />
                : <input className={inputCls} placeholder={label} value={it[k] || ""} onChange={(e) => setItems(items.map((x, j) => j === i ? { ...x, [k]: e.target.value } : x))} />}
            </div>
          ))}
          <div className="sm:col-span-2 text-right"><button type="button" onClick={() => setItems(items.filter((_, j) => j !== i))} className="inline-flex items-center gap-1 text-xs font-semibold text-red-700"><Trash2 className="h-3.5 w-3.5" />Remove</button></div>
        </div>
      ))}
    </div>
  );
}

export function SkillsEditor({ skills, onChange, onResult }) {
  const [name, setName] = useState("");
  const [kind, setKind] = useState("technical");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const add = async (e) => {
    e.preventDefault(); if (!name.trim()) return;
    setBusy(true); setErr("");
    try { const { data } = await api.post("/profile/skills", { name: name.trim(), kind }); onChange(data.skills); onResult?.(data); setName(""); }
    catch (x) { setErr(errMsg(x)); }
    setBusy(false);
  };
  const remove = async (id) => {
    setErr("");
    try { const { data } = await api.delete(`/profile/skills/${id}`); onChange(data.skills); onResult?.(data); } catch (x) { setErr(errMsg(x)); }
  };
  return (
    <div className="space-y-3">
      <ErrorBox message={err} />
      <div className="flex flex-wrap gap-2">
        {skills.length === 0 && <p className="text-sm text-slate-500">No skills yet. Add at least three for good matches.</p>}
        {skills.map((s) => (
          <span key={s.id} className="inline-flex items-center gap-1 rounded-full bg-brand-100 py-1 pl-3 pr-1.5 text-sm font-semibold text-brand-700">
            {s.name}{s.kind === "non_technical" && <span className="text-xs font-normal">(soft)</span>}
            <button type="button" aria-label={`Remove ${s.name}`} onClick={() => remove(s.id)} className="rounded-full p-0.5 hover:bg-brand-500/20"><X className="h-3.5 w-3.5" /></button>
          </span>
        ))}
      </div>
      <form onSubmit={add} className="flex flex-wrap gap-2">
        <input className={`${inputCls} max-w-xs`} placeholder="e.g. Python, React, SEO" value={name} onChange={(e) => setName(e.target.value)} aria-label="Skill name" />
        <select className={`${inputCls} max-w-[11rem]`} value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Skill type">
          <option value="technical">Technical</option><option value="non_technical">Non-technical</option>
        </select>
        <Button type="submit" loading={busy}>Add skill</Button>
      </form>
    </div>
  );
}

export default function ProfileForm({ profile, onSaved, submitLabel = "Save changes" }) {
  const p = profile, pr = profile.preferences;
  const [f, setF] = useState({
    full_name: p.full_name, headline: p.headline, bio: p.bio, experience_level: p.experience_level, years_experience: p.years_experience,
    weekly_availability: p.weekly_availability, portfolio_url: p.portfolio_url, github_url: p.github_url, linkedin_url: p.linkedin_url,
    min_budget: pr.min_budget ?? "", max_budget: pr.max_budget ?? "", currency: pr.currency, budget_period: pr.budget_period,
    work_mode: pr.work_mode, preferred_locations: (pr.preferred_locations || []).join(", "), preferred_categories: pr.preferred_categories || [],
  });
  const [exp, setExp] = useState(p.work_experience || []);
  const [edu, setEdu] = useState(p.education || []);
  const [cert, setCert] = useState(p.certifications || []);
  const [skills, setSkills] = useState(p.skills);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const toggleCat = (c) => setF({ ...f, preferred_categories: f.preferred_categories.includes(c) ? f.preferred_categories.filter((x) => x !== c) : [...f.preferred_categories, c] });

  const save = async (e) => {
    e.preventDefault(); setBusy(true); setErr(""); setMsg("");
    const num = (v) => (v === "" || v == null ? null : Number(v));
    const body = {
      full_name: f.full_name, headline: f.headline, bio: f.bio, experience_level: f.experience_level, years_experience: Number(f.years_experience) || 0,
      weekly_availability: Number(f.weekly_availability) || 0, portfolio_url: f.portfolio_url, github_url: f.github_url, linkedin_url: f.linkedin_url,
      work_experience: exp.filter((x) => x.title?.trim()), education: edu.filter((x) => x.institution?.trim()), certifications: cert.filter((x) => x.name?.trim()),
      preferred_categories: f.preferred_categories, currency: f.currency, budget_period: f.budget_period, work_mode: f.work_mode,
      preferred_locations: f.preferred_locations.split(",").map((s) => s.trim()).filter(Boolean),
      min_budget: num(f.min_budget), max_budget: num(f.max_budget), clear_budget: num(f.min_budget) == null && num(f.max_budget) == null,
    };
    try {
      const { data } = await api.put("/profile", body);
      setSkills(data.skills);
      setMsg(data.recommendations_updated ? `Saved. Your recommendations were recalculated (${data.suitable_count} suitable jobs found).` : "Saved. No matching-relevant changes, so recommendations stay as they were.");
      onSaved?.(data);
    } catch (x) { setErr(errMsg(x)); }
    setBusy(false);
  };

  return (
    <form onSubmit={save} className="space-y-6">
      <Card className="space-y-4">
        <h2 className="text-lg font-bold text-navy-900">About you</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Full name"><input className={inputCls} value={f.full_name} onChange={set("full_name")} required minLength={2} /></Field>
          <Field label="Professional headline"><input className={inputCls} value={f.headline} onChange={set("headline")} placeholder="Backend developer focused on data APIs" maxLength={200} /></Field>
        </div>
        <Field label="Biography" hint="Skills mentioned here are detected automatically and added to your skill list."><textarea className={inputCls} rows={4} value={f.bio} onChange={set("bio")} maxLength={5000} /></Field>
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="Experience level"><select className={inputCls} value={f.experience_level} onChange={set("experience_level")}><option value="entry">Entry</option><option value="intermediate">Intermediate</option><option value="expert">Expert</option></select></Field>
          <Field label="Years of experience"><input type="number" min="0" max="60" step="0.5" className={inputCls} value={f.years_experience} onChange={set("years_experience")} /></Field>
          <Field label="Weekly availability (hours)"><input type="number" min="0" max="100" className={inputCls} value={f.weekly_availability} onChange={set("weekly_availability")} /></Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="Portfolio URL"><input className={inputCls} value={f.portfolio_url} onChange={set("portfolio_url")} placeholder="https://" /></Field>
          <Field label="GitHub URL"><input className={inputCls} value={f.github_url} onChange={set("github_url")} placeholder="https://github.com/…" /></Field>
          <Field label="LinkedIn URL"><input className={inputCls} value={f.linkedin_url} onChange={set("linkedin_url")} placeholder="https://linkedin.com/in/…" /></Field>
        </div>
      </Card>

      <Card className="space-y-3">
        <h2 className="text-lg font-bold text-navy-900">Skills</h2>
        <p className="text-sm text-slate-600">Skills save immediately and refresh your recommendations.</p>
        <SkillsEditor skills={skills} onChange={setSkills} onResult={(d) => d.recommendations_updated && setMsg(`Skills updated. ${d.suitable_count} suitable jobs found.`)} />
      </Card>

      <Card className="space-y-6">
        <ListEditor title="Work experience" items={exp} setItems={setExp} template={blank.exp}
          fields={[["title", "Job title"], ["company", "Company"], ["start", "Start (e.g. 2022-01)"], ["end", "End or 'present'"], ["description", "What you did", true]]} />
        <ListEditor title="Education" items={edu} setItems={setEdu} template={blank.edu}
          fields={[["institution", "Institution"], ["degree", "Degree"], ["field", "Field of study"], ["year", "Year"]]} />
        <ListEditor title="Certifications" items={cert} setItems={setCert} template={blank.cert}
          fields={[["name", "Certification name"], ["issuer", "Issuer"], ["year", "Year"]]} />
      </Card>

      <Card className="space-y-4">
        <h2 className="text-lg font-bold text-navy-900">Preferences</h2>
        <div>
          <span className="mb-2 block text-sm font-semibold text-navy-900">Preferred categories</span>
          <div className="flex flex-wrap gap-2">
            {(p.available_categories || []).map((c) => (
              <button type="button" key={c} onClick={() => toggleCat(c)} aria-pressed={f.preferred_categories.includes(c)}
                className={`rounded-full border px-3 py-1 text-sm font-semibold ${f.preferred_categories.includes(c) ? "border-brand-600 bg-brand-600 text-white" : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"}`}>{c}</button>
            ))}
          </div>
        </div>
        <div className="grid gap-4 sm:grid-cols-4">
          <Field label="Minimum budget"><input type="number" min="0" className={inputCls} value={f.min_budget} onChange={set("min_budget")} /></Field>
          <Field label="Maximum budget"><input type="number" min="0" className={inputCls} value={f.max_budget} onChange={set("max_budget")} /></Field>
          <Field label="Currency"><input className={inputCls} value={f.currency} onChange={set("currency")} maxLength={3} /></Field>
          <Field label="Budget is per"><select className={inputCls} value={f.budget_period} onChange={set("budget_period")}><option value="hourly">Hour</option><option value="monthly">Month</option><option value="yearly">Year</option></select></Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Work preference"><select className={inputCls} value={f.work_mode} onChange={set("work_mode")}><option value="any">No preference</option><option value="remote">Remote</option><option value="hybrid">Hybrid</option><option value="onsite">On-site</option></select></Field>
          <Field label="Preferred locations" hint="Comma separated. Used for on-site and hybrid roles."><input className={inputCls} value={f.preferred_locations} onChange={set("preferred_locations")} placeholder="Islamabad, Lahore" /></Field>
        </div>
      </Card>

      <ErrorBox message={err} />
      <Notice tone="green">{msg}</Notice>
      <Button type="submit" loading={busy}>{submitLabel}</Button>
    </form>
  );
}
