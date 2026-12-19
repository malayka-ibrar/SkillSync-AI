import api from "../services/api";
import { useAsync } from "../hooks/useAsync";
import ProfileForm from "../components/ProfileForm";
import { Card, ErrorBox, PageHeader, Spinner } from "../components/ui";

export default function Settings() {
  const { data, loading, error, reload } = useAsync(async () => (await api.get("/profile")).data);
  return (
    <div className="max-w-3xl">
      <PageHeader title="Profile & settings" subtitle="Changes are saved to your account and trigger fresh recommendations." />
      {loading ? <Spinner /> : error ? <ErrorBox message={error} onRetry={reload} /> : (
        <div className="space-y-6">
          <Card>
            <h2 className="font-bold text-navy-900">Profile strength: {data.analysis?.completeness ?? 0}%</h2>
            <div className="mt-2 h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-brand-600" style={{ width: `${data.analysis?.completeness ?? 0}%` }} /></div>
            {data.analysis?.missing?.length > 0 && <p className="mt-2 text-sm text-slate-600">To improve matching, add: {data.analysis.missing.join(", ")}.</p>}
            <p className="mt-1 text-xs text-slate-500">Matching text analysis: {data.analysis?.embedding_backend}</p>
          </Card>
          <ProfileForm profile={data} onSaved={() => {}} />
        </div>
      )}
    </div>
  );
}
