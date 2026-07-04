"use client";
import { useState } from "react";
import useSWR from "swr";
import { api } from "@/lib/api";
import { Badge, Button, Card, NavLink } from "@/components/ui";

const fetcher = (url: string) => fetch(url).then((r) => r.json());

export default function JobsPage() {
  const [minScore, setMinScore] = useState(0);
  const [priority, setPriority] = useState<string>("");
  const qs = new URLSearchParams();
  if (minScore) qs.set("min_overall", String(minScore));
  if (priority) qs.set("priority", priority);
  const { data, mutate, isLoading } = useSWR(`${api.base}/api/jobs?${qs}`, fetcher);

  const [ingest, setIngest] = useState({ url: "", description: "", company: "", title: "", location: "" });
  const [busyId, setBusyId] = useState<string | null>(null);

  async function doIngest() {
    if (!ingest.url && !ingest.description) return;
    await api.ingestJob(ingest);
    setIngest({ url: "", description: "", company: "", title: "", location: "" });
    mutate();
  }

  async function doAction(jobId: string, fn: () => Promise<any>) {
    setBusyId(jobId);
    try {
      await fn();
      mutate();
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Jobs</h1>
        <div className="flex gap-2 items-center text-sm">
          <label>Min score</label>
          <input type="range" min={0} max={1} step={0.05} value={minScore} onChange={(e) => setMinScore(parseFloat(e.target.value))} />
          <span className="font-mono w-10">{minScore.toFixed(2)}</span>
          <label className="ml-4">Priority</label>
          <select value={priority} onChange={(e) => setPriority(e.target.value)} className="rounded border border-border bg-card px-2 py-1">
            <option value="">any</option>
            <option value="high">high</option>
            <option value="medium">medium</option>
            <option value="low">low</option>
          </select>
        </div>
      </div>

      <Card>
        <h2 className="font-semibold mb-2">Add a job manually</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
          <input className="rounded border border-border bg-bg px-2 py-1" placeholder="URL (optional)" value={ingest.url} onChange={(e) => setIngest({ ...ingest, url: e.target.value })} />
          <input className="rounded border border-border bg-bg px-2 py-1" placeholder="Company (optional)" value={ingest.company} onChange={(e) => setIngest({ ...ingest, company: e.target.value })} />
          <input className="rounded border border-border bg-bg px-2 py-1" placeholder="Title (optional)" value={ingest.title} onChange={(e) => setIngest({ ...ingest, title: e.target.value })} />
          <input className="rounded border border-border bg-bg px-2 py-1" placeholder="Location (optional)" value={ingest.location} onChange={(e) => setIngest({ ...ingest, location: e.target.value })} />
          <textarea className="rounded border border-border bg-bg px-2 py-1 md:col-span-2" placeholder="…or paste a job description" rows={4} value={ingest.description} onChange={(e) => setIngest({ ...ingest, description: e.target.value })} />
        </div>
        <div className="mt-2">
          <Button onClick={doIngest}>Ingest + match</Button>
        </div>
      </Card>

      {isLoading ? (
        <div className="text-muted">Loading…</div>
      ) : (
        <ul className="space-y-2">
          {(data?.items || []).map((j: any) => (
            <li key={j.id}>
              <Card className="hover:border-accent transition">
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <a href={j.url} target="_blank" rel="noreferrer" className="font-semibold hover:underline">{j.title}</a>
                      <span className="text-muted">@ {j.company}</span>
                      {j.match_priority && (
                        <Badge tone={j.match_priority === "high" ? "success" : j.match_priority === "medium" ? "warn" : "default"}>
                          {j.match_priority} · {Math.round((j.match_overall || 0) * 100)}%
                        </Badge>
                      )}
                      {j.remote_type && j.remote_type !== "unknown" && <Badge>{j.remote_type}</Badge>}
                      {j.location && <span className="text-xs text-muted">{j.location}</span>}
                    </div>
                    <p className="text-sm text-muted mt-1 line-clamp-2">{j.description}</p>
                  </div>
                  <div className="flex flex-col gap-1.5 items-end">
                    <Button variant="secondary" disabled={busyId === j.id} onClick={() => doAction(j.id, () => api.tailorJob(j.id))}>
                      Tailor resume
                    </Button>
                    <Button variant="ghost" disabled={busyId === j.id} onClick={() => doAction(j.id, () => api.coverLetterJob(j.id))}>
                      Cover letter
                    </Button>
                    <Button variant="ghost" disabled={busyId === j.id} onClick={() => doAction(j.id, () => api.createApplication(j.id).then(() => api.patchApplication(j.id, { state: "interested" })))}>
                      Interested
                    </Button>
                  </div>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
