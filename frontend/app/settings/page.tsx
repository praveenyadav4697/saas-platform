"use client";
import { useState } from "react";
import useSWR from "swr";
import { api } from "@/lib/api";
import { Badge, Button, Card } from "@/components/ui";

const fetcher = (url: string) => fetch(url).then((r) => r.json());

export default function SettingsPage() {
  const { data: settings } = useSWR(`${api.base}/api/settings`, fetcher);
  const { data: profile, mutate: mutateProfile } = useSWR(`${api.base}/api/profile`, fetcher);
  const { data: sources, mutate: mutateSources } = useSWR(`${api.base}/api/sources`, fetcher);

  const [newSource, setNewSource] = useState({ kind: "rss", name: "", config: "" });

  async function addSource() {
    let config: any = {};
    try {
      config = newSource.config ? JSON.parse(newSource.config) : {};
    } catch {
      alert("Config must be valid JSON");
      return;
    }
    await api.createSource({ kind: newSource.kind, name: newSource.name, config, enabled: true });
    setNewSource({ kind: "rss", name: "", config: "" });
    mutateSources();
  }

  async function updatePrefs(field: string, value: any) {
    const current = (profile?.preferences) || {};
    const next = { ...current, [field]: value };
    await fetch(`${api.base}/api/profile/preferences`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(next),
    });
    mutateProfile();
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Settings</h1>

      <Card>
        <h2 className="font-semibold mb-2">Feature flags</h2>
        <div className="text-sm space-y-1">
          <div>Playwright scraper: {settings?.playwright_scraper_enabled ? <Badge tone="warn">enabled</Badge> : <Badge>off</Badge>}</div>
          <div>Auto-apply: {settings?.auto_apply_authorized ? <Badge tone="warn">authorized</Badge> : <Badge>off</Badge>}</div>
          <div className="text-xs text-muted">See docs/scraping-policy.md before turning these on.</div>
        </div>
      </Card>

      <Card>
        <h2 className="font-semibold mb-2">Career preferences</h2>
        <p className="text-xs text-muted mb-2">Used by the matcher to filter and weight jobs.</p>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
          <Field label="Min match score" type="number" step="0.05" min={0} max={1}
                 value={profile?.preferences?.min_match_score ?? 0.5}
                 onChange={(v) => updatePrefs("min_match_score", parseFloat(v))} />
          <Field label="Daily application target" type="number" min={0}
                 value={profile?.preferences?.daily_application_target ?? 3}
                 onChange={(v) => updatePrefs("daily_application_target", parseInt(v, 10))} />
          <Field label="Min salary"
                 value={profile?.preferences?.min_salary ?? ""}
                 onChange={(v) => updatePrefs("min_salary", v ? parseInt(v, 10) : null)} />
          <Field label="Remote"
                 value={profile?.preferences?.remote ?? "any"}
                 onChange={(v) => updatePrefs("remote", v)} />
          <Field label="Preferred titles (comma-separated)"
                 value={(profile?.preferences?.preferred_titles ?? []).join(", ")}
                 onChange={(v) => updatePrefs("preferred_titles", v.split(",").map((s: string) => s.trim()).filter(Boolean))} />
          <Field label="Preferred technologies"
                 value={(profile?.preferences?.preferred_technologies ?? []).join(", ")}
                 onChange={(v) => updatePrefs("preferred_technologies", v.split(",").map((s: string) => s.trim()).filter(Boolean))} />
          <Field label="Excluded companies"
                 value={(profile?.preferences?.excluded_companies ?? []).join(", ")}
                 onChange={(v) => updatePrefs("excluded_companies", v.split(",").map((s: string) => s.trim()).filter(Boolean))} />
        </div>
      </Card>

      <Card>
        <h2 className="font-semibold mb-2">Job sources</h2>
        <div className="space-y-1.5">
          {(sources || []).map((s: any) => (
            <div key={s.id} className="flex items-center justify-between rounded border border-border bg-bg px-2 py-1 text-sm">
              <div>
                <Badge>{s.kind}</Badge> <span className="ml-1 font-medium">{s.name}</span>
                {s.last_polled_at && <span className="text-xs text-muted ml-2">last polled {s.last_polled_at.slice(0, 16).replace("T", " ")}</span>}
                {s.last_error && <span className="text-xs text-danger ml-2">{s.last_error}</span>}
              </div>
              <div className="flex gap-1.5">
                <Button variant="ghost" onClick={async () => { await api.pollSource(s.id); mutateSources(); }}>Poll</Button>
                <Button variant="ghost" onClick={async () => { await api.deleteSource(s.id); mutateSources(); }}>×</Button>
              </div>
            </div>
          ))}
        </div>
        <div className="mt-3 grid grid-cols-1 md:grid-cols-3 gap-2 text-sm">
          <select className="rounded border border-border bg-bg px-2 py-1" value={newSource.kind} onChange={(e) => setNewSource({ ...newSource, kind: e.target.value })}>
            <option value="rss">rss</option>
            <option value="greenhouse">greenhouse</option>
            <option value="lever">lever</option>
            <option value="ashby">ashby</option>
            <option value="playwright">playwright</option>
          </select>
          <input className="rounded border border-border bg-bg px-2 py-1" placeholder="Name" value={newSource.name} onChange={(e) => setNewSource({ ...newSource, name: e.target.value })} />
          <input className="rounded border border-border bg-bg px-2 py-1" placeholder='Config JSON (e.g. {"feeds":["…"]} or {"board":"stripe"})' value={newSource.config} onChange={(e) => setNewSource({ ...newSource, config: e.target.value })} />
        </div>
        <div className="mt-2"><Button onClick={addSource} disabled={!newSource.name}>Add source</Button></div>
      </Card>
    </div>
  );
}

function Field({ label, value, onChange, type = "text", ...rest }: { label: string; value: any; onChange: (v: string) => void } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="block">
      <span className="text-xs text-muted">{label}</span>
      <input
        type={type}
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value)}
        {...rest}
        className="w-full rounded border border-border bg-bg px-2 py-1 mt-0.5"
      />
    </label>
  );
}
