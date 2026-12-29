import { BookOpen, Plus, Save, Send } from 'lucide-react';
import React, { useEffect, useState } from 'react';
import { api, LibraryPaper, WikiPage } from '../api/client';

interface WikiChatProps {
  projectId: number | null;
}

export const WikiChat: React.FC<WikiChatProps> = ({ projectId }) => {
  const [pages, setPages] = useState<WikiPage[]>([]);
  const [activePage, setActivePage] = useState<WikiPage | null>(null);
  const [newTitle, setNewTitle] = useState('');
  const [papers, setPapers] = useState<LibraryPaper[]>([]);
  const [scope, setScope] = useState('project');
  const [scopePaperId, setScopePaperId] = useState<number | undefined>(undefined);
  const [scopeTag, setScopeTag] = useState('');
  const [chatInput, setChatInput] = useState('');
  const [messages, setMessages] = useState<{ role: 'user' | 'assistant'; text: string; sources?: any[] }[]>([]);
  const [chatting, setChatting] = useState(false);

  const loadData = async () => {
    if (!projectId) return;
    const [w, p] = await Promise.all([api.listWikiPages(projectId), api.listPapers(projectId)]);
    setPages(w);
    setPapers(p);
    if (!activePage && w.length > 0) setActivePage(w[0]);
  };

  useEffect(() => {
    loadData();
  }, [projectId]);

  const handleCreatePage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!projectId || !newTitle.trim()) return;
    const created = await api.createWikiPage(
      projectId,
      newTitle.trim(),
      `# ${newTitle.trim()}\n\nLink related notes with [[Concept Note]] and cite papers with [^paper-id].\n`
    );
    setNewTitle('');
    setPages([created, ...pages]);
    setActivePage(created);
  };

  const handleSavePage = async () => {
    if (!activePage) return;
    const updated = await api.updateWikiPage(activePage.id, {
      title: activePage.title,
      content: activePage.content,
    });
    setPages(pages.map((p) => (p.id === updated.id ? updated : p)));
  };

  const handleSendChat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!projectId || !chatInput.trim()) return;
    const q = chatInput.trim();
    setChatInput('');
    setMessages((m) => [...m, { role: 'user', text: q }]);
    setChatting(true);
    try {
      const res = await api.ragChat(projectId, q, scope, scopePaperId, scopeTag || undefined);
      setMessages((m) => [...m, { role: 'assistant', text: res.answer, sources: res.sources }]);
    } catch (err: any) {
      setMessages((m) => [...m, { role: 'assistant', text: `Error: ${err.message}` }]);
    } finally {
      setChatting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Wiki & Hybrid RAG Chat</h2>
        <p className="text-sm text-slate-500">
          Obsidian-style Markdown synthesis notes ([[wikilinks]] & [^paper-id]) paired with pgvector + PostgreSQL FTS RAG chat.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Wiki Notes */}
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm flex flex-col space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-1.5">
              <BookOpen className="w-4 h-4 text-indigo-600" /> Synthesis Notes
            </h3>
            {activePage && (
              <button
                onClick={handleSavePage}
                className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium bg-indigo-600 text-white rounded-lg hover:bg-indigo-500"
              >
                <Save className="w-3.5 h-3.5" /> Save Note
              </button>
            )}
          </div>

          <form onSubmit={handleCreatePage} className="flex gap-2">
            <input
              type="text"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="New note title..."
              className="flex-1 px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium bg-slate-900 text-white rounded-lg"
            >
              <Plus className="w-3.5 h-3.5" /> New
            </button>
          </form>

          <div className="flex flex-wrap gap-1.5">
            {pages.map((p) => (
              <button
                key={p.id}
                onClick={() => setActivePage(p)}
                className={`px-2.5 py-1 text-xs rounded-lg border ${
                  activePage?.id === p.id
                    ? 'bg-indigo-50 border-indigo-300 text-indigo-800 font-medium'
                    : 'bg-slate-50 border-slate-200 text-slate-600'
                }`}
              >
                {p.title}
              </button>
            ))}
          </div>

          {activePage ? (
            <textarea
              value={activePage.content}
              onChange={(e) => setActivePage({ ...activePage, content: e.target.value })}
              rows={15}
              className="w-full p-3 text-xs font-mono border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          ) : (
            <div className="py-12 text-center text-xs text-slate-400">Create a synthesis note to begin.</div>
          )}
        </div>

        {/* Hybrid RAG Chat */}
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm flex flex-col space-y-3 h-[560px]">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
            <h3 className="text-sm font-semibold text-slate-900">Hybrid RAG Chat</h3>
            <div className="flex items-center gap-2 text-xs">
              <select
                value={scope}
                onChange={(e) => setScope(e.target.value)}
                className="px-2 py-1 border border-slate-300 rounded-lg bg-white"
              >
                <option value="project">Entire Project</option>
                <option value="paper">Single Paper</option>
                <option value="tag">By Screening Tag</option>
              </select>
              {scope === 'paper' && (
                <select
                  value={scopePaperId ?? ''}
                  onChange={(e) => setScopePaperId(Number(e.target.value))}
                  className="px-2 py-1 border border-slate-300 rounded-lg bg-white max-w-[160px]"
                >
                  <option value="">Select paper...</option>
                  {papers.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.title}
                    </option>
                  ))}
                </select>
              )}
              {scope === 'tag' && (
                <input
                  type="text"
                  value={scopeTag}
                  onChange={(e) => setScopeTag(e.target.value)}
                  placeholder="Tag..."
                  className="px-2 py-1 border border-slate-300 rounded-lg w-24"
                />
              )}
            </div>
          </div>

          <div className="flex-1 overflow-y-auto space-y-3 pr-1">
            {messages.length === 0 && (
              <div className="text-xs text-slate-400 text-center py-12">
                Ask a question grounded in your project library (vector + full-text search).
              </div>
            )}
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`p-3 rounded-xl text-xs space-y-2 ${
                  m.role === 'user'
                    ? 'bg-indigo-600 text-white ml-8'
                    : 'bg-slate-50 border border-slate-200 text-slate-800 mr-4'
                }`}
              >
                <div className="whitespace-pre-wrap leading-relaxed">{m.text}</div>
                {m.sources && m.sources.length > 0 && (
                  <div className="pt-2 border-t border-slate-200 space-y-1">
                    <div className="font-semibold text-[11px] text-slate-600">Sources:</div>
                    {m.sources.map((s) => (
                      <div key={s.chunk_id} className="text-[11px] bg-white p-2 rounded border border-slate-200">
                        <span className="font-semibold text-indigo-700">
                          [^{s.paper_id}] {s.title}
                        </span>{' '}
                        {s.page_number ? `(p.${s.page_number})` : ''} — "{s.quote.slice(0, 140)}..."
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>

          <form onSubmit={handleSendChat} className="flex gap-2 pt-2 border-t border-slate-100">
            <input
              type="text"
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              placeholder="Ask across your papers..."
              className="flex-1 px-3 py-2 text-xs border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
            <button
              type="submit"
              disabled={chatting}
              className="inline-flex items-center gap-1 px-3.5 py-2 text-xs font-medium bg-indigo-600 text-white rounded-lg hover:bg-indigo-500 disabled:opacity-50"
            >
              <Send className="w-3.5 h-3.5" /> Ask
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
