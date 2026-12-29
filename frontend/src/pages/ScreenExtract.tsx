import { Download, Play, Plus, Trash2 } from 'lucide-react';
import React, { useEffect, useState } from 'react';
import { api, ExtractionColumn, ExtractionRow, ScreeningPaper } from '../api/client';
import { ExtractionTable } from '../components/ExtractionTable';

interface ScreenExtractProps {
  projectId: number | null;
}

export const ScreenExtract: React.FC<ScreenExtractProps> = ({ projectId }) => {
  const [papers, setPapers] = useState<ScreeningPaper[]>([]);
  const [criteria, setCriteria] = useState(
    'Include empirical studies, clinical trials, systematic reviews, and relevant peer-reviewed papers.'
  );
  const [columns, setColumns] = useState<ExtractionColumn[]>([]);
  const [newColName, setNewColName] = useState('');
  const [newColDesc, setNewColDesc] = useState('');
  const [extData, setExtData] = useState<{ columns: string[]; rows: ExtractionRow[] }>({
    columns: [],
    rows: [],
  });
  const [busyMsg, setBusyMsg] = useState<string | null>(null);

  const loadAll = async () => {
    if (!projectId) return;
    const [scr, cols, ext] = await Promise.all([
      api.listScreenings(projectId),
      api.getColumns(projectId),
      api.listExtractions(projectId),
    ]);
    setPapers(scr);
    setColumns(cols);
    setExtData(ext);
  };

  useEffect(() => {
    loadAll();
  }, [projectId]);

  const handleRunStage1 = async () => {
    if (!projectId) return;
    setBusyMsg('Stage 1 abstract screening queued...');
    await api.runStage1(projectId, criteria);
    setTimeout(loadAll, 2500);
  };

  const handleRunStage2 = async () => {
    if (!projectId) return;
    setBusyMsg('Stage 2 full-text screening queued...');
    await api.runStage2(projectId, criteria);
    setTimeout(loadAll, 2500);
  };

  const handleDecisionChange = async (paper_id: number, decision: string) => {
    await api.updateScreening(paper_id, { decision });
    await loadAll();
  };

  const handleAddColumn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!projectId || !newColName.trim()) return;
    await api.createColumn(projectId, newColName.trim(), newColDesc.trim());
    setNewColName('');
    setNewColDesc('');
    await loadAll();
  };

  const handleRunExtraction = async () => {
    if (!projectId) return;
    setBusyMsg('Structured extraction queued for included papers...');
    await api.runExtraction(projectId);
    setTimeout(loadAll, 3000);
  };

  const apiBase = import.meta.env.VITE_API_URL || '/api';

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Screen & Extract</h2>
        <p className="text-sm text-slate-500">
          Two-stage AI screening (abstracts + full-text chunks) and Elicit-style structured JSON extraction with direct quotes.
        </p>
      </div>

      {/* Stage 1 & 2 Screening Controls */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
        <label className="block text-xs font-semibold text-slate-700">
          Inclusion / Exclusion Criteria
        </label>
        <textarea
          value={criteria}
          onChange={(e) => setCriteria(e.target.value)}
          rows={2}
          className="w-full text-sm border border-slate-300 rounded-lg p-2.5 focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleRunStage1}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg"
          >
            <Play className="w-3.5 h-3.5" /> Run Stage 1 (Abstracts)
          </button>
          <button
            onClick={handleRunStage2}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium bg-amber-600 hover:bg-amber-500 text-white rounded-lg"
          >
            <Play className="w-3.5 h-3.5" /> Run Stage 2 (Full-Text for Maybe)
          </button>
          <button
            onClick={loadAll}
            className="px-3 py-2 text-xs border border-slate-200 rounded-lg hover:bg-slate-50"
          >
            Refresh
          </button>
          {projectId && (
            <div className="ml-auto flex items-center gap-2">
              <a
                href={`${apiBase}/screening/export?project_id=${projectId}&kind=screening&format=csv`}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg hover:bg-slate-50"
              >
                <Download className="w-3.5 h-3.5" /> Screening CSV
              </a>
              <a
                href={`${apiBase}/screening/export?project_id=${projectId}&kind=extractions&format=csv`}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg hover:bg-slate-50"
              >
                <Download className="w-3.5 h-3.5" /> Extraction CSV
              </a>
            </div>
          )}
        </div>
        {busyMsg && <p className="text-xs text-indigo-600 font-medium">{busyMsg}</p>}
      </div>

      {/* Screening Queue */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
        <h3 className="text-sm font-semibold text-slate-900">Screening Decisions ({papers.length})</h3>
        <div className="divide-y divide-slate-100 max-h-80 overflow-y-auto">
          {papers.map((p) => (
            <div key={p.paper_id} className="py-2.5 flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0 flex-1">
                <div className="text-sm font-medium text-slate-900">{p.title}</div>
                {p.reasoning && <p className="text-xs text-slate-600 mt-0.5">{p.reasoning}</p>}
                {p.tags?.length > 0 && (
                  <div className="flex flex-wrap gap-1 mt-1">
                    {p.tags.map((t, i) => (
                      <span key={i} className="px-1.5 py-0.5 text-[10px] bg-slate-100 text-slate-600 rounded">
                        {t}
                      </span>
                    ))}
                  </div>
                )}
              </div>
              <select
                value={p.decision}
                onChange={(e) => handleDecisionChange(p.paper_id, e.target.value)}
                className="px-2.5 py-1 text-xs border border-slate-300 rounded-lg bg-white font-medium"
              >
                <option value="pending">Pending</option>
                <option value="Include">Include</option>
                <option value="Maybe">Maybe</option>
                <option value="Exclude">Exclude</option>
              </select>
            </div>
          ))}
        </div>
      </div>

      {/* Configurable Extraction Columns */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900">Elicit-Style Extraction Columns</h3>
          <button
            onClick={handleRunExtraction}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg"
          >
            <Play className="w-3.5 h-3.5" /> Extract Structured Table
          </button>
        </div>

        <div className="flex flex-wrap gap-2">
          {columns.map((c) => (
            <span
              key={c.id}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 text-xs bg-indigo-50 text-indigo-800 rounded-full border border-indigo-200"
              title={c.description}
            >
              {c.name}
              <button
                onClick={async () => {
                  await api.deleteColumn(c.id);
                  await loadAll();
                }}
                className="text-indigo-400 hover:text-rose-600"
              >
                <Trash2 className="w-3 h-3" />
              </button>
            </span>
          ))}
        </div>

        <form onSubmit={handleAddColumn} className="flex flex-wrap gap-2 pt-2">
          <input
            type="text"
            value={newColName}
            onChange={(e) => setNewColName(e.target.value)}
            placeholder="New column name (e.g. Adverse Events)"
            className="px-3 py-1.5 text-xs border border-slate-300 rounded-lg flex-1 min-w-[180px]"
          />
          <input
            type="text"
            value={newColDesc}
            onChange={(e) => setNewColDesc(e.target.value)}
            placeholder="Extraction instruction..."
            className="px-3 py-1.5 text-xs border border-slate-300 rounded-lg flex-1 min-w-[220px]"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium bg-slate-800 text-white rounded-lg hover:bg-slate-700"
          >
            <Plus className="w-3.5 h-3.5" /> Add Column
          </button>
        </form>
      </div>

      <ExtractionTable columns={extData.columns} rows={extData.rows} />
    </div>
  );
};
