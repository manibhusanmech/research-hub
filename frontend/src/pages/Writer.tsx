import { BookMarked, CheckCircle2, Search, Sparkles, Wand2 } from 'lucide-react';
import React, { useRef, useState } from 'react';
import { api } from '../api/client';

interface WriterProps {
  projectId: number | null;
  onVerifyClaim: (claim: string) => void;
}

export const Writer: React.FC<WriterProps> = ({ projectId, onVerifyClaim }) => {
  const [draft, setDraft] = useState(
    'Intermittent fasting has been shown to improve insulin sensitivity in overweight adults. However, long-term adherence remains a significant challenge across clinical trials.'
  );
  const [suggestions, setSuggestions] = useState<any[]>([]);
  const [citationMatches, setCitationMatches] = useState<any[]>([]);
  const [doiInput, setDoiInput] = useState('');
  const [citationStyle, setCitationStyle] = useState('APA');
  const [doiResult, setDoiResult] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const getSelectedOrAll = () => {
    const el = textareaRef.current;
    if (el && el.selectionStart !== el.selectionEnd) {
      return draft.slice(el.selectionStart, el.selectionEnd).trim();
    }
    return draft.trim();
  };

  const handleCheckGrammar = async () => {
    setLoading(true);
    try {
      const res = await api.checkGrammar(draft);
      setSuggestions(res.suggestions);
    } finally {
      setLoading(false);
    }
  };

  const handleRewrite = async (mode: string) => {
    const text = getSelectedOrAll();
    if (!text) return;
    setLoading(true);
    try {
      const res = await api.rewriteText(text, mode);
      setDraft(res.rewritten);
    } finally {
      setLoading(false);
    }
  };

  const handleFindCitations = async () => {
    if (!projectId) return;
    const claim = getSelectedOrAll();
    setLoading(true);
    try {
      const res = await api.citationFinder(projectId, claim);
      setCitationMatches(res.matches);
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyDoi = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!doiInput.trim()) return;
    const res = await api.verifyDoi(doiInput.trim(), citationStyle);
    setDoiResult(res);
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Write & Verify (Paperpal + Citation Finder)</h2>
        <p className="text-sm text-slate-500">
          Grammar & tone suggestions, academic rewriting, local pgvector Citation Finder, CrossRef DOI verification, and one-click claim verification.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Editor */}
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
          <div className="flex flex-wrap items-center gap-2 border-b border-slate-100 pb-3">
            <button
              onClick={handleCheckGrammar}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg"
            >
              <Sparkles className="w-3.5 h-3.5" /> Grammar & Tone
            </button>
            {['Concise', 'Formal Academic', 'Paraphrase', 'Improve Flow'].map((mode) => (
              <button
                key={mode}
                onClick={() => handleRewrite(mode)}
                disabled={loading}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg font-medium"
              >
                <Wand2 className="w-3 h-3" /> {mode}
              </button>
            ))}
            <button
              onClick={handleFindCitations}
              disabled={loading || !projectId}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs bg-emerald-50 hover:bg-emerald-100 text-emerald-700 rounded-lg font-medium"
            >
              <Search className="w-3.5 h-3.5" /> Find Citations
            </button>
            <button
              onClick={() => onVerifyClaim(getSelectedOrAll())}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs bg-amber-50 hover:bg-amber-100 text-amber-800 rounded-lg font-medium ml-auto"
            >
              <CheckCircle2 className="w-3.5 h-3.5" /> Verify Claim
            </button>
          </div>

          <textarea
            ref={textareaRef}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            rows={14}
            className="w-full text-sm leading-relaxed text-slate-800 focus:outline-none resize-y"
            placeholder="Write or paste your manuscript paragraph here. Highlight any sentence to rewrite, find citations, or verify..."
          />
        </div>

        {/* Right Rail: Suggestions, Citation Finder & CrossRef */}
        <div className="space-y-4">
          {/* CrossRef DOI Verifier */}
          <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-2.5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
              <BookMarked className="w-3.5 h-3.5" /> CrossRef DOI Verifier
            </h3>
            <form onSubmit={handleVerifyDoi} className="space-y-2">
              <input
                type="text"
                value={doiInput}
                onChange={(e) => setDoiInput(e.target.value)}
                placeholder="10.1038/s41586-020-2649-2"
                className="w-full px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg"
              />
              <div className="flex gap-2">
                <select
                  value={citationStyle}
                  onChange={(e) => setCitationStyle(e.target.value)}
                  className="px-2 py-1.5 text-xs border border-slate-300 rounded-lg bg-white"
                >
                  <option value="APA">APA</option>
                  <option value="IEEE">IEEE</option>
                  <option value="Chicago">Chicago</option>
                  <option value="Vancouver">Vancouver</option>
                </select>
                <button
                  type="submit"
                  className="flex-1 px-3 py-1.5 text-xs font-medium bg-slate-900 text-white rounded-lg hover:bg-slate-800"
                >
                  Validate & Format
                </button>
              </div>
            </form>
            {doiResult && (
              <div className="text-xs p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                {doiResult.valid ? (
                  <p className="text-slate-800">{doiResult.formatted}</p>
                ) : (
                  <p className="text-rose-600">{doiResult.error}</p>
                )}
              </div>
            )}
          </div>

          {/* Grammar Suggestions */}
          {suggestions.length > 0 && (
            <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Editor Suggestions ({suggestions.length})
              </h3>
              <div className="space-y-2 max-h-60 overflow-y-auto">
                {suggestions.map((s, i) => (
                  <div key={i} className="text-xs p-2.5 rounded-lg bg-slate-50 border border-slate-200 space-y-1">
                    <div className="font-semibold text-slate-800">{s.issue}</div>
                    {s.excerpt && <div className="text-rose-600 line-through">{s.excerpt}</div>}
                    {s.replacement && <div className="text-emerald-700 font-medium">{s.replacement}</div>}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Citation Finder Results */}
          {citationMatches.length > 0 && (
            <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Local Library Matches ({citationMatches.length})
              </h3>
              <div className="space-y-2 max-h-72 overflow-y-auto">
                {citationMatches.map((m) => (
                  <div key={m.chunk_id} className="text-xs p-2.5 rounded-lg bg-indigo-50/60 border border-indigo-100 space-y-1">
                    <div className="font-semibold text-indigo-950">
                      {m.title} ({m.year || 'n.d.'})
                    </div>
                    <p className="text-slate-700 line-clamp-3">{m.content}</p>
                    <div className="text-[11px] text-indigo-700">
                      Score: {m.score} {m.page_number ? `• p.${m.page_number}` : ''}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
