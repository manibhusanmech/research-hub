import { GitBranch, Save } from 'lucide-react';
import React, { useEffect, useState } from 'react';
import { api } from '../api/client';
import { MermaidEditor } from '../components/MermaidEditor';

interface DiagramsProps {
  projectId: number | null;
}

const DEFAULT_MERMAID = `flowchart TD
    A["Research Question"] --> B["OpenAlex + Semantic Scholar"]
    B --> C["Deduplication & Screening"]
    C --> D["Consensus Meter & Synthesis"]`;

export const Diagrams: React.FC<DiagramsProps> = ({ projectId }) => {
  const [code, setCode] = useState(DEFAULT_MERMAID);
  const [title, setTitle] = useState('PRISMA 2020 Flow Diagram');
  const [savedList, setSavedList] = useState<{ id: number; title: string; code: string }[]>([]);
  const [prismaCounts, setPrismaCounts] = useState<Record<string, number> | null>(null);

  const loadDiagrams = async () => {
    const rows = await api.listDiagrams(projectId ?? undefined);
    setSavedList(rows);
  };

  useEffect(() => {
    loadDiagrams();
  }, [projectId]);

  const handleGeneratePrisma = async () => {
    if (!projectId) return;
    const res = await api.generatePrisma(projectId);
    setCode(res.mermaid_code);
    setPrismaCounts(res.counts);
    setTitle('PRISMA 2020 Flow Diagram');
  };

  const handleSave = async () => {
    await api.saveDiagram(projectId, title, code);
    await loadDiagrams();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Diagrams & PRISMA 2020</h2>
          <p className="text-sm text-slate-500">
            Live Mermaid.js editor with SVG/PNG export and one-click PRISMA 2020 flowchart generation from your screening database.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleGeneratePrisma}
            disabled={!projectId}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg disabled:opacity-50"
          >
            <GitBranch className="w-3.5 h-3.5" /> Auto-Generate PRISMA 2020
          </button>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg bg-white"
          />
          <button
            onClick={handleSave}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg"
          >
            <Save className="w-3.5 h-3.5" /> Save
          </button>
        </div>
      </div>

      {prismaCounts && (
        <div className="flex flex-wrap gap-3 text-xs bg-white border border-slate-200 rounded-xl p-3">
          {Object.entries(prismaCounts).map(([k, v]) => (
            <span key={k} className="px-2.5 py-1 bg-slate-100 rounded-lg font-medium text-slate-700">
              {k.replace('_', ' ')}: <strong>{v}</strong>
            </span>
          ))}
        </div>
      )}

      {savedList.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="text-slate-500 font-medium">Saved:</span>
          {savedList.map((d) => (
            <button
              key={d.id}
              onClick={() => {
                setTitle(d.title);
                setCode(d.code);
              }}
              className="px-2.5 py-1 bg-white border border-slate-200 rounded-lg hover:bg-slate-50"
            >
              {d.title}
            </button>
          ))}
        </div>
      )}

      <MermaidEditor code={code} onChange={setCode} />
    </div>
  );
};
