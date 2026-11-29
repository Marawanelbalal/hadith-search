import { ApiError, readToken, request } from './client';
import { API_BASE_URL } from './config';

// ---------- annotator side (blinded) ----------

export type LabelStatus = 'graded' | 'unresolved' | 'skipped';
export type Grade = 0 | 1 | 2;
export type Rubric = Record<'0' | '1' | '2', string>;

export interface MyRound {
  id: number;
  name: string;
  kind: 'pilot' | 'main';
  status: 'open' | 'closed';
  assigned: number;
  graded: number;
  unresolved: number;
  skipped: number;
  onboarded: boolean;
}

export interface Label {
  status: LabelStatus;
  grade: Grade | null;
  evidence_text: string | null;
  evidence_start: number | null;
  evidence_end: number | null;
  notes: string | null;
  updated_at: string;
}

export interface Neighbours {
  previous_id: number | null;
  next_id: number | null;
  next_todo_id: number | null;
}

export interface AnnotationItem extends Neighbours {
  assignment_id: number;
  round_id: number;
  round_status: 'open' | 'closed';
  position: number;
  total: number;
  done: number;
  query: { text_ar: string; text_en: string | null } | null;
  rubric: Rubric | null;
  text: string;
  book: string | null;
  label: Label | null;
  onboarded: boolean;
}

export interface ItemSummary {
  assignment_id: number;
  position: number;
  query_id: string;
  status: LabelStatus | null;
  grade: Grade | null;
}

export interface LabelInput {
  status: LabelStatus;
  grade?: Grade | null;
  evidence_text?: string | null;
  evidence_start?: number | null;
  evidence_end?: number | null;
  notes?: string | null;
  active_ms_delta?: number;
}

export const annotateApi = {
  rounds: () => request<{ rounds: MyRound[] }>('/annotate/rounds'),
  onboarding: (roundId: number) => request<{
    round: { id: number; name: string; kind: string; status: string };
    guidelines_md: string; guidelines_version: number; acknowledged: boolean;
  }>(`/annotate/rounds/${roundId}/onboarding`),
  acknowledge: (roundId: number) => request(`/annotate/rounds/${roundId}/onboarding/ack`, { method: 'POST' }),
  items: (roundId: number, status = 'all', offset = 0, limit = 500) =>
    request<{ total: number; items: ItemSummary[] }>(
      `/annotate/rounds/${roundId}/items?status=${status}&offset=${offset}&limit=${limit}`),
  item: (assignmentId: number, signal?: AbortSignal) =>
    request<AnnotationItem>(`/annotate/items/${assignmentId}`, { signal }),
  save: (assignmentId: number, body: LabelInput) =>
    request<{ label: Label } & Neighbours>(`/annotate/items/${assignmentId}/label`, { method: 'PUT', body }),
  clear: (assignmentId: number) =>
    request<{ label: null } & Neighbours>(`/annotate/items/${assignmentId}/label`, { method: 'DELETE' }),
};

// ---------- admin side ----------

export interface User {
  id: number;
  username: string;
  role: 'admin' | 'annotator';
  pseudonym: string | null;
  is_active: number;
  created_at: string;
  last_login_at: string | null;
}

export interface IngestReport {
  kind: string;
  name: string;
  mode: string;
  dry_run: boolean;
  status: 'ingested' | 'dry_run' | 'invalid' | 'already_ingested';
  rows: number;
  errors: { at: string; message: string }[];
  warnings: string[];
  changes: Record<string, Partial<Record<'inserted' | 'updated' | 'unchanged' | 'deleted', number>>>;
  batch_id?: number;
}

export interface Batch {
  id: number;
  kind: string;
  name: string;
  filename: string | null;
  mode: string;
  uploaded_at: string;
  row_count: number;
  uploaded_by: string | null;
}

export interface RoundSummary {
  id: number;
  name: string;
  kind: 'pilot' | 'main';
  status: 'draft' | 'open' | 'closed';
  guidelines_version: number;
  created_at: string;
  judgment_set: string | null;
  pool: string | null;
  items: number;
  overlap_items: number;
  pilot_items: number;
  queries: number;
  assignments: number;
  labelled: number;
  annotators: number;
}

export interface RoundDetail extends RoundSummary {
  guidelines_md: string;
  strata: { stratum: Record<string, unknown> | null; items: number }[];
}

export interface AnnotatorProgress {
  id: number;
  username: string;
  pseudonym: string | null;
  assigned: number;
  graded: number;
  unresolved: number;
  skipped: number;
  remaining: number;
  last_activity: string | null;
  active_ms: number;
  median_ms_per_item: number | null;
  acked_version: number | null;
}

export interface AgreementSummary {
  n: number;
  weighted_kappa: number | null;
  raw_agreement: number | null;
  binary_agreement: number | null;
  confusion: number[][];
}

export interface AgreementReport {
  labels: Record<string, number>;
  note: string;
  human_vs_human: AgreementSummary & { items: number; krippendorff_alpha: number | null };
  llm_vs_human?: {
    labels_without_llm_grade: number;
    unweighted: AgreementSummary;
    design_weighted: AgreementSummary;
    by_stratum: Record<string, { n: number; raw_agreement: number | null; binary_agreement: number | null }>;
    per_annotator: Record<string, { n: number; weighted_kappa: number | null; raw_agreement: number | null }>;
  };
}

