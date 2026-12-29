const API_BASE = import.meta.env.VITE_API_URL || '/api';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export interface Project {
  id: number;
  name: string;
  description: string;
  inclusion_criteria: string;
  paper_count: number;
  created_at: string;
}

export interface SearchPaper {
  title: string;
  abstract: string;
  authors: string[];
  year: number | null;
  doi: string | null;
  openalex_id: string | null;
  semantic_scholar_id: string | null;
  venue: string | null;
  citation_count: number;
  open_access_url: string | null;
  source: string;
  keywords: string[];
  references: string[];
  url?: string | null;
}

export interface LibraryPaper {
  id: number;
  project_id: number;
  title: string;
  abstract: string;
  authors: string[];
  year: number | null;
  doi: string | null;
  venue: string | null;
  citation_count: number;
  open_access_url: string | null;
  has_pdf: boolean;
  source: string;
  keywords: string[];
  created_at: string;
}

export interface ScreeningPaper {
  paper_id: number;
  title: string;
  abstract: string;
  authors: string[];
  year: number | null;
  doi: string | null;
  has_pdf: boolean;
  stage: string;
  decision: string;
  reasoning: string;
  exclusion_reason: string | null;
  tags: string[];
}

export interface ExtractionColumn {
  id: number;
  name: string;
  description: string;
}

export interface ExtractionRow {
  paper_id: number;
  title: string;
  year: number | null;
  doi: string | null;
  cells: Record<string, { value: string; quote: string; page_number: number | null }>;
}

export interface ConsensusSummary {
  yes_count?: number;
  mixed_count?: number;
  no_count?: number;
  not_enough_info_count?: number;
  yes_pct?: number;
  mixed_pct?: number;
  no_pct?: number;
  weighted_score?: number;
  weighted_yes_pct?: number;
  weighted_mixed_pct?: number;
  weighted_no_pct?: number;
}

export interface ClaimEvidence {
  id: number;
  claim_run_id: number;
  source_type: string;
  paper_id: number | null;
  external_id: string | null;
  title: string;
  authors: string[];
  year: number | null;
  citation_count: number;
  study_design: string;
  stance: 'SUPPORTS' | 'REFUTES' | 'MIXED' | 'NOT_ENOUGH_INFO';
  confidence: number;
  verbatim_quote: string;
  quote_verified: boolean;
  reasoning: string;
  url: string | null;
}

export interface ClaimRun {
  id: number;
  project_id: number | null;
  claim_text: string;
  expanded_queries: string[];
  status: 'queued' | 'running' | 'completed' | 'failed';
  error_message: string | null;
  consensus_summary: ConsensusSummary;
  search_local: boolean;
  created_at: string;
  evidences?: ClaimEvidence[];
}

export interface WikiPage {
  id: number;
  project_id: number;
  slug: string;
  title: string;
  content: string;
  updated_at: string;
}

export interface LLMSettingsData {
  base_url: string;
  api_key_masked: string;
  has_api_key: boolean;
  model_name: string;
  embedding_model: string;
  temperature: number;
}

