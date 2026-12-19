import { useNavigate } from "react-router-dom";
import api from "../services/api";
import { useAsync } from "../hooks/useAsync";
import ProfileForm from "../components/ProfileForm";
import { ErrorBox, Spinner } from "../components/ui";

export default function Onboarding() {
  const nav = useNavigate();
  const { data, loading, error, reload } = useAsync(async () => (await api.get("/profile")).data);
  return (
    <div className="min-h-full bg-mist px-4 py-10">
      <div className="mx-auto max-w-3xl">
        <h1 className="text-3xl font-extrabold text-navy-900">Set up your profile</h1>
        <p className="mb-6 mt-1 text-slate-600">The more complete it is, the better your matches. You can change anything later in Profile & settings.</p>
        {loading ? <Spinner /> : error ? <ErrorBox message={error} onRetry={reload} /> :
          <ProfileForm profile={data} submitLabel="Save and see my recommendations" onSaved={() => setTimeout(() => nav("/app/recommendations"), 900)} />}
      </div>
    </div>
  );
}