export interface AssignResult {
  dry_run: boolean;
  items: number;
  assignments: number;
  per_annotator: Record<string, { items: number; by_stratum: Record<string, number> }>;
}

export interface Overview {
  queries: number;
  judgments: number;
  runs: number;
  pools: number;
  rounds: Record<string, number>;
  users: Record<string, number>;
  recent_batches: Batch[];
}

export type MetricRow = Record<string, number | null>;

export interface BenchmarkSystem {
  mean: MetricRow;
  ci: Record<string, [number, number] | null>;
  per_query: Record<string, MetricRow>;
  missing_queries: string[];
}

export interface BenchmarkTable {
  queries: { query_id: string; text: string | null; tags: string[]; judged: number; relevant: number }[];
  depths: number[];
  systems: Record<string, BenchmarkSystem>;
}

export interface Comparison {
  a: string;
  b: string;
  metric: string;
  n: number;
  mean_difference: number | null;
  ci: [number, number] | null;
  p_greater: number | null;
  wins: number;
  losses: number;
  ties: number;
  per_query: { query_id: string; a: number; b: number; difference: number }[];
}

export interface HumanVsLlm {
  metric: string;
  items_with_human_grades: number;
  kendall_tau: number | null;
  systems: { system: string; llm: number | null; human: number | null; llm_rank: number; human_rank: number }[];
}

const query = (params: Record<string, string | number | undefined>) =>
  new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== '')
    .map(([k, v]) => [k, String(v)])).toString();

export const benchmarkApi = {
  options: () => request<{ judgment_sets: string[]; runs: string[]; tags: string[]; rounds: { id: number; name: string }[] }>(
    '/admin/benchmark/options'),
  table: (p: { judgment_set?: string; depths: string; tag?: string; bootstrap: number }, signal?: AbortSignal) =>
    request<BenchmarkTable>(`/admin/benchmark?${query(p)}`, { signal }),
  compare: (p: { a: string; b: string; metric: string; depths: string; judgment_set?: string; tag?: string }) =>
    request<Comparison>(`/admin/benchmark/compare?${query(p)}`),
  humanVsLlm: (p: { round_id: number; metric: string; depths: string; judgment_set?: string }) =>
    request<HumanVsLlm>(`/admin/benchmark/human-vs-llm?${query(p)}`),
};

export const adminApi = {
  overview: () => request<Overview>('/admin/overview'),
  users: () => request<{ users: User[] }>('/admin/users'),
  addUser: (body: { username: string; password: string; role: string }) =>
    request<User>('/admin/users', { method: 'POST', body }),
  changeUser: (id: number, body: { role?: string; is_active?: boolean; password?: string }) =>
    request<User>(`/admin/users/${id}`, { method: 'PATCH', body }),
  kinds: () => request<{ kinds: string[]; modes: string[] }>('/admin/ingest/kinds'),
  ingest: (form: FormData) => request<IngestReport>('/admin/ingest', { method: 'POST', body: form }),
  batches: () => request<{ batches: Batch[] }>('/admin/ingest/batches'),
  judgmentSets: () => request<{ judgment_sets: { id: number; name: string; judgments: number }[] }>('/admin/judgment-sets'),
  pools: () => request<{ pools: { id: number; name: string; items: number }[] }>('/admin/pools'),
  rounds: () => request<{ rounds: RoundSummary[] }>('/admin/rounds'),
  round: (id: number) => request<RoundDetail>(`/admin/rounds/${id}`),
  changeRound: (id: number, body: { status?: string; kind?: string; guidelines_md?: string; judgment_set?: string }) =>
    request<RoundDetail>(`/admin/rounds/${id}`, { method: 'PATCH', body }),
  assign: (id: number, body: { annotators: string[]; overlap_k: number; seed: number; subset: string; dry_run: boolean }) =>
    request<AssignResult>(`/admin/rounds/${id}/assign`, { method: 'POST', body }),
  clearAssignments: (id: number) => request<{ removed: number }>(`/admin/rounds/${id}/assignments`, { method: 'DELETE' }),
  progress: (id: number) => request<{ round: RoundSummary; annotators: AnnotatorProgress[] }>(`/admin/rounds/${id}/progress`),
  agreement: (id: number) => request<AgreementReport>(`/admin/rounds/${id}/agreement`),
};

/** Download a round export as a file (the endpoint needs the token, so a plain link cannot be used). */
export const downloadExport = async (roundId: number, unblind: boolean) => {
  const response = await fetch(`${API_BASE_URL}/admin/rounds/${roundId}/export?unblind=${unblind}`, {
    headers: { Authorization: `Bearer ${readToken() ?? ''}` },
  });
  if (!response.ok) throw new ApiError(`Export failed (${response.status})`, response.status);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement('a');
  link.href = url;
  link.download = `round-${roundId}${unblind ? '-unblinded' : ''}.jsonl`;
  link.click();
  URL.revokeObjectURL(url);
};
