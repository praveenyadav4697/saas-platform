"use client";
import { useState } from "react";
import useSWR from "swr";
import { api } from "@/lib/api";
import { Badge, Button, Card } from "@/components/ui";

const fetcher = (url: string) => fetch(url).then((r) => r.json());

export default function ResumePage() {
  const { data, mutate } = useSWR(`${api.base}/api/resume/versions`, fetcher);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  async function onUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    if (!f) return;
    setUploading(true);
    setUploadError(null);
    try {
      await api.uploadResume(f);
      mutate();
    } catch (err: any) {
      setUploadError(err.message);
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Resume</h1>

      <Card>
        <h2 className="font-semibold mb-2">Upload</h2>
        <p className="text-sm text-muted mb-2">PDF or DOCX, max 10MB. The app parses it, builds your profile, and infers seniority + skills.</p>
        <input type="file" accept=".pdf,.docx,.txt" onChange={onUpload} disabled={uploading} />
        {uploading && <div className="text-sm text-muted mt-2">Parsing…</div>}
        {uploadError && <div className="text-sm text-danger mt-2">{uploadError}</div>}
      </Card>

      <Card>
        <h2 className="font-semibold mb-2">Versions</h2>
        {(!data || data.length === 0) ? (
          <div className="text-muted text-sm">No versions yet — upload a resume, or tailor one from the Jobs page.</div>
        ) : (
          <ul className="divide-y divide-border">
            {data.map((v: any) => (
              <li key={v.id} className="py-3 flex items-center justify-between gap-3">
                <div>
                  <div className="font-medium">{v.label}</div>
                  <div className="text-xs text-muted">{v.created_at?.slice(0, 16).replace("T", " ")}</div>
                  {v.ats_score != null && <div className="text-xs">ATS score: {Math.round(v.ats_score * 100)}%</div>}
                </div>
                <div className="flex gap-2">
                  {v.pdf_url && <a href={`${api.base}${v.pdf_url}`}><Badge tone="success">PDF</Badge></a>}
                  {v.docx_url && <a href={`${api.base}${v.docx_url}`}><Badge>DOCX</Badge></a>}
                  {v.job_id && <Badge>for {v.job_id.slice(0, 8)}…</Badge>}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
