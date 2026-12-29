import {
  BookOpen,
  CheckCircle2,
  FileText,
  Filter,
  GitBranch,
  PenTool,
  Plus,
  Search,
  Settings,
} from 'lucide-react';
import React, { useState } from 'react';
import { Project } from '../api/client';

export type TabKey =
  | 'discover'
  | 'screen'
  | 'verify'
  | 'writer'
  | 'wiki'
  | 'diagrams'
  | 'settings';

interface SidebarProps {
  activeTab: TabKey;
  onSelectTab: (tab: TabKey) => void;
  projects: Project[];
  activeProjectId: number | null;
  onSelectProject: (id: number) => void;
  onCreateProject: (name: string, description: string) => Promise<void>;
}

const NAV_ITEMS: { key: TabKey; label: string; sub: string; icon: React.ReactNode }[] = [
  { key: 'discover', label: 'Discover & Network', sub: 'OpenAlex + S2 + Graph', icon: <Search className="w-4 h-4" /> },
  { key: 'screen', label: 'Screen & Extract', sub: '2-Stage + Elicit Table', icon: <Filter className="w-4 h-4" /> },
  { key: 'verify', label: 'Verify Claims', sub: 'Consensus Meter', icon: <CheckCircle2 className="w-4 h-4" /> },
  { key: 'writer', label: 'Write & Verify', sub: 'Paperpal + Citations', icon: <PenTool className="w-4 h-4" /> },
  { key: 'wiki', label: 'Wiki & RAG Chat', sub: 'Notes + Hybrid RAG', icon: <BookOpen className="w-4 h-4" /> },
  { key: 'diagrams', label: 'Diagrams & PRISMA', sub: 'Mermaid + PRISMA 2020', icon: <GitBranch className="w-4 h-4" /> },
  { key: 'settings', label: 'LLM Gateway', sub: 'OpenAI-Compatible API', icon: <Settings className="w-4 h-4" /> },
];

export const Sidebar: React.FC<SidebarProps> = ({
  activeTab,
  onSelectTab,
  projects,
  activeProjectId,
  onSelectProject,
  onCreateProject,
}) => {
  const [creating, setCreating] = useState(false);
  const [newName, setNewName] = useState('');
  const [newDesc, setNewDesc] = useState('');

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    await onCreateProject(newName.trim(), newDesc.trim());
    setNewName('');
    setNewDesc('');
    setCreating(false);
  };

  return (
    <aside className="w-64 shrink-0 bg-slate-900 text-slate-100 flex flex-col h-screen sticky top-0 border-r border-slate-800">
      <div className="px-4 py-4 border-b border-slate-800 flex items-center gap-2.5">
        <div className="w-8 h-8 rounded-lg bg-indigo-500 flex items-center justify-center font-bold text-white shadow">
          <FileText className="w-4 h-4" />
        </div>
        <div>
          <h1 className="font-semibold text-sm tracking-tight">ResearchHub</h1>
          <p className="text-[11px] text-slate-400">Unified Research OS</p>
        </div>
      </div>

      {/* Project Selector */}
      <div className="p-3 border-b border-slate-800">
        <div className="flex items-center justify-between mb-1.5">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Active Project
          </span>
          <button
            onClick={() => setCreating(!creating)}
            className="text-xs text-indigo-400 hover:text-indigo-300 flex items-center gap-0.5"
            title="New Project"
          >
            <Plus className="w-3.5 h-3.5" /> New
          </button>
        </div>
        <select
          value={activeProjectId ?? ''}
          onChange={(e) => onSelectProject(Number(e.target.value))}
          className="w-full bg-slate-800 border border-slate-700 rounded-md px-2.5 py-1.5 text-xs text-slate-100 focus:outline-none focus:ring-1 focus:ring-indigo-500"
        >
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} ({p.paper_count})
            </option>
          ))}
        </select>

        {creating && (
          <form onSubmit={handleCreate} className="mt-2 space-y-1.5 bg-slate-800/80 p-2 rounded-md border border-slate-700">
            <input
              type="text"
              placeholder="Project name..."
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              className="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1 text-xs text-white"
              autoFocus
            />
            <input
              type="text"
              placeholder="Description (optional)"
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
              className="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1 text-xs text-white"
            />
            <div className="flex justify-end gap-1.5">
              <button
                type="button"
                onClick={() => setCreating(false)}
                className="px-2 py-0.5 text-[11px] text-slate-400 hover:text-white"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-2 py-0.5 text-[11px] bg-indigo-600 hover:bg-indigo-500 text-white rounded"
              >
                Create
              </button>
            </div>
          </form>
        )}
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto p-2 space-y-1">
        {NAV_ITEMS.map((item) => {
          const active = activeTab === item.key;
          return (
            <button
              key={item.key}
              onClick={() => onSelectTab(item.key)}
              className={`w-full flex items-start gap-2.5 px-3 py-2 rounded-lg text-left transition ${
                active
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'text-slate-300 hover:bg-slate-800 hover:text-white'
              }`}
            >
              <span className="mt-0.5 shrink-0">{item.icon}</span>
              <div className="min-w-0">
                <div className="text-xs font-medium truncate">{item.label}</div>
                <div className={`text-[10px] truncate ${active ? 'text-indigo-100' : 'text-slate-400'}`}>
                  {item.sub}
                </div>
              </div>
            </button>
          );
        })}
      </nav>

      <div className="p-3 border-t border-slate-800 text-[11px] text-slate-500">
        API-First • pgvector + OpenAlex + S2
      </div>
    </aside>
  );
};
