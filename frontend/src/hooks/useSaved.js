import { useCallback, useEffect, useState } from "react";
import api from "../services/api";

export function useSavedIds() {
  const [ids, setIds] = useState(new Set());
  useEffect(() => { api.get("/saved-jobs").then((r) => setIds(new Set(r.data.map((s) => s.job.id)))).catch(() => {}); }, []);
  const toggle = useCallback(async (jobId) => {
    const has = ids.has(jobId);
    if (has) await api.delete(`/saved-jobs/${jobId}`); else await api.post(`/saved-jobs/${jobId}`);
    setIds((prev) => { const n = new Set(prev); has ? n.delete(jobId) : n.add(jobId); return n; });
  }, [ids]);
  return { ids, toggle };
}
