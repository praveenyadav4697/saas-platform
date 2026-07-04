"use client";
import { useState } from "react";
import useSWR from "swr";
import { api } from "@/lib/api";
import { Badge, Button, Card } from "@/components/ui";

const fetcher = (url: string) => fetch(url).then((r) => r.json());

export default function InterviewPage({ params }: { params: { id: string } }) {
  const { data, isLoading, error, mutate } = useSWR(`${api.base}/api/interview/${params.id}`, fetcher);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Interview prep</h1>
      {isLoading && <div className="text-muted">Generating plan…</div>}
      {error && <div className="text-danger">Failed to load.</div>}
      {data && (
        <>
          <Section title="Behavioral" items={data.behavioral || []} field="question" />
          <Section title="Technical" items={data.technical || []} field="question" />
          <Section title="Coding" items={data.coding || []} field="title" sub={(x: any) => x.problem} />
          <Section title="System design" items={data.system_design || []} field="title" sub={(x: any) => x.problem} />
          <Card>
            <h2 className="font-semibold mb-2">Company research</h2>
            <ul className="list-disc pl-5 text-sm space-y-1">
              {(data.company_research || []).map((s: string, i: number) => <li key={i}>{s}</li>)}
            </ul>
          </Card>
          <Card>
            <h2 className="font-semibold mb-2">Learning</h2>
            <ul className="space-y-1.5 text-sm">
              {(data.learning || []).map((l: any, i: number) => (
                <li key={i}>
                  <Badge>{l.skill}</Badge> <span>{l.reason}</span>
                  {l.resource && <a href={l.resource} className="ml-1 underline">resource</a>}
                </li>
              ))}
            </ul>
          </Card>
        </>
      )}
    </div>
  );
}

function Section({ title, items, field, sub }: { title: string; items: any[]; field: string; sub?: (x: any) => string }) {
  return (
    <Card>
      <h2 className="font-semibold mb-2">{title}</h2>
      {items.length === 0 ? <div className="text-muted text-sm">—</div> : (
        <ol className="list-decimal pl-5 text-sm space-y-1.5">
          {items.map((it: any, i: number) => (
            <li key={i}>
              <div className="font-medium">{it[field]}</div>
              {sub && <div className="text-muted">{sub(it)}</div>}
              {it.intent && <div className="text-xs text-muted">intent: {it.intent}</div>}
              {it.star_hint && <div className="text-xs text-muted">STAR: {it.star_hint}</div>}
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}
