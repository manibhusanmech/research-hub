import { BookmarkPlus, CheckCircle, ExternalLink, ShieldAlert } from 'lucide-react';
import React, { useState } from 'react';
import { ClaimEvidence } from '../api/client';

interface EvidenceCardProps {
  evidence: ClaimEvidence;
  projectId: number | null;
  onSaveToProject: (evidenceId: number) => Promise<void>;
}

const STANCE_STYLE: Record<string, string> = {
  SUPPORTS: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  MIXED: 'bg-amber-50 text-amber-700 border-amber-200',
  REFUTES: 'bg-rose-50 text-rose-700 border-rose-200',
  NOT_ENOUGH_INFO: 'bg-slate-100 text-slate-600 border-slate-200',
};

export const EvidenceCard: React.FC<EvidenceCardProps> = ({
  evidence,
  projectId,
  onSaveToProject,
}) => {
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(Boolean(evidence.paper_id));

  const handleSave = async () => {
    setSaving(true);
    try {
      await onSaveToProject(evidence.id);
      setSaved(true);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-2.5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="space-y-1 flex-1 min-w-[240px]">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`px-2 py-0.5 text-[11px] font-semibold rounded-full border ${
                STANCE_STYLE[evidence.stance] || STANCE_STYLE.NOT_ENOUGH_INFO
              }`}
            >
              {evidence.stance}
            </span>
            <span className="px-2 py-0.5 text-[11px] font-medium rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200">
              {evidence.study_design}
            </span>
            <span className="text-[11px] text-slate-500">
              {evidence.year || 'n.d.'} • {evidence.citation_count} citations • Source: {evidence.source_type}
            </span>
          </div>
          <h4 className="text-sm font-semibold text-slate-900 leading-snug">{evidence.title}</h4>
          {evidence.authors?.length > 0 && (
            <p className="text-xs text-slate-500 truncate">{evidence.authors.slice(0, 4).join(', ')}</p>
          )}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {evidence.url && (
            <a
              href={evidence.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 px-2.5 py-1 text-xs border border-slate-200 rounded-lg text-slate-600 hover:bg-slate-50"
            >
              <ExternalLink className="w-3.5 h-3.5" /> Link
            </a>
          )}
          {projectId && (
            <button
              onClick={handleSave}
              disabled={saving || saved}
              className={`inline-flex items-center gap-1 px-2.5 py-1 text-xs rounded-lg font-medium transition ${
                saved
                  ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                  : 'bg-indigo-600 hover:bg-indigo-500 text-white'
              }`}
            >
              <BookmarkPlus className="w-3.5 h-3.5" />
              {saved ? 'Saved' : saving ? 'Saving...' : 'Save to Project'}
            </button>
          )}
        </div>
      </div>

      {evidence.verbatim_quote && (
        <div className="bg-slate-50 border-l-4 border-indigo-400 p-3 rounded-r-lg space-y-1">
          <p className="text-xs italic text-slate-800">"{evidence.verbatim_quote}"</p>
          <div className="flex items-center gap-1.5 text-[11px]">
            {evidence.quote_verified ? (
              <span className="inline-flex items-center gap-1 text-emerald-700 font-medium">
                <CheckCircle className="w-3.5 h-3.5" /> Verified verbatim quote
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 text-amber-700 font-medium">
                <ShieldAlert className="w-3.5 h-3.5" /> Unverified quote (paraphrased or partial match)
              </span>
            )}
          </div>
        </div>
      )}

      {evidence.reasoning && (
        <p className="text-xs text-slate-600 leading-relaxed">{evidence.reasoning}</p>
      )}
    </div>
  );
};
