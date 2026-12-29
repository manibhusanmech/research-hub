import React, { useEffect, useState } from 'react';
import { api, Project } from './api/client';
import { Sidebar, TabKey } from './components/Sidebar';
import { Diagrams } from './pages/Diagrams';
import { Discover } from './pages/Discover';
import { ScreenExtract } from './pages/ScreenExtract';
import { Settings } from './pages/Settings';
import { VerifyClaims } from './pages/VerifyClaims';
import { WikiChat } from './pages/WikiChat';
import { Writer } from './pages/Writer';

export function App() {
  const [activeTab, setActiveTab] = useState<TabKey>('discover');
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<number | null>(null);
  const [claimToVerify, setClaimToVerify] = useState<string | undefined>(undefined);

  const loadProjects = async () => {
    const list = await api.listProjects();
    setProjects(list);
    if (activeProjectId === null && list.length > 0) {
      setActiveProjectId(list[0].id);
    }
  };

  useEffect(() => {
    loadProjects();
  }, []);

  const handleCreateProject = async (name: string, description: string) => {
    const created = await api.createProject({ name, description });
    await loadProjects();
    setActiveProjectId(created.id);
  };

  const handleVerifyClaimFromWriter = (claim: string) => {
    setClaimToVerify(claim);
    setActiveTab('verify');
  };

  return (
    <div className="min-h-screen flex bg-slate-50">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        projects={projects}
        activeProjectId={activeProjectId}
        onSelectProject={setActiveProjectId}
        onCreateProject={handleCreateProject}
      />
      <main className="flex-1 p-6 lg:p-8 max-w-7xl mx-auto w-full overflow-x-hidden">
        {activeTab === 'discover' && (
          <Discover projectId={activeProjectId} onLibraryChanged={loadProjects} />
        )}
        {activeTab === 'screen' && <ScreenExtract projectId={activeProjectId} />}
        {activeTab === 'verify' && (
          <VerifyClaims projectId={activeProjectId} initialClaim={claimToVerify} />
        )}
        {activeTab === 'writer' && (
          <Writer projectId={activeProjectId} onVerifyClaim={handleVerifyClaimFromWriter} />
        )}
        {activeTab === 'wiki' && <WikiChat projectId={activeProjectId} />}
        {activeTab === 'diagrams' && <Diagrams projectId={activeProjectId} />}
        {activeTab === 'settings' && <Settings />}
      </main>
    </div>
  );
}

export default App;