export const api = {
  // Projects
  listProjects: () => request<Project[]>('/projects'),
  createProject: (data: { name: string; description?: string; inclusion_criteria?: string }) =>
    request<Project>('/projects', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  // Discovery
  searchPapers: (q: string, source = 'both', limit = 15) =>
    request<{ query: string; count: number; results: SearchPaper[] }>(
      `/discovery/search?q=${encodeURIComponent(q)}&source=${source}&limit=${limit}`
    ),
  importPapers: (project_id: number, papers: SearchPaper[]) =>
    request<{ imported: number; duplicates_skipped: number; paper_ids: number[] }>('/discovery/import', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id, papers }),
    }),
  listPapers: (project_id: number) => request<LibraryPaper[]>(`/discovery/papers?project_id=${project_id}`),
  deletePaper: (paper_id: number) =>
    request<{ deleted: boolean }>(`/discovery/papers/${paper_id}`, { method: 'DELETE' }),
  uploadFile: async (endpoint: string, project_id: number, file: File, paper_id?: number) => {
    const fd = new FormData();
    fd.append('project_id', String(project_id));
    if (paper_id) fd.append('paper_id', String(paper_id));
    fd.append('file', file);
    return request<Record<string, unknown>>(endpoint, { method: 'POST', body: fd });
  },

  // Bibliometrics
  getNetwork: (project_id: number, network_type: string) =>
    request<{ network_type: string; node_count: number; edge_count: number; nodes: any[]; edges: any[] }>(
      `/bibliometrics/network?project_id=${project_id}&network_type=${network_type}`
    ),

  // Screening & Extraction
  listScreenings: (project_id: number, decision?: string) =>
    request<ScreeningPaper[]>(
      `/screening/papers?project_id=${project_id}${decision ? `&decision=${encodeURIComponent(decision)}` : ''}`
    ),
  runStage1: (project_id: number, inclusion_criteria?: string) =>
    request<{ task_id: string }>('/screening/run-stage1', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id, inclusion_criteria }),
    }),
  runStage2: (project_id: number, inclusion_criteria?: string) =>
    request<{ task_id: string }>('/screening/run-stage2', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id, inclusion_criteria }),
    }),
  updateScreening: (paper_id: number, data: { decision: string; tags?: string[]; exclusion_reason?: string }) =>
    request(`/screening/papers/${paper_id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),
  getColumns: (project_id: number) => request<ExtractionColumn[]>(`/screening/columns?project_id=${project_id}`),
  createColumn: (project_id: number, name: string, description: string) =>
    request<ExtractionColumn>('/screening/columns', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id, name, description }),
    }),
  deleteColumn: (col_id: number) => request(`/screening/columns/${col_id}`, { method: 'DELETE' }),
  runExtraction: (project_id: number) =>
    request<{ task_id: string }>('/screening/extract', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id }),
    }),
  listExtractions: (project_id: number) =>
    request<{ columns: string[]; rows: ExtractionRow[] }>(`/screening/extractions?project_id=${project_id}`),

  // Verification (Consensus Meter)
  createClaimRun: (claim_text: string, project_id: number | null, search_local: boolean) =>
    request<ClaimRun>('/verification/claims', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ claim_text, project_id, search_local }),
    }),
  batchVerifyClaims: async (file: File, project_id: number | null, search_local: boolean) => {
    const fd = new FormData();
    if (project_id) fd.append('project_id', String(project_id));
    fd.append('search_local', String(search_local));
    fd.append('file', file);
    return request<{ queued: number; claim_run_ids: number[] }>('/verification/batch', {
      method: 'POST',
      body: fd,
    });
  },
  listClaimRuns: (project_id?: number | null) =>
    request<ClaimRun[]>(`/verification/claims${project_id ? `?project_id=${project_id}` : ''}`),
  getClaimRun: (id: number) => request<ClaimRun>(`/verification/claims/${id}`),
  saveEvidenceToProject: (evidence_id: number, project_id: number) =>
    request<{ saved: boolean; paper_id: number }>(
      `/verification/evidences/${evidence_id}/save?project_id=${project_id}`,
      { method: 'POST' }
    ),

  // Writer
  checkGrammar: (text: string) =>
    request<{ engine: string; suggestions: { issue: string; severity: string; excerpt: string; replacement: string }[] }>(
      '/writer/check',
      { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) }
    ),
  rewriteText: (text: string, mode: string) =>
    request<{ mode: string; rewritten: string }>('/writer/rewrite', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, mode }),
    }),
  citationFinder: (project_id: number, claim_text: string) =>
    request<{
      matches: {
        chunk_id: number;
        paper_id: number;
        title: string;
        authors: string[];
        year: number | null;
        doi: string | null;
        page_number: number | null;
        content: string;
        score: number;
      }[];
    }>('/writer/citation-finder', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id, claim_text }),
    }),
  verifyDoi: (doi: string, style: string) =>
    request<{
      valid: boolean;
      doi: string;
      title?: string;
      authors?: string[];
      year?: number | null;
      venue?: string;
      formatted?: string;
      error?: string;
    }>('/writer/verify-doi', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ doi, style }),
    }),

  // Wiki & RAG
  listWikiPages: (project_id: number) => request<WikiPage[]>(`/wiki/pages?project_id=${project_id}`),
  createWikiPage: (project_id: number, title: string, content: string) =>
    request<WikiPage>('/wiki/pages', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id, title, content }),
    }),
  updateWikiPage: (id: number, data: { title?: string; content?: string }) =>
    request<WikiPage>(`/wiki/pages/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),
  ragChat: (project_id: number, query: string, scope: string, paper_id?: number, tag?: string) =>
    request<{
      answer: string;
      sources: { chunk_id: number; paper_id: number; title: string; year: number | null; page_number: number | null; quote: string; score: number }[];
    }>('/wiki/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id, query, scope, paper_id, tag }),
    }),

  // PRISMA & Diagrams
  generatePrisma: (project_id: number) =>
    request<{ counts: Record<string, number>; mermaid_code: string }>(`/prisma/generate?project_id=${project_id}`),
  listDiagrams: (project_id?: number) =>
    request<{ id: number; title: string; code: string; updated_at: string }[]>(
      `/prisma/diagrams${project_id ? `?project_id=${project_id}` : ''}`
    ),
  saveDiagram: (project_id: number | null, title: string, code: string) =>
    request('/prisma/diagrams', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id, title, code }),
    }),

  // Settings
  getLLMSettings: () => request<LLMSettingsData>('/settings/llm'),
  updateLLMSettings: (data: {
    base_url: string;
    api_key?: string;
    model_name: string;
    embedding_model: string;
    temperature: number;
  }) =>
    request<LLMSettingsData>('/settings/llm', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),
  testLLM: () =>
    request<{ ok: boolean; model?: string; latency_ms?: number; reply?: string; error?: string }>(
      '/settings/test-llm',
      { method: 'POST' }
    ),
};
