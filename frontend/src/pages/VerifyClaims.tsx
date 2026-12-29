import { CheckCircle2, Download, Loader2, Upload } from 'lucide-react';
import React, { useEffect, useState } from 'react';
import { api, ClaimRun } from '../api/client';
import { ConsensusMeter } from '../components/ConsensusMeter';
import { EvidenceCard } from '../components/EvidenceCard';

interface VerifyClaimsProps {
  projectId: number | null;
  initialClaim?: string;
}

export const VerifyClaims: React.FC<VerifyClaimsProps> = ({ projectId, initialClaim }) => {
  const [claimText, setClaimText] = useState(initialClaim || '');
  const [searchLocal, setSearchLocal] = useState(true);
  const [runs, setRuns] = useState<ClaimRun[]>([]);
  const [activeRun, setActiveRun] = useState<ClaimRun | null>(null);
  const [stanceFilter, setStanceFilter] = useState<string>('ALL');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (initialClaim) setClaimText(initialClaim);
  }, [initialClaim]);

  const loadRuns = async () => {
    const list = await api.listClaimRuns(projectId);
    setRuns(list);
    if (!activeRun && list.length > 0) {
      const detail = await api.getClaimRun(list[0].id);
      setActiveRun(detail);
    }
  };

  useEffect(() => {
    loadRuns();
  }, [projectId]);

  // Poll active run if queued or running
  useEffect(() => {
    if (!activeRun || (activeRun.status !== 'queued' && activeRun.status !== 'running')) return;
    const timer = setInterval(async () => {
      const updated = await api.getClaimRun(activeRun.id);
      setActiveRun(updated);
      if (updated.status === 'completed' || updated.status === 'failed') {
        loadRuns();
      }
    }, 2000);
    return () => clearInterval(timer);
  }, [activeRun?.id, activeRun?.status]);

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!claimText.trim()) return;
    setSubmitting(true);
    try {
      const run = await api.createClaimRun(claimText.trim(), projectId, searchLocal);
      setActiveRun(run);
      await loadRuns();
    } finally {
      setSubmitting(false);
    }
  };

  const handleBatchCsv = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    await api.batchVerifyClaims(file, projectId, searchLocal);
    await loadRuns();
    e.target.value = '';
  };

  const filteredEvidences = (activeRun?.evidences || []).filter((ev) =>
    stanceFilter === 'ALL' ? true : ev.stance === stanceFilter
  );

  const apiBase = import.meta.env.VITE_API_URL || '/api';

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Verify Claims (Consensus Meter)</h2>
        <p className="text-sm text-slate-500">
          Live OpenAlex + Semantic Scholar + local pgvector claim verification with programmatic verbatim quote checks.
        </p>
      </div>

      {/* Claim Input */}
      <form onSubmit={handleVerify} className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
        <div className="flex flex-wrap gap-2">
          <input
            type="text"
            value={claimText}
            onChange={(e) => setClaimText(e.target.value)}
            placeholder="Enter a scientific claim or question (e.g., Does creatine supplementation improve cognitive function?)..."
            className="flex-1 min-w-[260px] px-3.5 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-sm font-medium bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg disabled:opacity-50"
          >
            <CheckCircle2 className="w-4 h-4" /> {submitting ? 'Starting...' : 'Verify Claim'}
          </button>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 text-xs pt-1">
          <label className="inline-flex items-center gap-2 text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={searchLocal}
              onChange={(e) => setSearchLocal(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600"
            />
            Search Local Library + Live Web
          </label>

          <label className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 rounded-lg cursor-pointer font-medium text-slate-700">
            <Upload className="w-3.5 h-3.5" /> Batch Verify CSV
            <input type="file" accept=".csv" className="hidden" onChange={handleBatchCsv} />
          </label>
        </div>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Recent / Batch Runs */}
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-2 lg:col-span-1 h-fit">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Claim History / Batch Matrix
          </h3>
          <div className="divide-y divide-slate-100 max-h-[520px] overflow-y-auto">
            {runs.map((r) => (
              <button
                key={r.id}
                onClick={async () => setActiveRun(await api.getClaimRun(r.id))}
                className={`w-full text-left py-2.5 px-2 rounded-lg transition ${
                  activeRun?.id === r.id ? 'bg-indigo-50' : 'hover:bg-slate-50'
                }`}
              >
                <div className="text-xs font-medium text-slate-900 line-clamp-2">{r.claim_text}</div>
                <div className="flex items-center justify-between mt-1 text-[10px] text-slate-500">
                  <span className="uppercase font-semibold">{r.status}</span>
                  {r.status === 'completed' && (
                    <span>Yes {r.consensus_summary.yes_pct ?? 0}%</span>
                  )}
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Active Run Results */}
        <div className="lg:col-span-3 space-y-4">
          {activeRun ? (
            <>
              <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-base font-semibold text-slate-900">{activeRun.claim_text}</h3>
                  {activeRun.expanded_queries?.length > 0 && (
                    <p className="text-xs text-slate-500 mt-0.5">
                      Queries: {activeRun.expanded_queries.join(' • ')}
                    </p>
                  )}
                </div>
                {activeRun.status === 'completed' && (
                  <div className="flex items-center gap-1.5">
                    {['csv', 'json', 'md'].map((fmt) => (
                      <a
                        key={fmt}
                        href={`${apiBase}/verification/claims/${activeRun.id}/export?format=${fmt}`}
                        className="inline-flex items-center gap-1 px-2.5 py-1 text-xs border border-slate-200 rounded-lg hover:bg-slate-50 uppercase"
                      >
                        <Download className="w-3 h-3" /> {fmt}
                      </a>
                    ))}
                  </div>
                )}
              </div>

              {(activeRun.status === 'queued' || activeRun.status === 'running') && (
                <div className="bg-indigo-50 border border-indigo-200 rounded-xl p-6 flex items-center gap-3 text-sm text-indigo-800">
                  <Loader2 className="w-5 h-5 animate-spin" />
                  Running query expansion, live OpenAlex/Semantic Scholar retrieval, and stance verification...
                </div>
              )}

              {activeRun.status === 'failed' && (
                <div className="bg-rose-50 border border-rose-200 rounded-xl p-4 text-xs text-rose-800">
                  Verification failed: {activeRun.error_message || 'Unknown error'}
                </div>
              )}

              {activeRun.status === 'completed' && (
                <>
                  <ConsensusMeter summary={activeRun.consensus_summary} />

                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    {[
                      ['ALL', 'All Evidence'],
                      ['SUPPORTS', 'Supporting'],
                      ['MIXED', 'Mixed'],
                      ['REFUTES', 'Contradicting'],
                    ].map(([val, label]) => (
                      <button
                        key={val}
                        onClick={() => setStanceFilter(val)}
                        className={`px-3 py-1.5 rounded-lg font-medium border ${
                          stanceFilter === val
                            ? 'bg-slate-900 text-white border-slate-900'
                            : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                        }`}
                      >
                        {label}
                      </button>
                    ))}
                  </div>

                  <div className="space-y-3">
                    {filteredEvidences.map((ev) => (
                      <EvidenceCard
                        key={ev.id}
                        evidence={ev}
                        projectId={projectId}
                        onSaveToProject={async (id) => {
                          if (projectId) await api.saveEvidenceToProject(id, projectId);
                        }}
                      />
                    ))}
                  </div>
                </>
              )}
            </>
          ) : (
            <div className="bg-white border border-dashed border-slate-300 rounded-xl p-10 text-center text-sm text-slate-400">
              Submit a research claim above to compute a live Consensus Meter.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
