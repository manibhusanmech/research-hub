import { FileUp, Network, Plus, Search, Trash2, Upload } from 'lucide-react';
import React, { useEffect, useState } from 'react';
import { api, LibraryPaper, SearchPaper } from '../api/client';
import { CitationGraph } from '../components/CitationGraph';
import { PdfViewer } from '../components/PdfViewer';

interface DiscoverProps {
  projectId: number | null;
  onLibraryChanged: () => void;
}

export const Discover: React.FC<DiscoverProps> = ({ projectId, onLibraryChanged }) => {
  const [query, setQuery] = useState('');
  const [source, setSource] = useState('both');
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState<SearchPaper[]>([]);
  const [selectedIdx, setSelectedIdx] = useState<Set<number>>(new Set());
  const [library, setLibrary] = useState<LibraryPaper[]>([]);
  const [networkType, setNetworkType] = useState('citation');
  const [graphData, setGraphData] = useState<{ nodes: any[]; edges: any[] }>({ nodes: [], edges: [] });
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [viewPdf, setViewPdf] = useState<{ id: number; title: string } | null>(null);

  const loadLibraryAndGraph = async () => {
    if (!projectId) return;
    const [papers, net] = await Promise.all([
      api.listPapers(projectId),
      api.getNetwork(projectId, networkType),
    ]);
    setLibrary(papers);
    setGraphData({ nodes: net.nodes, edges: net.edges });
  };

  useEffect(() => {
    loadLibraryAndGraph();
  }, [projectId, networkType]);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    setStatusMsg(null);
    try {
      const res = await api.searchPapers(query.trim(), source, 15);
      setResults(res.results);
      setSelectedIdx(new Set());
    } finally {
      setSearching(false);
    }
  };

  const toggleSelect = (idx: number) => {
    const next = new Set(selectedIdx);
    if (next.has(idx)) next.delete(idx);
    else next.add(idx);
    setSelectedIdx(next);
  };

  const handleImportSelected = async () => {
    if (!projectId || selectedIdx.size === 0) return;
    const chosen = Array.from(selectedIdx).map((i) => results[i]);
    const res = await api.importPapers(projectId, chosen);
    setStatusMsg(`Imported ${res.imported} paper(s), skipped ${res.duplicates_skipped} duplicate(s).`);
    setSelectedIdx(new Set());
    await loadLibraryAndGraph();
    onLibraryChanged();
  };

  const handleFileUpload = async (endpoint: string, e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !projectId) return;
    setStatusMsg(`Uploading ${file.name}...`);
    try {
      const res = await api.uploadFile(endpoint, projectId, file);
      setStatusMsg(`Uploaded ${file.name}: ${JSON.stringify(res)}`);
      await loadLibraryAndGraph();
      onLibraryChanged();
    } catch (err: any) {
      setStatusMsg(`Upload failed: ${err.message}`);
    }
    e.target.value = '';
  };

  const handleDeletePaper = async (id: number) => {
    await api.deletePaper(id);
    await loadLibraryAndGraph();
    onLibraryChanged();
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Discover & Network</h2>
        <p className="text-sm text-slate-500">
          Search OpenAlex & Semantic Scholar live, import RIS/BibTeX/PDFs with automatic deduplication, and explore citation networks.
        </p>
      </div>

      {/* Search & Import Bar */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-4">
        <form onSubmit={handleSearch} className="flex flex-wrap gap-2">
          <div className="relative flex-1 min-w-[260px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search academic literature (e.g., intermittent fasting metabolic health)..."
              className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
          <select
            value={source}
            onChange={(e) => setSource(e.target.value)}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
          >
            <option value="both">OpenAlex + Semantic Scholar</option>
            <option value="openalex">OpenAlex Only</option>
            <option value="semantic_scholar">Semantic Scholar Only</option>
          </select>
          <button
            type="submit"
            disabled={searching}
            className="px-4 py-2 text-sm font-medium bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg disabled:opacity-50"
          >
            {searching ? 'Searching...' : 'Search'}
          </button>
        </form>

        {/* Upload RIS / BibTeX / PDF */}
        <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-100 text-xs">
          <span className="font-medium text-slate-600 flex items-center gap-1">
            <Upload className="w-3.5 h-3.5" /> Import Files:
          </span>
          <label className="cursor-pointer px-3 py-1.5 bg-slate-100 hover:bg-slate-200 rounded-lg font-medium text-slate-700">
            RIS (.ris)
            <input type="file" accept=".ris,.txt" className="hidden" onChange={(e) => handleFileUpload('/discovery/upload-ris', e)} />
          </label>
          <label className="cursor-pointer px-3 py-1.5 bg-slate-100 hover:bg-slate-200 rounded-lg font-medium text-slate-700">
            BibTeX (.bib)
            <input type="file" accept=".bib,.txt" className="hidden" onChange={(e) => handleFileUpload('/discovery/upload-bibtex', e)} />
          </label>
          <label className="cursor-pointer px-3 py-1.5 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 rounded-lg font-medium flex items-center gap-1">
            <FileUp className="w-3.5 h-3.5" /> Upload PDF
            <input type="file" accept=".pdf" className="hidden" onChange={(e) => handleFileUpload('/discovery/upload-pdf', e)} />
          </label>
          {statusMsg && <span className="text-indigo-700 font-medium ml-auto">{statusMsg}</span>}
        </div>
      </div>

      {/* Live Search Results */}
      {results.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">
              Live Search Results ({results.length})
            </h3>
            <button
              onClick={handleImportSelected}
              disabled={selectedIdx.size === 0 || !projectId}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg disabled:opacity-50"
            >
              <Plus className="w-3.5 h-3.5" /> Import Selected ({selectedIdx.size})
            </button>
          </div>
          <div className="divide-y divide-slate-100 max-h-96 overflow-y-auto">
            {results.map((r, idx) => (
              <label key={idx} className="flex items-start gap-3 py-3 cursor-pointer hover:bg-slate-50 px-2 rounded-lg">
                <input
                  type="checkbox"
                  checked={selectedIdx.has(idx)}
                  onChange={() => toggleSelect(idx)}
                  className="mt-1 rounded border-slate-300 text-indigo-600"
                />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900">{r.title}</span>
                    <span className="px-1.5 py-0.5 text-[10px] rounded bg-slate-100 text-slate-600 uppercase">
                      {r.source}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    {r.authors.slice(0, 3).join(', ')} {r.year ? `(${r.year})` : ''} • {r.citation_count} citations
                    {r.doi ? ` • DOI: ${r.doi}` : ''}
                  </div>
                  {r.abstract && (
                    <p className="text-xs text-slate-600 mt-1 line-clamp-2">{r.abstract}</p>
                  )}
                </div>
              </label>
            ))}
          </div>
        </div>
      )}

      {/* Bibliometric Network */}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-1.5">
            <Network className="w-4 h-4 text-indigo-600" /> Bibliometric Network ({graphData.nodes.length} nodes, {graphData.edges.length} edges)
          </h3>
          <div className="flex items-center gap-1 bg-white border border-slate-200 rounded-lg p-1 text-xs">
            {[
              ['citation', 'Citation'],
              ['coauthorship', 'Co-Authorship'],
              ['cocitation', 'Co-Citation'],
              ['keyword', 'Keywords'],
            ].map(([val, label]) => (
              <button
                key={val}
                onClick={() => setNetworkType(val)}
                className={`px-2.5 py-1 rounded-md font-medium transition ${
                  networkType === val ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        <CitationGraph nodes={graphData.nodes} edges={graphData.edges} networkType={networkType} />
      </div>

      {/* Project Library */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
        <h3 className="text-sm font-semibold text-slate-900">Project Library ({library.length} papers)</h3>
        {library.length === 0 ? (
          <p className="text-xs text-slate-400">No papers in this project yet.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {library.map((p) => (
              <div key={p.id} className="py-2.5 flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-sm font-medium text-slate-900">{p.title}</div>
                  <div className="text-xs text-slate-500">
                    {p.authors.slice(0, 3).join(', ')} {p.year ? `(${p.year})` : ''} • {p.citation_count} citations • Source: {p.source}
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {p.has_pdf && (
                    <button
                      onClick={() => setViewPdf({ id: p.id, title: p.title })}
                      className="px-2 py-1 text-xs bg-indigo-50 text-indigo-700 rounded hover:bg-indigo-100"
                    >
                      View PDF
                    </button>
                  )}
                  <button
                    onClick={() => handleDeletePaper(p.id)}
                    className="p-1 text-slate-400 hover:text-rose-600"
                    title="Delete paper"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <PdfViewer
        paperId={viewPdf?.id ?? null}
        title={viewPdf?.title}
        onClose={() => setViewPdf(null)}
      />
    </div>
  );
};
