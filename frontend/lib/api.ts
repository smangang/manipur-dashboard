// Reads the portal API from the server. Pages never fetch official sites themselves.

export const API_BASE = `${process.env.API_BASE_URL || "http://localhost:8000"}/api/v1`;

export type RecordMeta = {
  source_id: string;
  source_name: string;
  source_url: string;
  fetched_at: string;
  is_verified: boolean;
  is_derived: boolean;
};

export type Scheme = {
  id: string;
  scheme_name: string;
  slug: string;
  category: { slug: string; name: string };
  department: string | null;
  level: "state" | "central" | "both" | null;
  eligibility: string | null;
  benefits: string | null;
  documents_required: string | null;
  apply_url: string | null;
  official_page_url: string | null;
  status: "active" | "closed" | "unknown";
  last_verified: string | null;
  review_note: string | null;
  source_changed: boolean;
  meta: RecordMeta;
};

export type Category = {
  slug: string;
  name: string;
  description: string | null;
  scheme_count: number;
};

export type Job = {
  id: string;
  post_name: string;
  department: string | null;
  district: string | null;
  vacancies: number | null;
  qualification: string | null;
  pay_scale: string | null;
  notification_date: string | null;
  last_date: string | null;
  apply_url: string | null;
  notification_url: string | null;
  status: "active" | "expired";
  needs_review: boolean;
  meta: RecordMeta;
};

export type Project = {
  id: string;
  project_code: string;
  project_name: string;
  department: string | null;
  district: string | null;
  sector: string | null;
  amount_unit: string | null;
  approved_project_cost: number | null;
  fund_utilized: number | null;
  utilisation_pct: number | null;
  amounts_doubtful: boolean;
  source_of_funding: string | null;
  physical_progress: string | null;
  financial_progress: string | null;
  status: string | null;
  financial_year: string | null;
  project_start_date: string | null;
  listed_on: string | null;
  latest_update_date: string | null;
  latest_progress: string | null;
  meta: RecordMeta;
};

export type ProjectDetail = Project & {
  updates: { approve_date: string | null; phase: string | null; progress_status: string | null }[];
  same_code_count: number;
};

type ProjectTotals = {
  project_count: number;
  counted: number;
  doubtful: number;
  approved_project_cost: number | null;
  fund_utilized: number | null;
  utilisation_pct: number | null;
};

export type ProjectSummary = ProjectTotals & {
  districts: (ProjectTotals & { district: string | null })[];
};

type Page<T, Facets> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  facets: Facets;
};
export type SchemePage = Page<Scheme, { departments: string[] }>;
export type JobPage = Page<Job, { departments: string[]; districts: string[] }>;

export type ProjectPage = Page<
  Project,
  {
    departments: string[];
    districts: string[];
    sectors: string[];
    financial_years: string[];
    sources_of_funding: string[];
  }
>;

export type Source = {
  id: string;
  name: string;
  module: "schemes" | "jobs" | "mgnrega" | "projects";
  url: string;
  enabled: boolean;
  cadence: string | null;
  robots_status: string;
  tos_status: string;
  owner_approved: string | null;
  checked: string | null;
  public_note: string | null;
  last_success_at: string | null;
  is_stale: boolean;
  last_run: { started_at: string; status: string | null; error: string | null } | null;
};

export type ModuleFreshness = {
  module: Source["module"];
  record_count: number;
  newest_record_at: string | null;
  last_success_at: string | null;
  automated: boolean;
  is_stale: boolean;
  stale_sources: string[];
  failed_sources: string[];
};

/** Returns null for 404. Any other failure throws and shows the error page. */
export async function api<T>(
  path: string,
  params: Record<string, string | undefined> = {},
): Promise<T | null> {
  const query = new URLSearchParams(
    Object.entries(params).filter((entry): entry is [string, string] => Boolean(entry[1])),
  );
  const response = await fetch(`${API_BASE}${path}?${query}`, {
    cache: "no-store",
    signal: AbortSignal.timeout(10_000),
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`${path} answered ${response.status}`);
  return response.json();
}

export async function list<T>(path: string, params?: Record<string, string | undefined>) {
  const body = await api<T>(path, params);
  if (!body) throw new Error(`${path} is missing`);
  return body;
}

export async function freshness(module: Source["module"]) {
  const { modules } = await list<{ modules: ModuleFreshness[] }>("/meta/freshness");
  return modules.find((item) => item.module === module);
}

export type SearchParams = Promise<Record<string, string | string[] | undefined>>;

/** Picks known filters from the address, trimmed to what the API accepts. */
export async function readFilters<K extends string>(searchParams: SearchParams, keys: K[]) {
  const params = await searchParams;
  const filters = {} as Record<K, string>;
  for (const key of keys) {
    const value = params[key];
    const text = Array.isArray(value) ? value[0] : value;
    filters[key] = text?.replaceAll("\0", "").trim().slice(0, 200) ?? "";
  }
  return filters;
}

/** A page number from the address, or "1" for anything that is not one. */
export const pageNumber = (value: string) => (/^[1-9]\d{0,3}$/.test(value) ? value : "1");
