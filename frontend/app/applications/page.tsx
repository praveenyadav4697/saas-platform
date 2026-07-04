"use client";
import useSWR from "swr";
import { api } from "@/lib/api";
import { Badge, Button, Card } from "@/components/ui";
import Link from "next/link";

const fetcher = (url: string) => fetch(url).then((r) => r.json());

const COLUMNS = [
  "saved",
  "interested",
  "resume_generated",
  "ready",
  "applied",
  "assessment",
  "interview",
  "offer",
  "rejected",
  "withdrawn",
];

export default function ApplicationsPage() {
  const { data, mutate, isLoading } = useSWR(`${api.base}/api/applications`, fetcher);
  if (isLoading) return <div className="text-muted">Loading…</div>;
  const items = data || [];
  const grouped: Record<string, any[]> = Object.fromEntries(COLUMNS.map((c) => [c, []]));
  for (const a of items) grouped[a.state]?.push(a);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Applications</h1>
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {COLUMNS.map((col) => (
          <div key={col} className="space-y-2">
            <div className="flex items-center justify-between text-sm font-semibold">
              <span className="capitalize">{col.replace("_", " ")}</span>
              <Badge>{grouped[col].length}</Badge>
            </div>
            <div className="space-y-2">
              {grouped[col].map((a) => (
                <Card key={a.id} className="hover:border-accent transition">
                  <div className="font-medium text-sm">{a.job?.title || a.job_id}</div>
                  <div className="text-xs text-muted">{a.job?.company || ""}</div>
                  {a.match_overall != null && (
                    <div className="mt-1">
                      <Badge tone={a.match_priority === "high" ? "success" : "default"}>
                        {Math.round((a.match_overall || 0) * 100)}%
                      </Badge>
                    </div>
                  )}
                  <div className="mt-2 flex flex-col gap-1">
                    <Link href={`/interview/${a.id}`} className="text-xs underline">Interview prep</Link>
                    <Button
                      variant="ghost"
                      onClick={async () => {
                        await api.prepareApplication(a.id);
                        mutate();
                      }}
                    >
                      Build package
                    </Button>
                  </div>
                </Card>
              ))}
              {grouped[col].length === 0 && <div className="text-xs text-muted">—</div>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
