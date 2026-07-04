// Mirrors backend/app/schemas/__init__.py. Keep in sync manually.

export type Priority = "low" | "medium" | "high";

export interface Job {
  id: string;
  company: string;
  title: string;
  location: string | null;
  remote_type: string;
  url: string;
  salary_min: number | null;
  salary_max: number | null;
  description: string;
  first_seen_at: string | null;
  match_overall: number | null;
  match_priority: Priority | null;
}

export interface Profile {
  id?: string;
  full_name: string;
  email: string;
  summary?: string | null;
  parsed?: any;
  inferred?: any;
  updated_at?: string;
}

export interface Preferences {
  preferred_titles: string[];
  preferred_technologies: string[];
  preferred_companies: string[];
  preferred_industries: string[];
  preferred_countries: string[];
  preferred_cities: string[];
  remote: "any" | "remote" | "hybrid" | "onsite";
  min_salary: number | null;
  employment_type: string;
  notice_period_days: number | null;
  visa_requirements: string | null;
  excluded_companies: string[];
  excluded_roles: string[];
  min_match_score: number;
  daily_application_target: number;
}

export interface JobSource {
  id: string;
  kind: "manual" | "rss" | "greenhouse" | "lever" | "ashby" | "playwright";
  name: string;
  enabled: boolean;
  config: Record<string, any>;
  last_polled_at: string | null;
  last_error: string | null;
}

export interface Application {
  id: string;
  job_id: string;
  state: string;
  submitted_at: string | null;
  notes: string | null;
  follow_up_at: string | null;
  recruiter_contact: Record<string, any>;
  created_at: string | null;
  updated_at: string | null;
  job?: Job | null;
  match_overall?: number | null;
  match_priority?: Priority | null;
}

export interface DashboardSummary {
  total_jobs: number;
  high_priority_jobs: number;
  total_applications: number;
  interviews_scheduled: number;
  offers: number;
  rejections: number;
  by_state: Record<string, number>;
  recent_activity: { type: string; job_id: string; company: string; title: string; at: string | null }[];
}

export interface ResumeVersion {
  id: string;
  label: string;
  job_id: string | null;
  pdf_url: string | null;
  docx_url: string | null;
  ats_score: number | null;
  diff_summary: Record<string, any>;
  created_at: string | null;
}

export interface Settings {
  playwright_scraper_enabled: boolean;
  auto_apply_enabled: boolean;
  auto_apply_authorized: boolean;
  scraper_user_agent: string;
  scraper_min_interval_seconds: number;
  ollama_chat_model: string;
  ollama_embed_model: string;
  app_env: string;
}
