"use client";
import useSWR from "swr";
import { api } from "@/lib/api";
import { Card, StatTile } from "@/components/ui";

const fetcher = (url: string) => fetch(url).then((r) => r.json());

export default function DashboardPage() {
  const { data, error } = useSWR(`${api.base}/api/dashboard/summary`, fetcher, { refreshInterval: 5000 });

  if (error) return <div className="text-danger">Failed to load dashboard.</div>;
  if (!data) return <div className="text-muted">Loading…</div>;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Dashboard</h1>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatTile label="Jobs discovered" value={data.total_jobs} />
        <StatTile label="High-priority" value={data.high_priority_jobs} sub="≥ 75% match" />
        <StatTile label="Applications" value={data.total_applications} />
        <StatTile label="Interviews" value={data.interviews_scheduled} />
        <StatTile label="Offers" value={data.offers} tone="success" />
        <StatTile label="Rejections" value={data.rejections} />
        <StatTile label="Daily target" value="— " sub="set in Settings" />
        <StatTile label="By state" value={Object.keys(data.by_state || {}).length} sub="distinct states" />
      </div>

      <Card>
        <h2 className="font-semibold mb-2">Recent activity</h2>
        {(data.recent_activity || []).length === 0 ? (
          <div className="text-muted">No jobs yet — add a source in <a className="underline" href="/settings">Settings</a>.</div>
        ) : (
          <ul className="divide-y divide-border">
            {data.recent_activity.map((a: any) => (
              <li key={a.job_id} className="py-2 flex items-center justify-between">
                <div>
                  <div className="font-medium">{a.title}</div>
                  <div className="text-xs text-muted">{a.company}</div>
                </div>
                <div className="text-xs text-muted">{a.at?.slice(0, 16).replace("T", " ")}</div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
